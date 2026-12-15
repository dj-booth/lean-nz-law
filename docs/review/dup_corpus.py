"""Duplicate labels over a whole corpus, with the repository's parser and check.

Review evidence for AUDIT-3 item 4 and AUDIT-4 item 1 (the corpus counts in
`docs/PILOT-claude.md`). Structural checks of published text, not legal
advice.

Usage (repo root):
  python3 docs/review/dup_corpus.py CORPUS_XML_DIR OUT.json [--limit N]

Reads every `*.xml` under CORPUS_XML_DIR (recursively; files only, no
network), one file at a time, and runs `nzlaw.faults.duplicate_labels` on
it alone. Each file is first parsed with the fail-closed vocabulary gate
(AUDIT-3 item 7), as `tools/ingest.py` does. A file the gate refuses for
unseen markup is parsed again with the gate off, the way the corpus index
reads it, so the counts can be given both ways:

* all files the parser reads with the gate off (before item 7 this was
  the only way, so it is the figure to compare with earlier counts);
* only the files the gate admits (what a fail-closed run normalizes).

A file the parser refuses even with the gate off (an unseen attribute
value, or a link on an element it does not read) is listed as refused.

OUT.json holds every row with its file name and whether the gate admits
the file, plus the refused files. It holds names and ids, no XML. For the
live rows, `where` is a rough location read from the numbering scope
(form, preamble, table cell, schedule, body). It only locates a pattern;
it does not decide whether a number is wrong.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.faults import DUPLICATE_KINDS, duplicate_labels  # noqa: E402
from nzlaw.parse_xml import UnknownMarkup, parse_instrument  # noqa: E402


def where(row: dict) -> str:
    """A rough location for a row, from its numbering scope and context."""

    scope = row["scope"]
    if "form:" in scope:
        return "form"
    if "preamble" in scope:
        return "preamble"
    if "entry:" in scope:
        return "table cell"
    if row["ctx"].startswith("sch"):
        return "schedule"
    return "body"


def read(path: Path) -> tuple[dict | None, bool, str | None]:
    """``(document, admitted by the gate, refusal)``."""

    raw = path.read_text(encoding="utf-8")
    try:
        return parse_instrument(raw, path.name, "pco"), True, None
    except UnknownMarkup as error:
        if error.reason != "unseen-markup":
            return None, False, f"{error.reason}: {str(error)[:160]}"
    try:
        return parse_instrument(raw, path.name, "pco", vocabulary=False), False, None
    except UnknownMarkup as error:
        return None, False, f"{error.reason}: {str(error)[:160]}"


def totals(rows: list[dict]) -> dict:
    kinds = collections.Counter(row["kind"] for row in rows)
    return {"rows": len(rows), "by_kind": {kind: kinds.get(kind, 0) for kind in DUPLICATE_KINDS}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("corpus", type=Path, help="directory of corpus XML (read recursively)")
    parser.add_argument("out", type=Path, help="JSON file for every row (write it outside the repository)")
    parser.add_argument("--limit", type=int, default=0, help="read only the first N files (for a quick look)")
    args = parser.parse_args()
    start = time.time()
    files = sorted(args.corpus.rglob("*.xml"))
    if args.limit:
        files = files[: args.limit]
    rows: list[dict] = []
    refused: list[list[str]] = []
    admitted_files = 0
    for path in files:
        document, admitted, refusal = read(path)
        if document is None:
            refused.append([path.name, refusal or ""])
            continue
        admitted_files += admitted
        for row in duplicate_labels([document]):
            row["file"] = path.name
            row["admitted"] = admitted
            if row["kind"] == "live":
                row["where"] = where(row)
            rows.append(row)
    summary = {
        "files": len(files),
        "read_with_the_gate_off": len(files) - len(refused),
        "admitted_by_the_gate": admitted_files,
        "refused_even_with_the_gate_off": len(refused),
        "all_read_files": totals(rows),
        "gate_admitted_files": totals([row for row in rows if row["admitted"]]),
        "live_rows_by_where": dict(collections.Counter(row["where"] for row in rows if row["kind"] == "live")),
        "files_with_live_rows": len({row["file"] for row in rows if row["kind"] == "live"}),
        "seconds": round(time.time() - start),
    }
    payload = {
        "note": "Structural checks of published text, not legal advice. Names and ids only, no XML.",
        "summary": summary,
        "rows": rows,
        "refused": refused,
    }
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    live = collections.Counter(row["file"] for row in rows if row["kind"] == "live")
    for name, count in live.most_common(15):
        title = next(row["instrument_title"] for row in rows if row["file"] == name)
        print(f"  {count:4} live  {name}  {title[:60]}")


if __name__ == "__main__":
    main()
