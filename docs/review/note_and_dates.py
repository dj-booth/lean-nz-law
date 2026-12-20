"""Print history notes' full text and their amending instruments' dates.

Review evidence for queue 10 item 4 (`docs/PILOT-claude.md`, "two source
typos are not identifier mismatches"): the words of the notes as the report
read them (a report row keeps only the first 240 characters), and the
corpus index's dates of the works named.

usage (repo root), offline:
  python3 docs/review/note_and_dates.py NORMALIZED.json IDS.json.gz NOTE_ID [NOTE_ID ...] [--work WORK_ID ...]

NORMALIZED.json is one instrument from `tools/ingest.py`; IDS.json.gz the
corpus index (`tools/corpus_index.py`). Structural checks of published
text, not legal advice.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.corpus import CorpusIds, normal_work_id  # noqa: E402


def main() -> None:
    args = sys.argv[1:]
    works = set()
    if "--work" in args:
        at = args.index("--work")
        works = set(args[at + 1:])
        args = args[:at]
    instrument_path, index_path, *notes = args
    instrument = json.loads(Path(instrument_path).read_text(encoding="utf-8"))
    wanted = set(notes)
    for record in instrument["provisions"]:
        for note in record.get("history") or []:
            if note.get("id") in wanted:
                print(note["id"], "| section", record.get("label"), "|", note.get("raw"))
    if works:
        index = CorpusIds.load(Path(index_path))
        for entry in index.files:
            if normal_work_id(entry["work_id"]) in works:
                print(entry["work_id"], "|", entry.get("title"), "|", entry.get("dates"))


if __name__ == "__main__":
    main()
