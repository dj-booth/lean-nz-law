#!/usr/bin/env python3
"""Run the full-corpus report and check its peak memory against the record.

``results/corpus/report-memory.json`` records a measured run of
tools/report.py over the corpus: the command, the revision, the platform,
the number of instrument files and the peak resident memory (queue 10 item
3). This script runs the same report and measures its peak the way
docs/review/peak_rss.py does: the largest resident set of the child,
``getrusage(RUSAGE_CHILDREN).ru_maxrss``. It exits 1 when the report fails
or the peak is more than 10% above the peak recorded for this platform, so
growth is seen when it happens. It exits 2 when there is nothing to compare
against: no recorded peak for this platform, or a different number of
files.

With ``--write`` it records the run instead (for this platform), with the
revision of the checkout and the report's sha256.

usage: report_memory.py NORM IDS PARITY OUT [--record FILE] [--write]
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / "results" / "corpus" / "report-memory.json"
# A run may peak this much above the record before the check fails.
TOLERANCE = 0.10
COMMAND = ("python3 tools/report.py NORM --corpus-index IDS --parity PARITY -o OUT "
           "(NORM: tools/ingest.py output for the corpus; IDS: tools/corpus_index.py output)")
NOTE = ("Peak resident memory of tools/report.py over the full corpus, measured by docs/review/report_memory.py "
        "(getrusage of the child, as docs/review/peak_rss.py). report_memory.py fails when a run peaks more "
        "than 10% above the peak recorded for its platform. Structural checks only, not legal advice.")


def platform_key() -> str:
    return f"{sys.platform}-{platform.machine()}"


def over_limit(peak: int, recorded: int, tolerance: float = TOLERANCE) -> bool:
    """True when ``peak`` is more than ``tolerance`` above ``recorded``."""

    return peak > recorded * (1 + tolerance)


def revision() -> str:
    """The checkout's commit, marked ``-dirty`` if tools/ has changes."""

    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                          text=True, check=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "tools"], cwd=ROOT, capture_output=True,
                           text=True, check=True).stdout.strip()
    return head + ("-dirty" if dirty else "")


def measure(norm: Path, ids: Path, parity: Path, out: Path) -> dict:
    command = [sys.executable, str(ROOT / "tools" / "report.py"), str(norm), "--corpus-index", str(ids),
               "--parity", str(parity), "-o", str(out)]
    start = time.time()
    rc = subprocess.run(command, cwd=ROOT, stdout=subprocess.DEVNULL).returncode
    wall = time.time() - start
    peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    if sys.platform != "darwin":
        peak *= 1024
    run = {"rc": rc, "peak_bytes": peak, "peak_gib": round(peak / 2**30, 2), "wall_seconds": round(wall, 1)}
    report = out / "report.json"
    if rc == 0 and report.exists():
        run["report_json_sha256"] = hashlib.sha256(report.read_bytes()).hexdigest()
    return run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("norm", type=Path, help="normalized instrument JSON (tools/ingest.py)")
    parser.add_argument("ids", type=Path, help="corpus id index (tools/corpus_index.py)")
    parser.add_argument("parity", type=Path, help="te reo parity results (results/corpus/tereo-parity.json)")
    parser.add_argument("out", type=Path, help="directory for the report")
    parser.add_argument("--record", type=Path, default=RECORD)
    parser.add_argument("--write", action="store_true", help="record this run for this platform")
    args = parser.parse_args(argv)
    files = sum(1 for _ in args.norm.glob("*.json"))
    run = measure(args.norm, args.ids, args.parity, args.out)
    key = platform_key()
    print(json.dumps({"platform": key, "files": files, **run}, indent=1), flush=True)
    if run["rc"] != 0:
        print("the report failed", file=sys.stderr)
        return 1
    record = json.loads(args.record.read_text(encoding="utf-8")) if args.record.exists() else {}
    if args.write:
        record.update(note=NOTE, command=COMMAND, tolerance=TOLERANCE)
        record.setdefault("runs", {})[key] = {
            "revision": revision(), "measured": datetime.date.today().isoformat(), "files": files,
            "python": platform.python_version(), **{name: run[name] for name in
                                                    ("peak_bytes", "peak_gib", "wall_seconds", "report_json_sha256")},
        }
        args.record.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"recorded for {key} in {args.record}")
        return 0
    recorded = (record.get("runs") or {}).get(key)
    if recorded is None:
        print(f"no recorded peak for {key}: nothing to compare (run with --write to record one)", file=sys.stderr)
        return 2
    if recorded["files"] != files:
        print(f"{files} files, but the record is for {recorded['files']}: not comparable", file=sys.stderr)
        return 2
    limit = recorded["peak_bytes"] * (1 + TOLERANCE)
    if over_limit(run["peak_bytes"], recorded["peak_bytes"]):
        print(f"FAIL: peak {run['peak_gib']} GiB is more than {TOLERANCE:.0%} above the recorded "
              f"{recorded['peak_gib']} GiB ({recorded['revision']}); limit {limit / 2**30:.2f} GiB", file=sys.stderr)
        return 1
    print(f"ok: peak {run['peak_gib']} GiB, recorded {recorded['peak_gib']} GiB ({recorded['revision']}), "
          f"limit {limit / 2**30:.2f} GiB", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
