"""The instruments with no host cross-reference, by title pattern (backlog B8).

Reads a report.json's coverage rows (``coverage.instruments_without_host_cross_references``)
and counts them by a title pattern, overall and by coverage class, then lists the 25 with
the most host provisions. Title patterns only: a reading aid for docs/REPORT-POLISH.md,
not a classification of the instruments. Structural checks of published text, not legal
advice. Not an official version.

usage: no_cross_titles.py REPORT_JSON
"""

from __future__ import annotations

import collections
import json
import re
import sys

PATTERNS = (
    ("title has 'Amendment'", r"\bAmendment\b"),
    ("Taxation Act", r"\bTaxation\b"),
    ("Reserves and Other Lands Disposal Act", r"Reserves and other Lands Disposal"),
    ("order", r"\bOrders?\b"),
    ("regulations, rules, notice, warrant or proclamation", r"\bRegulations?\b|\bRules\b|\bNotice\b|\bWarrant\b|\bProclamation\b"),
    ("other Act", r"\bAct\b"),
)


def pattern_of(title: str) -> str:
    for name, pattern in PATTERNS:
        if re.search(pattern, title, re.IGNORECASE if name.startswith("Reserves") else 0):
            return name
    return "other"


def main(path: str) -> int:
    rows = json.load(open(path, encoding="utf-8"))["coverage"]["instruments_without_host_cross_references"]
    overall = collections.Counter(pattern_of(row["title"]) for row in rows)
    print("instruments", len(rows))
    for name, number in overall.most_common():
        print(f"  {number:5d}  {name}")
    for name in sorted({row["class"] for row in rows}):
        found = collections.Counter(pattern_of(row["title"]) for row in rows if row["class"] == name)
        print(name, dict(found.most_common()))
    print("the 25 with the most host provisions:")
    for row in sorted(rows, key=lambda row: (-row["host_provisions"], row["instrument_id"]))[:25]:
        print(f"  {row['instrument_id']}  {row['host_provisions']:5d}  {pattern_of(row['title'])}  {row['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
