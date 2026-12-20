"""Count the identifier forms on notes with an href and one distinct amending-leg text.

Review evidence for queue 09 item 6 (`docs/PILOT-claude.md`, "The same 53
links as AUDIT-6's measurement"). Rerun at 8,890 files, `m13_titles.py`
gives the same named rows as at queue 06 item 1, but fewer notes with no
identifier: 1,347 became 1,192, and those with one distinct amending-leg
text 219 became 64. This script reads every history note in the corpus XML
that has an `amending-provision` href and exactly one distinct non-empty
amending-leg text and an identifier (`note_identifiers`), and counts the
notes whose identifier is a local or private Act number ("(2001 No 2
(L))"), the form the reader has recognised since queue 06 item 5.

usage (repo root), offline:
  python3 docs/review/m13_moved_notes.py CORPUS_XML

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import collections
import glob
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.parse_xml import note_identifiers  # noqa: E402

LOCAL_OR_PRIVATE = re.compile(r"\((L|P)\)")


def main() -> None:
    corpus = Path(sys.argv[1])
    counts = collections.Counter()
    examples = {}
    for path in sorted(glob.glob(str(corpus / "*" / "*.xml"))):
        root = ET.parse(path).getroot()
        for note in root.iter("history-note"):
            hrefs = [node.get("href") for node in note.iter("amending-provision") if node.get("href")]
            if not hrefs:
                continue
            text = " ".join("".join(note.itertext()).split())
            found = note_identifiers(text)
            if not found:
                continue
            elements = [" ".join("".join(node.itertext()).split()) for node in note.iter("amending-leg")]
            legs = [leg for leg in dict.fromkeys(elements) if leg]
            if len(legs) != 1:
                continue
            counts["notes with an identifier"] += 1
            if any(LOCAL_OR_PRIVATE.search(identifier) for identifier in found):
                counts["notes with a local or private identifier"] += 1
                examples.setdefault("local or private", (Path(path).name, note.get("id"), found, text[:160]))
            counts["notes with several identifiers"] += len(found) > 1
    print(dict(counts))
    for name, example in examples.items():
        print(name, example)


if __name__ == "__main__":
    main()
