#!/usr/bin/env python3
"""Count the element names the corpus XML uses (queue 07 item 4).

  python3 docs/review/corpus_element_names.py CORPUS_XML_DIR [NAME ...]

Prints the number of distinct element names, written as the extract writes
kinds (``atidlm:`` and ``atict:`` for the two Arbortext namespaces), and
for each NAME given, the elements and files that use it. Also compares the
names with the parser's vocabulary (KNOWN_ELEMENTS in
tools/nzlaw/parse_xml.py). Reads local files only.

Structural checks only, not legal advice.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.parse_xml import KNOWN_ELEMENTS  # noqa: E402

PREFIXES = {
    "{http://www.arbortext.com/namespace/atidlm}": "atidlm:",
    "{http://www.arbortext.com/namespace/atict}": "atict:",
}


def name_of(tag: str) -> str:
    for namespace, prefix in PREFIXES.items():
        if tag.startswith(namespace):
            return prefix + tag[len(namespace):]
    return tag


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    corpus, wanted = Path(argv[0]), argv[1:]
    elements: Counter = Counter()
    files: Counter = Counter()
    paths = sorted(corpus.rglob("*.xml"))
    for path in paths:
        seen = set()
        for _, el in ET.iterparse(path, events=("start",)):
            name = name_of(el.tag)
            elements[name] += 1
            seen.add(name)
        files.update(seen)
    known = {name_of(tag) for tag in KNOWN_ELEMENTS}
    print(json.dumps({
        "files": len(paths),
        "distinct_element_names": len(elements),
        "in_corpus_not_in_vocabulary": sorted(set(elements) - known),
        "in_vocabulary_not_in_corpus": sorted(known - set(elements)),
        "names": {name: {"elements": elements[name], "files": files[name]} for name in wanted},
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
