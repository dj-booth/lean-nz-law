# Standing backlog: where each item stands (Claude)

**Structural checks of published text. Not legal advice. Not an official
version of New Zealand legislation.**

This file tracks the standing backlog (`CLAUDE_BACKLOG.md`, items B0 to
B12). Queue briefs 01 to 10 ran before it and did much of the backlog under
other names; each row below says which commit did what, so nothing is done
twice. Counts are reproduced in this run unless a row says otherwise.
Paths in angle brackets (`<corpus>`, `<pilot>`, `<scratch>`, `<local>`) are
local folders outside the repository.

The run that wrote this section started at 2026-12-15T16:08 PT on
`claude/pilot-real-data` at `40cc60f` (queue folder empty: briefs 01 to 10
all in `queue/done/`). Draft PR #2 (base `cursor/lean-nz-law-skeleton-7708`)
is open and still a draft.

## B0. Baseline at 40cc60f

`S` is a scratch folder outside the repository
(`<scratch>/backlog-20261215`), `P` the 25 pilot Acts
(`<pilot>/xml`), `C` the corpus
(`<corpus>`: 8,890 XML files and `manifest.jsonl`).
Wall time and peak RSS come from a wrapper that reads the child's
`ru_maxrss` (`os.wait4`), on this Mac (macOS arm64).

| Step | Command | Result |
|---|---|---|
| Python tests | `python3 -m unittest discover -s tests` | `Ran 454 tests in 4.314s`, `OK`; wall 4.6 s, peak 218 MB |
| Lean library | `lake build` | `Build completed successfully (12 jobs).` (library and the three synthetic fixtures; not the pilot) |
| Corpus id index | `python3 tools/corpus_index.py C/xml --manifest C/manifest.jsonl -o S/ids.json.gz` | 8,890 files, 8,890 parsed, 0 refused, 1,471,522 ids, 146 in more than one file, 43,391 history links; rc 0, 127.7 s, 765 MB |
| Pilot ingest | `python3 tools/ingest.py P --classification pco -o S/pilot-norm` | 25 JSON files; rc 0, 11.0 s, 1,349 MB |
| Pilot report | `python3 tools/report.py S/pilot-norm --corpus-index S/ids.json.gz --parity results/corpus/tereo-parity.json -o S/pilot-rep` | rc 0, 10.1 s, 1,134 MB |
| Pilot in Lean | `python3 docs/review/bench_pilot.py P S/bench-b0 --limit-mb 6144 --timeout 1800` | 56 modules (25 data, 25 check, 6 check parts of ITA and RMA), all rc 0, none killed; 29,645 IntRef and 2,085 ExtRef claims; 1 hint miss (the ERA reference) and 0 present targets missing their hint; largest process ITA Part0 1,590 MB; 124.6 s of Lean, 157.0 s in all; full search of ITA's 6,493 rows 3,100 ms in the kernel |

### Pilot counts (25 Acts, with the corpus index)

From `S/pilot-rep/report.json`. Each cell: all host sites / live sites only
(a live site is a citing provision that is not itself repealed or expired).

| List | All host sites | Live sites only |
|---|---:|---:|
| Dangling references | 1 | 1 |
| References to repealed provisions | 276 | 261 |
| References to expired provisions | 7 | 6 |
| References to repealed instruments | 0 | 0 |
| Reference element type mismatches | 8 | 8 |
| References on any list above, each counted once | 292 | 276 |
| References the loaded corpus cannot check (not findings) | 7,471 | 7,427 |
| of which: target id in an unloaded corpus instrument | 6,439 | 6,396 |
| of which: target id nowhere in the corpus | 1,003 | 1,002 |
| of which: web address | 29 | 29 |
| Defined-term links that miss or reach a repealed or expired definition | 63 | 63 |
| Amendment links that contradict their history note | 8 | 8 |
| Amendment-chain findings (descriptive) | 108 | — |
| Duplicate provision labels | 72 (0 live, 61 reused-after-repeal, 11 all-repealed) | — |
| Te reo parity findings | 2 | — |

Denominators (`reference_counts.by_kind`, host / all): `intref` 29,645 /
30,096; `extref` 6,642 / 23,437; `leg-title` 2,914 / 4,396; `term` 22,915 /
22,915; `pageref` 101 / 101; `amending-provision` 0 / 30,441 (read in history
notes). Host cross-references (`intref`, `extref`, `leg-title`): 39,201
(39,105 from live sites). Reference targets: 27,218 (25,952 host), by kind:
prov 15,591, def-para 5,473, schedule.amendments.group2 2,603, crosshead
1,927, subpart 580, part 455, schedule 261, head1 to head5 252, act 25, form
19, schedule.amendments.group1 29 and group3 1, preamble 2.

These equal the pilot figures recorded at the end of queue 10
(`docs/PILOT-claude.md`, "Queue 10 (AUDIT-8): where each item stands"):
the tools have not changed since.

## Checklist

States: **done** (finished, with the commit), **partial** (what is left is
listed), **not started**. "Astra" means work on `codex/astra-tooling`,
merged into this branch (88e0985, 17a7b83) and kept as Astra wrote it.

