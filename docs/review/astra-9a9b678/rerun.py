"""Rerun every script behind docs/review/ASTRA-9a9b678.md on its original
inputs and compare the outputs with the ones the review was written from.

usage: python3 docs/review/astra-9a9b678/rerun.py WORK OLD

  WORK  a new scratch directory outside the repository
  OLD   the scratch directory the review was written from (work2/run5).
        It holds the inputs: the pilot's normalized JSON at 53123f5
        (norm7), its report (rep7c/report.json), the corpus id index built
        at 53123f5 (corpus-ids-7.json.gz) and the fail-closed refusal list
        (corpus-norm.refusals.json); and the outputs to compare with.

Astra's tree is extracted from this repository's git objects at 9a9b678
(read-only; nothing on Astra's branch is written). Needs the corpus at
~/lean-nz-law-context/corpus and the pilot XML at
~/lean-nz-law-context/pilot/xml. Prints one line per output: identical or
not. Structural checks only, not legal advice.
"""

import filecmp
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SHA = "9a9b678dc0ea7d5192a4dd22491f181003862941"
WORK, OLD = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
C = Path.home() / "lean-nz-law-context" / "corpus"
P = C.parent / "pilot" / "xml"
A = WORK / "astra-9a9b678"
A.mkdir(parents=True, exist_ok=True)
(WORK / "out").mkdir(exist_ok=True)
archive = subprocess.run(["git", "-C", str(REPO), "archive", SHA, "tools", "results"], check=True,
                         capture_output=True).stdout
subprocess.run(["tar", "-x", "-C", str(A)], input=archive, check=True)

REPORT = OLD / "rep7c" / "report.json"
REFUSALS = OLD / "corpus-norm.refusals.json"
STEPS = [
    ("xreview", [A / "tools", C, P, OLD / "norm7", REPORT, WORK / "xreview.json"]),
    ("xreview_dups", [A / "tools", P, REPORT, WORK / "xreview_dups.json"]),
    ("hand_absent", [A / "results/astra/extref-sample.json", C, OLD / "corpus-ids-7.json.gz", REFUSALS,
                     WORK / "hand_absent.json"]),
    ("parity_pick", [A / "results/astra/parity.json", WORK / "parity_pick.json"]),
    ("parity_check", [WORK / "parity_pick.json", C, REFUSALS, WORK / "parity_check.json"]),
    ("parity_targeted", [C]),
    ("parity_targeted2", [C]),
    ("hand_dups", [A / "results/astra/duplicates.json", C, REFUSALS, WORK / "hand_dups.json"]),
    ("claude_only", [REPORT, A / "results/astra", WORK / "claude_only.json"]),
]
for name, args in STEPS:
    with open(WORK / f"{name}.log", "w", encoding="utf-8") as log:
        rc = subprocess.run([sys.executable, str(HERE / f"{name}.py"), *map(str, args)], stdout=log,
                            stderr=subprocess.STDOUT).returncode
    print(f"{name}.py exit {rc}", flush=True)

OUTPUTS = ("xreview", "xreview_dups", "hand_absent", "parity_pick", "parity_check", "hand_dups", "claude_only")
for name in OUTPUTS:
    same = filecmp.cmp(WORK / f"{name}.json", OLD / f"{name}.json", shallow=False)
    print(f"{name}.json: {'identical' if same else 'DIFFERS'} to {OLD / (name + '.json')}")

# hand_dups.py parses the ten files with the parser of the tree it runs from.
# The review describes the parse at 53123f5, before the alternatives fix
# (faede67), so print the rows whose Claude result moved, and write the
# document from the 53123f5 rows.
before = json.loads((OLD / "hand_dups.json").read_text(encoding="utf-8"))
now = json.loads((WORK / "hand_dups.json").read_text(encoding="utf-8"))
for old_row, new_row in zip(before, now):
    if old_row != new_row:
        changed = sorted(key for key in old_row if old_row[key] != new_row.get(key))
        print(f"  hand_dups {old_row['work']}: {changed} differ; at 53123f5 {old_row['claude_rows']}, now "
              f"{new_row['claude_rows']}")
inputs = WORK / "inputs-53123f5"
inputs.mkdir(exist_ok=True)
for name in OUTPUTS:
    shutil.copy2((OLD if name == "hand_dups" else WORK) / f"{name}.json", inputs / f"{name}.json")
if not (inputs / "astra-9a9b678").exists():
    (inputs / "astra-9a9b678").symlink_to(A)
with open(WORK / "write_review.log", "w", encoding="utf-8") as log:
    rc = subprocess.run([sys.executable, str(HERE / "write_review.py"), str(inputs), "53123f5", "faede67",
                         str(WORK / "out")], stdout=log, stderr=subprocess.STDOUT).returncode
print(f"write_review.py exit {rc}", flush=True)
for relative in ("docs/review/ASTRA-9a9b678.md", "results/review/astra-9a9b678.json"):
    same = filecmp.cmp(REPO / relative, WORK / "out" / relative, shallow=False)
    print(f"{relative}: {'identical' if same else 'DIFFERS'} to the committed file")
