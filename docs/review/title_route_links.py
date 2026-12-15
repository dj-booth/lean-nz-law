"""List the links the M13 title route names, and set them beside AUDIT-6's measurement.

Review evidence for queue 09 item 6. The report's amendment check
(`nzlaw.faults.amendment_links`) names a history note's instrument by its one
amending-leg title only when the note has no identifier and no root link, and
exactly one manifest work has the title (`note_names`, the title route). This
script walks the same references the check reads (kind `amending-provision`,
block `history`, in a history note), asks `note_names` how each note names
its instrument, and lists every link named by title: the file, the note's
title, the work it names, the link's target and where the corpus index
holds it.

It then compares that list with `docs/review/m13_titles.py`'s rows for
AUDIT-6's rule (manifest titles, one `amending-leg` element), which read the
XML directly: the same links, or which differ and why.

usage (repo root), offline:
  python3 docs/review/title_route_links.py NORM IDS.json.gz M13-TITLES.json [OUT.json]

NORM is the normalized corpus (`tools/ingest.py`), IDS.json.gz the corpus
index built with the manifest (`tools/corpus_index.py --manifest`), and
M13-TITLES.json the output of `m13_titles.py`. Structural checks of
published text, not legal advice.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.corpus import CorpusIds, normal_work_id  # noqa: E402
from nzlaw.faults import TITLE_ROUTE, note_names  # noqa: E402

HOST = "host"


def where(index: CorpusIds, href: str, named: str) -> tuple[str, str | None]:
    """The link's target, as m13_titles.py classes it."""

    holders = index.holders(href)
    if not holders:
        return "nowhere", None
    works = {normal_work_id(holder["work_id"]) for holder in holders if holder["class"] == HOST}
    if len(works) != 1:
        return "no single host copy", None
    work = next(iter(works))
    return ("match" if work == named else "mismatch"), work


def main() -> None:
    norm, index_path, m13_path = (Path(arg) for arg in sys.argv[1:4])
    out = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    index = CorpusIds.load(index_path)
    roots = {root_id: normal_work_id(index.files[number]["work_id"]) for root_id, number in index.roots.items()}
    named_by = collections.Counter()
    rows = []
    for path in sorted(norm.glob("*.json")):
        if path.name.endswith(".refusals.json"):
            continue
        instrument = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(instrument, dict) or "refs" not in instrument:
            continue
        source = Path(instrument.get("source_path") or instrument["id"]).name
        for ref in instrument["refs"]:
            if (ref["kind"] != "amending-provision" or ref.get("block") != "history"
                    or ref.get("in_history_note") is False):
                continue
            label, work, evidence = note_names(ref, roots, index)
            named_by[evidence or "nothing"] += 1
            if evidence != TITLE_ROUTE:
                continue
            href = ref.get("href") or ""
            result, holder = where(index, href, work)
            rows.append({"file": source, "instrument_id": instrument["id"], "site": ref.get("site"),
                         "amending_leg": label, "named_work_id": work, "href": href, "outcome": result,
                         "holder_work_id": holder})
    m13 = json.loads(m13_path.read_text(encoding="utf-8"))
    audit6 = [row for row in m13["rows"]["manifest titles"] if row["amending_leg_elements"] == 1]
    ours = collections.Counter((row["file"], row["href"]) for row in rows)
    theirs = collections.Counter((row["file"], row["href"]) for row in audit6)
    print("named_by:", dict(sorted(named_by.items())))
    print(f"title route: {len(rows)} links;",
          ", ".join(f"{name} {count}" for name, count in sorted(collections.Counter(r["outcome"] for r in rows).items())))
    print(f"AUDIT-6's rule (m13_titles.py, one amending-leg element): {len(audit6)} links;",
          ", ".join(f"{name} {count}" for name, count in sorted(collections.Counter(r["outcome"] for r in audit6).items())))
    only_ours = ours - theirs
    only_theirs = theirs - ours
    print("in both:", sum((ours & theirs).values()), "| title route only:", sum(only_ours.values()),
          "| AUDIT-6's rule only:", sum(only_theirs.values()))
    for key in sorted(only_ours):
        print("   title route only:", next(row for row in rows if (row["file"], row["href"]) == key))
    for key in sorted(only_theirs):
        print("   AUDIT-6's rule only:", next(row for row in audit6 if (row["file"], row["href"]) == key))
    for row in rows:
        if row["outcome"] != "match":
            print(f"   {row['outcome']}: {row}")
    if out:
        out.write_text(json.dumps({
            "named_by": dict(sorted(named_by.items())),
            "title_route": {"links": len(rows), "outcomes": dict(collections.Counter(r["outcome"] for r in rows))},
            "audit6_rule": {"links": len(audit6), "outcomes": dict(collections.Counter(r["outcome"] for r in audit6))},
            "in_both": sum((ours & theirs).values()),
            "title_route_only": [list(key) for key in sorted(only_ours.elements())],
            "audit6_rule_only": [list(key) for key in sorted(only_theirs.elements())],
            "rows": rows,
            "note": "Structural checks of published text, not legal advice.",
        }, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
