#!/usr/bin/env python3
"""Run the corpus pipeline incrementally: ingest, global id index, and (with
--lean) Lean generation and proofs, one file and one Lean process at a time.

A content hash per XML file, with the code's hash, keys the ingest cache; a
module's text, its imports' keys and the toolchain key its proof. Unchanged
work is not done again (nzlaw.runner). WORK_DIR gets the normalized JSON
(norm/<version_id>.json, and norm.refusals.json beside it), the id index
(ids.json.gz), the Lean project (proj/), the journals, manifest.jsonl (one
line per XML file), run.json (this run) and runs.jsonl (every run, one line
each, so a corpus done in batches keeps each batch's record). Keep WORK_DIR
outside the repository: it is derived from corpus XML.

Examples:
  python3 tools/corpus_run.py ~/lean-nz-law-context/pilot/xml /tmp/pilot-run --lean
  python3 tools/corpus_run.py ~/lean-nz-law-context/corpus/xml /tmp/corpus-run \\
      --manifest ~/lean-nz-law-context/corpus/manifest.jsonl --lean --max-hours 1

Then: python3 tools/report.py WORK_DIR/norm --corpus-index WORK_DIR/ids.json.gz -o REPORT_DIR

Exit code: 3 when a batch or time limit stopped the run (run it again to go
on); otherwise 2 when a file was refused (markup outside the parser's checked
vocabulary, not well-formed, or a root id another file has: the run goes on
without it, as tools/ingest.py does, and says so on every run until the file
or the vocabulary changes), a root id is in two files or (with --lean) a
module was not proved; 0 when every file was ingested and every module proved.
Where ``ps`` cannot read a lean process's memory (missing, or denied by a
sandbox), stderr says how many ran with the timeout as their only guard.
Structural checks of published text, not legal advice. Not an official version.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.runner import Runner  # noqa: E402


def record(runner: Runner) -> Path:
    """Write run.json and add the run to runs.jsonl."""

    path = runner.finish()
    with open(runner.work / "runs.jsonl", "a", encoding="utf-8") as handle:
        handle.write(json.dumps(runner.run, ensure_ascii=False, sort_keys=True) + "\n")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("xml", type=Path, help="corpus XML directory (searched recursively)")
    parser.add_argument("work", type=Path, help="work directory, outside the repository")
    parser.add_argument("--manifest", type=Path, help="the corpus manifest.jsonl (work titles, sha256, "
                                                      "works with no XML)")
    parser.add_argument("--classification", choices=("pco", "synthetic"), default="pco")
    parser.add_argument("--lean", action="store_true", help="also generate the Lean modules and prove them")
    parser.add_argument("--limit-mb", type=int, default=6144, help="kill a lean process past this resident memory")
    parser.add_argument("--timeout", type=int, default=1800, help="kill a lean process past this many seconds")
    parser.add_argument("--max-hours", type=float, help="stop proving after this long (run again to go on)")
    parser.add_argument("--batch", type=int, help="parse at most this many changed files, and prove at most this "
                                                  "many changed modules, then stop (run again to go on)")
    args = parser.parse_args(argv)
    args.work.mkdir(parents=True, exist_ok=True)
    runner = Runner(args.xml, args.work, args.classification, args.manifest)
    ingest = runner.ingest(batch=args.batch)
    if ingest["stopped_before"] is not None:
        record(runner)
        print(f"stopped before {ingest['stopped_before']}: run again to go on", file=sys.stderr)
        return 3
    status = 0
    if ingest["refused"]:
        reasons = ", ".join(f"{reason} {count}" for reason, count in sorted(ingest["refused_by_reason"].items()))
        print(f"{ingest['refused']} file(s) refused ({reasons}); not checked. See {args.work / 'norm.refusals.json'}",
              file=sys.stderr)
        status = 2
    index = runner.index()
    if index["uniqueness"]["root_ids_in_more_than_one_file"]:
        print("a root id is in more than one file: see the refusals", file=sys.stderr)
        status = 2
    if args.lean:
        runner.generate()
        prove = runner.prove(args.limit_mb, args.timeout, args.max_hours, args.batch)
        if prove["memory_guard_unavailable"]:
            print(f"{prove['memory_guard_unavailable']} lean process(es) ran with no memory reading (ps missing or "
                  f"denied): the {args.timeout} s timeout applied, the {args.limit_mb} MB limit could not; "
                  f"see memory_guard_error in {args.work / 'proofs.jsonl'}", file=sys.stderr)
        if prove["stopped"] is not None:
            status = 3
            print(f"stopped before {prove['stopped']['path']} (job {prove['stopped']['next_job']} of "
                  f"{prove['stopped']['of']}): run again to go on", file=sys.stderr)
        elif prove["not_proved"]:
            status = 2
    print(record(runner))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
