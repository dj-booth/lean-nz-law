# Offline fetch verification

Structural checks of published text, not legal advice.

The review at docs/REVIEW-claude.md:1093–1130 covers the original header and error tests. AUDIT-1 correction A14 and PILOT_NOTES.md §2 identify the dated www XML endpoint. No live service, key or response was used here.

* N35–36 and N44 (review lines 1093–1129 and 1252–1264). tools/nzlaw/fetch.py:197–228,275–306,330–380 disable implicit proxy and redirect handling, validate literal HTTPS authorities and restrict each redirect chain to its starting host. The initial URL can use api.legislation.govt.nz or www.legislation.govt.nz on port 443. Production uses from_env. A direct constructor requires an explicit transport for testing. URLs are checked before cache lookup. The client suppresses server error bodies and transport exceptions and refuses echoed credentials in successful responses before writing them. Checks cover literal, percent-escaped and JSON-escaped test echoes, without claiming protection against arbitrary encodings or a logging transport.
* N37–39 (review lines 1130–1194). fetch.py:411–436,470 onward request fresh descending pages, reject repeated IDs, wrong works, invalid totals or short reads, and choose the latest valid calendar date through today in Auckland. Bare dates precede A through Z, then AA onward by length and alphabetic order. This is a project convention. An ephemeral ~ ID can still change.
* N40–41 (review lines 1195–1228). fetch.py:231–249,330–380 stop without retry, expose a delay for possible 403 bursts and read 429 Retry-After seconds or HTTP dates with a Unix reset fallback. Network errors become FetchError, handled at tools/ingest.py:43–45.
* N42, N46 and N18 (review lines 1229–1240,1289–1303,644–662). fetch.py:307–328,442–457 reuse listing formats when present. Each successful fresh version XML download appends a line to the cache's manifest.jsonl before caching. A cache hit adds no download. The record pins the version, final query-free source, SHA-256, byte length, timestamp and status fields. A disagreement compares work-level act_status with presence of a termination date. Treat it as a prompt for review, especially on historical versions. Missing or incomparable statuses yield null.
* N43 (review lines 1241–1251). The limiter still assumes a single process and shared cache per key. N45 (1267–1288) concerns normalized output ownership. Use a fresh output directory for each run.

The old tests now expect authenticated www requests, refusal before disallowed hops, and sorted listing queries with a total. A synthetic future fixture moved to a past date to preserve its classification test. The missing-key test replaces the environment mapping. The echo test captures stdout, stderr, logging, exception text and all files including the manifest. Live paging support, the server's suffix convention and coordinated rate limits across clients remain unverified.

## Test transcript

From the checkout with bytecode disabled and TMPDIR set to the Astra scratch directory.

```text
$ python3 -m unittest discover -s tests -p '*fetch.py'
.................
----------------------------------------------------------------------
Ran 17 tests in 0.015s

OK
$ timeout 600 python3 -m unittest discover -s tests 2>&1 | tee "$S/tests1" | tail -5

----------------------------------------------------------------------
Ran 38 tests in 0.041s

FAILED (failures=2)
```

Only the two existing test_pipeline fixture comparisons failed.
