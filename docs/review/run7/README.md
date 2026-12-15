# The six scripts of the queue-04 run (work2/run7)

The queue-04 addendum run (15e0550, 42db77e, 3a6ed75) wrote six scratch
scripts in `~/lean-nz-law-context/work2/run7`. AUDIT-6 found that claims
rested on them while they were not committed. Queue 06 item 3 commits them
here with their code unchanged. Each docstring now opens with a one-line
summary, followed by the claim the script backs and the command used.

Structural checks of published text, not legal advice.

## Which claim each backs

| Script | Claim it backs | Where the claim is | Committed successor |
|---|---|---|---|
| `reconcile_155.py` | On the 412 live rows of c88297e, the withdrawn rough rule finds Astra's 148 note marks plus 7 real numbers: 155 rows in 37 files, against 148 in 33 | 15e0550 (`docs/PILOT-claude.md`, AUDIT-3 item 4 and the closing check) | `docs/review/note_mark_155.py` (15e0550) |
| `export_commit.py` | "tests 74/74 at this commit": the suite of 15e0550's own tree, without the working copy's uncommitted test | the 15e0550 STATUS line | none needed (a `git archive` wrapper) |
| `same_numbering_docs.py` | The 16 M35-M50 documents of `tests/test_parse.py` are Astra's `numbering_cases()` at e6e5922 and 35b8fd4: 16/16 identical | 42db77e (commit message, `docs/PILOT-claude.md`) | `docs/review/numbering_mirror.py`, part 1 (42db77e) |
| `flatten_scope.py` | With every numbering scope emptied, the six boundary cases (M35, M37, M39, M41, M43, M45) fail and the ten others pass | 42db77e | `docs/review/numbering_mirror.py`, part 2 (42db77e) |
| `pilot_summary.py` | "Pilot at 42db77e": duplicate labels 72 = 0 live + 61 reused + 11 all repealed; dangling 1, repealed 276, expired 7, type mismatch 8, unverified 7,471, amendment faults 7, defined-term faults 63, host id clashes 0 | 3a6ed75 (`docs/PILOT-claude.md`, closing check) | none |
| `compare_refusals.py` | The fail-closed ingest at 42db77e refuses the same files as `results/corpus/refusals.json`: 52 element and 44 attribute names with the same counts, and the same 384 signatures with the same files | 3a6ed75 (closing check, row 2) | none |

So the 15e0550 claims depend on `reconcile_155.py` and `export_commit.py`,
and the 42db77e claims on `same_numbering_docs.py` and `flatten_scope.py`.
For each of these four, a script committed in that same commit, or a plain
`git archive`, now gives the same result. The 3a6ed75 closing check
depends on `pilot_summary.py` and `compare_refusals.py`.

## Reruns (queue 06 item 3)

Each script was run again from this folder. Where a script's input lived
in run7's scratch folders, the input was regenerated from the commit's own
tree, exported with `export_commit.py`. `C` is the corpus XML, `P` the
pilot XML, `M` the manifest and `S` a scratch folder outside the
repository.

| Script | Rerun | Result |
|---|---|---|
| `reconcile_155.py` | The 04 run's command on run 4's three outputs; and on `dup_corpus.py C S/dup-c88297e.json --commit c88297e` | As in the 04 run: c88297e has 1,134 rows (459 reused, 412 live, 50 all repealed, 213 parallel text), with 412 live in 112 files. The rough rule finds 155 rows in 37 files and Astra's predicate 148 in 33. Only the rough rule finds 7: "“(a)" in Act 2026/18, "“1" to "“4" in sch 3 of SR 2000/210, "(ii)" in SR 2003/256 and "i)" in SR 2018/72. |
| `export_commit.py` | `export_commit.py <repo> 15e0550 S/tree-15e0550`, then the suite there | "Ran 74 tests … OK" |
| `same_numbering_docs.py` | at 2690c22, against Astra's 35b8fd4 and e6e5922 | "16/16 identical", both |
| `flatten_scope.py` | at 2690c22 | "would fail: ['M35', 'M37', 'M39', 'M41', 'M43', 'M45']"; the other ten pass |
| `pilot_summary.py` | on a pilot report regenerated with the exported 42db77e tree (`tools/ingest.py P`, `tools/corpus_index.py C --manifest M`, `tools/report.py … --corpus-index`, the 04 run's commands) | the same figures as the 04 run. The regenerated `report.json` is byte-identical to the 04 run's, and the index line is the same: 8,890 files, 1,471,522 ids, 146 shared, 43,324 history links. |
| `compare_refusals.py` | on `tools/ingest.py C --recursive --classification pco -o S/corpus-norm --quiet` from the exported 42db77e tree (exit 2), against `git show 42db77e:results/corpus/refusals.json` | 8,890 read, 1,281 normalized, 7,609 refused; the same 52 element and 44 attribute counts; 384 signatures with the same keys, and 0 whose file lists differ |

Every input these claims need therefore regenerates from a commit.
`results/pilot/lean-build-42db77e.json` (queue 06 item 2) keeps the
memory figures of run7's bench. So run7's `bench`, `corpus-norm` and
`pilot` folders are no longer needed for any committed claim. This run
deleted nothing.
