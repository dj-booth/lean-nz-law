"""Pluggable client for the NZ Legislation API.

The official API is https://api.legislation.govt.nz/v0. A key is required
(``NZ_LEGISLATION_API_KEY``). The key is sent only as the ``X-Api-Key``
header, and only over https to the API's host and port. It is never put
in a query string, a cache key, a plain-http request (a redirect to http
included), or a request to any other host or port.

Documented limits, enforced locally before a request is sent:

* 10,000 requests per key per day, resetting at midnight New Zealand time
* 2,000 requests per IP per 5 minutes

Cache hits do not count. HTTP 202 is treated as the bot challenge
described for automated clients of legislation.govt.nz. This client does
not retry it, does not change its user agent, and does not try to get
past it.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable
from zoneinfo import ZoneInfo

NZ = ZoneInfo("Pacific/Auckland")
API_BASE = "https://api.legislation.govt.nz"
USER_AGENT = (
    "lean-nz-law/0.1 (structural checks of NZ legislation; not an official client)"
)
DAILY_LIMIT = 10_000
WINDOW_LIMIT = 2_000
WINDOW_SECONDS = 5 * 60


class FetchError(Exception):
    """Base error for the fetch layer."""


class MissingApiKey(FetchError):
    """``NZ_LEGISLATION_API_KEY`` is not set."""


class DailyLimitError(FetchError):
    """The local daily budget for this key is exhausted."""


class WindowLimitError(FetchError):
    """The local 5-minute budget is exhausted and the caller will not wait."""

    def __init__(self, retry_at: float):
        super().__init__(f"window limit reached; retry after {retry_at:.0f}")
        self.retry_at = retry_at


class ApiError(FetchError):
    def __init__(self, status: int, url: str, detail: str = ""):
        super().__init__(f"HTTP {status} for {url}" + (f": {detail}" if detail else ""))
        self.status = status
        self.url = url


class BotChallenge(FetchError):
    """The URL answered HTTP 202. This client does not try to get past it."""

    def __init__(self, url: str):
        super().__init__(
            f"HTTP 202 from {url}. This client does not bypass bot protection."
        )
        self.url = url


@dataclass
class HttpResponse:
    status: int
    body: bytes
    headers: dict


Transport = Callable[[str, dict], HttpResponse]
Clock = Callable[[], datetime]


def _aware(now: datetime) -> datetime:
    if now.tzinfo is None:
        raise ValueError("clock must return a timezone-aware datetime")
    return now


class RateLimiter:
    """Persistent daily and 5-minute budgets.

    ``clock`` returns an aware datetime. ``sleep`` is called only when
    ``acquire(block=True)`` has to wait for the 5-minute window. If the
    clock does not move during that sleep, the wait is abandoned so a
    frozen test clock cannot loop.
    """

    def __init__(
        self,
        path: Path,
        clock: Clock | None = None,
        sleep: Callable[[float], None] | None = None,
        daily_limit: int = DAILY_LIMIT,
        window_limit: int = WINDOW_LIMIT,
        window_seconds: int = WINDOW_SECONDS,
    ):
        self.path = Path(path)
        self.clock = clock or (lambda: datetime.now(NZ))
        self.sleep = sleep or time.sleep
        self.daily_limit = daily_limit
        self.window_limit = window_limit
        self.window_seconds = window_seconds

    def _load(self) -> dict:
        if not self.path.exists():
            return {"day": "", "day_count": 0, "hits": []}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self, state: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(state, sort_keys=True) + "\n", encoding="utf-8")

    def acquire(self, block: bool = True) -> None:
        while True:
            now = _aware(self.clock())
            state = self._load()
            day = now.astimezone(NZ).date().isoformat()
            if state.get("day") != day:
                # The 5-minute window is independent of the daily reset.
                state = {"day": day, "day_count": 0, "hits": state.get("hits", [])}
            cutoff = now.timestamp() - self.window_seconds
            hits = [t for t in state.get("hits", []) if t > cutoff]
            if state["day_count"] >= self.daily_limit:
                raise DailyLimitError(
                    f"daily limit of {self.daily_limit} reached for {day} (Pacific/Auckland)"
                )
            if len(hits) >= self.window_limit:
                retry_at = min(hits) + self.window_seconds
                if not block:
                    raise WindowLimitError(retry_at)
                self.sleep(max(retry_at - now.timestamp(), 0))
                if self.clock().timestamp() <= now.timestamp():
                    raise WindowLimitError(retry_at)
                continue
            hits.append(now.timestamp())
            state["day_count"] += 1
            state["hits"] = hits
            self._save(state)
            return


class Cache:
    """Byte cache keyed by URL. The API key is not part of the key."""

    def __init__(self, root: Path):
        self.root = Path(root)

    def _paths(self, url: str) -> tuple[Path, Path]:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
        folder = self.root / "http"
        return folder / f"{digest}.meta.json", folder / f"{digest}.body"

    def get(self, url: str) -> bytes | None:
        meta, body = self._paths(url)
        if not meta.exists() or not body.exists():
            return None
        recorded = json.loads(meta.read_text(encoding="utf-8"))
        if recorded.get("url") != url:
            return None
        return body.read_bytes()

    def put(self, url: str, body: bytes) -> None:
        meta, dest = self._paths(url)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        meta.write_text(
            json.dumps({"url": url}, sort_keys=True) + "\n",
            encoding="utf-8",
        )


def urllib_transport(url: str, headers: dict, timeout: float = 60) -> HttpResponse:
    """GET ``url`` without following redirects. The caller does that."""

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            return None

    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with opener.open(request, timeout=timeout) as response:
            return HttpResponse(response.status, response.read(), dict(response.headers))
    except urllib.error.HTTPError as error:
        return HttpResponse(error.code, error.read(), dict(error.headers))


def _origin(url: str) -> tuple[str, str | None, int | None] | None:
    """``(scheme, host, port)`` with the default port filled in.

    Returns None when the port is not a number, so no key is sent there.
    """

    parts = urllib.parse.urlparse(url)
    try:
        port = parts.port
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if port is None:
        port = {"https": 443, "http": 80}.get(scheme)
    return scheme, parts.hostname, port


class LegislationClient:
    """JSON client for ``/v0``. ``transport`` replaces the network in tests."""

    def __init__(
        self,
        api_key: str,
        cache: Cache,
        limiter: RateLimiter,
        transport: Transport | None = None,
        base_url: str = API_BASE,
    ):
        if not api_key or not api_key.strip():
            raise MissingApiKey(
                "Set NZ_LEGISLATION_API_KEY. This client does not call the API without it."
            )
        self.api_key = api_key.strip()
        self.cache = cache
        self.limiter = limiter
        self.transport = transport or urllib_transport
        self.base_url = base_url.rstrip("/")

    @classmethod
    def from_env(cls, cache_dir: Path, **kwargs) -> "LegislationClient":
        key = os.environ.get("NZ_LEGISLATION_API_KEY", "")
        cache = Cache(cache_dir)
        limiter = RateLimiter(Path(cache_dir) / "rate-limit.json")
        return cls(api_key=key, cache=cache, limiter=limiter, **kwargs)

    def _sends_key(self, url: str) -> bool:
        """True only for https on the API's own host and port."""
        origin = _origin(url)
        return origin is not None and origin[0] == "https" and origin == _origin(self.base_url)

    def _headers(self, url: str, accept: str) -> dict:
        headers = {"User-Agent": USER_AGENT, "Accept": accept}
        if self._sends_key(url):
            headers["X-Api-Key"] = self.api_key
        return headers

    def _redact(self, text: str) -> str:
        """Remove the key from text that may reach an error message."""
        return text.replace(self.api_key, "[redacted]")

    def _once(self, url: str, accept: str) -> HttpResponse:
        cached = self.cache.get(url)
        if cached is not None:
            return HttpResponse(200, cached, {"X-Cache": "hit"})
        self.limiter.acquire()
        response = self.transport(url, self._headers(url, accept))
        shown = self._redact(url)
        if response.status == 202:
            raise BotChallenge(shown)
        if response.status == 401:
            raise ApiError(401, shown, "missing or invalid API key")
        if response.status == 429:
            raise ApiError(429, shown, "server rate limit")
        if response.status in {301, 302, 303, 307, 308}:
            return response
        if response.status != 200:
            # Redact before truncating, so a cut cannot leave part of the key.
            detail = self._redact(response.body.decode("utf-8", "replace"))[:200]
            raise ApiError(response.status, shown, detail)
        self.cache.put(url, response.body)
        return response

    def _get(self, url: str, accept: str) -> HttpResponse:
        current = url
        seen = 0
        while seen < 4:
            seen += 1
            response = self._once(current, accept)
            if response.status not in {301, 302, 303, 307, 308}:
                return response
            location = response.headers.get("Location") or response.headers.get("location")
            if not location:
                raise ApiError(response.status, self._redact(current), "redirect without Location")
            current = urllib.parse.urljoin(current, location)
        raise ApiError(0, self._redact(url), "too many redirects")

    def get_json(self, path: str, query: dict | None = None) -> dict:
        query = {k: v for k, v in (query or {}).items() if v is not None}
        if any(str(k).lower() == "api_key" for k in query):
            raise FetchError("refusing to put the API key in the query string")
        url = self.base_url + "/" + path.lstrip("/")
        if query:
            url += "?" + urllib.parse.urlencode(query)
        response = self._get(url, "application/json")
        return json.loads(response.body.decode("utf-8"))

    def list_works(self, page: int = 1, per_page: int = 100, **filters) -> dict:
        per_page = min(int(per_page), 100)
        return self.get_json(
            "/v0/works/",
            {"page": page, "per_page": per_page, **filters},
        )

    def iter_works(self, per_page: int = 100, **filters) -> Iterable[dict]:
        page = 1
        per_page = min(int(per_page), 100)
        while True:
            payload = self.list_works(page=page, per_page=per_page, **filters)
            results = payload.get("results") or []
            yield from results
            total = int(payload.get("total") or 0)
            if not results or page * per_page >= total:
                return
            page += 1

    def list_versions(self, work_id: str) -> dict:
        quoted = urllib.parse.quote(work_id, safe="")
        return self.get_json(f"/v0/works/{quoted}/versions/")

    def get_version(self, version_id: str) -> dict:
        quoted = urllib.parse.quote(version_id, safe="")
        return self.get_json(f"/v0/versions/{quoted}/")

    def fetch_version_xml(self, version_id: str) -> tuple[dict, bytes]:
        """Return ``(version_json, xml_bytes)``.

        The XML URL is the ``formats`` entry whose type is ``xml``. If that
        URL answers HTTP 202, ``BotChallenge`` is raised and nothing is cached
        for it.
        """

        version = self.get_version(version_id)
        xml_url = xml_format_url(version)
        response = self._get(xml_url, "application/xml")
        return version, response.body


def xml_format_url(version: dict) -> str:
    for item in version.get("formats") or []:
        if str(item.get("type", "")).lower() == "xml" and item.get("url"):
            return str(item["url"])
    raise ApiError(200, version.get("version_id", ""), "version payload has no xml format")


def choose_latest_version(results: list[dict]) -> dict:
    """Pick the version whose id contains the greatest ISO date.

    The version-list schema exposed by the docs does not include an
    ``is_latest`` flag (search results do, on ``latest_matching_version``).
    Until a real payload says otherwise, the greatest ``YYYY-MM-DD`` in
    ``version_id`` is the latest. Ties break on the id string.
    """

    if not results:
        raise ApiError(200, "versions", "work has no versions")

    def key(item: dict) -> tuple[str, str]:
        version_id = str(item.get("version_id") or "")
        found = re.findall(r"\d{4}-\d{2}-\d{2}", version_id)
        return (found[-1] if found else "", version_id)

    return max(results, key=key)
