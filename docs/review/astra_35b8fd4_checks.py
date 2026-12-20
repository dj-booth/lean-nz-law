"""Run Astra's brief-5 verifiers at 35b8fd4, read-only, in scratch (AUDIT-5 item 8).

usage (repo root):
  python3 docs/review/astra_35b8fd4_checks.py CORPUS PILOT_DIR WORK OUT_JSON
                                             [--only NAME ...] [--limit-mb 6144] [--timeout 3600]

1. `git archive 35b8fd4` into WORK/astra: Astra's whole tree, unchanged.
   `git archive` of each Claude revision the verifiers pin into
   WORK/archives/<short>/, with <short>.tree holding its tree id (Astra's D2
   layout; Astra's verifiers check every tree hash before running).
2. Runs, one at a time in WORK/astra, the commands Astra's SUMMARY.md gives
   for E1 and E3 to E6 with --check, then Astra's unit tests (NZW_PILOT_DIR
   set). Each run is killed past --limit-mb of resident memory (the process
   and its descendants, polled every 0.5 s) or --timeout seconds.
3. Records rc, wall time, peak RSS and the last lines of output, with the
   scratch, corpus and pilot paths replaced by WORK, CORPUS and PILOT.

Not run: E2 (Lean builds of the 25 Acts at three revisions) and the archive
replays (queue.py, round5.py: the test suites of ten earlier Claude trees).

Nothing under Astra's paths in this repository is read or written: the tree
comes from `git archive`. Structural checks only, never legal advice.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tarfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TIP = "35b8fd4ef41eca8f839de6b63adf9ae0e80ef67d"
REVISIONS = ("fcf050a", "1177a5c", "1edf99b", "79fb26a")
CHECKS = {
    "e1_failclosed_1edf99b": ["tools/verify/failclosed.py", "1edf99b", "{C}", "--pilot-xml", "{P}", "--archives",
                              "{T}", "--check"],
    "e1_failclosed_79fb26a": ["tools/verify/failclosed.py", "79fb26a", "{C}", "--pilot-xml", "{P}", "--archives",
                              "{T}", "--check"],
    "e3_amendments": ["tools/verify/amendments.py", "{C}", "--archives", "{T}", "--check"],
    "e3_timeline": ["tools/verify/timeline.py", "{C}", "--pilot-xml", "{P}", "--archives", "{T}", "--check"],
    "e4_alignment": ["tools/verify/alignment.py", "{C}", "--archives", "{T}", "--check"],
    "e5_repealed": ["tools/verify/repealed.py", "{C}", "--check"],
    "e6_reuse": ["tools/verify/reuse.py", "{C}", "--check"],
    "unit_tests": ["-m", "unittest", "discover", "-s", "tests", "-p", "test_astra_*.py"],
}


def git(*args: str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, **kw)


def unpack(rev: str, dest: Path) -> None:
    dest.mkdir(parents=True)
    tar = dest.parent / f"{dest.name}.tar"
    git("archive", f"--output={tar}", rev)
    with tarfile.open(tar) as handle:
        handle.extractall(dest, filter="tar")
    tar.unlink()


def setup(work: Path) -> None:
    if (work / "astra").exists():
        return
    unpack(TIP, work / "astra")
    for rev in REVISIONS:
        unpack(rev, work / "archives" / rev)
        tree = git("rev-parse", f"{rev}^{{tree}}", capture_output=True, text=True).stdout.strip()
        (work / "archives" / f"{rev}.tree").write_text(tree + "\n", encoding="ascii")


def tree_rss_kb(pid: int) -> int:
    rows = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,rss="], capture_output=True, text=True).stdout.split("\n")
    children, rss = {}, {}
    for row in rows:
        parts = row.split()
        if len(parts) == 3 and all(p.isdigit() for p in parts):
            child, parent, kb = map(int, parts)
            children.setdefault(parent, []).append(child)
            rss[child] = kb
    total, stack = 0, [pid]
    while stack:
        current = stack.pop()
        total += rss.get(current, 0)
        stack += children.get(current, [])
    return total


def run(name: str, cmd: list[str], cwd: Path, env: dict, limit_mb: int, timeout: int, scrub: dict) -> dict:
    start, peak, killed = time.time(), 0, None
    log = cwd.parent / f"{name}.log"
    with open(log, "w", encoding="utf-8") as handle:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=handle, stderr=subprocess.STDOUT,
                                start_new_session=True)
        done = threading.Event()

        def guard() -> None:
            nonlocal peak, killed
            while not done.is_set():
                kb = tree_rss_kb(proc.pid)
                peak = max(peak, kb)
                if kb > limit_mb * 1024 or time.time() - start > timeout:
                    killed = "memory-guard" if kb > limit_mb * 1024 else "timeout"
                    os.killpg(proc.pid, signal.SIGKILL)
                    return
                time.sleep(0.5)

        thread = threading.Thread(target=guard, daemon=True)
        thread.start()
        _, status, usage = os.wait4(proc.pid, 0)
        done.set()
        thread.join()
    text = log.read_text(encoding="utf-8", errors="replace")
    for path, mark in scrub.items():
        text = text.replace(path, mark)
    scale = 1 if sys.platform == "darwin" else 1024
    out = {"name": name, "command": " ".join(["python3", "-B", *cmd[2:]]) if cmd[1] == "-B" else " ".join(cmd),
           "rc": os.waitstatus_to_exitcode(status), "killed": killed, "wall_s": round(time.time() - start, 1),
           "peak_rss_mb_main": round(usage.ru_maxrss * scale / 2 ** 20), "peak_rss_mb_tree_polled": round(peak / 1024),
           "tail": text.strip().splitlines()[-6:]}
    # unittest writes its summary to stderr, which can land before buffered stdout.
    summary = [line for line in text.splitlines() if re.match(r"(Ran \d+ tests? in|OK\b|FAILED\b)", line)]
    if summary:
        out["unittest_summary"] = summary
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus", type=Path)
    ap.add_argument("pilot", type=Path, help="the directory holding the pilot's xml/")
    ap.add_argument("work", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--limit-mb", type=int, default=6144)
    ap.add_argument("--timeout", type=int, default=3600)
    args = ap.parse_args()
    work, corpus, pilot = args.work.resolve(), args.corpus.resolve(), args.pilot.resolve()
    setup(work)
    env = dict(os.environ, NZW_PILOT_DIR=str(pilot), PYTHONDONTWRITEBYTECODE="1")
    values = {"C": str(corpus), "P": str(pilot / "xml"), "T": str(work / "archives")}
    scrub = {str(work): "WORK", str(corpus): "CORPUS", str(pilot): "PILOT", str(Path.home()): "HOME"}
    results = json.loads(args.out.read_text(encoding="utf-8"))["runs"] if args.out.exists() else {}
    for name, template in CHECKS.items():
        if args.only and name not in args.only:
            continue
        cmd = [sys.executable, "-B", *[part.format(**values) for part in template]]
        result = run(name, cmd, work / "astra", env, args.limit_mb, args.timeout, scrub)
        result["command"] = " ".join(["python3 -B", *template])
        results[name] = result
        print(f"{name:24} rc={result['rc']} {result['killed'] or ''} wall={result['wall_s']}s "
              f"rss={result['peak_rss_mb_tree_polled']}MB :: {result['tail'][-1] if result['tail'] else ''}",
              flush=True)
    data = {"notice": "Structural checks only, never legal advice. Astra's tree at 35b8fd4, run unchanged.",
            "astra_commit": TIP, "archives": list(REVISIONS), "limit_mb": args.limit_mb,
            "python": sys.version.split()[0], "runs": results}
    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
