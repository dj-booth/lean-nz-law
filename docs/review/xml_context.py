#!/usr/bin/env python3
"""Show where a match sits in an XML file's raw text: the elements open at
that point, outermost first, by a plain scan of the tags (no XML library),
and the raw text from the match. For hand checks (queue 07 item 3).

  python3 docs/review/xml_context.py FILE PATTERN [--after ID] [--nth N] [--chars N]

PATTERN is a regular expression over the raw text, for instance
'id="DLM6955623"' or '<quote.in '. With --after, the search starts at the
start tag of the element whose id is ID; --nth picks the Nth match (1 by
default). The open elements are listed with the attributes that decide host,
status, language and identity.

Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

TAG = re.compile(r"<!--.*?-->|<\?.*?\?>|<!\[CDATA\[.*?\]\]>|<!DOCTYPE[^>]*>|<(/?)([A-Za-z_][\w.:-]*)([^>]*?)(/?)>",
                 re.S)
ATTR = re.compile(r'([\w.:-]+)\s*=\s*"([^"]*)"')
SHOWN = ("id", "href", "deletion-status", "skeleton", "xml:lang", "quote", "in.amend")


def open_elements(text: str, offset: int) -> list[tuple[str, dict]]:
    stack: list[tuple[str, dict]] = []
    for match in TAG.finditer(text, 0, offset):
        closing, name, attrs, empty = match.groups()
        if name is None:
            continue
        if closing:
            while stack:
                if stack.pop()[0] == name:
                    break
        elif not empty:
            shown = {key: value for key, value in ATTR.findall(attrs) if key in SHOWN}
            stack.append((name, shown))
    return stack


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path)
    parser.add_argument("pattern")
    parser.add_argument("--after", help="start at the start tag of the element with this id")
    parser.add_argument("--nth", type=int, default=1)
    parser.add_argument("--chars", type=int, default=240)
    args = parser.parse_args(argv)
    text = args.file.read_text(encoding="utf-8")
    start = 0
    if args.after:
        found = re.search(r'<[^>]*\sid="%s"' % re.escape(args.after), text)
        if not found:
            print(f"no element with id {args.after}", file=sys.stderr)
            return 1
        start = found.start()
    matches = list(re.finditer(args.pattern, text[start:]))
    if len(matches) < args.nth:
        print(f"{len(matches)} matches", file=sys.stderr)
        return 1
    offset = start + matches[args.nth - 1].start()
    print(f"offset {offset}, line {text.count(chr(10), 0, offset) + 1}")
    for depth, (name, shown) in enumerate(open_elements(text, offset)):
        print("  " * depth + name + (" " + str(shown) if shown else ""))
    print("-- raw:", text[offset:offset + args.chars].replace("\n", " "))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
