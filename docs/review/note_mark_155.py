"""The retired rough note-mark rule: 155 rows = Astra's 148 plus 7 real numbers ("“1" in sch 3 of SR 2000/210 and six more).

RETIRED. This rule is not used by the pipeline and its 155 is withdrawn
(15e0550). The code's note-mark kind uses Astra's predicate,
`nzlaw.faults.is_note_mark`. On the 412 live rows at c88297e, this rule
finds Astra's 148 note marks (33 files) and 7 rows that are real numbers,
not marks (37 files in all): "“(a)" in Act 2026/18, "“1" to "“4" in
sch 3 of SR 2000/210, "(ii)" in SR 2003/256 and "i)" in SR 2018/72.

Review evidence for the queue-04 addendum (AUDIT-4 item 1): the AUDIT-3
item 4 section of `docs/PILOT-claude.md` once split the 412 live
duplicate-label rows of the whole corpus into rough classes, with 155
note-mark rows in 37 files. That split came from a scratch script
(`work2/run4/dup_classes.py`) that was never committed. This is that
script's rule, so the withdrawn figures can be checked, beside the
note-mark predicate the code now uses (`nzlaw.faults.is_note_mark`,
Astra's predicate).

Usage (repo root), offline:
  python3 docs/review/dup_corpus.py CORPUS_XML_DIR <scratch>/dup-c88297e.json --commit c88297e
  python3 docs/review/note_mark_155.py <scratch>/dup-c88297e.json

The first command runs the c88297e parser and duplicate check over the
corpus (the code of AUDIT-3 item 4); the second reads its live rows. The
rough rule, first match wins: a leaf label with any character other than
an ASCII letter, digit, dot or white space is a "note-mark label"; then a
scope inside a form, a preamble or a table cell; then a schedule context;
else the body. Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.faults import is_note_mark  # noqa: E402

ROUGH_MARK = re.compile(r"[^0-9A-Za-z.\s]")


def leaf(row: dict) -> str:
    return row["path"].split("/")[-1]


def rough_class(row: dict) -> str:
    """The withdrawn split's class for a live row (first match wins)."""

    if ROUGH_MARK.search(leaf(row)):
        return "note-mark label"
    if "form:" in row["scope"]:
        return "in a form"
    if "preamble" in row["scope"]:
        return "in a preamble"
    if "entry:" in row["scope"]:
        return "in a table cell"
    if row["ctx"].startswith("sch"):
        return "in a schedule"
    return "body"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("rows", type=Path, help="OUT.json of docs/review/dup_corpus.py")
    args = parser.parse_args()
    data = json.loads(args.rows.read_text(encoding="utf-8"))
    rows = data["rows"]
    live = [row for row in rows if row["kind"] == "live"]
    print(f"rows {len(rows)}; live {len(live)} in {len({row['file'] for row in live})} files")
    classes: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for row in live:
        classes[rough_class(row)][row["file"]] += 1
    print("withdrawn rough split:")
    for name, files in sorted(classes.items(), key=lambda item: -sum(item[1].values())):
        print(f"  {name}: {sum(files.values())} rows in {len(files)} files")
    rough = [row for row in live if ROUGH_MARK.search(leaf(row))]
    astra = [row for row in live if is_note_mark(leaf(row))]
    print(f"rough note-mark rule: {len(rough)} rows in {len({row['file'] for row in rough})} files")
    print(f"Astra's predicate (is_note_mark): {len(astra)} rows in {len({row['file'] for row in astra})} files")
    only_astra = [row for row in astra if row not in rough]
    only_rough = [row for row in rough if row not in astra]
    print(f"found by Astra's predicate only: {len(only_astra)}; by the rough rule only: {len(only_rough)}")
    for row in only_rough:
        print(f"  {row['file']}  {row['ctx']}  {row['path']}")


if __name__ == "__main__":
    main()
