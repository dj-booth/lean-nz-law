#!/usr/bin/env python3
"""Scratch: run the be2726e encoding (one literal per list, plain decide, full
corpus index) on the real pilot Acts, one Lean file at a time, same guard.

usage: old_bench.py <old_src> <work> <module> [<module> ...]

Committed from work2/run3/scripts/old_bench.py in queue 05 item 0, as it was run for AUDIT-2 item 2, the before-run at be2726e.
Hardcoded paths are now relative to this file or to the home directory.
It measured the code of that time and was not re-run at a later commit.
"""
import json
import subprocess
import sys
from pathlib import Path

old, work = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
modules = sys.argv[3:]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench_pilot as B  # noqa: E402  (the committed runner: real lean binary, RSS guard)

xml = Path.home() / "lean-nz-law-context" / "pilot" / "xml"
norm, proj = work / "norm", work / "proj"
work.mkdir(parents=True, exist_ok=True)
if not norm.exists():
    subprocess.run([sys.executable, "tools/ingest.py", str(xml), "-o", str(norm), "--classification", "pco"],
                   cwd=old, check=True, capture_output=True)
if not proj.exists():
    subprocess.run(["cp", "-R", str(old), str(proj)], check=True)
    for stale in list((proj / "Gen").glob("*.lean")):
        stale.unlink()
    subprocess.run([sys.executable, "tools/generate.py", str(norm), "-o", str(proj), "--max-refs", "1"],
                   cwd=proj, check=True, capture_output=True)
lean = B.Lean(proj, 6144, 900)
build = proj / ".lake" / "build" / "lib" / "lean"
logs = work / "logs"
logs.mkdir(exist_ok=True)
jobs = [("NzLaw/Corpus.lean", build / "NzLaw" / "Corpus.olean")]
jobs += [(f"Gen/{m}.lean", build / "Gen" / f"{m}.olean") for m in modules]
for src, olean in jobs:
    result = lean.run(proj / src, olean, logs / (src.replace("/", "-") + ".txt"))
    first_error = next((l for l in (logs / (src.replace("/", "-") + ".txt")).read_text().splitlines() if "error" in l), "")
    print(json.dumps({"file": src, "rc": result["rc"], "killed": result["killed"], "wall_s": result["wall_s"],
                      "peak_rss_mb": result["peak_rss_mb"], "first_error": first_error[-160:]}), flush=True)
