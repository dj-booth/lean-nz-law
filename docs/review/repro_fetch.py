"""Fetch-layer counter-examples (review evidence). No network.

Run from the repo root:  python3 docs/review/repro_fetch.py [CASE ...]

Every case injects a transport, so nothing is sent anywhere. The key
below is a dummy string, not a real key. Standard library only.

Cases f01, f02, f07 and f10 were fixed on this branch, so they now print
the fixed behaviour. See docs/REVIEW-claude.md for before and after.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.fetch import (  # noqa: E402
    ApiError,
    Cache,
    HttpResponse,
    LegislationClient,
    RateLimiter,
    choose_latest_version,
)

DUMMY = "dummy-key-for-tests"
CASES = {}


def case(fn):
    CASES[fn.__name__] = fn
    return fn


def client(tmp: str, transport) -> LegislationClient:
    return LegislationClient(DUMMY, Cache(Path(tmp)), RateLimiter(Path(tmp) / "rate.json"), transport=transport)


@case
def f01_key_sent_over_plain_http_and_other_port():
    seen = []

    def transport(url, headers):
        seen.append((url, "X-Api-Key" in headers))
        return HttpResponse(200, b"{}", {})

    with TemporaryDirectory() as tmp:
        c = client(tmp, transport)
        c._get("http://api.legislation.govt.nz/v0/works/", "application/json")
        c._get("https://api.legislation.govt.nz:8443/v0/works/", "application/json")
        c._get("https://api.legislation.govt.nz/v0/works/", "application/json")
    for url, sent in seen:
        print(f"  {url:55} key header attached: {sent}")


@case
def f02_redirect_downgrade_to_http_same_host():
    seen = []

    def transport(url, headers):
        seen.append((url, "X-Api-Key" in headers))
        if url.startswith("https://"):
            return HttpResponse(301, b"", {"Location": "http://api.legislation.govt.nz/v0/works/"})
        return HttpResponse(200, b"{}", {})

    with TemporaryDirectory() as tmp:
        client(tmp, transport).get_json("/v0/works/")
    for url, sent in seen:
        print(f"  {url:55} key header attached: {sent}")


@case
def f03_version_listing_is_cached_forever():
    calls = {"n": 0}

    def transport(url, headers):
        calls["n"] += 1
        date = "2024-01-01" if calls["n"] == 1 else "2026-12-01"
        body = json.dumps({"results": [{"version_id": f"act_public_1990_109_en_{date}"}], "total": 1, "page": 1}).encode()
        return HttpResponse(200, body, {})

    with TemporaryDirectory() as tmp:
        c = client(tmp, transport)
        first = choose_latest_version(c.list_versions("act_public_1990_109")["results"])["version_id"]
        second = choose_latest_version(c.list_versions("act_public_1990_109")["results"])["version_id"]
    print(f"  first run picks {first}; a later run (server now has 2026-12-01) picks {second}; transport calls: {calls['n']}")


@case
def f04_burst_403_and_daily_429():
    for status, headers in ((403, {}), (429, {"Retry-After": "3600", "X-RateLimit-Remaining": "0"})):
        def transport(url, hdrs, status=status, headers=headers):
            return HttpResponse(status, b'{"error":"limit"}', headers)

        with TemporaryDirectory() as tmp:
            try:
                client(tmp, transport).get_json("/v0/works/")
            except ApiError as error:
                print(f"  HTTP {status}: {type(error).__name__}: {error}")


@case
def f05_versions_listing_first_page_only_and_no_sort():
    requested = []

    def transport(url, headers):
        requested.append(url)
        # a server that ignored the documented default and returned ascending order, page 1 of 3
        results = [{"version_id": f"act_public_2007_97_en_{y}-04-01"} for y in range(1990, 2010)]
        return HttpResponse(200, json.dumps({"results": results, "total": 60, "page": 1, "per_page": 20}).encode(), {})

    with TemporaryDirectory() as tmp:
        listing = client(tmp, transport).list_versions("act_public_2007_97")
    print(f"  requested: {requested}")
    print(f"  total={listing['total']} but only {len(listing['results'])} results read; chosen: {choose_latest_version(listing['results'])['version_id']}")


@case
def f06_dedup_suffix_and_future_versions():
    pick = choose_latest_version([
        {"version_id": "act_public_2020_31_en_2023-12-31Z"},
        {"version_id": "act_public_2020_31_en_2023-12-31AA"},
    ])["version_id"]
    print(f"  among ...31Z and ...31AA the client picks {pick} (the docs do not define suffix order)")
    pick = choose_latest_version([
        {"version_id": "act_public_2020_31_en_2023-12-31"},
        {"version_id": "act_public_2020_31_en_2023-12-31A"},
    ])["version_id"]
    print(f"  among ...31 and ...31A the client picks {pick}")
    today = datetime.now().date().isoformat()
    pick = choose_latest_version([
        {"version_id": "act_public_2020_31_en_2025-07-01"},
        {"version_id": "act_public_2020_31_en_2099-01-01"},
    ])["version_id"]
    print(f"  today is {today}; with a future-dated version listed the client picks {pick}")


@case
def f07_error_detail_echo_reaches_message():
    def transport(url, headers):
        echoed = f"upstream error; request headers were X-Api-Key: {headers.get('X-Api-Key')}"
        return HttpResponse(502, echoed.encode(), {})

    with TemporaryDirectory() as tmp:
        try:
            client(tmp, transport).get_json("/v0/works/")
        except ApiError as error:
            print(f"  message printed by tools/ingest.py would contain the key: {DUMMY in str(error)}")


@case
def f08_network_error_is_not_a_fetch_error():
    import urllib.error

    def transport(url, headers):
        raise urllib.error.URLError("temporary failure in name resolution")

    with TemporaryDirectory() as tmp:
        try:
            client(tmp, transport).get_json("/v0/works/")
        except Exception as error:  # noqa: BLE001
            print(f"  raised {type(error).__module__}.{type(error).__name__}; tools/ingest.py catches only FetchError -> traceback")


@case
def f09_api_status_vs_xml_status():
    from nzlaw.ingest import ingest_api_work

    xml = (b'<?xml version="1.0"?><act id="DLM-X" stage="in-force"><cover><title>Old Act 1950</title></cover>'
           b'<body><prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov></body></act>')

    def transport(url, headers):
        if url.endswith("/versions/"):
            return HttpResponse(200, b'{"results":[{"version_id":"act_public_1950_1_en_2001-01-01"}],"total":1,"page":1}', {})
        if "/v0/versions/" in url:
            body = {"version_id": "act_public_1950_1_en_2001-01-01", "work_id": "act_public_1950_1", "title": "Old Act 1950",
                    "legislation_status": "no_value", "act_status": "repealed", "legislation_type": "act",
                    "administering_agencies": [], "formats": [{"type": "xml", "url": "https://api.legislation.govt.nz/x.xml"}]}
            return HttpResponse(200, json.dumps(body).encode(), {})
        return HttpResponse(200, xml, {})

    with TemporaryDirectory() as tmp:
        c = client(tmp, transport)
        path = ingest_api_work("act_public_1950_1", Path(tmp) / "out", Path(tmp), client=c)
        document = json.loads(path.read_text(encoding="utf-8"))
    print(f"  API act_status=repealed; normalized status={document['status']}; api block={document['api']}")
    print(f"  classification of an API-fetched document: {document['classification']}; instrument id: {document['id']} (work_id kept only in api block)")


@case
def f10_api_document_classified_synthetic_by_title():
    from nzlaw.ingest import ingest_api_work

    xml = (b'<?xml version="1.0"?><act id="DLM-Y" stage="in-force"><cover><title>Synthetic Biology (Gene Technology) Act 2031</title></cover>'
           b'<body><prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov></body></act>')

    def transport(url, headers):
        if url.endswith("/versions/"):
            return HttpResponse(200, b'{"results":[{"version_id":"act_public_2031_5_en_2031-01-01"}],"total":1,"page":1}', {})
        if "/v0/versions/" in url:
            body = {"version_id": "act_public_2031_5_en_2031-01-01", "work_id": "act_public_2031_5", "title": "x",
                    "legislation_status": "in_force", "legislation_type": "act", "administering_agencies": [],
                    "formats": [{"type": "xml", "url": "https://api.legislation.govt.nz/y.xml"}]}
            return HttpResponse(200, json.dumps(body).encode(), {})
        return HttpResponse(200, xml, {})

    with TemporaryDirectory() as tmp:
        path = ingest_api_work("act_public_2031_5", Path(tmp) / "out", Path(tmp), client=client(tmp, transport))
        document = json.loads(path.read_text(encoding="utf-8"))
    print(f"  API-fetched document classified as: {document['classification']}")


def main(argv: list[str]) -> None:
    for name in argv or list(CASES):
        print(f"== {name}")
        CASES[name]()


if __name__ == "__main__":
    main(sys.argv[1:])
