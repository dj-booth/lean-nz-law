#!/usr/bin/env python3
"""Check that the M35-M50 mirror test fails when every numbering scope is emptied.

Committed from work2/run7/flatten_scope.py (queue 06 item 3); the code is
unchanged. It backs the 42db77e claim "with every provision's scope
emptied, the six boundary cases fail and the ten others pass". The same
check is part 2 of docs/review/numbering_mirror.py, committed in 42db77e,
which supersedes this script.

usage: flatten_scope.py <repo>
Parses each of the 16 documents, then replaces every provision's numbering
scope with one shared value (as if no boundary started a new list) and runs
the duplicate check. Prints which cases would then fail.

Command used (04 run): python3 -I -B flatten_scope.py <repo>
Output: "would fail: ['M35', 'M37', 'M39', 'M41', 'M43', 'M45']".
"""
import importlib
import sys
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(repo / "tools"))
sys.path.insert(0, str(repo / "tests"))
from nzlaw.faults import defect_lists  # noqa: E402
from nzlaw.parse_xml import parse_instrument  # noqa: E402

cases = importlib.import_module("test_parse").astra_numbering_cases()
failing = []
for number, (body, expected) in enumerate(cases, 35):
    document = parse_instrument(f'<act id="DLM4"><body>{body}</body></act>', "4.xml", classification="pco")
    for prov in document["provisions"]:
        prov["scope"] = type(prov["scope"])()  # empty: one numbering space for everything
    rows = [(row["kind"], row["ids"]) for row in defect_lists([document])["duplicate_labels"]]
    ok = rows == expected
    if not ok:
        failing.append(f"M{number}")
    print(f"M{number} {'pass' if ok else 'FAIL'}: {rows} (expected {expected})")
print("would fail:", failing)
