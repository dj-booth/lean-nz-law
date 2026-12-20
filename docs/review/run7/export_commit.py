#!/usr/bin/env python3
"""Export a commit's tree (git archive, tarfile data filter) into a fresh folder.

Committed from work2/run7/export_commit.py (queue 06 item 3); the code is
unchanged. It backs the 15e0550 STATUS line "tests 74/74 at this commit":
15e0550's own tree, without the uncommitted test of the working copy, was
exported and its suite run there ("Ran 74 tests ... OK").

usage: export_commit.py <repo> <commit> <dest dir (must not exist)>

Command used (04 run):
  python3 -I export_commit.py <repo> 15e0550 <scratch>/tree-15e0550 &&
    cd <scratch>/tree-15e0550 && python3 -B -m unittest discover -s tests
"""
import io
import subprocess
import sys
import tarfile
from pathlib import Path

repo, commit, dest = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
dest.mkdir(parents=True)
archive = subprocess.run(["git", "-C", str(repo), "archive", commit], check=True, capture_output=True).stdout
with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
    tar.extractall(dest, filter="data")
print("exported", commit, "to", dest)
