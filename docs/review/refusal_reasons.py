"""Every refusal reason of some corpus files, under two vocabularies.

usage: refusal_reasons.py CORPUS_XML_DIR FILE_NAME [FILE_NAME ...]

For each named file (a file name under CORPUS_XML_DIR), prints the reasons
``parse_xml.markup_problems`` gives with the vocabulary of this tree and
with the vocabulary before AUDIT-5 item 2 (the current one less
``DECIDED_ELEMENTS`` and ``DECIDED_ATTRIBUTES``, as in
``vocab_survey.py --vocabulary audit4``). Before item 2 the parser stopped at
the first reason, so a file refused for its vocabulary never showed its other
problems; SR 2016/225's ``quote.in`` href is the case the brief names.

Reasons, names and ids only. Structural checks only, not legal advice.
"""

from __future__ import annotations

import sys
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw import parse_xml as P  # noqa: E402


def reasons(root: ET.Element) -> list[tuple]:
    return [(problem.reason, problem.ident, len(problem.elements), len(problem.attributes))
            for problem in P.markup_problems(root)]


def main() -> None:
    corpus = Path(sys.argv[1])
    paths = {path.name: path for path in corpus.rglob("*.xml")}
    for name in sys.argv[2:]:
        root = ET.parse(paths[name]).getroot()
        hrefs = sum(1 for el in root.iter() if el.tag in {"intref", "extref", "leg-title"} and el.get("href"))
        print(name, f"({hrefs} citation hrefs)")
        print("  current vocabulary:", reasons(root))
        known = P.KNOWN_ELEMENTS, P.KNOWN_ATTRIBUTES
        P.KNOWN_ELEMENTS = P.KNOWN_ELEMENTS - set(P.DECIDED_ELEMENTS)
        P.KNOWN_ATTRIBUTES = P.KNOWN_ATTRIBUTES - set(P.DECIDED_ATTRIBUTES)
        try:
            print("  AUDIT-4 vocabulary:", reasons(root))
        finally:
            P.KNOWN_ELEMENTS, P.KNOWN_ATTRIBUTES = known
    print("(reason, id, unknown element names, unknown attribute names)")


if __name__ == "__main__":
    main()
