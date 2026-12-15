"""List the date checks bug 1 changes: the audit's rows, and the new class.

Queue 09 item 1, bug 1 (AUDIT-7 section 5; docs/review/ASTRA-35b8fd4.md
section 9). Before the fix the assent and signature checks bound a note's
amending instrument by its one identifier alone. This script reads two corpus
report.json files, one from before the fix and one from after it, and lists:

- **the audit's rows**: every assent or signature row before the fix whose
  bound instrument's title is not in the note's text (``nzlaw.cite.fold``,
  the audit's test), with what the fixed check does with the note: an
  ``identifier-mismatch`` row, still bound (and how it is confirmed), or
  not compared;
- **the new class**: every ``identifier-mismatch`` row after the fix, with
  what speaks against the identifier: the link's one host holder is another
  instrument (``link``), the note has no such holder and its amending-leg
  gives another title (``amending-leg``), or the note gives neither
  (``nothing``).

The note's text is read in full from the normalized instruments (NORM_DIR,
one ``<root id>.json`` each, as ``tools/report.py`` read them): a report row
keeps only the first 240 characters of it.

usage: chain_binding.py BEFORE_REPORT_JSON AFTER_REPORT_JSON NORM_DIR [OUT_JSON]

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from chain_diff import load  # noqa: E402
from nzlaw.cite import fold  # noqa: E402


def note_texts(norm: Path, instrument_id: str) -> dict[str, str]:
    """Note id -> the note's full text, for one normalized instrument."""

    instrument = json.loads((norm / f"{instrument_id}.json").read_text(encoding="utf-8"))
    return {note["id"]: note.get("raw") or "" for record in instrument.get("provisions") or []
            for note in record.get("history") or [] if note.get("id")}


def main(argv: list[str]) -> int:
    before, after = load(argv[0]), load(argv[1])
    norm = Path(argv[2])
    texts: dict[str, dict[str, str]] = {}
    by_note_after: dict[str, list[dict]] = collections.defaultdict(list)
    for row in after.values():
        if row.get("note_id"):
            by_note_after[(row["instrument_id"], row["note_id"])].append(row)
    audit = []
    for key, row in sorted(before.items()):
        if row["check"] not in {"assent", "signature"}:
            continue
        if row["instrument_id"] not in texts:
            texts[row["instrument_id"]] = note_texts(norm, row["instrument_id"])
        text = texts[row["instrument_id"]].get(row["note_id"], row.get("excerpt") or "")
        if fold(row.get("amending_title") or "") in fold(text):
            continue
        now = [other for other in by_note_after.get((row["instrument_id"], row["note_id"]), [])
               if other["check"] in {"assent", "signature", "identifier-mismatch"}]
        if not now:
            outcome = "not compared (no row)"
        elif now[0]["check"] == "identifier-mismatch":
            outcome = "identifier-mismatch"
        else:
            outcome = f"still {now[0]['check']}, confirmed by {now[0].get('amending_confirmed_by')}"
        audit.append({"instrument_title": row["instrument_title"], "holder_path": row["holder_path"],
                      "note_id": row["note_id"], "check": row["check"], "note_date": row["note_date"],
                      "bound_before": row["amending_work_id"], "bound_title": row["amending_title"],
                      "after": outcome, "excerpt": row["excerpt"]})
    mismatches = []
    for key, row in sorted(after.items()):
        if row["check"] != "identifier-mismatch":
            continue
        if row.get("link_holder_work_id"):
            against = "link"
        elif row.get("amending_leg"):
            against = "amending-leg"
        else:
            against = "nothing"
        mismatches.append({"instrument_title": row["instrument_title"], "holder_path": row["holder_path"],
                           "note_id": row["note_id"], "note_date": row["note_date"],
                           "note_identifier": row["note_identifier"], "identifier_title": row["identifier_title"],
                           "link_holder_work_id": row.get("link_holder_work_id"),
                           "amending_leg": row.get("amending_leg"), "against": against})
    print(f"audit's rows (bound title not in the note text): {len(audit)}",
          dict(collections.Counter(row["check"] for row in audit)))
    for row in audit:
        print(f"  {row['check']:9} {row['instrument_title']} {row['holder_path']} {row['note_id']}: "
              f"{row['bound_title']} -> {row['after']}")
    print("identifier-mismatch rows:", len(mismatches), dict(collections.Counter(r["against"] for r in mismatches)))
    for row in mismatches:
        print(f"  [{row['against']}] {row['instrument_title']} {row['holder_path']} {row['note_id']}: "
              f"{row['note_identifier']} = {row['identifier_title']!r}; link in {row['link_holder_work_id']}; "
              f"amending-leg {row['amending_leg']!r}")
    if len(argv) > 3:
        Path(argv[3]).write_text(json.dumps({
            "audit_rows": audit, "identifier_mismatch": mismatches,
            "counts": {"audit_rows": dict(collections.Counter(row["after"] for row in audit)),
                       "identifier_mismatch": dict(collections.Counter(r["against"] for r in mismatches))},
            "note": "Structural checks of published text, not legal advice."},
            indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
