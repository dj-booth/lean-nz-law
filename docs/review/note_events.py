"""Count history notes that record several events (queue 09 item 1, bug 2).

Reads normalized JSON (tools/ingest.py output) and counts the history notes
on provisions that carry ``events``: the parser gives a note ``events`` when
it holds more than one ``amending-operation`` or more than one
``amendment-date`` (``history_events`` in tools/nzlaw/parse_xml.py). For
each such note: its number of events, whether one of several events has no
date of its own (``event_dates`` in tools/nzlaw/chains.py), and the set of
its operations' first words. Backs the event counts in docs/PILOT-claude.md
(queue 09 item 1, bug 2).

usage: note_events.py NORMALIZED_DIR [--json OUT.json]

Structural checks only, not legal advice.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from nzlaw.chains import event_dates, note_events  # noqa: E402


def survey(norm: Path) -> dict:
    notes = 0
    with_events = 0
    by_count: collections.Counter = collections.Counter()
    by_operations: collections.Counter = collections.Counter()
    undated_event = 0
    for path in sorted(norm.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for record in doc.get("provisions") or []:
            for note in record.get("history") or []:
                notes += 1
                if "events" not in note:
                    continue
                events = note_events(note)
                with_events += 1
                by_count[len(events)] += 1
                if len(events) > 1 and any(not event_dates(event) for event in events):
                    undated_event += 1
                if len(events) > 1:
                    words = sorted({(event.get("amending_operation") or "-").split()[0].lower() for event in events})
                    by_operations["+".join(words)] += 1
    return {
        "notes_on_provisions": notes,
        "notes_with_events": with_events,
        "notes_by_number_of_events": {str(key): by_count[key] for key in sorted(by_count)},
        "notes_with_several_events_one_undated": undated_event,
        "notes_with_several_events_by_operations": dict(sorted(by_operations.items(), key=lambda item: (-item[1],
                                                                                                         item[0]))),
        "note": "Structural checks only, not legal advice.",
    }


def main(argv: list[str]) -> int:
    if len(argv) not in {2, 4} or (len(argv) == 4 and argv[2] != "--json"):
        print(__doc__, file=sys.stderr)
        return 2
    result = survey(Path(argv[1]))
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    if len(argv) == 4:
        Path(argv[3]).write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
