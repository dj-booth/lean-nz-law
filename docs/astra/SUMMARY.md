# Astra supporting work

Structural checks of published text, not legal advice.

The baseline is e95e2bb. The branch is codex/astra-tooling. All data runs used local files. The independent Python checks do not extend the Lean proofs or replace the placeholders in the integrated report. The table links to commands, output, interpretation and open questions for each piece.

| Item | Commit | Verified change |
|---|---|---|
| [A1 Fetch](FETCH.md) | 504b551 | The previous api-only policy blocked authenticated www XML. Both hosts now require HTTPS on port 443. Version listings refresh and successful XML downloads have a provenance record. The injected fetch suite passed. |
| [A2 Wording](WORDING.md) | b60edee | Corrected attribution, proposed plan wording and clarified the proof boundary. The Canadian total from recorded components is 132 (101 internal + 31 external). |
| [A3 Mutations](MUTATION.md) | bc370f4 | The unchanged base pipeline caught M1, M3, M4, M5, M11 and M14. M4 produced nine rows for a single duplicated number. All other cases are documented expected misses. |
| [A4 Māori parity](PARITY.md) | 2d239d2 | The tag-only screen covers Te Ture mō Te Reo Māori and Te Awa Tupua. The prose screen also finds the Treaty and Te Ture Whenua Maori preamble. Deletion, renumbering and heading removal each produce a new difference. |
| [A5 Recount](RECOUNT.md) | 5489987 | No differences against the comparable audit census fields or the lexical scan. Normalized host counts of 28,622 internal and 5,761 external compare with 29,645 and 6,640 in XML. Repealed-target totals change from 241 to 276 when unlabelled sites are included. |
| [A6 Amendments](AMEND.md) | d13c5d5 | The standalone checker resolved 893 amendment hrefs. It separately counted 29,548 outside the loaded corpus. The control had no review rows. Each real mutation produced one intended row. |
| [A7 Requests](REQUESTS.md) | This summary commit | Proposed a host-site fallback and per-instrument counts. Checked patch applicability without changing the pipeline. |

## Interpretation

All checks here are offline. No live API request, external publication, plan edit, Lean change or Lean build was made. The local terms summary is the wording source. The suffix ordering is an explicit client convention. Parity signals are structural and can reflect layout choices. Schedule 5's unmarked clauses inherit the Māori schedule language. The amendment checker cannot certify missing works or decide legal commencement. The independent report comparison intentionally exits nonzero to surface the mismatches.

The [requests](REQUESTS.md) address unlabelled sites, the inherited-status comment and counts.json. The remaining target restrictions, citation and term fault lists, integrated report changes and stale fixture refresh belong to the core pipeline. Rerun the mutation and recount commands after those changes.

## Verification transcript

From the checkout, S is ~/lean-nz-law-context/astra. TMPDIR and SQLITE_TMPDIR point there and PYTHONDONTWRITEBYTECODE is set. The initial run and the final run have the same two failing fixture comparisons.

```text
$ grep -E '^FAIL|^ERROR|^Ran' "$S/base-tests"
FAIL: test_generator_matches_committed_files_and_has_no_forbidden_tactics (test_pipeline.PipelineTests)
FAIL: test_golden_faults_and_excluded_blocks (test_pipeline.PipelineTests)
Ran 32 tests in 0.031s
FAILED (failures=2)
$ timeout 600 python3 -m unittest discover -s tests -p 'test_astra_*.py'
............................
----------------------------------------------------------------------
Ran 28 tests in 2.517s

OK
$ NZW_PILOT_DIR="$S/no-pilot" timeout 600 python3 -m unittest discover -s tests -p 'test_astra_*.py'
....s............s...ss.s...
----------------------------------------------------------------------
Ran 28 tests in 2.113s

OK (skipped=5)
$ timeout 600 python3 -m unittest discover -s tests 2>&1 | tail -5

----------------------------------------------------------------------
Ran 60 tests in 2.550s

FAILED (failures=2)
```
