"""Check the M35-M50 mirror test against Astra's probes, and that it can fail.

Review evidence for the queue-04 addendum (AUDIT-4 item 1):
`tests/test_parse.py` has `test_astra_m35_to_m50_numbering_scope_controls`,
built from `astra_numbering_cases()`. This script checks two things.

1. The documents are Astra's. Astra's `tools/` is taken from Astra's git
   repository at COMMIT with `git archive` into a temporary folder (nothing
   in Astra's tree is edited and no copy is kept), and each of its
   `mutation.review.numbering_cases()` is compared with ours: the body, and
   the expected (kind, ids) rows. Astra's `provision()` leaves an empty
   attribute slot (`<prov id="DLM41" >`); that space is closed up first.
2. The test can fail. Every provision's numbering scope is emptied after
   parsing, as if no boundary started a new list, and the duplicate check
   is run again. Each boundary case should then fail, and each control,
   where the two labels already collide, should still pass.

usage (repo root), offline:
  python3 docs/review/numbering_mirror.py <astra git dir> <commit>

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import argparse
import importlib
import io
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

from nzlaw.faults import defect_lists  # noqa: E402
from nzlaw.parse_xml import parse_instrument  # noqa: E402
from test_parse import astra_numbering_cases  # noqa: E402


def astra_cases(git_dir: Path, commit: str) -> list[tuple[str, str, list]]:
    archive = subprocess.run(["git", "--git-dir", str(git_dir), "archive", commit, "tools"],
                             check=True, capture_output=True).stdout
    with tempfile.TemporaryDirectory() as folder:
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(folder, filter="data")
        sys.path.insert(0, str(Path(folder) / "tools"))
        return list(importlib.import_module("mutation.review").numbering_cases())


def rows(body: str, flatten: bool) -> list[tuple[str, list[str]]]:
    document = parse_instrument(f'<act id="DLM4"><body>{body}</body></act>', "4.xml", classification="pco")
    if flatten:
        for prov in document["provisions"]:
            prov["scope"] = type(prov["scope"])()
    return [(row["kind"], row["ids"]) for row in defect_lists([document])["duplicate_labels"]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("astra_git", type=Path, help="git directory holding Astra's commits")
    parser.add_argument("commit", help="Astra commit to compare with (e6e5922 or later)")
    args = parser.parse_args()
    ours = astra_numbering_cases()
    theirs = astra_cases(args.astra_git, args.commit)
    same = 0
    print(f"Astra {args.commit}: {len(theirs)} cases; tests/test_parse.py: {len(ours)}")
    for number, ((name, body, expected), (our_body, our_expected)) in enumerate(zip(theirs, ours), 35):
        same_body = body.replace(" >", ">") == our_body
        same_expected = [tuple(row) for row in expected] == [tuple(row) for row in our_expected]
        same += same_body and same_expected
        as_given = rows(our_body, flatten=False) == our_expected
        flattened = rows(our_body, flatten=True) == our_expected
        print(f"M{number} document {'same' if same_body else 'DIFFERENT'}, expected rows"
              f" {'same' if same_expected else 'DIFFERENT'}; passes {as_given};"
              f" with scopes emptied {'passes' if flattened else 'FAILS'}: {name}")
    print(f"{same}/{len(theirs)} identical to Astra's")


if __name__ == "__main__":
    main()