| Item | State | Evidence | Left to do |
|---|---|---|---|
| B0 orientation | done | this section | — |
| B1(a) kernel-checked absence (A7) | done | c26fea7: `resolveProv` searches the whole index when the hint misses, `resolveProv_absent`; `auditProbe_*` theorems in `NzLaw/Basic.lean:396-418` show a false "absent" claim at an out-of-range position is rejected; `tests/test_parse.py:438`; AUDIT-2 re-ran the probe and 7 more false claims, all rejected; false claims fed through the generator into `lean` rejected on three real Acts (B1(f) below) | — |
| B1(b) structural targets with a kind (N09) | done | 698c431, narrowed to structural kinds in 2569077 (AUDIT-2 item 1); every target row has `kind`; pilot internal dangling 2,600 → 1 | — |
| B1(c) extref by global id, unverified bucket | done | 2569077, bb6f038 (corpus index; unverified split into unloaded / nowhere / web / clash) | — |
| B1(d) Act citations and defined-term links | done | 1177a5c (leg-title as `act-citation`, 633 pilot Lean ExtRef claims; term links checked); 5ea1779 corrected the absent term links to four terms: 19 "unit trust" → DLM1522892, 4 "out-of-town secondment", 3 "IFRS 4", 1 "non-resident owning body", each hand-checked in the ITA XML (`docs/review/check_terms.py`) | — |
| B1(e) N02 references outside labelled provisions | done | cce47e2 (tables, schedule empowering provisions, forms, headings; pilot host intref 29,645, M2 3/3) | — |
| B1(f) mutations | done | section B1(f) below: runner 13/14 (M13 missed by design, caught on real data), probes 20/20, numbering 16/16; false claims through the generator into `lean` 22/22 rejected, controls 6/6 accepted (`docs/review/forged_claims.py`, `tests/test_forged_claims.py`) | — |
| B1 brief 2 item 1 (pilot.patch exclusions) | done | section below: nine rules, each with what it excludes on the pilot, evidence, whether it can hide a defect, and this tree's rule (`docs/review/pilot_patch_audit.py`, `results/review/pilot-patch-audit.json`); mutation table in B1(f) | — |
| B1 brief 2 item 2 (Lean scaling) | done | see B2 | — |
| B1 brief 2 item 3 (below section level) | done (mechanical) | section below: `nzlaw/subdiv.py` reads the designation after the target's label in the link text and looks it up in the target's label tree; report list `subdivision_refs` (pilot 78, corpus 4,618), readings apart; every row re-derived from the raw XML (pilot 105/105, corpus sample 76/76) and 62 + 47 rows read by hand, all true; mutations S1 to S3 12/12 each | — |
| B1 brief 2 item 4 (reclassify refs to repealed) | done (mechanical, sampled) | see B4 | — |
| B1 brief 2 item 5 (duplicates in schedules and tables) | done | fcf050a, 4e3f1b3, e54163c, 73b17bf; pilot 1,717 → 72 (0 live); corpus 1,052 rows | — |
| B1 brief 2 item 6 (te reo) | done | see B6 | — |
| B1 brief 2 item 7 (3 failing tests) | done | the three tests AUDIT-1 B names (`tests/test_pipeline.py:61`, `:117`, `:273`) pass; be2726e fixed the stale fixtures; 454 tests OK in B0 | — |
| B1 brief 2 item 8 (copyright wording) | done | README line 7 and every report header; 88e0985 dropped the last "Crown copyright" wording; B8 made every statement the backlog's sentence word for word (`tests/test_wording.py`) and proposed the plan's licence row in [`docs/REPORT-POLISH.md`](REPORT-POLISH.md) (the plan is outside the repo and was not edited) | — |
| B1 brief 2 item 9 (counts.json denominators) | done (mechanical) | section below: `nzlaw/counts.py`; `counts.json` beside every report, per instrument and in total: references by element (host, non-host), host references by site kind, non-host by block (with what opens it), one result per checked reference, provisions by status, rows per list; every summary count printed with what it is out of, both ways; reconciled with the report's lists on the pilot and the corpus (0 problems); Astra's `recount.py` agrees on every element total, and its host/non-host split differs only by two rules, reconciled block by block | — |
| B1 brief 2 item 10 (fetch allowlist) | done | 9338567; Astra 504b551 (`docs/astra/FETCH.md`) | — |
| B1 brief 2 item 11 (prior art, djcopp) | done | [`docs/PRIOR-ART-djcopp.md`](PRIOR-ART-djcopp.md). Their corpus has no Health and Safety at Work Act, so the pilot overlap is the ERA alone. All 17 of their instruments are in our corpus, so all 85 of their faults were compared with the corpus run (`docs/review/djcopp_overlap.py` → `results/review/djcopp-overlap.json`). Every quote is in the XML. Of their 19 proved or mechanical faults, the structural fact holds for all 19: we list 2 as findings, record 3 as readings, list 4 links as unverified and count 1 designation as not read; 8 are our false negatives (words outside link text, unlinked citations, title words); 1 is out of scope. We list links they do not, such as ERA s 137(1)(a)(viii) and (x). Their design ideas feed B3 and B4 | — |
| B2 Lean scaling | done | 58412a1 (25/25 under 6 GB), fdaadd5 (ITA check module split into Parts), 7a5ab05 (full corpus, 17,796 modules, all rc 0, largest Oranga Tamariki Act 1989 at 2,073 MB, `results/corpus/lean-build-summary.json`); this run's pilot bench above; split checked against unsplit (`docs/review/split_accept.py`, `claims_compare.py`); Linux figures measured by the auditor (2690c22) | — |
| B3 evidence labels | done | [`docs/EVIDENCE-LABELS.md`](EVIDENCE-LABELS.md), `nzlaw/evidence.py`, `tests/test_evidence.py`. Every row of every report list carries `evidence`: `proved` rows (dangling, repealed, expired, repealed instrument) name their theorem (`<name>_int_dangling` …) and the target as stated, and the fixtures' theorem lists equal the proved rows; everything else is `mechanical`; `reading-based` is for hand-check verdicts only. The Markdown ends each row with its label and has an Evidence column; the report fails closed on an unlabelled row or an unknown list. Pilot: 284 proved rows equal the 175 generated theorems' entries; corpus: proved 9,032, mechanical everything else (1 empty-href dangling row). Reports unchanged apart from labels; `counts.json` identical; mutations 13/14 (M13 by design), 20/20, 16/16 | — |
| B4 references to repealed, expired, not-in-force | done (mechanical, sampled) | [`docs/INACTIVE-REFS.md`](INACTIVE-REFS.md), `nzlaw/inactive.py`, `tools/inactive_refs.py`, `tests/test_inactive.py` (29 tests). Classes (a) to (e) from 15 ordered rules over the sentence, its list, the headings, the citing instrument's repeal words and the target's history; repealed, expired and revoked targets and internal, external and act-citation reported apart; not-in-force targets 0 (counts.json); instruments outside the corpus named through the manifest (corpus 5,812 named, 7,598 status unknown). Corpus 14,428 rows: (a) 2,874, (b) 9,165, (c) 1,928, (d) 388, (e) 73; pilot 751. Two seeded stratified samples of 50, read in full: the first rules scored 31/50 ((a) 4/16), so they were changed (skeleton outline counted as live, recital, commencement-pivot words, repealed-here, list-level old-and-new) and a fresh sample from 50 other instruments scored 43/50 (86%, Wilson 74% to 93%; (a) 13/18, (b) 14/14, (c) 6/6, (d) 4/4, (e) 6/8; about 94% population-weighted). The pilot's 247 all match ours one to one; our 36 more are schedule-level sites pilot.patch did not read (`docs/review/pilot247_join.py`). Earlier: 286bae0, cce47e2; Astra's heading screen (`docs/astra/REPEALED.md`) | (a) is a list of candidates (13/18 stale on reading); words outside the link's block and list are not read; expired rows not sampled |
| B5 amendment chains | done (mechanical) | 6bdae76 (`nzlaw/chains.py`), queue 09 bug fixes 6094348, f48ea59, 875610f, 8989427, 875ed88; 3 rule mutations (8419e8e); corpus 1,511 findings, each labelled `mechanical` (B3). The brief's three mutations, on real XML: [`docs/CHAIN-MUTATIONS.md`](CHAIN-MUTATIONS.md), `docs/review/chain_mutation.py`, `tests/test_chain_mutation.py` (6 tests). 317 corpus instruments (159 Acts, 158 secondary), seed 20261217. Every mutation was caught: control 317/317; fake link id 147/147 (dangling fault); repeal note removed 40/40 (`deleted-unrecorded`); date one day before assent or signature 165/165; and on the boundary day, no row 165/165. The 3 other rows are true consequences (1 identifier-mismatch, 2 not-monotone). A check switched off shows as missed | C2 covers only deletions one note on the provision records; C3 only single-event notes |
| B6 te reo parity | done | Astra `tools/parity.py` (heuristic, Treaty, Schedule 5, mutations delete/renumber/heading in `tests/test_astra_parity.py`); a9f789c (95 `labelsMatch` Lean claims, controls rejected); corpus 38 instruments, 115 pairs | — |
| B7 hand-checked sample of 50 | done | [`docs/FINDINGS-SAMPLE.md`](FINDINGS-SAMPLE.md); `docs/review/findings_sample.py` (seeded stratified draw over 11 report lists, score with Wilson intervals, per-row table; `tests/test_findings_sample.py`); results in `results/review/findings-sample-{1,2}*.json`. Sample 1 (seed 20261218): 47/50 (94.0%, 83.8–97.9%); amendment links 2/4 and amendment chains 5/6 were below 90%. Three causes fixed, 4 tests (each fails with its fix off): a link to the citing instrument's own provision, a regulation's Act-form number read as secondary legislation, a s 87(o) editorial change recording a repeal. Corpus report: amendment faults 91 → 62, chain findings 1,511 → 1,510, no other list changed. Sample 2 (seed 20261219, after the fixes): 50/50 (100%, 92.9–100%); pooled 97/97. Mutation suites rerun, all as before | 3 to 6 rows per type a sample, so per-type lower bounds stay at 61–76% pooled. A second reader (Astra 12) read all 100 rows: the same finding-or-false-positive decision in 100/100, the same verdict in 99/100 (FINDINGS-SAMPLE.md section 12) |
| B8 report polish | done | [`docs/REPORT-POLISH.md`](REPORT-POLISH.md). Already there: disclaimer and copyright header on every report, denominators beside every summary count (item 9), README "What the kernel proves", evidence labels (B3). New: "How to read this report"; coverage warnings (`tools/nzlaw/coverage.py`, `tests/test_coverage.py`): ingest refusals (read beside the normalized folder or `--refusals`), reference kinds with no description, deletion-status values outside the parser's table, host references without a result, host elements no check reads, instruments with no host reference or no host cross-reference, by class. Also new: counts.json totals as tables in report.md (parsed, host, excluded by block, by site kind, results). Corpus: 0 refused, 0 unknown kinds, 0 unknown deletion-status values, 0 references without a result; 184 instruments with no host reference, 2,099 with no host cross-reference (1,912 of them because their host references are Arbortext links, which no check reads; their 40,745 targets measured in `results/review/atidlm-targets.json`). Copyright sentence word for word everywhere (`tests/test_wording.py`); plan licence row proposed. Lists and counts.json unchanged on the corpus; 2.52 GiB | Arbortext links are counted, not checked (a new list, not in B8); the disclaimer keeps "of New Zealand legislation" after the backlog's words |
| B9 corpus runner | done | bf3e3b0: `tools/corpus_run.py` (`nzlaw/runner.py`), one XML file and one `lean` process at a time. Keys: each file's sha256 with the ingest code and classification; the index by every path and sha256, the index code and the corpus manifest; generate by every JSON sha256, the index content, the generator code and its chunk sizes; a proof by the module's text, its imports' keys and the toolchain. `manifest.jsonl` with version_id, sha256, code commit and counts. 3bb32d6: pilot change scenarios (each run proves exactly the modules whose key changed) and equivalence (25/25 JSON, the index, 56/56 Lean). 90a3174: exit 2 on every run while a file is refused (N01), `runs.jsonl`. 6edbd5e: corpus equivalence (8,890/8,890 JSON, the index, 17,796/17,796 Lean); a `bill` root refused. fa84df0: the guard timing fault fixed (a 0.12 s module had been recorded at 0.2 to 0.5 s). ce465dd: scenarios and equivalence rerun. adbcc8b: [`docs/CORPUS-RUNNER.md`](CORPUS-RUNNER.md), the corpus in batches: 17,796 modules all rc 0, none killed, largest 2,043 MB, warm 7.7 s, a stopped batch resumed; the pilot measured and extrapolated, with assumptions; budget cold 67 min and 7.22 GB; `results/corpus/corpus-run.json`; 184 element names, all in the vocabulary; `bench_pilot.py` given the fixed guard; 582 tests (7 new) | the corpus not measured on Linux (an estimate in CORPUS-RUNNER.md); a cached JSON file is checked by its size |
| B10 fetch hardening | done | Astra 504b551 (N35 to N44, N46, N18; `docs/astra/FETCH.md`), tests with injected transports | — |
| B11 independent recount | done | Astra `tools/verify` (independent reader, `docs/astra/RECOUNT.md`), its recount compared row by row (1ed2439); grep-level checks (`docs/review/extref_census.py`, `raw_check.py`) | — |
| B12 consolidation | done | [section B12](#b12-final-state) below: final checks, before and after on the pilot and the corpus, the mutation and forgery tables, what is verified and how, open questions; the description for draft PR #2 is written in [`docs/PR-DESCRIPTION.md`](PR-DESCRIPTION.md) but not applied: `gh pr edit` needs an approval this unattended run cannot get (blocked; paste it with `gh pr edit 2 --body-file docs/PR-DESCRIPTION.md`) | — |

## B12. Final state

Written at the end of the standing backlog. The last run started from
`0ff46a4` (an automatic save of B9 part 1's two scripts, 20:58 PT on
2026-12-15) and ended with the commit that adds this section, after `adbcc8b`. Each item's row in the
[checklist](#checklist) gives its commits; the sections below and the
documents they point to give the commands and their outputs. Draft PR #2
stays a draft and is not merged.

### Final checks at `adbcc8b`

`S` is the scratch folder and `C` the corpus, as in B0. The commit that adds this section changes documents only.

| Check | Command | Output |
|---|---|---|
| Python tests | `python3 -m unittest discover -s tests` | `Ran 582 tests in 21.331s`, `OK` |
| Lean library | `lake build` | after `lake clean`: `Build completed successfully (12 jobs).` (1.5 s, 334 MB) |
| Forbidden tactics | `grep -rnwE "sorry\|native_decide\|admit" --include=*.lean NzLaw NzLaw.lean Gen`, and `decide +native`; the same over the corpus modules in `S/b9d/proj/Gen` | none in the repository. In the 17,796 corpus modules only two string literals in the Family Court Rules 2002 data module (`"notice to admit documents"`, `"notice to admit facts"`): words of the rules, not tactics |
| Mutations, runner | `python3 docs/review/astra_mutation.py runner .git 50df51b . S/mut-final-runner` | `13/14 mutations caught in full`: M13 missed by design, as before (caught on real data) |
| Mutations, probes | `python3 docs/review/astra_mutation.py probes .git 50df51b . S/mut-final-probes.json` | `20/20 caught` |
| Mutations, numbering | `python3 docs/review/astra_mutation.py numbering .git 50df51b . S/mut-final-numbering.json` | `16/16 caught` |
| The corpus in Lean | `python3 tools/corpus_run.py C/xml S/b9d --manifest C/manifest.jsonl --lean` (in batches; [CORPUS-RUNNER.md](CORPUS-RUNNER.md)) | `prove: 17796 proved, 0 cached, 0 not proved, 3724.7 s`; none killed; largest process 2,043 MB |

### Before and after: the 25 pilot Acts

The same 25 PCO XML files throughout. The skeleton, PR #2 and pilot.patch
figures are AUDIT-1's (ingest and report only, run 2026-12-14). "This tree"
is the report at `90a3174` with the corpus id index (`S/b12-pilot-rep`),
equal to the B0 baseline at `40cc60f` in every count below; the report
code has not changed since.

| Count | Skeleton base | PR #2 after review run 1 | pilot.patch | This tree |
|---|---:|---:|---:|---|
| Internal dangling references | 2,600 | 2,600 | 1 | 1, proved: the Employment Relations Act 2000 Schedule 1AA link to "sections 22 to 30", marked `intref`, whose target DLM5160239 is in another corpus instrument (a direction mismatch) |
| External references | 12,007 "instrument-absent" | 12,007 unverified, all "no-target-document" | 1,432 resolved by global id, the rest outside the 25 | 7,471 unverified, not findings: 6,439 target ids in a corpus instrument outside the 25, 1,003 nowhere in the corpus, 29 web addresses; 5,190 `extref` and 2,281 Act citations |
| Reference element type mismatches | not listed | not listed | not listed | 8: an `extref` whose target is in its own Act |
| Duplicate labels | 1,717 | 1,038 | 0 | 72 rows, none live: 61 reused after repeal, 11 all repealed |
| References to repealed provisions | 231 | 231 | 247 (243 internal: 237 repealed and 6 expired; 4 external) | 276 repealed (272 internal, 4 external; 261 from live sites) and 7 expired (6), each proved; the pilot's 247 all match ours, and our 36 more are schedule-level sites pilot.patch did not read |
| Act citations (`leg-title`) | not read | not read | not read | 2,914 host citations: 633 Lean `ExtRef` claims, all live; 2,281 unverified |
| Defined-term links (`term`) | not read | not read | not read | 63 faults, all in the Income Tax Act 2007: 27 absent (19 "unit trust", 4 "out-of-town secondment", 3 "IFRS 4", 1 "non-resident owning body"), 34 to repealed definitions, 1 to a definition in non-host text, 1 direction mismatch |
| Amendment links (`amending-provision`) | not read | not read | not read | 8 faults (identifier mismatches), each read in the XML |
| Amendment-chain findings | not checked | not checked | not checked | 108 (assent 61, commencement 20, deleted-unrecorded 13, identifier-mismatch 7, after-version 6, deletion-missing 1) |
| References below section level | not checked | not checked | not checked | 78 findings in 74 references (designations read from link text) |
| Te reo parity findings | not checked | not checked | not checked | 2 |
| Lean | synthetic instruments fail from 500 provisions and 200 references (REVIEW N27) | generated Lean unchanged (AUDIT-1) | chunks of 400 and `maxRecDepth` (AUDIT-1, N27) | 25 of 25: 56 modules, 29,645 `IntRef` and 2,085 `ExtRef` claims, largest process 1,628 MB (CORPUS-RUNNER.md). Before B2 (at be2726e) the 25,952-row corpus index aborted with a stack overflow after 175 s, so no Act was checked (58412a1) |
| Python tests | 18 | 28, OK | 18, 3 failing | 582, OK |

### The corpus: 8,890 files

From `results/corpus/report-summary.json` (report at `43bd6cd`; the code it
runs has not changed since) and the runner's corpus run at `fa84df0`
([CORPUS-RUNNER.md](CORPUS-RUNNER.md)). Where two figures are given: all
host sites / live sites only.

| List | Rows | Evidence |
|---|---|---|
| Dangling references | 342 / 341 | 341 proved, 1 mechanical (an empty `href`) |
| References to repealed provisions | 8,582 / 8,198 | proved |
| References to expired provisions | 109 / 106 | proved |
| References to repealed instruments | 0 | the corpus holds in-force works only. B4 ties 5,812 external references whose target is outside the corpus to a manifest work (4,715 repealed, 1,022 revoked, 61 in force, 14 not yet in force); 7,598 more cannot be tied to one |
| Reference element type mismatches | 294 / 294 | mechanical |
| External references the corpus cannot check (not findings) | 13,608 / 13,606: 13,410 target ids nowhere in the corpus, 198 web addresses | mechanical |
| Defined-term link faults | 63 | mechanical |
| Amendment-link faults | 62 | mechanical |
| Amendment-chain findings | 1,510 | mechanical |
| Duplicate labels | 1,052, 141 live | mechanical |
| References below section level | 4,618 in 4,072 references / 4,549 | mechanical |
| Te reo parity findings | 58, over 115 English and Māori pairs in 38 instruments | mechanical; 95 `labelsMatch` claims proved in 35 Lean modules |
| Ids that two instruments hold as host targets | 1 (DLM2765116) | mechanical |
| Lean | 17,796 modules, all rc 0, none killed: 208,621 `IntRef` and 191,965 `ExtRef` claims in 8,890 instruments; largest process 2,043 MB | kernel |

### Mutation and forgery tables

| Suite | What it injects | Result at this tree | Where |
|---|---|---|---|
| Astra runner, M1 to M14 | the six AUDIT-1 B defect classes and the brief-2 extras, in the Crimes Act 1961 | 13 of 14 (M13 by design, as before) | [B1(f)](#b1f-mutations-and-false-claims-fed-through-the-generator) |
| Astra probes, M15 to M34 | small probe documents (clashes, shared ids, attribution, bilingual) | 20 of 20 | B1(f) |
| Astra numbering probes, M35 to M50 | eight numbering-scope boundaries, each with a control | 16 of 16 | B1(f) |
| False claims through the generator into `lean` | F1 to F10 on three real Acts, with two honest controls | 22 of 22 rejected, 6 of 6 controls accepted (bdf0641). The pilot's generated Lean is byte-identical since (checked at `90a3174`), so the result stands | B1(f) |
| Below section level, S1 to S3 | a subdivision marked repealed, relabelled, a designation cut from the link words | S1 and S2 caught 12 of 12 each; S3 leaves the findings unchanged 12 of 12, as it should | [B1 item 3](#b1-brief-2-item-3-references-below-section-level) |
| Amendment chains on real XML | a fake link id, a repeal note removed, a date one day before assent or signature, the boundary day | 147/147, 40/40, 165/165, and no row on the boundary day 165/165; control 317/317; 3 side effects, each a true consequence | [CHAIN-MUTATIONS.md](CHAIN-MUTATIONS.md) |
| Te reo parity | a Māori paragraph deleted, one renumbered, a heading removed | caught (`tests/test_astra_parity.py`); 2 negative controls refuted in Lean | B6 |
| Runner change scenarios | a comment, a cited section repealed, a cited Act removed, all restored | each run proved exactly the modules whose proof key changed; restored equals cold byte for byte | [CORPUS-RUNNER.md](CORPUS-RUNNER.md) |

### What is verified, and how

- **Proved by the kernel:** the four reference lists marked `proved`. For
  each instrument a generated theorem states its fault list, and the kernel
  recomputes every status from the target rows it is given, searching the
  whole list when a position hint misses. That rules out a false "absent"
  claim against the rows given (the A7 probe is rejected). It does not show
  that Python read every reference, read the XML correctly or chose the
  right instrument.
- **Mechanical:** everything else, by deterministic code, re-counted
  independently: Astra's reader and recount (`tools/verify`) agree with the
  report's headline numbers by kind and with `counts.json` on every element
  total, and grep-level counts of the raw XML back them
  (`docs/review/extref_census.py`, `raw_check.py`).
- **Read in the XML by hand:** two seeded samples of 50 report rows
  (sample 1: 47/50, three causes fixed; sample 2: 50/50, Wilson
  92.9–100%); two samples of 50 repealed-target classifications (31/50
  before the rule changes, 43/50 after); 62 + 47 rows below section level;
  the 8 pilot amendment-link faults; the 27 absent defined-term links.
- **Compared with prior art:** all 85 of djcopp's faults against the
  corpus run (`docs/review/djcopp_overlap.py`). Their 85 quotations are in
  the XML where they cite; for their 19 proved or mechanical faults the
  structural fact holds in the XML in all 19, and 8 of them are our false
  negatives (we read link text and do not compare title words).
- **Equivalence:** the runner's JSON and Lean modules equal the separate
  tools' output byte for byte, and its id index equals theirs as
  decompressed data (the gzip files differ only in the header's timestamp,
  bytes 4 and 5), on the pilot and on all 8,890 corpus files; the corpus
  modules equal the 7a5ab05 full build's sources.

Not verified, or only in part:

- the 13,608 external references whose target the corpus cannot check:
  most cite repealed or revoked works, whose XML is not in the corpus;
- 40,745 Arbortext link targets: counted and measured, not checked;
- class (a) of the repealed-target classification is a list of
  candidates (13 of 18 stale on reading), and each sample had one reader;
- the amendment-chain mutations cover provisions whose deletion one note
  on the provision records (C2) and single-event notes (C3); other notes
  rest on unit tests;
- te reo parity compares labels and structure, never meaning;
- title words in citations are not compared (8 of djcopp's faults);
- memory on Linux was measured by the auditors for the pilot only; the
  corpus figures are this Mac's.

### Open questions for David

1. **Licence wording in the plan.** The plan is outside the repository and
   was not edited; [REPORT-POLISH.md](REPORT-POLISH.md) proposes its licence
   row. The README gives the copyright statement's sources as the pilot
   notes record them; no page was fetched, so the wording's sources are for
   David to confirm.
2. **Extract v3.** A report computed from the extract alone needs the
   target facts in it (PILOT-claude.md, queue 10 item 3): a format
   decision. Queue 12 added them as version 3; the recount from the extract
   alone equals the report byte for byte (`docs/EXTRACT-FORMAT.md`).
3. **Expired targets.** Listed and proved apart from repealed ones; whether
   they are faults at all is open (DESIGN.md question 2).
4. **Arbortext links.** The corpus has 40,745 host Arbortext entries
   (40,744 links and one `resourcepair` outside a link). 1,912 corpus
   instruments have no host cross-reference other than these, and hold
   39,028 of them. Checking them would be a new list. Queue 12 triaged them
   in `docs/ARBOR-LINKS.md`.
5. **Repealed works.** The corpus has in-force works only. So 13,410
   external reference occurrences point at ids in no corpus file (5,578
   distinct target ids; the other 198 unverified references are web
   addresses), and 7,598 of those references cannot be tied to a manifest
   work. The report alone does not show why an id is absent. A corpus of
   repealed and revoked works' XML would let them be checked.
6. **The missing file.** The Electoral Amendment Regulations 2001 are in
   force, but their XML returned HTTP 404 when the corpus was fetched.
7. **A second reader** for the hand-checked samples, if the per-type
   intervals are to narrow. Astra 12 has since read all 100 rows: the same
   finding-or-false-positive decision in 100 of 100, the same verdict in 99
   of 100 ([FINDINGS-SAMPLE.md](FINDINGS-SAMPLE.md) section 12). Larger
   samples are still needed for narrower intervals.
8. **Reprinted text in schedules** (DESIGN.md question 7, still open). A
   reprinted Act that is not in one of the excluded blocks is still counted
   as host text.
9. **The live server's version policy** (DESIGN.md question 6). Astra's
   fetch tests run offline; the server's suffix and paging behaviour is
   unconfirmed, and this project makes no request to legislation.govt.nz.

### Corrections after Astra 12's cross-check (queue 13)

Astra 12 checked this section's figures at `d8a75be`
([docs/astra/B12-CROSSCHECK.md](astra/B12-CROSSCHECK.md)). Every corpus
figure agrees. Each correction below was checked again against the local
data, and the text above now has it:

- pilot.patch resolved 1,432 external references by global id, not 1,442:
  the 25 rows of `pilot_table.md` sum to 1,432. It was a transcription
  error, and no other figure rests on it.
- The id index matches the separate tool's as decompressed data. The two
  gzip files differ at bytes 4 and 5 (the header's timestamp); both
  decompress to sha256 `03730ad5…`.
- The memory figures here are the runner's: bytes divided by 1,048,576. So
  the largest `lean` process's 2,043 MB is 2,043 MiB, under a 6 GiB guard,
  and the runner's 3,112 MiB while generating was the run's largest
  process.
- The forbidden-tactic row already had its caveat: two string literals in
  the Family Court Rules 2002 data module, lines 1170 and 1171 of
  `Gen/Data/Dlm142994.lean`. The PR description lacked it and now has it.
- Open questions 4, 5 and 7 now give the two Arbortext populations, the
  occurrences and distinct ids of the unverified targets, and the second
  reading.

Astra's runner request (a denied `ps` stopped the guard's timeout) is fixed
in `tools/nzlaw/runner.py` ([CORPUS-RUNNER.md](CORPUS-RUNNER.md), "When
memory cannot be read").

## B1(f). Mutations, and false claims fed through the generator

### False claims fed through the generator into `lean`

The kernel never trusts a claimed status: for each reference chunk it
recomputes every status from the target rows in the data module
(`intChunkAgrees`, `extChunkAgrees`, `decide +kernel`). To test that on
real Acts, `docs/review/forged_claims.py` plays a resolver bug. It changes
one resolved status (or the stated dangling list, or a position hint) before
the generator writes the check module, compiles the module with `lean`
against the bench's compiled data modules, and records whether the kernel
accepted it. Each case is its own `lean` process.

```
python3 docs/review/forged_claims.py S/bench-b0 results/review/forged-claims.json \
    --instrument DLM58316 --instrument DLM64784 --instrument DLM6830821
```

rc 0. Results (`results/review/forged-claims.json`; ERA = Employment
Relations Act 2000, 1,022 internal and 48 external claims; OIA = Official
Information Act 1982, 162 and 10; TAT = Te Awa Tupua (Whanganui River
Claims Settlement) Act 2017, 199 and 91; n/a = the Act has no claim of that
kind):

| Case | Forgery | Expected | ERA | OIA | TAT | Rejected at |
|---|---|---|---|---|---|---|
| C1 | none (control) | accepted | accepted | accepted | accepted | — |
| C2 | wrong position hint, true status (control) | accepted | accepted | accepted | accepted | — |
| F1 | live internal target claimed absent | rejected | rejected | rejected | rejected | the chunk's `_iN_agrees` |
| F2 | absent internal target claimed live | rejected | rejected | n/a | n/a | `dlm58316_i3_agrees` |
| F3 | live internal target claimed repealed | rejected | rejected | rejected | rejected | `_i0_agrees` |
| F4 | repealed internal target claimed live | rejected | rejected | n/a | n/a | `dlm58316_i1_agrees` |
| F5 | expired internal target claimed live | rejected | n/a | rejected | n/a | `dlm64784_i0_agrees` |
| F6 | AUDIT-1 A7 probe: live target claimed absent at an out-of-range position | rejected | rejected | rejected | rejected | `_i0_agrees` |
| F7 | live external target claimed absent | rejected | rejected | rejected | rejected | `_e0_agrees` |
| F8 | repealed external target claimed live | rejected | n/a | n/a | rejected | `dlm6830821_e0_agrees` |
| F9 | live external instrument claimed repealed | rejected | rejected | rejected | rejected | `_e0_agrees` |
| F10 | honest claims, a row dropped from the stated dangling list | rejected | rejected | rejected | rejected | `_int_dangling` |

Forgeries rejected 22 of 22, controls accepted 6 of 6; every case F1 to
F10 is rejected in at least one Act. `tests/test_forged_claims.py` runs the
same cases on the synthetic host fixture (F5 not applicable there) with
`lake env lean`, and checks that the honest text is the committed
`Gen/Check/DlmSynHost.lean`; it is skipped where `lake` or the built data
modules are missing.

What this cannot show: a reference the generator leaves out is not a claim,
so the kernel cannot miss it; that every host reference is listed is a
Python test (`test_chunks_cover_every_item_once_and_hints_point_at_the_row`).
An external reference wrongly called unverified is not a claim either;
`statuses_agree` checks that in Python.

### The mutation table at this tree

Astra's runner and probes, taken from `codex/astra-tooling` at 50df51b (the
version merged here), run against this tree with
`docs/review/astra_mutation.py {runner,probes,numbering} .git 50df51b . OUT`:

| Id | Mutation (Crimes Act 1961 and its control Acts) | Injected | Caught | Signal |
|---|---|---:|---:|---|
| M1 | section intref → absent id | 5 | 5 | dangling +5 |
| M2 | table or schedule intref → absent id (N02 sites) | 3 | 3 | dangling +3 |
| M3 | repeal a section cited 10 times | 10 | 10 | repealed +10 |
| M4 | duplicate section number | 1 | 1 | duplicate labels +1 (one number, no cascade) |
| M5 | duplicate paragraph label | 1 | 1 | duplicate labels +1 |
| M6 | leg-title → absent id | 1 | 1 | unverified +1 |
| M7 | intref → a reference element's id | 3 | 3 | dangling +3 |
| M8 | intref → a history note's id | 3 | 3 | dangling +3 |
| M9 | intref → a provision in quoted or amending text | 3 | 3 | dangling +3 |
| M10 | intref → a def-term id | 2 | 2 | dangling +2 |
| M11 | extref → absent id in a loaded Act | 1 | 1 | dangling +1 |
| M12 | term → absent id | 1 | 1 | defined-term faults +1 |
| M13 | amending-provision → absent id | 1 | 0 | missed by design: the probe note names its Act only by an `amending-leg` title, and the runner gives no corpus index, so the title route has no manifest to look in |
| M14 | intref → a target repealed through an ancestor | 1 | 1 | repealed +1 |

13 of 14 caught in full. On real data M13 is caught:
`docs/review/m13_real.py` (Crimes Act, with the corpus index) points the
link of the note "Section 1(3): amended, on 12 March 2019, by section 13 of
the Crimes Amendment Act 2019 (2019 No 4)" at LMS999999991, and amendment
faults go 0 → 1 ("the instrument the note names is in the corpus and
carries no element with this id", named by identifier). Probes M15 to M34:
20 of 20. Numbering probes M35 to M50: 16 of 16. These are the same results
as the last recorded runs (STATUS.md, 406377f), so nothing since has broken
a mutation.

Tests: 456 OK (454 + the 2 above). The six defect classes of AUDIT-1 B
(dangling in text, dangling in a table or schedule citation, repeal of a
cited section, duplicate section number counted once, duplicate paragraph
label, fake leg-title) and the four extras (extref, term and
amending-provision to a fake id, inherited repeal) are all caught, M13 on
real data only.

## B1, brief 2 item 1: pilot.patch, rule by rule

`pilot.patch` (457 lines; `faults.py`, `generate.py`, `parse_xml.py`) took
the pilot from 2,600 dangling and 1,717 duplicates to 1 and 0. It was never
applied as a unit: AUDIT-1 B set merge rules (a) to (f), and the rules
were re-implemented one at a time, with tests, in the queue briefs. This
table takes each rule that excludes something, says what it excludes on the
25 pilot Acts, the evidence that the exclusion is right, and whether it can
hide a real defect. Counts are from this tree
(`docs/review/pilot_patch_audit.py`, which reads the raw XML with
ElementTree, separately from the parser, plus the B0 normalized JSON and
report; output `results/review/pilot-patch-audit.json`):

```
python3 docs/review/pilot_patch_audit.py P S/pilot-norm S/pilot-rep/report.json results/review/pilot-patch-audit.json
```

| # | pilot.patch rule | What it excludes (25 pilot Acts) | Evidence it is right | Can it hide a real defect? | This tree |
|---|---|---|---|---|---|
| 1 | `corpus_indexes`: rows with no id are not targets | 69,170 `label-para` and 44,463 `subprov` elements: none carries an id in the raw XML | an `href` names an id; 0 references in the pilot have an empty `href` | no: nothing can name them by id. References below section level are a separate gap (brief 2 item 3), read from link text, not ids | structural kinds with ids only (2569077); an empty id never resolves (c6c422a) |
| 2 | `_resolve_ext`: an `extref` whose id no loaded Act holds, and which has no `document`, goes to a silent `outside` list | the counterparts now listed as unverified: 5,190 `extref` and 2,281 Act citations (6,439 in an unloaded corpus instrument, 1,003 nowhere in the corpus, 29 web addresses) | most cite instruments that are not loaded; the corpus index names the holder of 6,439 | yes: an `extref` to a fake id meant for a loaded Act (mutation M11) would have gone to `outside` unseen, and so would the 1,003 ids no corpus file holds | every one is listed with its reason; M11 caught (dangling +1) through the citation's root; M6 caught (unverified +1) |
| 3 | `duplicate_labels`: only `prov` and `subprov` compared ("label-para lists restart too often") | every `label-para` | none: the audit's M5 (duplicate paragraph label) was 0/1 under the patch | yes: M5 | `label-para` compared within numbering scopes; M5 caught 1/1; the pilot has 0 live duplicates |
| 4 | `duplicate_labels`: non-live provisions skipped ("a repealed label may be re-used") | the 72 rows this tree lists: 61 reused after repeal, 11 all repealed | each row has a repealed or expired copy (kinds in `report.json`) | it hides those 72 from view; it cannot hide a live/live duplicate, which the rule keeps | every row listed with its kind; 0 live |
| 5 | duplicate key adds `xml:lang` | 338 rows of Te Ture mō Te Reo Māori 2016 | all 338 were a `mi-NZ` provision and its `en-NZ` parallel, none a same-language pair (AUDIT-3 item 4 above, in `docs/PILOT-claude.md`) | no: a same-language pair still collides (Astra probe M28) | kept (fcf050a) |
| 6 | scope steps: schedule Part and subpart, `variable-def`, table `entry`, `def-para`, `head1` to `head5` restarts | label collisions across separate numbering scopes; with these steps the pilot had 431 rows, 93 with rule 5 as well, 72 with this tree's further sibling-list rules | `docs/PILOT-claude.md` AUDIT-3 item 4 (each step's rows, hand-checked); Astra numbering probes M35 to M50, 16/16, each boundary with a control that keeps the duplicate | only if numbering really ran on across the boundary; the controls show the same labels without the boundary are still caught | extended: `head6`, id-less headings, preambles and their blocks, a definition's sibling lists, lead-in text |
| 7 | non-host tags `cf`, `skeletons`, `skeleton.act`, `reprint.note`, `reprint.notes`, `cover.reprint-note`, `end.reprint-note` | references inside them: compare notes 6,354 (90 `intref`, 6,248 `extref`, 16 Act citations), reprint notes 1,464, skeletons 39 | see the next table: every `cf` is a child of a provision (6,298) or a schedule (1), 6,010 begin with a year ("1908 No 32 s 3") and the rest with a title ("Model Law", "Corporations Act 2001"); none is in host operative text (the 73 under a paragraph are inside `amend` blocks); skeletons are in `end` and outline an amending Act; the reprint notes are PCO's notes on the consolidation | not in the operative text. It does leave these notes' links unchecked. Of their 137 internal links, 81 reach a live target, 53 a repealed one, 1 an expired one, and 2 no element of the Act (below) | the same tags are non-host, with their own block names (`compare-note`, `reprint-note`, `skeleton`), and counted in "References read, by kind" |
| 8 | anchors: Part, subpart, schedule, `head1` to `head5`, form, preamble and amendment groups become targets; amendment groups always host | nothing (an inclusion): it removes the 2,600 false dangling of N09 | AUDIT-1 N09: the 2,600 targets were exactly part 694, subpart 1,006, schedule 785, head1 86, group1 19, form 8, preamble 2 | forcing groups to host lets a link to an amendment group resolve live; 19 host `intref`s here target `schedule.amendments.group1` elements (18 in the Planning Act 2026, 1 in the Education and Training Act 2020), and each link's text ("Part 2", "Part 5") is the group's own label | structural targets with a kind (2569077); text inside the groups stays non-host, so M9 (link into quoted or amending text) is caught |
| 9 | `generate.py` `localize`: each instrument gets only the corpus rows its external references need | nothing it excludes from the report; it shrinks the Lean index | memory (5 to 8 GB per shard otherwise) | an absent claim against a local slice is only as good as the slice (the A7 risk) | external claims are checked against the target Act's own rows, with a full search on a hint miss (e34f0e0); forged claims rejected (B1(f)) |

Rule 7, from the raw XML:

| Tag | Elements | Acts | Refs (`intref`/`extref`/`leg-title`) | Under a provision's text container | of which inside `amend` | In host operative text | Begins with |
|---|---:|---:|---|---:|---:|---:|---|
| `cf` | 6,299 | 20 | 90 / 6,248 / 16 | 73 | 73 | 0 | a year 6,010; "Model" 125; "Corporations" 102; "Landlord" 16; others under 10 each |
| `skeletons` | 9 | 9 | 0 / 0 / 39 | 0 | 0 | 0 | the amending Act's title (e.g. "Homosexual Law Reform Act 1986 … see section 1(2)") |
| `cover.reprint-note` | 23 | 23 | 0 / 23 / 0 | 0 | 0 | 0 | "The …" 19 (e.g. "The Parliamentary Counsel Office has made editorial and format changes …"), "This …" 4 |
| `end.reprint-note` | 23 | 23 | 47 / 1,191 / 226 | 0 | 0 | 0 | "Notes 1 General This is a consolidation of …" |
| `skeleton.act`, `reprint.note`, `reprint.notes` | 0 | 0 | — | — | — | — | — |

The two internal links in compare notes that reach no element of their
Act, read in the raw XML:

- Contract and Commercial Law Act 2017, Schedule 1 clause 16:
  `<cf>1987 No 188 <citation><intref href="DLM125368">s 2(3)</intref></citation></cf>`.
- Income Tax Act 2007, s CV 11: `<cf><citation>2004 No 35 ss <extref
  href="DLM264336">HI 4(3)</extref>, <extref href="DLM264340">HI 5(2),
  (3)</extref>, <intref href="DLM264344">HI 7</intref></citation></cf>`.

Each cites a predecessor Act and marks the link `intref` where the rest of
the same note uses `extref`. Neither id is in any of the 8,890 corpus files
(a plain search finds each only in its own Act). They are markup slips in
editorial notes, not in the operative text, and this project does not report
them; they are recorded here as what rule 7 leaves unchecked.

Verdict: rules 1, 5, 6, 7, 8 and 9 are justified by the counts above and
kept in this tree. Rules 2, 3 and 4 could hide real defects (M11, M5, and
non-live duplicate rows from view) and were replaced: unverified references
are listed with reasons, `label-para` is compared within scopes, and every
duplicate row is listed with its kind. The mutation table in B1(f) shows the
six defect classes and the four extras caught at this tree. The pilot's "1
dangling" is reproduced (the ERA Schedule 1AA reference, now a direction
mismatch); its "0 duplicates" is 72 rows here, none live.

## B1, brief 2 item 3: references below section level

Subsections, paragraphs and subparagraphs have no ids, so a link such as
`section 14(2)(b) and (c)` names section 14 by its href and the rest only
in its words. `tools/nzlaw/subdiv.py` reads the designation that follows
the target's own label in the link text and looks each item up in the
target provision's label tree (the parser's `subprov` and `label-para` rows
under it, with their statuses). The report lists the results as
`subdivision_refs` (findings) and `subdivision_readings`, with the
denominators in `subdivision_counts`, under "References below section
level". It is mechanical: every row carries `"evidence": "mechanical"`, and
none is a Lean claim.

- Read: a host `intref` whose target is a live or not-yet-in-force section
  of its instrument, and a host `extref` whose target is one in a loaded
  instrument. External ones are looked up in one more pass over only the
  cited instruments (`InstrumentStore.select`), building only the cited
  provisions' trees.
- Forms: single, list (`(3)(a) or (4)(a)`), range (`(a) to (d)`, only the
  two ends looked up). A later item replaces the part of the item before
  whose level its label's kind fits.
- Outcomes: `present` (with the subdivision's status), `absent`,
  `under (N)` (`(a)` of a provision whose one `(a)` is in subsection (N):
  the words leave out a subsection the provision now has) and
  `implicit (1)` (`(1)(a)` of a provision with paragraphs straight under
  it). Findings are absent designations and present ones that are repealed
  or expired; the middle two are readings, listed apart.
- Not read: relative designations (`subsection (2)`, whose href names the
  enclosing provision), Act citations, and range interiors. Link text that
  does not contain the target's label is counted (`label not in text`),
  not listed.

Commands (`P` the pilot XML, `C` the corpus XML, `S` scratch,
`<scratch>/backlog-20261215`; `N` the corpus ingest at
15:45 today, after the parser last changed at ae3ee13,
`<scratch>/run15/norm`):

```
python3 tools/report.py S/pilot-norm --corpus-index S/ids.json.gz --parity results/corpus/tereo-parity.json -o S/pilot-rep-sub
python3 docs/review/report_memory.py N S/ids.json.gz results/corpus/tereo-parity.json S/corpus-rep-sub
python3 docs/review/subdiv_handcheck.py P S/pilot-rep-sub/report.json results/review/subdiv-handcheck.json
python3 docs/review/subdiv_handcheck.py C S/corpus-rep-sub/report.json results/review/subdiv-handcheck-corpus.json --sample 8
python3 docs/review/subdiv_mutation.py results/review/subdiv-mutation.json P/<Crimes Act> P/<Companies Act> P/<ERA>
```

Pilot report 10.3 s, 1,139 MB. Corpus report under `report_memory.py`:
"ok: peak 2.43 GiB, recorded 2.37 GiB (75225b5), limit 2.61 GiB", 85.3 s.

References read:

| | read | no designation | label not in text | not read |
|---|---:|---:|---:|---:|
| pilot, internal | 7,782 | 19,008 | 3 | 2 |
| pilot, external | 237 | 663 | 1 | 0 |
| corpus, internal | 49,095 | 128,777 | 792 | 14 |
| corpus, external | 62,943 | 66,506 | 725 | 42 |

Designations by form and outcome:

| | present, live | present, repealed | present, expired | absent | under (N), live | under (N), repealed or expired | implicit (1), live |
|---|---:|---:|---:|---:|---:|---:|---:|
| pilot, single | 6,970 | 30 | 0 | 30 | 19 | 1 | 2 |
| pilot, list | 1,715 | 8 | 0 | 6 | 6 | 0 | 0 |
| pilot, range | 429 | 1 | 0 | 2 | 0 | 0 | 0 |
| corpus, single | 96,987 | 2,152 | 1 | 1,133 | 576 | 25 | 19 |
| corpus, list | 20,883 | 829 | 0 | 209 | 108 | 13 | 2 |
| corpus, range | 3,997 | 224 | 0 | 32 | 15 | 0 | 0 |

Findings: pilot 78 designations in 74 references (38 absent, 39 present
and repealed, 1 under (N) and repealed; 77 internal, 1 external; 71 from
live sites, 7 from repealed ones); 27 readings. Corpus 4,618 in 4,072
references (1,374 absent, 3,205 present and repealed, 1 present and
expired, 37 under (N) and repealed, 1 under (N) and expired; 572 internal,
4,046 external; 4,549 from live sites); 720 readings.

The check, row by row, in the raw XML (`docs/review/subdiv_handcheck.py`,
which reads the target's labelled subdivisions with ElementTree alone, not
the parser, and the words around the link):

| | rows | raw XML agrees | read by hand | true |
|---|---:|---:|---:|---:|
| pilot, every row | 105 | 105 | 62 (38 of 38 absent, 13 of 39 repealed, 1 of 1 under (N) repealed, 10 of 25 under (N) live) | 62 |
| corpus, seeded sample (up to 8 per list, kind and outcome; seed 20261215) | 76 | 76 | 47 (every finding in the sample: 16 absent, 16 repealed, 1 expired, 12 under (N) repealed, 1 under (N) expired; 1 reading) | 47 |

"True" means the structural statement holds in the published text: the
designation is, or is not, in the target provision, with that status. What
the hand check showed the findings to be:

- Designations of subdivisions the target, as published, does not have:
  ITA EK 16(3)(a) and (b) (EK 16(3) has no paragraphs), Electoral Act s
  77(5) and (6) (s 77 has (1) to (3)), Education and Training Act ss 320(1)
  and 475(1) (no paragraphs).
- Words that say so: "as in force before commencement" (Education and
  Training Act Sch 1 cl 128(2)(b)), "as they read immediately before"
  (Accident Compensation Act 2001 Sch 1AA cl 6(2)), "as they were
  immediately before they were repealed" (ERA Sch 1AA cl 8(2)).
- Amending instructions to text since changed or repealed: "In section
  189(8)(b), delete …", "Section 336(5) is repealed." In the corpus, 2,627
  of the 4,618 findings cite from instruments whose title contains
  "Amendment".
- Links whose words name another instrument or schedule than the href
  (the first five are `intref`s into their own Act, the last an `extref`
  into the principal Act): Companies Act 1993 s 292(4) "section 32(1)
  or (5) of the Receiverships Act 1993"; Planning Act 2026 Sch 3 cl
  11(2)(d) "section 106(3) of the Natural Environment Act 2026"; Planning
  Act 2026 Sch 5 cl 1(b)(i) "clause 7(5)(a) … of Schedule 3" (href: Sch 5
  cl 7); Education and Training Act 2020 s 362(2)(b)(ii) "clause 131(1)(b)
  … of Schedule 1" (href: s 131); in the corpus sample, Human Rights Act
  1993 s 114(2)(e) "section 11(2)(b) of that Act" and Accident Compensation
  Amendment Act 2010 s 55(1)(a) "section 20(2) of the principal Act"
  (href: Sch 5 cl 20). These are 4 of the 38 pilot absent rows and 2 of the
  16 sampled corpus absent rows.

The hand check also changed the reader before these counts were taken: the
ITA labels CE 1(1)(bb) "(bb)" in its XML, so labels are now compared
without brackets (2 false absent rows); `under (N)` was added after LGA
s 146 (26 pilot designations leave out a subsection the provision has: 25
are now readings, and 1, whose subdivision is repealed, a finding; before,
all 26 were absent); the Natural Environment Act 2026 numbers the
paragraphs of s 321(1), and the ITA has subparagraph (iib) (8 references
were "not read"; now read, all present); and the Takeovers Code's and Wi
Pere Trust Act's convention provisions are host targets whose rows the
parser keeps non-host (37 corpus designations had no tree; now 0).

Label not in text, pilot (counted, not listed): ITA s CZ 37(1) "section EZ
80" whose href is EZ 82; Te Ture mō Te Reo Māori 2016 Te Āpitihanga 6
rārangi 3(1) "rārangi 1(1)" whose href is rārangi 6; and two anchor words
("sections", "Act(s)"). The corpus's 1,517 are not examined.

Mutations of real Acts (`docs/review/subdiv_mutation.py`, Crimes Act,
Companies Act, ERA, 4 leaf subdivisions each by seed 20261215): S0, the XML
written back unchanged, leaves the lists unchanged (3/3); S1 marks the
subdivision repealed (caught 12/12: every designation of it becomes a
"present, repealed" finding and nothing else changes); S2 relabels it
(caught 12/12: each becomes "absent"); S3 cuts the designation from a
link's words (12/12 leave the findings unchanged). Astra's table at this
tree is unchanged: runner 13/14 (M13 by design), probes 20/20, numbering
16/16. Tests: 472 OK. `lake build`: "Build completed successfully (12
jobs)." Lean output is unchanged (the generator's golden test passes).

Golden files: `results/fixtures/report.json` (+37 lines) and `report.md`
(+26 lines) change, and only by additions: the new keys and the new
section, with zero rows (the synthetic fixtures' 5 references to sections
have no designation). No existing line changes.

## B1, brief 2 item 9: denominators per Act (counts.json)

Review N32: a finding count means little without a count of what was
checked. `tools/nzlaw/counts.py` counts, in the report's one pass
(`defect_lists`), for each loaded instrument, and `write_report` writes
the result to `counts.json` beside `report.json` and `report.md`:

- `by_element`: reference elements by kind (`intref`, `extref`,
  `leg-title`, `term`, `amending-provision` always; `pageref`,
  `atidlm:link` and the rest when present), `total`, `host`, `nonhost`;
- `host_by_site_kind`: host references by the kind of site that holds
  them: `labelled` (inside a labelled provision), `table` (a table cell),
  `schedule-citation` (a schedule's empowering provision), `heading` (a
  Part, subpart, cross-heading or head1 to head6), `schedule-text`,
  `form`, `title` (long title, preamble, enacting words), `context` (body
  or schedule text in no container), and the outer parts; read from the
  site the parser gives each reference (`parse_xml.site_of`,
  `container_site`). `unclassified` is 0 on the pilot and the corpus;
- `host_by_site_status`: host references by the status of the citing site;
- `nonhost_by_block`: non-host references by the block that makes them
  non-host; `blocks` gives, for each, the elements and attributes that
  open it, generated from the parser's own table (`NON_HOST_TAGS`, the
  quote, in.amend and skeleton attributes);
- `results`: one result per checked reference: a host cross-reference is
  a live, not-in-force, repealed or expired target, dangling, or (external
  only) unverified; a defined-term link reaches a live, not-in-force,
  repealed or expired definition, or no host definition; every
  `amending-provision` is a history link with the amendment check's
  outcome, an amends-note's (not read), or outside the history block (not
  checked);
- `provisions` (host by status, non-operative, other non-host),
  `elements_with_ids`, `history_notes_on_host_provisions`, and `findings`
  (rows on each list, and references on any reference-finding list, each
  once).

`totals` sums them, and adds the results over live sites only. Each
instrument's entry is one line, so the corpus file is 8.7 MB. The report's
summary table has a new last column, what each count is out of, over all
host sites and over live sites only (`summary.denominators`); for example,
on the pilot:

| List | All | Live sites | Out of (all / live) |
|---|---:|---:|---|
| Dangling references | 1 | 1 | 39,201 / 39,105 host cross-references checked |
| References to repealed provisions | 276 | 261 | 31,729 / 31,677 host cross-references that resolve in a loaded instrument |
| References to expired provisions | 7 | 6 | 31,729 / 31,677 (the same) |
| References to repealed instruments | 0 | 0 | 2,085 / 2,080 external references and Act citations that resolve |
| Element type mismatches | 8 | 8 | 2,085 / 2,080 (the same) |
| Unverified (not findings) | 7,471 | 7,427 | 9,556 / 9,507 host external references and Act citations |
| Defined-term links | 63 | 63 | 22,915 / 22,915 host term links |
| Designations below section level | 78 | 71 | 9,219 / 9,201 designations looked up |
| Amendment links | 8 | 8 | 30,371 / 28,665 history links checked |
| Amendment-chain findings | 108 | — | 28,478 history notes on host provisions, and 2,701 deleted host provisions checked |
| Duplicate labels | 72 | — | 119,785 host provisions |
| Duplicate ids | 0 | — | 183,669 elements with an id |
| Te reo parity findings | 2 | — | 2 pairs compared |

Corpus (8,890 instruments): dangling 342 of 414,195 host
cross-references (341 of 413,333 from live sites); repealed provisions
8,582 and expired 109 of 400,245 that resolve; type mismatches 294 of
191,893; unverified 13,608 of 205,574; designations 4,618 of 127,205;
amendment links 91 of 175,374; chain findings 1,511 (166,699 notes,
24,185 deleted provisions); duplicate labels 1,052 of 1,142,506 host
provisions; te reo 58 findings over 115 pairs.

Pilot totals by site kind and block (host intrefs: labelled 28,622,
schedule-citation 490, table 461, heading 68, form 2, schedule-text 2;
non-host intrefs: history 293, compare-note 90, reprint-note 47, example
19, quote 2) and by result (intref: live 29,365, repealed 272, expired 7,
dangling 1; extref: live 1,448, repealed 4, unverified 5,190; leg-title:
live 633, unverified 2,281; term: live 22,852, no host definition 29,
repealed definition 34; history links: in an unloaded corpus instrument
29,108, resolved 882, named outside the corpus 373, fault 8, and 70
amending-provisions outside the history block). Corpus host intrefs:
labelled 184,577, table 11,657, schedule-citation 10,452, schedule-text
794, form 452, context 361, heading 257, title 71.

Checks:

- Reconciliation (`S/counts_check.py`, scratch; the same checks are the
  test `assert_reconciles`): every instrument's results add up to its host
  references of that kind (all of them for history links), site kinds and
  site statuses to its host count, blocks to its non-host count; the
  totals equal the report's `reference_counts` and `provision_counts`;
  results "dangling", "unverified", "repealed target" and "expired target"
  equal the lengths of those lists; the history outcomes equal
  `amendment_chains.outcomes`; rows per list add up to each list. Pilot
  25 instruments and corpus 8,890: 0 problems.
- The report is otherwise unchanged: pilot and corpus `report.json`,
  regenerated with the same inputs, differ from the reports above
  (`S/pilot-rep-sub`, `S/corpus-rep-sub`) only by `summary.denominators`
  and `subdivision_counts.designations_from_live_sites`.
- Astra's independent raw-XML recount (`tools/verify/recount.py`, which
  reads `per_act` and `totals` by element) agrees on every element total,
  pilot and corpus. On the pilot it differs only on 2 extrefs of Te Ture
  Whenua Maori Act 1993 (host 178 raw, 180 ours): "te Tiriti o Waitangi"
  (DLM3413007) and "Treaty of Waitangi" (LMS3489), both in its
  `<preamble id="DLM289885">` inside `<front>`. recount.py counts all of
  `<front>` as non-host; the parser reads the long title, preamble and
  enacting words as host text (AUDIT-5 item 2). Over the corpus the split
  differs more (host intref 212,256 raw, 208,621 ours), and reconciles block
  by block (`S/recount_blocks.py`): recount's non-host count is ours, less
  the references in blocks recount.py's `BLOCKS` does not name (explanatory
  notes, promulgation statements, a convention's end matter, signature
  blocks, struck-out words, PCO notes, `skeleton="yes"`), plus its
  references in `<front>`. That holds for 53,338 of the 53,340 instrument
  and element pairs; the other 2 (SR 2021/170 extref, SR 2024/219
  leg-title) hold 4 references in footnotes inside explanatory notes,
  non-host to both readers, which ours files under the outer block
  (explnote) and recount.py under the inner one (footnote). So every
  difference comes from those two rules. recount.py exits 1, as on the
  pilot at the base (`docs/astra/RECOUNT.md`): on the pilot 27 of its 32
  lines compare its own resolver's lists with the report's, as there, and
  the other 5 are the 2 preamble extrefs (1 line against the normalized
  JSON, 4 against counts.json). Over the corpus it was given counts.json
  only: 13,924 lines, every one a host or non-host split (10 totals,
  13,914 per instrument), none an element total.
