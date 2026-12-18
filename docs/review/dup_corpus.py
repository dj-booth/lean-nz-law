"""Duplicate labels over a whole corpus, with the repository's parser and check.

Review evidence for AUDIT-3 item 4 and AUDIT-4 item 1 (the corpus counts in
`docs/PILOT-claude.md`). Structural checks of published text, not legal
advice.

Usage (repo root):
  python3 docs/review/dup_corpus.py CORPUS_XML_DIR OUT.json [--limit N] [--commit SHA]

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

Each row also has `positions`: where its members are among all the file's
elements in document order, one-based with the root as 1, so member `p` is
`list(root.iter())[p - 1]` (the parser's `order` plus 1). Many members have
no id, so ids alone cannot join two runs' groups; Astra asked for these
positions (docs/astra/REQUESTS.md, "ASTRA8 · Duplicate group positions").
Code from before the parser recorded `order` gives `positions: null`.

`--commit SHA` runs the parser and check of an earlier commit of this
repository instead of the working tree's: its `tools/` is taken with
`git archive` into a temporary folder (nothing is checked out). Code from
before the gate (53123f5) has no `vocabulary` switch, so every file it
reads counts as admitted. With `--commit c88297e` this gives the 1,134
rows and 412 live rows that `docs/PILOT-claude.md` gives under AUDIT-3
item 4 (see `note_mark_155.py`).
"""

from __future__ import annotations

import argparse
import collections
import importlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def pipeline_tools(commit: str | None, folder: str) -> Path:
    """The `tools/` folder to import: the working tree's, or COMMIT's."""

    if commit is None:
        return ROOT / "tools"
    archive = subprocess.run(["git", "-C", str(ROOT), "archive", commit, "tools"],
                             check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(folder, filter="data")
    return Path(folder) / "tools"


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


def read(path: Path, parse_xml) -> tuple[dict | None, bool, str | None]:
    """``(document, admitted by the gate, refusal)``."""

    raw = path.read_text(encoding="utf-8")
    try:
        return parse_xml.parse_instrument(raw, path.name, "pco"), True, None
    except parse_xml.UnknownMarkup as error:
        # No reason: code from before the gate, which has no second try.
        reason = getattr(error, "reason", None)
        if reason != "unseen-markup":
            return None, False, f"{reason or 'refused'}: {str(error)[:160]}"
    try:
        return parse_xml.parse_instrument(raw, path.name, "pco", vocabulary=False), False, None
    except parse_xml.UnknownMarkup as error:
        return None, False, f"{error.reason}: {str(error)[:160]}"


def member_positions(document: dict, rows: list[dict]) -> None:
    """Give each duplicate row of ``document`` its members' ``positions``:
    one-based places among all the file's elements in document order (the
    root is 1), the parser's ``order`` plus 1.

    A row's members are found again by the check's own key (context,
    language and numbering scope, ``nzlaw.faults.duplicate_labels``); their
    ids must be the row's ids, in order, or this stops."""

    groups: dict[tuple, list[dict]] = {}
    for prov in document["provisions"]:
        key = (prov["ctx"], prov.get("lang") or "", "/".join(prov.get("scope") or prov["path"]))
        groups.setdefault(key, []).append(prov)
    for row in rows:
        members = groups.get((row["ctx"], row["lang"], row["scope"]), [])
        if [prov["id"] for prov in members] != row["ids"]:
            raise ValueError(f"{row['instrument_id']} {row['ctx']} {row['scope']}: "
                             f"the members found are not the row's ({row['ids']})")
        row["positions"] = ([prov["order"] + 1 for prov in members]
                            if all("order" in prov for prov in members) else None)


def totals(rows: list[dict], kinds_in_order: tuple[str, ...]) -> dict:
    kinds = collections.Counter(row["kind"] for row in rows)
    return {"rows": len(rows), "by_kind": {kind: kinds.get(kind, 0) for kind in kinds_in_order}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("corpus", type=Path, help="directory of corpus XML (read recursively)")
    parser.add_argument("out", type=Path, help="JSON file for every row (write it outside the repository)")
    parser.add_argument("--limit", type=int, default=0, help="read only the first N files (for a quick look)")
    parser.add_argument("--commit", help="use this commit's tools/ (git archive) instead of the working tree's")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        sys.path.insert(0, str(pipeline_tools(args.commit, folder)))
        faults = importlib.import_module("nzlaw.faults")
        parse_xml = importlib.import_module("nzlaw.parse_xml")
        run(args, faults, parse_xml)


def run(args: argparse.Namespace, faults, parse_xml) -> None:
    start = time.time()
    files = sorted(args.corpus.rglob("*.xml"))
    if args.limit:
        files = files[: args.limit]
    rows: list[dict] = []
    refused: list[list[str]] = []
    admitted_files = 0
    for path in files:
        document, admitted, refusal = read(path, parse_xml)
        if document is None:
            refused.append([path.name, refusal or ""])
            continue
        admitted_files += admitted
        found = faults.duplicate_labels([document])
        member_positions(document, found)
        for row in found:
            row["file"] = path.name
            row["admitted"] = admitted
            if row["kind"] == "live":
                row["where"] = where(row)
            rows.append(row)
    summary = {
        "code": args.commit or "working tree",
        "files": len(files),
        "read_with_the_gate_off": len(files) - len(refused),
        "admitted_by_the_gate": admitted_files,
        "refused_even_with_the_gate_off": len(refused),
        "all_read_files": totals(rows, faults.DUPLICATE_KINDS),
        "gate_admitted_files": totals([row for row in rows if row["admitted"]], faults.DUPLICATE_KINDS),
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
