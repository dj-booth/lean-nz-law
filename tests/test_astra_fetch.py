"""Only injected transports. The environment is replaced, never inspected."""
import hashlib
import io
import json
import logging
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from nzlaw.fetch import (API_BASE, FetchError, HttpResponse, LegislationClient,
                         ServerLimit, choose_latest_version)

WWW = "https://www.legislation.govt.nz"
KEY = "dummy-key-for-tests"
VID = "A_en_2024-12-01B"


def ok(data):
    return HttpResponse(200, json.dumps(data).encode(), {})


class FetchSafety(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.calls = []
        self.answers = []
        with patch("nzlaw.fetch.os.environ", {"NZ_LEGISLATION_API_KEY": KEY}):
            self.client = LegislationClient.from_env(self.root, transport=self.transport)
        self.client.limiter.clock = lambda: datetime.fromisoformat("2025-01-01T00:00:00+00:00")

    def transport(self, url, headers):
        self.calls.append(url)
        self.assertEqual(headers["X-Api-Key"], KEY)
        self.assertNotIn(KEY, url)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def test_strict_origins_before_cache_and_transport(self):
        for bad in [WWW + ".example", WWW + ":80", WWW + ":", WWW + ":bad",
                    "http://www.legislation.govt.nz", "https://example.org",
                    "https://a@api.legislation.govt.nz", "https://[", WWW + "\n"]:
            with self.subTest(bad=bad), self.assertRaises(FetchError):
                self.client._get(bad, "application/xml")
        self.assertFalse(self.calls)
        for destination in [WWW + "/x", "//other.invalid", API_BASE + ":444/x", "http://[bad"]:
            self.answers.append(HttpResponse(307, b"", {"LOCATION": destination}))
            with self.assertRaises(FetchError):
                self.client.get_json("jump")
        self.assertEqual(len(self.calls), 4)

    def test_no_echo_in_errors_output_cache_or_manifest(self):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output), self.assertLogs(level='DEBUG') as logs:
            logging.debug('capture started')
            for answer in [HttpResponse(302, b"", {"Location": "/?k=" + KEY}),
                           HttpResponse(302, b"", {"Location": "/%64" + KEY[1:]}),
                           HttpResponse(500, KEY.encode(), {}), URLError(KEY),
                           TimeoutError(KEY), OSError(KEY), ok({"url": WWW + "/" + KEY}),
                           HttpResponse(200, b'{"v":"\\u0064ummy-key-for-tests"}', {})]:
                self.answers.append(answer)
                with self.assertRaises(FetchError) as error:
                    self.client.get_json("v0/fail")
                self.assertNotIn(KEY, str(error.exception))
                self.assertNotIn(KEY, repr(vars(error.exception)))
            self.answers.extend([ok(self.version()), HttpResponse(200, KEY.encode(), {})])
            with self.assertRaises(FetchError):
                self.client.fetch_version_xml(VID)
            self.answers.append(HttpResponse(200, b"<act/>", {}))
            self.client.fetch_version_xml(VID)
        self.assertNotIn(KEY, output.getvalue())
        self.assertNotIn(KEY, '\n'.join(logs.output))
        self.assertTrue((self.root / "manifest.jsonl").exists())
        for path in self.root.rglob("*"):
            if path.is_file():
                self.assertNotIn(KEY.encode(), path.read_bytes())

    def version(self):
        return {"version_id": VID, "act_status": "repealed", "work_id": "A",
                "formats": [{"type": "xml", "url": WWW + ":443/a.xml"}]}

    def test_manifest_on_download_only_and_listing_reuse(self):
        body = b'<act date.terminated="nulldate"/>'
        self.answers.extend([ok({"results": [self.version()], "total": 1}),
                             HttpResponse(301, b"", {"Location": "/b.xml?tracking=1"}),
                             HttpResponse(200, body, {})])
        self.client.list_versions("A")
        self.client.fetch_version_xml(VID)
        self.assertEqual(len(self.calls), 3)
        self.answers.append(HttpResponse(301, b"", {"Location": "/b.xml?tracking=1"}))
        self.client.fetch_version_xml(VID)
        entry = json.loads((self.root / "manifest.jsonl").read_text())
        self.assertEqual(entry["source_url"], WWW + ":443/b.xml")
        self.assertEqual(entry["version_id"], VID)
        self.assertEqual(entry["sha256"], hashlib.sha256(body).hexdigest())
        self.assertEqual(entry["bytes"], len(body))
        self.assertEqual(entry["fetched_at"], "2025-01-01T00:00:00+00:00")
        self.assertTrue(entry["status_disagreement"])

    def test_listing_refresh_paging_and_future_filter(self):
        self.answers.extend(ok({"total": n, "results": [{"version_id": "A_en_" + stamp}]})
                            for n, stamp in [(1, "2024-01-01"), (2, "2099-01-01"),
                                             (2, "2024-12-01B")])
        self.client.list_versions("A")
        rows = self.client.list_versions("A")["results"]
        self.assertEqual(choose_latest_version(rows, today=date(2025, 1, 1))["version_id"], VID)
        self.assertIn("page=2", self.calls[-1])
        self.assertTrue(all("sort=desc" in url for url in self.calls))
        for suffix in ["", "A", "B", "Z", "AA"]:
            row = {"version_id": VID[:-1] + suffix}
            rows.append(row)
        self.assertEqual(choose_latest_version(rows, today=date(2025, 1, 1)), row)
        for bad in ["2099-12-01", "2024-02-31", "2024-02-28?"]:
            with self.assertRaises(FetchError):
                choose_latest_version([{"version_id": bad}], today=date(2025, 1, 1))

    def test_incomplete_or_repeated_listing_fails(self):
        first = ok({"total": 2, "results": [self.version()]})
        for last in [first, ok({"total": 2, "results": []}),
                     ok({"total": 1, "results": []}), ok({})]:
            self.answers.extend([first, last])
            with self.assertRaises(FetchError):
                self.client.list_versions("A")

    def test_limits_stop_with_delay(self):
        for status, headers, delay in [
            (403, {}, 300), (429, {"RETRY-AFTER": "9"}, 9),
            (429, {"Retry-After": "Wed, 01 Jan 2025 00:01:00 GMT"}, 60),
            (429, {"X-RateLimit-Reset": "1735689612"}, 12),
            (429, {"Retry-After": "invalid"}, None),
        ]:
            self.answers.append(HttpResponse(status, b"", headers))
            with self.assertRaises(ServerLimit) as raised:
                self.client.get_json("limited")
            self.assertEqual(raised.exception.retry_after, delay)