- A mutation moves one result and no denominator
  (`tests/test_counts.py`): pointing a heading's intref at an absent id
  moves it from "live target" to "dangling"; by element, site kinds,
  blocks and provisions are unchanged. `recount.report_diff` catches a
  host count raised by one.
- Astra's tables at this tree: runner 13/14 (M13 by design, as before),
  probes 20/20, numbering 16/16. Tests: 485 OK. `lake build`: "Build
  completed successfully (12 jobs)."
- Memory: pilot report 10.7 s, 1,136 MB. Corpus report under
  `report_memory.py`: "ok: peak 2.5 GiB, recorded 2.37 GiB (75225b5), limit
  2.61 GiB", 86.4 s (2.43 GiB before; the per-instrument counts cost about
  70 MB). The record is left at 75225b5.

Commands (as above, `P`, `C`, `S`, `N`):

```
python3 tools/report.py S/pilot-norm --corpus-index S/ids.json.gz --parity results/corpus/tereo-parity.json -o S/pilot-rep-counts
python3 docs/review/report_memory.py N S/ids.json.gz results/corpus/tereo-parity.json S/corpus-rep-counts
python3 tools/verify/recount.py P --census <local>/audit/census.json --norm S/pilot-norm --report S/pilot-rep-counts --out S/recount-counts.json
python3 tools/verify/recount.py C --report S/corpus-rep-counts/counts.json --out S/recount-corpus-counts.json
```

Golden files: `results/fixtures/report.json` gains `summary.denominators`
and `subdivision_counts.designations_from_live_sites` (+68 lines, additions
only); `report.md`'s summary table gains the last column and three lines of
text (every row of the table changes, no count changes); and
`results/fixtures/counts.json` is new. The fixture counts reconcile by hand:
host intrefs 7 = 2 dangling + 3 live + 1 not in force + 1 repealed; host
extrefs 5 = 1 dangling + 2 live + 1 repealed + 1 unverified; host
provisions 20 + 2 + 1 = 23.
