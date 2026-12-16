#!/usr/bin/env python3
"""Run a command, write its output, exit code, wall time and peak RSS to a log.

  python3 docs/review/run_logged.py LOG [--cwd DIR] [--timeout S] -- CMD...

The measurements in docs/CORPUS-RUNNER.md were taken with this wrapper (a
scratch copy whose only difference is that it ran in the repository by
default; here the default is the current directory). The last line of LOG
is ``[run_logged] rc=.. wall_s=.. peak_rss_mb=..``, which
docs/review/corpus_run_summary.py reads.

* wall_s: from start to the poll that sees the child gone; it polls every
  0.2 s, so it is long by at most one poll (on this Mac a sleep of 0.2 s
  can take about 0.35 s), once per command.
* peak_rss_mb: ``ru_maxrss`` of the child from ``os.wait4``, in MiB
  (bytes on macOS, kilobytes on Linux; the scratch copy assumed bytes). On
  macOS this includes the children it has reaped: a child that stays at
  15 MB while its own child holds 300 MB is reported at 315 MB. So for
  tools/corpus_run.py it is the largest of the runner and every ``lean``
  process it ran.
* --timeout S: kill the child after S seconds; rc is then ``timeout``.

Standard library only. Structural checks of published text, not legal
advice. Not an official version.
"""
import os
import subprocess
import sys
import time

args = sys.argv[1:]
if not args or args[0] in ("-h", "--help"):
    print(__doc__)
    raise SystemExit(0)
log = args.pop(0)
cwd = os.getcwd()
timeout = None
while args and args[0] != "--":
    flag = args.pop(0)
    if flag == "--cwd":
        cwd = args.pop(0)
    elif flag == "--timeout":
        timeout = float(args.pop(0))
args.pop(0)
start = time.time()
with open(log, "w") as out:
    proc = subprocess.Popen(args, cwd=cwd, stdout=out, stderr=subprocess.STDOUT)
    rc = None
    while True:
        pid, status, usage = os.wait4(proc.pid, os.WNOHANG)
        if pid:
            rc = os.waitstatus_to_exitcode(status)
            break
        if timeout and time.time() - start > timeout:
            proc.kill()
            pid, status, usage = os.wait4(proc.pid, 0)
            rc = "timeout"
            break
        time.sleep(0.2)
    wall = time.time() - start
    peak = usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024) / 2**20
    out.write(f"\n[run_logged] rc={rc} wall_s={wall:.1f} peak_rss_mb={peak:.0f}\n")
print(f"rc={rc} wall_s={wall:.1f} peak_rss_mb={peak:.0f}")
