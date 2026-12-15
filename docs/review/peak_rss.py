"""Run a command and print its exit code, wall time and peak resident memory.

The peak is the largest resident set of the command and the children it
waited for (`getrusage(RUSAGE_CHILDREN).ru_maxrss`: bytes on macOS,
kilobytes on Linux). Used for the memory figures in docs/PILOT-claude.md.

usage: peak_rss.py COMMAND [ARG ...]
"""
import resource
import subprocess
import sys
import time


def main(argv):
    start = time.time()
    rc = subprocess.run(argv).returncode
    wall = time.time() - start
    peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    if sys.platform != "darwin":
        peak *= 1024
    print("rc %d  wall %.1f s  peak %.2f GiB" % (rc, wall, peak / 2**30), file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
