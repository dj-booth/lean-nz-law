Draft. Do not merge without review.

**Structural checks of published text. Not legal advice. Not an official version.**

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.

## What this branch is now

It began as Claude's review of the skeleton: 49 findings in `docs/REVIEW-claude.md`, with 9 bugs fixed in its first commits. Queue briefs 01 to 10 and the standing backlog (B0 to B12) then took the skeleton to a pipeline that reads the real PCO XML of all 8,890 in-force public Acts and PCO-drafted instruments. It kernel-checks every reference claim in Lean and reports structural findings, each with its denominator and an evidence label. Astra's tooling (`codex/astra-tooling`) was merged twice, as Astra wrote it (88e0985, 17a7b83). It gives an independent XML reader, recount and mutation suite. `tools/corpus_run.py` runs the whole pipeline incrementally, one file and one `lean` process at a time.

## Headline numbers

The 25 pilot Acts, before and now:

| | Skeleton base | PR head after review run 1 | pilot.patch | Now |
|---|---:|---:|---:|---|
| Internal dangling references | 2,600 | 2,600 | 1 | 1: the ERA Schedule 1AA link marked `intref` whose target is in another Act |
| External references | 12,007 "instrument-absent" | 12,007 unverified, all "no-target-document" | 1,442 resolved by global id, the rest set aside as outside the 25 | 7,471 unverified, with reasons (6,439 in a corpus instrument outside the 25, 1,003 nowhere in the corpus, 29 web addresses) |
| Duplicate labels | 1,717 | 1,038 | 0 | 72, none live |
| References to repealed provisions | 231 | 231 | 247 | 276 repealed and 7 expired (the 247 plus 36 schedule-level sites) |
| Lean | fails from 500 provisions (synthetic) | unchanged | not measured here | 25 of 25 Acts, 56 modules |
| Python tests | 18 | 28 | 18, 3 failing | 582 |

The 8,890-file corpus (all host sites; evidence label in brackets):
- dangling references 342 (341 proved, 1 mechanical: an empty `href`);
- references to repealed provisions 8,582 and to expired provisions 109 (proved);
- reference element type mismatches 294; external references the corpus cannot check 13,608, not findings (mechanical);
- defined-term link faults 63, amendment-link faults 62, amendment-chain findings 1,510, duplicate labels 1,052 (141 live), references below section level 4,618, te reo parity findings 58 (mechanical);
- Lean: 17,796 modules, all rc 0, none killed, 208,621 `IntRef` and 191,965 `ExtRef` claims; the largest process 2,043 MB under a 6 GB guard. A cold run of the whole corpus takes 67 minutes and 7.22 GB on this Mac, a warm run 7.7 s (`docs/CORPUS-RUNNER.md`).

## What the kernel proves, and what it does not

For each instrument, Lean proves that the reference statuses and fault lists agree with the target rows Python extracted. If a position hint misses, the kernel searches the whole list, so a claimed absence holds against every row given. False claims fed through the generator are rejected: 22 of 22. The kernel does not prove that Python read the XML correctly or chose the right instrument. It also cannot show that the corpus is complete, or that a citation is legally wrong. Duplicates, amendment chains, defined-term links, references below section level and te reo parity are mechanical checks, not Lean claims. Every report row says which it is (`proved`, `mechanical`).

## Verification at adbcc8b

- `python3 -m unittest discover -s tests`: `Ran 582 tests`, `OK`.
- `lake clean && lake build`: `Build completed successfully (12 jobs).`
- Mutations (Astra's suites against this tree): runner 13 of 14 (M13 missed by design; caught on real data), probes 20 of 20, numbering 16 of 16. Amendment-chain mutations on real XML: 147/147, 40/40, 165/165, and no row on the boundary day 165/165.
- The corpus runner's output equals the separate tools' output byte for byte: 8,890 of 8,890 JSON files, the id index, 17,796 of 17,796 Lean modules.
- Two hand-checked samples of 50 report rows: 47 of 50, three causes fixed, then 50 of 50.
- No `sorry`, `native_decide`, `admit` or `decide +native` in the repository or the corpus modules.

## Where to look

- `docs/BACKLOG-claude.md`: every backlog item with its commits; section B12 has the final checks, before and after counts, the mutation tables, what is verified and what is not, and the open questions.
- `docs/CORPUS-RUNNER.md`: the incremental corpus runner, its measurements, the extrapolation from the pilot and a budget.
- `docs/PILOT-claude.md`, `docs/EVIDENCE-LABELS.md`, `docs/INACTIVE-REFS.md`, `docs/CHAIN-MUTATIONS.md`, `docs/FINDINGS-SAMPLE.md`, `docs/REPORT-POLISH.md`, `docs/PRIOR-ART-djcopp.md`, `docs/EXTRACT-FORMAT.md`, `docs/ARBOR-LINKS.md`, `docs/DESIGN.md`.
- `results/corpus/`: committed summaries of the corpus runs. No XML is committed.

## Open for David

1. Licence wording in the plan (outside the repository; `docs/REPORT-POLISH.md` proposes the row).
2. Extract v3 (queue 12): the target facts are now in the extract (version 3), and a recount from the extract alone equals the report's reference counts byte for byte, with no XML read (8.5 s, 0.39 GiB; `docs/EXTRACT-FORMAT.md`). Still open: whether Astra's reader moves to version 3 (it reads the version 2 projection, `--format-version 2`), and whether duplicate labels should get their numbering scope in a later version.
3. Expired targets: listed and proved apart from repealed ones; whether they are faults is open.
4. Arbortext links: 1,912 corpus instruments have no other host cross-reference (39,028 of the 40,745 host links; counted, not checked). Triaged in `docs/ARBOR-LINKS.md` (queue 12): 77.2% point at a live element, 9.9% at a repealed or expired one, 12.8% nowhere in the corpus. Checking them is feasible as a separate list; a hand-checked sample should come first.
5. Repealed works: 13,410 external target ids are nowhere in the in-force corpus; their works' XML would let them be checked.
6. The Electoral Amendment Regulations 2001 are in force but their XML returned HTTP 404.
7. A second reader for the hand-checked samples.
8. Reprinted text in schedules outside the excluded blocks (DESIGN.md question 7).
9. The live server's version and paging policy (tested offline only; no request was made).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
