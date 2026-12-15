"""Check a merge of Astra's branch path by path against Astra's OWNED.txt.

usage (repo root): python3 docs/review/merge_check.py OWNED.txt MERGE_COMMIT
                                                     [--shared README.md docs/DESIGN.md]

The merge rule (parent decision, 2026-12-15): a normal merge commit, with
Astra's version of every path Astra owns and Claude's version of every other
path. OWNED.txt lists Astra's paths: a line ending in / is a directory
prefix, any other line an exact file or file-name prefix; # starts a comment.
Two files Astra may commit, README.md and docs/DESIGN.md, are shared: both
sides edit them and the merges keep one version of each.

Taking the merge commit's first parent as Claude's side and its second as
Astra's, the check passes when:
- every path where the merge differs from Claude's side is Astra-owned;
- no Astra-owned path but a shared file differs from Astra's side.
It prints both lists and exits 0 when the check passes, 1 otherwise.
Standard library and git only. Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("owned", type=Path)
    ap.add_argument("merge")
    ap.add_argument("--shared", nargs="*", default=["README.md", "docs/DESIGN.md"])
    args = ap.parse_args()
    patterns = [line.strip() for line in args.owned.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.lstrip().startswith("#")]

    def owned(path: str) -> bool:
        return any(path.startswith(pattern) for pattern in patterns)

    parents = git("rev-list", "--parents", "-n", "1", args.merge).split()[1:]
    if len(parents) != 2:
        raise SystemExit(f"{args.merge} is not a merge of two parents")
    ours, theirs = parents
    vs_ours = [p for p in git("diff", "--name-only", ours, args.merge).splitlines() if p]
    vs_theirs = [p for p in git("diff", "--name-only", theirs, args.merge).splitlines() if p]
    not_owned = [p for p in vs_ours if not owned(p)]
    owned_unlike_theirs = [p for p in vs_theirs if owned(p) and p not in args.shared]
    print(f"Claude's side {ours[:7]}, Astra's side {theirs[:7]}")
    print(f"paths the merge changes from Claude's side: {len(vs_ours)}; not Astra-owned: {not_owned}")
    print(f"paths that differ from Astra's side: {len(vs_theirs)}; Astra-owned, shared files apart: "
          f"{owned_unlike_theirs}; shared files: {[p for p in vs_theirs if p in args.shared]}")
    ok = not not_owned and not owned_unlike_theirs
    print("OK" if ok else "PROBLEM")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
