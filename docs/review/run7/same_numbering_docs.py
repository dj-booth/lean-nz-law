#!/usr/bin/env python3
"""Check that tests/test_parse.py's M35-M50 documents are Astra's numbering_cases().

Committed from work2/run7/same_numbering_docs.py (queue 06 item 3); the
code is unchanged. It backs the 42db77e claim "at e6e5922 and 35b8fd4 they
are 16/16 identical". The same check is part 1 of
docs/review/numbering_mirror.py, committed in 42db77e, which supersedes
this script. Read-only toward Astra: its tools/ come from git archive into
a temporary folder.

Command used (04 run):
  python3 -I -B same_numbering_docs.py <repo> 35b8fd4
  python3 -I -B same_numbering_docs.py <repo> e6e5922

usage: same_numbering_docs.py <repo> <astra commit>
Extracts Astra's tools/ at the commit with git archive (tarfile, data filter)
into a temporary folder, imports mutation.review, and compares its 16
(description, body, expected) cases with astra_numbering_cases() from the
repo's test file. Astra's provision() writes '<prov id="DLM41" >' (an empty
attrs slot), so ' >' is normalized to '>' before comparing. Expected rows are
compared as given.
"""
import importlib
import io
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

repo, commit = Path(sys.argv[1]).resolve(), sys.argv[2]
archive = subprocess.run(["git", "--git-dir", str(repo / ".git"), "archive", commit, "tools"],
                         check=True, capture_output=True).stdout
with tempfile.TemporaryDirectory() as folder:
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(folder, filter="data")
    sys.path.insert(0, str(Path(folder) / "tools"))
    astra = list(importlib.import_module("mutation.review").numbering_cases())
sys.path.insert(0, str(repo / "tests"))
ours = importlib.import_module("test_parse").astra_numbering_cases()
print("astra cases", len(astra), "ours", len(ours))
same = 0
for number, ((description, body, expected), (our_body, our_expected)) in enumerate(zip(astra, ours), 35):
    ok_body = body.replace(" >", ">") == our_body
    ok_expected = [tuple(row) for row in expected] == [tuple(row) for row in our_expected]
    same += ok_body and ok_expected
    print(f"M{number} body {'same' if ok_body else 'DIFFERENT'} expected {'same' if ok_expected else 'DIFFERENT'}: {description}")
    if not ok_body:
        print("   astra:", body)
        print("   ours: ", our_body)
print(f"{same}/{len(astra)} identical")
