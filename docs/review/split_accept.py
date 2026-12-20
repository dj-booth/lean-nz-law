"""Check the ITA split against queue 05 item 1's acceptance points.

usage: split_accept.py NORMALIZED_DIR WORK [OLD_COMMIT]

Generates Lean for every instrument in NORMALIZED_DIR twice: with the
generator at OLD_COMMIT (default 1edf99b, before the split; extracted from
this repository's git objects with ``git archive``) and with this tree's
generator. Then it checks:

1. every ``Gen/Data`` file is byte-identical;
2. the IntRef and ExtRef rows are the same (every ``IntRef.mk`` /
   ``ExtRef.mk`` line of every check module, old and new, as a multiset),
   and counts them, with distinct external claims;
3. the theorem statements of the new modules (name and statement, up to
   ``:=``) are a superset of the old ones, and counts both;
4. no generated file contains ``sorry``, ``axiom`` or ``native_decide``.

Prints one line per check and exits 1 if any fails. WORK is deleted and
rewritten. Structural checks only, not legal advice.
"""

import collections
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
norm, work = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
old_commit = sys.argv[3] if len(sys.argv) > 3 else "1edf99b"
if work.exists():
    shutil.rmtree(work)
(work / "old-src").mkdir(parents=True)
archive = subprocess.run(["git", "-C", str(REPO), "archive", old_commit, "tools"], check=True,
                         capture_output=True).stdout
subprocess.run(["tar", "-x", "-C", str(work / "old-src")], input=archive, check=True)
for name, tools in (("old", work / "old-src" / "tools"), ("new", REPO / "tools")):
    out = work / name
    (out / "NzLaw").mkdir(parents=True)
    subprocess.run([sys.executable, str(tools / "generate.py"), str(norm), "-o", str(out)], check=True,
                   capture_output=True)


def files(root: Path, sub: str) -> dict[str, Path]:
    return {path.relative_to(root / sub).as_posix(): path for path in (root / sub).rglob("*.lean")}


failed = False


def report(ok: bool, line: str) -> None:
    global failed
    failed |= not ok
    print(("ok   " if ok else "FAIL ") + line)


old_data, new_data = files(work / "old", "Gen/Data"), files(work / "new", "Gen/Data")
same = sorted(name for name in old_data if name in new_data and old_data[name].read_bytes() == new_data[name].read_bytes())
report(set(old_data) == set(new_data) and len(same) == len(old_data),
       f"Gen/Data: {len(same)} of {len(old_data)} files byte-identical")


def rows(root: Path) -> tuple[collections.Counter, collections.Counter]:
    """Rows keyed by the citing instrument's module (a part module
    ``Gen/Check/<M>/Part<k>.lean`` belongs to ``<M>``) and the row text."""

    ints, exts = collections.Counter(), collections.Counter()
    for name, path in files(root, "Gen/Check").items():
        module = name.split("/")[0].removesuffix(".lean")
        for line in path.read_text(encoding="utf-8").splitlines():
            if "IntRef.mk" in line:
                ints[(module, line.strip().rstrip(","))] += 1
            elif "ExtRef.mk" in line:
                exts[(module, line.strip().rstrip(","))] += 1
    return ints, exts


old_int, old_ext = rows(work / "old")
new_int, new_ext = rows(work / "new")
report(old_int == new_int and old_ext == new_ext,
       f"IntRef rows {sum(new_int.values()):,} (old {sum(old_int.values()):,}); ExtRef rows {sum(new_ext.values()):,} "
       f"(old {sum(old_ext.values()):,}), {len(new_ext):,} distinct (old {len(old_ext):,}); same multisets")


def statements(root: Path) -> set[str]:
    found = set()
    for path in files(root, "Gen/Check").values():
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"^theorem (\S+)(.*?):=", text, flags=re.S | re.M):
            found.add(match.group(1) + " " + " ".join(match.group(2).split()))
    return found


old_thm, new_thm = statements(work / "old"), statements(work / "new")
report(old_thm <= new_thm, f"theorem statements: new {len(new_thm)} include all {len(old_thm)} old "
                           f"({len(new_thm - old_thm)} new, {len(old_thm - new_thm)} missing)")
bad = []
for side in ("old", "new"):
    for path in (work / side).rglob("*.lean"):
        text = path.read_text(encoding="utf-8")
        for word in ("sorry", "axiom", "native_decide"):
            if re.search(rf"\b{word}\b", text):
                bad.append(f"{side}/{path.relative_to(work / side)}: {word}")
report(not bad, f"no sorry, axiom or native_decide in {sum(1 for _ in (work / 'new').rglob('*.lean'))} new files"
                + (f": {bad[:5]}" if bad else ""))
sys.exit(1 if failed else 0)
