#!/usr/bin/env python3
"""Join the pilot's repealed and expired reference rows, row by row, with
the 247 that pilot.patch listed (backlog B4: "Explain any difference from
the pilot's 247").

  python3 docs/review/pilot247_join.py PILOT_REPORT_MD INACTIVE_ROWS -o OUT_JSON

PILOT_REPORT_MD is pilot.patch's report (r23-report.md): its "References
to repealed provisions" list holds rows like
``- `LMS170674` `sch1:p:LMS193895/p:LMS259714/15/2` → `LMS202224` (internal, repealed-provision)``,
the expired ones among them. INACTIVE_ROWS is the inactive-rows.jsonl (or
.jsonl.gz) of tools/inactive_refs.py on our pilot report; its repealed and
expired provision rows are joined. pilot.patch writes the Parts and
subparts above a provision into the site (``p:LMS193895/``); our sites leave
them out, and likewise the definition a paragraph is in (``def:ID/``), so
both sides drop those segments before the join, which is a multiset join on
(citing instrument, site, target id). Unmatched rows on
either side are listed with their site and our class.

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
from collections import Counter
from pathlib import Path

ROW = re.compile(r"^- `(?P<inst>[^`]+)` `(?P<site>[^`]+)` → `(?P<target>[^`]+)`(?: in `(?P<holder>[^`]+)`)? "
                 r"\((?P<scope>\w+), (?P<kind>[\w-]+)\)$")
# pilot.patch writes the Parts above a provision (p:ID/) and the definition
# a paragraph is in (def:ID/) into its sites; ours leave both out.
PART = re.compile(r"(?:p|def):[A-Z]+\d+/")
LISTS = ("repealed provision", "expired provision")


def normal(site: str) -> str:
    return PART.sub("", site)


def pilot_rows(path: Path) -> list[dict]:
    rows, section = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        found = ROW.match(line.strip())
        if found and section == "References to repealed provisions":
            rows.append(found.groupdict())
    return rows


def our_rows(path: Path) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as handle:
        return [row for row in map(json.loads, handle) if row["list"] in LISTS]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pilot_report", type=Path)
    parser.add_argument("rows", type=Path)
    parser.add_argument("-o", "--out", type=Path, required=True)
    args = parser.parse_args(argv)
    theirs = pilot_rows(args.pilot_report)
    ours = our_rows(args.rows)
    want = Counter((row["inst"], normal(row["site"]), row["target"]) for row in theirs)
    have = Counter((row["instrument_id"], normal(row["site"]), row["target_id"]) for row in ours)
    matched = want & have
    only_theirs = want - have
    only_ours = have - want
    by_key = {}
    for row in ours:
        by_key.setdefault((row["instrument_id"], normal(row["site"]), row["target_id"]), []).append(row)
    extra = []
    for key, number in sorted(only_ours.items()):
        row = by_key[key][0]
        extra.append({"instrument_id": key[0], "site": row["site"], "target_id": key[2], "times": number,
                      "list": row["list"], "scope": row["scope"], "site_status": row["site_status"],
                      "class": row["class"], "rule": row["rule"], "excerpt": row.get("excerpt")})
    site_kind = Counter(re.sub(r"^[^#:]*", "", item["site"]).split("/")[0] or item["site"] for item in extra
                        for _ in range(item["times"]))
    payload = {
        "kind": "pilot-247-join",
        "disclaimer": "Structural checks of published text. Not legal advice. Not an official version of New Zealand "
                      "legislation.",
        "pilot_rows": len(theirs),
        "pilot_by_scope": dict(Counter(row["scope"] for row in theirs)),
        "our_rows": len(ours),
        "our_by_list_and_scope": dict(Counter(f"{row['list']} / {row['scope']}" for row in ours)),
        "matched": sum(matched.values()),
        "only_pilot": [{"instrument_id": k[0], "site": k[1], "target_id": k[2], "times": n}
                       for k, n in sorted(only_theirs.items())],
        "only_ours": extra,
        "only_ours_by_site_kind": dict(site_kind.most_common()),
        "only_ours_by_site_status": dict(Counter(item["site_status"] for item in extra for _ in range(item["times"]))),
        "only_ours_by_list": dict(Counter(item["list"] for item in extra for _ in range(item["times"]))),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    print(json.dumps({key: payload[key] for key in ("pilot_rows", "our_rows", "matched", "only_ours_by_site_kind",
                                                    "only_ours_by_site_status", "only_ours_by_list")}
                     | {"only_pilot": len(payload["only_pilot"]), "only_ours": sum(i["times"] for i in extra)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
