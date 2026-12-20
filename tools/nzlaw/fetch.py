"""Pluggable client for the NZ Legislation API.

The official API is https://api.legislation.govt.nz/v0. A key is required
(``NZ_LEGISLATION_API_KEY``). The key is sent only as the ``X-Api-Key``
header, and only over HTTPS to the API and www hosts on port 443. It is never put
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
import http.client
import json
import math
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from dataclasses import dataclass
from datetime import date, datetime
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

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with opener.open(request, timeout=timeout) as response:
            return HttpResponse(response.status, response.read(), dict(response.headers))
    except urllib.error.HTTPError as error:
        return HttpResponse(error.code, error.read(), dict(error.headers))


ALLOWED = {"api.legislation.govt.nz", "www.legislation.govt.nz"}
REDIRECTS = {301, 302, 303, 307, 308}


def _host(url: str) -> str:
    """Require a literal authority. Reject userinfo, empty ports and controls."""
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return ""
    if parts.scheme != "https" or re.search(r"[\x00-\x20\x7f\\]", url):
        return ""
    for host in ALLOWED:
        if parts.netloc.lower() in (host, host + ":443"):
            return host
    return ""


class ServerLimit(ApiError):
    """Stop immediately. retry_after is a delay in seconds, if known."""

    def __init__(self, status, headers, now):
        retry = headers.get("retry-after", "")
        try:
            delay = int(retry) if re.fullmatch(r"[0-9]{1,9}", retry) else (
                parsedate_to_datetime(retry).timestamp() - now
            )
        except (ValueError, TypeError, OverflowError, OSError):
            reset = headers.get("x-ratelimit-reset", "")
            delay = int(reset) - now if re.fullmatch(r"[0-9]{1,11}", reset) else None
        if status == 403:
            delay = max(WINDOW_SECONDS, delay or 0)
        self.retry_after = max(0, math.ceil(delay)) if delay is not None else None
        detail = "possible IP burst limit" if status == 403 else "daily rate limit"
        if self.retry_after is not None:
            detail += f", retry after {self.retry_after} seconds"
        super().__init__(status, "request", detail)


class LegislationClient:
    """JSON client for ``/v0``. ``transport`` replaces the network in tests."""

    def __init__(
        self,
        api_key: str,
        cache: Cache,
        limiter: RateLimiter,
        transport: Transport,
        base_url: str = API_BASE,
    ):
        if not api_key or not api_key.strip():
            raise MissingApiKey(
                "Set NZ_LEGISLATION_API_KEY. This client does not call the API without it."
            )
        self.api_key = api_key.strip()
        self.cache = cache
        self.limiter = limiter
        self.transport = transport
        self.listed = {}
        self.base_url = base_url.rstrip("/")

    @classmethod
    def from_env(cls, cache_dir: Path, **kwargs) -> "LegislationClient":
        key = os.environ.get("NZ_LEGISLATION_API_KEY", "")
        cache = Cache(cache_dir)
        limiter = RateLimiter(Path(cache_dir) / "rate-limit.json")
        kwargs.setdefault("transport", urllib_transport)
        return cls(api_key=key, cache=cache, limiter=limiter, **kwargs)

    def _headers(self, url: str, accept: str) -> dict:
        headers = {"User-Agent": USER_AGENT, "Accept": accept}
        if _host(url):
            headers["X-Api-Key"] = self.api_key
        return headers

    def _check_text(self, text: str) -> None:
        # Check raw and percent-escaped echoes, including nested URLs.
        for _ in range(4):
            if self.api_key in text:
                raise ApiError(0, "[redacted]", "refusing credential echo")
            decoded = urllib.parse.unquote(text)
            if decoded == text:
                break
            text = decoded

    def _check_url(self, url: str) -> None:
        self._check_text(url)
        if not _host(url):
            raise FetchError("refusing URL outside permitted HTTPS origins")
        query = urllib.parse.urlsplit(url).query
        for name, _ in urllib.parse.parse_qsl(query, keep_blank_values=True):
            if name.lower().replace("-", "_") in {"api_key", "x_api_key", "apikey"}:
                raise FetchError("refusing credentials in URL")

    def _manifest(self, version: dict, url: str, body: bytes) -> None:
        root = ET.fromstring(body)
        terminated = root.get("date.terminated")
        xml_status = None
        if terminated:
            xml_status = "in_force" if terminated == "nulldate" else "repealed"
        status = version.get("act_status")
        entry = {
            "version_id": version["version_id"], "work_id": version.get("work_id"),
            "source_url": url.split("#")[0].split("?")[0],
            "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
            "fetched_at": _aware(self.limiter.clock()).isoformat(),
            "act_status": status, "legislation_status": version.get("legislation_status"),
            "date.terminated": terminated,
            "status_disagreement": status != xml_status if xml_status and status in
                ("in_force", "repealed") else None,
        }
        line = json.dumps(entry, ensure_ascii=False, sort_keys=True)
        self._check_text(line)
        self.cache.root.mkdir(parents=True, exist_ok=True)
        with (self.cache.root / "manifest.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(line + "\n")

    def _get(self, url: str, accept: str, *, refresh=False, version=None) -> HttpResponse:
        self._check_url(url)
        original = _host(url)
        for _ in range(4):
            try:
                cached = None if refresh else self.cache.get(url)
                if cached is None:
                    self.limiter.acquire()
                    response = self.transport(url, self._headers(url, accept))
                else:
                    response = HttpResponse(200, cached, {})
            except (OSError, http.client.HTTPException, ValueError, UnicodeError):
                raise FetchError("network or cache read failed") from None
            status = response.status
            headers = {k.lower(): v for k, v in response.headers.items()}
            if status in REDIRECTS:
                location = headers.get("location")
                if not location:
                    raise ApiError(status, "request", "redirect without Location")
                self._check_text(location)
                try:
                    url = urllib.parse.urljoin(url, location)
                except ValueError:
                    raise FetchError("malformed redirect") from None
                self._check_url(url)
                if _host(url) != original:
                    raise FetchError("refusing cross-host redirect")
                continue
            if status == 202:
                raise BotChallenge("request")
            if status in (403, 429):
                raise ServerLimit(status, headers, self.limiter.clock().timestamp())
            if status != 200:
                detail = "missing or invalid API key" if status == 401 else "[redacted]"
                raise ApiError(status, "request", detail)
            try:
                self._check_text(response.body.decode("utf-8"))
                if accept == "application/json":
                    payload = json.loads(response.body)
                    if not isinstance(payload, dict):
                        raise FetchError("expected a JSON object")
                    self._check_text(json.dumps(payload, ensure_ascii=False))
                if cached is None:
                    if version is not None:
                        self._manifest(version, url, response.body)
                    if not refresh:
                        self.cache.put(url, response.body)
            except (ValueError, OSError, ET.ParseError, LookupError):
                raise FetchError("invalid response or cache write failed") from None
            return HttpResponse(200, response.body, {})
        raise ApiError(0, "request", "too many redirects")

    def get_json(self, path: str, query: dict | None = None, *, refresh=False) -> dict:
        query = {k: v for k, v in (query or {}).items() if v is not None}
        if any(str(k).lower() == "api_key" for k in query):
            raise FetchError("refusing to put the API key in the query string")
        url = self.base_url + "/" + path.lstrip("/")
        if query:
            url += "?" + urllib.parse.urlencode(query)
        response = self._get(url, "application/json", refresh=refresh)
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
        path = f"/v0/works/{quoted}/versions/"
        results, seen = [], set()
        page, total = 1, None
        while True:
            payload = self.get_json(path, {"sort": "desc", "page": page}, refresh=True)
            rows = payload.get("results")
            count = payload.get("total")
            if (type(count) is not int or count < 0 or not isinstance(rows, list)
                    or payload.get("page", page) != page or total not in (None, count)):
                raise FetchError("inconsistent versions page or total")
            total = count
            for row in rows:
                vid = row.get("version_id") if isinstance(row, dict) else None
                if (not isinstance(vid, str) or not vid.startswith(work_id + "_")
                        or vid in seen or row.get("work_id", work_id) != work_id):
                    raise FetchError("wrong or repeated version in listing")
                seen.add(vid)
                results.append(row)
            if len(results) == total:
                self.listed = {row["version_id"]: row for row in results}
                return {"results": results, "total": total}
            if not rows or len(results) > total:
                raise FetchError("versions listing does not match total")
            page += 1

    def get_version(self, version_id: str) -> dict:
        quoted = urllib.parse.quote(version_id, safe="")
        return self.get_json(f"/v0/versions/{quoted}/")

    def fetch_version_xml(self, version_id: str) -> tuple[dict, bytes]:
        """Return ``(version_json, xml_bytes)``.

        The XML URL is the ``formats`` entry whose type is ``xml``. If that
        URL answers HTTP 202, ``BotChallenge`` is raised and nothing is cached
        for it.
        """

        version = self.listed.get(version_id)
        if not version or not version.get("formats"):
            version = self.get_version(version_id)
        if version.get("version_id") != version_id:
            raise FetchError("version response does not match request")
        xml_url = xml_format_url(version)
        response = self._get(xml_url, "application/xml", version=version)
        return version, response.body


def xml_format_url(version: dict) -> str:
    formats = version.get("formats")
    for item in formats if isinstance(formats, list) else []:
        if not isinstance(item, dict):
            continue
        if str(item.get("type", "")).lower() == "xml" and item.get("url"):
            return str(item["url"])
    raise ApiError(200, "version", "version payload has no xml format")


def choose_latest_version(results: list[dict], *, today: date | None = None) -> dict:
    """Latest through NZ today. Suffix rank is bare, A, ... Z, AA, ... ."""
    today = today or datetime.now(NZ).date()
    eligible = []
    for item in results:
        match = re.search(r"(\d{4}-\d{2}-\d{2})([A-Z]*)$", str(item.get("version_id")))
        if not match:
            raise FetchError("invalid version date or suffix")
        try:
            day = date.fromisoformat(match[1])
        except ValueError:
            raise FetchError("invalid version date") from None
        if day <= today:
            eligible.append(((day, len(match[2]), match[2]), item))
    if not eligible:
        raise ApiError(200, "versions", "no version through NZ today")
    return max(eligible, key=lambda pair: pair[0])[1]
