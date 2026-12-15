# Scripts behind `docs/review/ASTRA-9a9b678.md`

The cross-review of Astra at 9a9b678 was written in run 5 from scratch
scripts in `~/lean-nz-law-context/work2/run5`. They are committed here
(queue 05 item 0). The only changes are an argument for each hardcoded
path, imports of the repository's tools relative to this folder, and in
`write_review.py` the corrections below.

| Script | What it produces |
|---|---|
| `xreview.py` | every host reference of the 25 pilot Acts, Astra's resolver against Claude's report row (section 2) |
| `xreview_dups.py` | excerpts for Astra's live duplicate groups that Claude does not report (section 2) |
| `xreview_summary.py`, `xreview_examples.py` | printed summaries of `xreview.json`, used while writing |
| `hand_absent.py` | the 20 absent-from-corpus extrefs (section 3.1) |
| `parity_pick.py`, `parity_check.py`, `parity_targeted.py`, `parity_targeted2.py` | the 10 parity differences (section 3.2) |
| `hand_dups.py` | the 10 duplicate-label groups (section 3.3) |
| `claude_only.py` | Claude-only findings, searched for in Astra's results (section 4) |
| `write_review.py` | the document and `results/review/astra-9a9b678.json` |
| `rerun.py` | reruns all of the above and compares the outputs |

Rerun (about five minutes):

```sh
python3 docs/review/astra-9a9b678/rerun.py <new scratch dir> ~/lean-nz-law-context/work2/run5
```

At this commit every output is identical to run 5's, except one row of
`hand_dups.json`: `hand_dups.py` parses with the parser it runs from, and
since faede67 the Public Bodies Leases Act 1969 clause 17 is
`alternatives`, not `live`. The review describes the parse at 53123f5, so
`rerun.py` writes the document from run 5's rows for that script, and the
document and JSON then match the committed files byte for byte.

`write_review.py` differs from the run 5 script in four sentences of the
document: three now cite these committed scripts instead of `work2/run5`,
and "the 70 other notes linking `DLM2226641`" now reads 72 (73 notes link
it; AUDIT-5).

Structural checks only, not legal advice.
