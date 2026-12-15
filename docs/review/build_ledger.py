"""Time and memory figures from a corpus build's ledger (queue 09 item 5).

usage: python3 docs/review/build_ledger.py WORK_DIR [--slow 5] [--top 10]

``bench_corpus.py`` appends one JSON row per ``lean`` process to
WORK_DIR/build.jsonl. A module built again (``--rerun``) is counted once,
by its latest row, as ``bench_corpus.py``'s summary counts it. This prints:
the modules and their outcomes; the total wall and CPU time of the ``lean``
processes; the median wall time; the modules over ``--slow`` seconds of
wall time; the slowest modules with their CPU time (wall well above CPU is
time spent waiting, not working); and the largest peak RSS. Standard library
only. Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path)
    ap.add_argument("--slow", type=float, default=5.0)
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args()
    recorded = [json.loads(line) for line in (args.work / "build.jsonl").read_text(encoding="utf-8").splitlines()]
    rows = list({row["path"]: row for row in recorded}.values())
    outcomes: dict[str, int] = {}
    for row in rows:
        key = "rc 0" if row.get("rc") == 0 else (row.get("skipped") and "skipped") or row.get("killed") or \
            f"rc {row.get('rc')}"
        outcomes[key] = outcomes.get(key, 0) + 1
    walls = [row.get("wall_s") or 0 for row in rows]
    cpus = [row.get("cpu_s") or 0 for row in rows]
    print(f"rows recorded: {len(recorded)}; modules: {len(rows)}; outcomes: {outcomes}")
    print(f"wall: {sum(walls):.1f} s; cpu: {sum(cpus):.1f} s; median wall: {statistics.median(walls):.2f} s; "
          f"over {args.slow:g} s of wall: {sum(1 for wall in walls if wall > args.slow)}")
    print(f"killed: {sum(1 for row in rows if row.get('killed'))}; "
          f"skipped: {sum(1 for row in rows if row.get('skipped'))}")
    print(f"slowest {args.top} by wall:")
    for row in sorted(rows, key=lambda r: -(r.get("wall_s") or 0))[:args.top]:
        print(f"    {row['path']:32} {row['title'][:60]:60} wall {row.get('wall_s')} s, cpu {row.get('cpu_s')} s, "
              f"{row.get('peak_rss_mb')} MB")
    print(f"largest {args.top} peak RSS:")
    for row in sorted(rows, key=lambda r: -(r.get("peak_rss_mb") or 0))[:args.top]:
        print(f"    {row['path']:32} {row['title'][:60]:60} {row.get('peak_rss_mb')} MB, wall {row.get('wall_s')} s")


if __name__ == "__main__":
    main()
