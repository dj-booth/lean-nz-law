"""Count, over the whole corpus, the labelled elements the parser marks
"alternative": previous sibling is an "or" line (nzlaw.parse_xml.is_or_line)
and the sibling before that is labelled with the same label.
Usage: python3 or_exact.py CORPUS_DIR

Committed from work2/run5/or_exact.py (queue 05 item 0). The only change is
that the repository's tools are imported relative to this file.
"""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw.parse_xml import LABELLED, direct_text, is_or_line, local  # noqa: E402

hits = []
files = sorted(Path(sys.argv[1]).rglob("*.xml"))
for path in files:
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        continue
    for parent in root.iter():
        kids = list(parent)
        for i in range(2, len(kids)):
            child = kids[i]
            if local(child.tag) not in LABELLED:
                continue
            if not is_or_line(kids[i - 1]) or local(kids[i - 2].tag) not in LABELLED:
                continue
            label = direct_text(child, "label")
            if label and direct_text(kids[i - 2], "label") == label:
                hits.append((path.name, local(parent.tag), local(child.tag), label, kids[i - 2].get("id"), child.get("id")))
print("files", len(files), "marked", len(hits))
for hit in hits:
    print(*hit)
