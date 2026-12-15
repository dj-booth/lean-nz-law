"""List the history notes that omit words from a provision (queue 09 item 1, bug 3).

Reads normalized JSON (tools/ingest.py output). For every history note on a
provision record:

- ``partial``: the notes whose only deletion removes words from the provision
  (``removing_words`` in tools/nzlaw/chains.py: the subject of a deleting
  operation is "the words", "the word" or "the expression", alone or placed
  by "In ..."). The chain checks count these as partial deletions, not
  deletion notes.
- ``broad_only``: deleting events about the note's provision whose text
  before the operation has "the word(s)" or "the expression(s)" anywhere
  (the broader rule of the watchdog's auto-save 00b642d) but whose subject
  is not words. Under the broader rule these would have stopped being
  deletion notes.
- ``omitted_not_words``: notes with an "omitted" event about the provision
  that is not a partial deletion (what else "omitted" removes).

Each note is listed with its instrument, provision path, id, operations and
at most 160 characters of its text. Backs the bug 3 counts in
docs/PILOT-claude.md.

usage: partial_deletions.py NORMALIZED_DIR [--json OUT.json]

Structural checks only, not legal advice.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from nzlaw.chains import _deletes, _operation, note_events, removes_words, removing_words, subject_events  # noqa: E402

BROAD = re.compile(r"\bthe (?:words?|expressions?)\b", re.IGNORECASE)
EXCERPT = 160


def entry(doc: dict, record: dict, note: dict) -> dict:
    return {"instrument_id": doc["id"], "instrument_title": doc["title"], "path": "/".join(record["path"]),
            "ctx": record["ctx"], "note_id": note.get("id"),
            "operations": [_operation(event) or None for event in note_events(note)],
            "excerpt": " ".join((note.get("raw") or "").split())[:EXCERPT]}


def broad(event: dict) -> bool:
    operation = _operation(event)
    if not operation:
        return False
    text = " ".join((event.get("raw") or "").split())
    cut = text.lower().find(operation)
    return bool(BROAD.search(text[:cut] if cut >= 0 else text))


def survey(norm: Path) -> dict:
    notes = 0
    partial, broad_only, omitted = [], [], []
    for path in sorted(norm.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for record in doc.get("provisions") or []:
            for note in record.get("history") or []:
                notes += 1
                if removing_words(note):
                    partial.append(entry(doc, record, note))
                    continue
                events = [event for event in subject_events(note) if _deletes(event)]
                if any(broad(event) and not removes_words(event) for event in events):
                    broad_only.append(entry(doc, record, note))
                if any(_operation(event).startswith("omitted") for event in events):
                    omitted.append(entry(doc, record, note))
    return {"notes_on_provisions": notes, "partial": len(partial), "broad_only": len(broad_only),
            "omitted_not_words": len(omitted), "partial_notes": partial, "broad_only_notes": broad_only,
            "omitted_not_words_notes": omitted,
            "note": "Structural checks only, not legal advice."}


def main(argv: list[str]) -> int:
    out = None
    if "--json" in argv:
        at = argv.index("--json")
        out = Path(argv[at + 1])
        argv = argv[:at] + argv[at + 2:]
    result = survey(Path(argv[0]))
    print(f"notes on provisions {result['notes_on_provisions']}; partial deletions (words removed) "
          f"{result['partial']}; broader rule only {result['broad_only']}; 'omitted' events not words "
          f"{result['omitted_not_words']}")
    for key in ("partial_notes", "broad_only_notes", "omitted_not_words_notes"):
        for row in result[key]:
            print(f"  {key[:-6]}: {row['instrument_title']} {row['ctx']}:{row['path']} {row['note_id']} "
                  f"{row['operations']}: {row['excerpt']}")
    if out is not None:
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
