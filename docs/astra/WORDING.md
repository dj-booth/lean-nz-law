# Source wording and proof boundary

Paths in angle brackets (`<pilot>`, `<corpus>`, `<local>`) are local folders outside the repository: the 25-document pilot, the downloaded corpus, and other local files.

Structural checks of published text, not legal advice.

## Proposed plan wording

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.

(Backlog B8 ended the paragraph with the backlog's words, "This project is not an official version."; it ended "… an official version of any legislation." before. docs/REPORT-POLISH.md has the proposal for the plan's licence row.)

Use that paragraph in the plan. Keep rights in incorporated third-party works separate. The local source is <pilot>/PILOT_NOTES.md §1, copyright row (terms clauses 10–11) and embedded third-party material row. No public terms page was accessed. The external plan is unchanged.

The README now distinguishes the kernel's checks of supplied rows from Python extraction and eligibility decisions. See NzLaw/Basic.lean:145–192,200 onward and Gen/Shard0.lean:13–51 for the lookup, absence theorems and fixture claims. This was a source review. No Lean build was run. Completeness of future shard indexes remains an open question.

## Canadian comparison

The local clone's CORRECTIONS.md:92–94 matches the sum below. Count only the external notInIndex category. This reproduces the recorded total from component counts without rerunning the Canadian extraction or proofs.

```text
$ python3 - <<'PY'
import json
from pathlib import Path
f = json.loads((Path.home() / "<local>/lean-canadian-law/results/counts.json").read_text())["faults"]
i, e = f["internal"], f["externalBreakdown"]["notInIndex"]
print(f"{i + e} ({i} internal + {e} external)")
PY
132 (101 internal + 31 external)
```

## Test transcript

From the checkout with bytecode disabled and TMPDIR set to the Astra scratch directory.

```text
$ python3 -m unittest discover -s tests -p 'test_astra_wording.py'
.
----------------------------------------------------------------------
Ran 1 test in 0.000s

OK
$ timeout 600 python3 -m unittest discover -s tests 2>&1 | tee "$S/tests2" | tail -5

----------------------------------------------------------------------
Ran 39 tests in 0.037s

FAILED (failures=2)
```

Only the two existing test_pipeline fixture comparisons failed.
