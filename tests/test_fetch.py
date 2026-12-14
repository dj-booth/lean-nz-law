"""Fetch-layer tests. No network."""

from __future__ import annotations

import json
import os
import sys
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from nzlaw.fetch import (  # noqa: E402
    DAILY_LIMIT,
    WINDOW_LIMIT,
    WINDOW_SECONDS,
    ApiError,
    BotChallenge,
    Cache,
    DailyLimitError,
    HttpResponse,
    LegislationClient,
    MissingApiKey,
    RateLimiter,
    WindowLimitError,
    choose_latest_version,
)
from nzlaw.ingest import ingest_api_work  # noqa: E402


class Clock:
    def __init__(self, when: datetime):
        self.when = when

    def __call__(self) -> datetime:
        return self.when


class FetchTests(unittest.TestCase):
    def test_limits_match_the_api_rules(self):
        self.assertEqual(DAILY_LIMIT, 10_000)
        self.assertEqual(WINDOW_LIMIT, 2_000)
        self.assertEqual(WINDOW_SECONDS, 300)

    def test_missing_key_does_not_build_a_client(self):
        previous = os.environ.pop("NZ_LEGISLATION_API_KEY", None)
        try:
            with TemporaryDirectory() as tmp:
                with self.assertRaises(MissingApiKey):
                    LegislationClient.from_env(Path(tmp))
        finally:
            if previous is not None:
                os.environ["NZ_LEGISLATION_API_KEY"] = previous

    def test_daily_budget_resets_at_nz_midnight_and_window_can_refuse(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "rate.json"
            clock = Clock(datetime.fromisoformat("2026-12-12T23:00:00+13:00"))
            limiter = RateLimiter(path, clock=clock, daily_limit=1, window_limit=10)
            limiter.acquire(block=False)
            with self.assertRaises(DailyLimitError):
                limiter.acquire(block=False)
            clock.when = datetime.fromisoformat("2026-12-13T00:30:00+13:00")
            limiter.acquire(block=False)

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "rate.json"
            clock = Clock(datetime.fromisoformat("2026-12-12T12:00:00+13:00"))
            limiter = RateLimiter(path, clock=clock, daily_limit=10, window_limit=1)
            limiter.acquire(block=False)
            with self.assertRaises(WindowLimitError):
                limiter.acquire(block=False)

    def test_cache_hit_does_not_call_transport_or_spend_budget(self):
        with TemporaryDirectory() as tmp:
            calls = []

            def transport(url, headers):
                calls.append((url, headers))
                return HttpResponse(200, b'{"ok": true}', {})

            cache = Cache(Path(tmp))
            limiter = RateLimiter(Path(tmp) / "rate.json", daily_limit=1, window_limit=1)
            client = LegislationClient("test-key", cache, limiter, transport=transport)
            first = client.get_json("/v0/works/", {"page": 1})
            second = client.get_json("/v0/works/", {"page": 1})
            self.assertEqual(first, second)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][1]["X-Api-Key"], "test-key")
            self.assertNotIn("api_key", calls[0][0])
            blob = "".join(path.read_text(encoding="utf-8") for path in (Path(tmp) / "http").glob("*"))
            self.assertNotIn("test-key", blob)

    def test_key_is_not_sent_to_another_host_and_202_is_not_retried(self):
        with TemporaryDirectory() as tmp:
            calls = []

            def transport(url, headers):
                calls.append((url, dict(headers)))
                if url.endswith("/versions/"):
                    body = (
                        b'{"results":[{"version_id":"act_public_2020_1_en_2024-01-01",'
                        b'"work_id":"act_public_2020_1"}]}'
                    )
                    return HttpResponse(200, body, {})
                if "/v0/versions/" in url:
                    body = (
                        b'{"version_id":"act_public_2020_1_en_2024-01-01",'
                        b'"work_id":"act_public_2020_1","legislation_status":"in-force",'
                        b'"formats":[{"type":"xml","url":"https://www.legislation.govt.nz/sample.xml"}]}'
                    )
                    return HttpResponse(200, body, {})
                return HttpResponse(202, b"", {})

            cache = Cache(Path(tmp))
            limiter = RateLimiter(Path(tmp) / "rate.json")
            client = LegislationClient("secret-key", cache, limiter, transport=transport)
            with self.assertRaises(BotChallenge):
                client.fetch_version_xml("act_public_2020_1_en_2024-01-01")
            xml_calls = [item for item in calls if item[0].startswith("https://www.legislation.govt.nz")]
            self.assertEqual(len(xml_calls), 1)
            self.assertNotIn("X-Api-Key", xml_calls[0][1])
            self.assertNotIn("secret-key", xml_calls[0][0])
            metas = [
                json.loads(path.read_text(encoding="utf-8"))
                for path in Path(tmp).rglob("*.meta.json")
            ]
            self.assertTrue(all("www.legislation.govt.nz" not in meta["url"] for meta in metas))

    def test_redirect_drops_the_key_when_the_host_changes(self):
        with TemporaryDirectory() as tmp:
            seen = []

            def transport(url, headers):
                seen.append((url, dict(headers)))
                if url.startswith("https://api.legislation.govt.nz/jump"):
                    return HttpResponse(302, b"", {"Location": "https://files.example/x"})
                return HttpResponse(200, b"<act/>", {})

            client = LegislationClient(
                "secret-key",
                Cache(Path(tmp)),
                RateLimiter(Path(tmp) / "rate.json"),
                transport=transport,
            )
            response = client._get("https://api.legislation.govt.nz/jump", "application/xml")
            self.assertEqual(response.body, b"<act/>")
            self.assertEqual(seen[0][1]["X-Api-Key"], "secret-key")
            self.assertNotIn("X-Api-Key", seen[1][1])

    def test_key_is_sent_only_over_https_to_the_api_host_and_port(self):
        with TemporaryDirectory() as tmp:
            seen = []

            def transport(url, headers):
                seen.append((url, dict(headers)))
                if url.startswith("https://"):
                    return HttpResponse(302, b"", {"Location": "http://api.legislation.govt.nz/plain"})
                return HttpResponse(200, b"<act/>", {})

            client = LegislationClient(
                "secret-key",
                Cache(Path(tmp)),
                RateLimiter(Path(tmp) / "rate.json"),
                transport=transport,
            )
            client._get("https://api.legislation.govt.nz/jump", "application/xml")
            self.assertEqual(seen[0][1]["X-Api-Key"], "secret-key")
            self.assertEqual(seen[1][0], "http://api.legislation.govt.nz/plain")
            self.assertNotIn("X-Api-Key", seen[1][1])

            def sends(url: str) -> bool:
                return "X-Api-Key" in client._headers(url, "application/json")

            self.assertTrue(sends("https://api.legislation.govt.nz/v0/works/"))
            self.assertTrue(sends("https://api.legislation.govt.nz:443/v0/works/"))
            self.assertFalse(sends("http://api.legislation.govt.nz/v0/works/"))
            self.assertFalse(sends("https://api.legislation.govt.nz:8443/v0/works/"))
            self.assertFalse(sends("https://api.legislation.govt.nz:bad/v0/works/"))
            self.assertFalse(sends("ftp://api.legislation.govt.nz/v0/works/"))

    def test_error_messages_never_contain_the_key(self):
        key = "secret-key-0123456789"

        def echo(url, headers):
            # The key straddles the 200-character cut of the error detail.
            return HttpResponse(502, ("x" * 190 + headers.get("X-Api-Key", "")).encode(), {})

        def bounce(url, headers):
            if url.endswith("/jump"):
                return HttpResponse(302, b"", {"Location": f"/gone?echo={headers['X-Api-Key']}"})
            return HttpResponse(404, b"not found", {})

        for transport in (echo, bounce):
            with TemporaryDirectory() as tmp:
                client = LegislationClient(
                    key, Cache(Path(tmp)), RateLimiter(Path(tmp) / "rate.json"), transport=transport
                )
                with self.assertRaises(ApiError) as caught:
                    client.get_json("/v0/jump")
                message = str(caught.exception)
                self.assertNotIn("secret-key", message)
                self.assertIn("[redacted]", message)
                self.assertNotIn("secret-key", caught.exception.url)

    def test_choose_latest_uses_the_greatest_iso_date(self):
        chosen = choose_latest_version(
            [
                {"version_id": "act_public_1990_109_en_2020-01-01"},
                {"version_id": "act_public_1990_109_en_2022-08-30"},
                {"version_id": "act_public_1990_109_en_2021-05-05"},
            ]
        )
        self.assertEqual(chosen["version_id"], "act_public_1990_109_en_2022-08-30")

    def test_api_ingest_parses_xml_from_the_injected_client(self):
        xml = b"""<?xml version="1.0"?>
        <act id="DLM-API" year="2020" act.no="1" stage="in-force" xml:lang="en-NZ">
          <cover><title>From the API stub</title></cover>
          <body>
            <prov id="S1"><label>1</label>
              <prov.body><para><text>Text.</text></para></prov.body>
            </prov>
          </body>
        </act>
        """
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            def transport(url, headers):
                if url.endswith("/versions/"):
                    body = (
                        b'{"results":[{"version_id":"act_public_2020_1_en_2024-06-01",'
                        b'"work_id":"act_public_2020_1"}]}'
                    )
                    return HttpResponse(200, body, {})
                if "/v0/versions/" in url:
                    body = (
                        b'{"version_id":"act_public_2020_1_en_2024-06-01",'
                        b'"work_id":"act_public_2020_1","legislation_status":"in-force",'
                        b'"title":"From the API stub","formats":[{"type":"xml",'
                        b'"url":"https://api.legislation.govt.nz/files/act.xml"}]}'
                    )
                    return HttpResponse(200, body, {})
                return HttpResponse(200, xml, {})

            client = LegislationClient(
                "secret-key",
                Cache(root / "cache"),
                RateLimiter(root / "cache" / "rate.json"),
                transport=transport,
            )
            path = ingest_api_work("act_public_2020_1", root / "out", root / "cache", client=client)
            text = path.read_text(encoding="utf-8")
            self.assertIn("From the API stub", text)
            self.assertIn("act_public_2020_1_en_2024-06-01", text)
            self.assertNotIn("secret-key", text)
            self.assertEqual(json.loads(text)["classification"], "pco")

    def test_api_document_is_pco_even_if_its_title_says_synthetic(self):
        xml = (
            b'<?xml version="1.0"?><act id="DLM-SYN-TITLE" stage="in-force">'
            b"<cover><title>Synthetic Biology Act 2031</title></cover>"
            b'<body><prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov></body></act>'
        )

        def transport(url, headers):
            if url.endswith("/versions/"):
                return HttpResponse(200, b'{"results":[{"version_id":"act_public_2031_5_en_2031-01-01"}],"total":1,"page":1}', {})
            if "/v0/versions/" in url:
                body = (
                    b'{"version_id":"act_public_2031_5_en_2031-01-01","work_id":"act_public_2031_5",'
                    b'"formats":[{"type":"xml","url":"https://api.legislation.govt.nz/files/s.xml"}]}'
                )
                return HttpResponse(200, body, {})
            return HttpResponse(200, xml, {})

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = LegislationClient("k", Cache(root / "c"), RateLimiter(root / "c" / "r.json"), transport=transport)
            path = ingest_api_work("act_public_2031_5", root / "out", root / "c", client=client)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["classification"], "pco")


if __name__ == "__main__":
    unittest.main()
