Draft. Do not merge without review.

**Structural checks of published text. Not legal advice. Not an official version.**

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.

## What this branch is now

It began as Claude's review of the skeleton: 49 findings in `docs/REVIEW-claude.md`, with 9 bugs fixed in its first commits. Queue briefs 01 to 14 and the standing backlog (B0 to B12) then turned the skeleton into a pipeline. It reads the real PCO XML of all 8,890 in-force public Acts and PCO-drafted instruments that have XML: 2,992 Acts and 5,898 instruments. PCO's manifest lists 35,913 works. The 27,023 without XML here are 18,765 works not in force, 8,257 agency-drafted instruments, which have no XML, and one in-force instrument whose XML returned HTTP 404 (open item 6). The pipeline kernel-checks every reference claim in Lean and reports structural findings, each with its denominator and an evidence label. Astra's tooling (`codex/astra-tooling`) was merged four times, as Astra wrote it (88e0985, 17a7b83, 47288b9, 508d94d). It gives an independent XML reader, recount and mutation suite. Astra 12 adds an independent cross-check of this branch at d8a75be, and Astra 13 an independent check of extract version 3, the private explorer and the Arbortext memo. `tools/corpus_run.py` runs the whole pipeline incrementally, one file and one `lean` process at a time. Queue 15 made the static explorer ready to publish at <https://dj-booth.github.io/lean-nz-law/>, with a reading guide for lawyers, drafters and legislators, and rewrote the README to lead with it. Nothing is published: the repository stays private, and the merge, the `gh-pages` branch, the visibility change and GitHub Pages are left for David (open item 10).

## Headline numbers

The explorer's headline figures, checked by its build against `results/corpus/` and stated the same way in `README.md`: 8,890 instruments (2,992 Acts and 5,898 pieces of secondary legislation) as downloaded on 14 December 2026; 1,471,522 element ids indexed; 17,796 Lean 4.23 modules with 0 failures; 400,586 kernel-checked claims (208,621 `IntRef` and 191,965 `ExtRef`); no `sorry`, `admit` or `native_decide` used as a tactic; 16,690 findings in ten categories, 9,032 of them proved; 13,608 external references the corpus cannot check, which are not findings; and 2,726 non-operative provisions and 447 non-operative references, counted apart.

The 25 pilot Acts, before and now:

| | Skeleton base | PR head after review run 1 | pilot.patch | Now |
|---|---:|---:|---:|---|
| Internal dangling references | 2,600 | 2,600 | 1 | 1: the ERA Schedule 1AA link marked `intref` whose target is in another Act |
| External references | 12,007 "instrument-absent" | 12,007 unverified, all "no-target-document" | 1,432 resolved by global id, the rest set aside as outside the 25 | 7,471 unverified, with reasons (6,439 in a corpus instrument outside the 25, 1,003 nowhere in the corpus, 29 web addresses) |
| Duplicate labels | 1,717 | 1,038 | 0 | 72, none live |
| References to repealed provisions | 231 | 231 | 247 | 276 repealed and 7 expired (the 247 plus 36 schedule-level sites) |
| Lean | fails from 500 provisions (synthetic) | unchanged | not measured here | 25 of 25 Acts, 56 modules |
| Python tests | 18 | 28 | 18, 3 failing | 690 |

The 8,890-file corpus (all host sites; evidence label in brackets):
- dangling references 342 (341 proved, 1 mechanical: an empty `href`);
- references to repealed provisions 8,582 and to expired provisions 109 (proved);
- reference element type mismatches 294; external references the corpus cannot check 13,608, not findings (mechanical);
- defined-term link faults 63, amendment-link faults 62, amendment-chain findings 1,510, duplicate labels 1,052 (141 live), references below section level 4,618, te reo parity findings 58 (mechanical);
- Lean: 17,796 modules, all rc 0, none killed, 208,621 `IntRef` and 191,965 `ExtRef` claims. The largest `lean` process used 2,043 MiB under a 6 GiB guard; the runner's own generate step, at 3,112 MiB, was the largest process of the run. A cold run of the whole corpus takes 67 minutes and fills a 7.22 GB work folder on this Mac; a warm run takes 7.7 s (`docs/CORPUS-RUNNER.md`).

## What the kernel proves, and what it does not

For each instrument, Lean proves that the reference statuses and fault lists agree with the target rows Python extracted. If a position hint misses, the kernel searches the whole list, so a claimed absence holds against every row given. False claims fed through the generator are rejected: 22 of 22. The kernel does not prove that Python read the XML correctly or chose the right instrument. It also cannot show that the corpus is complete, or that a citation is legally wrong. Duplicates, amendment chains, defined-term links, references below section level and te reo parity are mechanical checks, not Lean claims. Every report row says which it is (`proved`, `mechanical`).

## Verification

At `adbcc8b` (backlog B12):
- `python3 -m unittest discover -s tests`: `Ran 582 tests`, `OK`.
- `lake clean && lake build`: `Build completed successfully (12 jobs).`
- Mutations (Astra's suites against this tree): runner 13 of 14 (M13 missed by design; caught on real data), probes 20 of 20, numbering 16 of 16. Amendment-chain mutations on real XML: 147/147, 40/40, 165/165, and no row on the boundary day 165/165.
- The corpus runner's output equals the separate tools' output. The 8,890 JSON files and the 17,796 Lean modules match byte for byte. The id index matches as decompressed data: the two gzip files differ only in the timestamp in the gzip header, at bytes 4 and 5.
- Two hand-checked samples of 50 report rows: 47 of 50, three causes fixed, then 50 of 50.
- No `sorry`, `native_decide`, `admit` or `decide +native` in the repository's Lean files. In the 17,796 corpus modules, `admit` appears only as a word inside two string entries of the Family Court Rules 2002 data module (`Gen/Data/Dlm142994.lean`: `"notice to admit documents"`, `"notice to admit facts"`). These are words of the rules, not tactics: there are zero tactic uses.

Since then:
- **Astra 12 cross-checked `d8a75be` independently** (`docs/astra/B12-CROSSCHECK.md`). Its extract writer and ours agree on 3,998,342 of 3,998,342 body rows over the 8,890 files, with 0 diff rows. All 17,796 Lean module records and `.olean` proof keys check, and every corpus headline figure agrees. It found one transcription error (1,442 for 1,432 in the pilot.patch column, now fixed) and asked for the qualifications above and in open items 4, 5 and 7.
- **A second reader** (Astra 12, `docs/astra/SECOND-READER.md`) read the 100 sampled rows in the XML. It made the same finding-or-false-positive decision in 100 of 100 rows and gave the same verdict in 99 of 100. The one difference is sample 1 row 9: "true" for the first reader, "deliberate" for the second, both counted correct. It also corrected one written reason (sample 2 row 35, now fixed in `docs/FINDINGS-SAMPLE.md`).
- **Extract version 3** (queue 12): `tools/extract_recount.py` recounts the report's reference findings from the extract alone, with no XML read, and equals the report byte for byte (8.5 s, 0.39 GiB). `docs/ARBOR-LINKS.md` triages the Arbortext links (open item 4).
- **The runner's guard** (queue 13): where `ps` is denied, the timeout still kills and each record says the memory guard was unavailable (`docs/CORPUS-RUNNER.md`). Astra's sandbox had found that a denied `ps` stopped both limits.
- **Duplicate groups** (queue 13): `docs/review/dup_corpus.py` gives each member of a group its XML element position, as Astra asked (ASTRA8).
- **The private explorer** (queue 13, `docs/EXPLORER.md`):
  - Its methodology page states the cross-check, the recount and the second reading from their committed files, and the build refuses inputs that disagree with `results/corpus/` or with each other.
  - The Whakatōhea example now carries the second reader's correction.
  - The Māori Purposes (Wi Pere Trust) Act 1991 was listed both in the corpus and outside it. The build now keeps its corpus entry, and the explorer data was re-extracted without the second entry, with rows unchanged byte for byte.
  - 26 new tests check the explorer's script and data without running the script. They check every element id it reads, its options and address keys, strict JSON, zero drift from `results/corpus/`, each address as its work id's page, the notices word for word, and no XML or secret behind an escape. Against the site as built before queue 13, the three that pin this queue's corrections fail. Against 15 copies of the current site, each broken in one way, every break was caught.
- **Astra 13** (`209136a`, merged in 508d94d; `docs/astra/EXTRACT-V3-AND-SITE-CHECK.md`) checked extract version 3, the explorer and the Arbortext memo at 1cdeb57:
  - Extract version 3: its version 2 and 1 projections equal the older streams byte for byte over 3,998,343 lines, and an independent XML walk confirms every new field. Both readers recount from the extract alone, under 1 GiB and with no other file opened, and equal the report.
  - The explorer: Astra ran its script (as of queue 11) in Node 25.6.1 with LinkeDOM, over all 30,298 rows, with no runtime error. Every category total is right, and every page carries the notices. It found one defect: the Wi Pere Trust Act's second entry, which hid one search result and added 2 to the `instruments.csv` findings sum.
  - The Arbortext memo: all headline figures agree with Astra's count from the raw XML.
- **The explorer fix, finished** (queue 14, 9071a95; `docs/EXPLORER.md`):
  - Report rows 7343 and 7344 name the Wi Pere Trust Act, which has no element `DLM229808`. Their target link is now the Act's page with no fragment, and their particulars say the work is in the corpus but has no element with that id. They stay unverified. No other row meets that rule. The 103 rows naming works outside the corpus keep their fragments.
  - The build now checks what it writes before writing it: each work once in `instruments.csv`, its columns summing to the 16,690 findings and the 13,608 references that are not findings, and a root id for every row's instrument.
  - `DuplicateWorkRegressionTests` rebuild the site from the committed data with queue 11's second entry put back, byte for byte. The build Astra checked (1cdeb57) passes 1 of the 6 tests: 8,915 rows summing to 16,692, a search for `DLM229597` finding row 1730 only. The end of queue 13 (3a1f449) passes 4 of 6, since the links are still wrong. This branch passes 6 of 6 (`docs/review/site_dup_regression.py`). The rebuilt site has zero count drift.
  - Queue 14 changed the script (`targetLink()`). The change was reviewed and checked statically; it has not run in any engine.
- **The Arbortext memo, qualified** (queue 14, b70418e): its link kinds come from the normalized JSON, as version 3 does not carry them, so it no longer says it read the links "from the extract alone". The 5,007 unverified occurrences in the 1,912 instruments refer to 2,126 distinct ids (5,445 and 2,276 over all 1,922). Both counts equal Astra 13's.
- **Duplicate scope, recorded** (queue 14): version 3 cannot recount duplicate labels, because it lacks the numbering scope the check keys by. Astra 13's request for a later version is open item 2 (`docs/EXTRACT-FORMAT.md`).

Queue 14's final checks:
- `python3 -m unittest discover -s tests`: `Ran 690 tests`, `OK`, none skipped.
- `lake clean && lake build`: `Build completed successfully (12 jobs).`
- `tests/test_wording.py` passes.
- No `sorry`, `native_decide`, `admit` or `decide +native` in the repository's 10 Lean files.

Queue 15:
- **Ready to publish** (2c1fc79 and 86bf61a; `docs/EXPLORER.md`):
  - The explorer no longer carries `noindex`. It gains:
    - a title, description, canonical address and Open Graph and Twitter tags on every page;
    - a `.nojekyll` file;
    - a banner and footer with the notices, the scope and the snapshot date;
    - links from every row and category to the guide and to the code on GitHub.
  - A new guide page for lawyers, drafters and legislators covers how to read a row, the two kinds of evidence, and each category with its samples, its code and its documents.
  - The README now leads with the explorer's address and the scope. It then gives the headline numbers, the two kinds of evidence, how the findings were checked, the notices, a document index and how to check the work yourself. A test checks that the README and this description state the site's numbers.
- **The pre-public audit** (d2ef7f6 and 7ea651c; `docs/PRE-PUBLIC-AUDIT.md`):
  - It found no credential, no phone number and no email address other than the noreply attribution, in any file or any version on any branch.
  - No downloaded corpus file was ever committed.
  - This branch's notes and scripts now write local paths as placeholders.
  - It stops publishing: every commit made on this Mac stores a machine-local author and committer address, which only a history rewrite removes (open item 10).

Queue 15's final checks, at 7ea651c:
- `python3 -m unittest discover -s tests`: `Ran 693 tests`, `OK`, none skipped.
- `tests/test_wording.py` passes (5 tests).
- `lake build`: `Build completed successfully (12 jobs).`
- `python3 tools/build_site.py`: 8 pages, 30,298 rows (16,690 findings and 13,608 that are not findings), 3,173 non-operative rows. The build's own checks of what it writes found nothing.
- A separate static check of the built site found:
  - 21 files, including `.nojekyll`;
  - no `noindex` or robots tag;
  - no broken relative link or anchor, and no root-absolute link;
  - every CSV rectangular, and every JSON Lines row and JSON file valid, with the row counts above;
  - an explorer payload that parses as JSON, with 30,298 rows of 15 values each;
  - outside links only to legislation.govt.nz, github.com and the site's own address.
- The explorer script was not run, or parsed, by a JavaScript engine: the unattended run cannot start Node. The tests check it statically.

## Where to look

- `docs/BACKLOG-claude.md`: every backlog item with its commits; section B12 has the final checks, before and after counts, the mutation tables, what is verified and what is not, and the open questions.
- `docs/CORPUS-RUNNER.md`: the incremental corpus runner, its measurements, the extrapolation from the pilot and a budget.
- `docs/astra/B12-CROSSCHECK.md` and `docs/astra/SECOND-READER.md`: Astra's cross-check of `d8a75be` and its second reading of the samples. `docs/astra/EXTRACT-V3-AND-SITE-CHECK.md`: Astra 13's check of extract version 3, the explorer and the Arbortext memo.
- `docs/EXPLORER.md`: the static explorer of the corpus findings, ready to publish at <https://dj-booth.github.io/lean-nz-law/> since queue 15 but not published; build it and open it locally. This branch's tests of it are static. Astra 13 ran the queue 11 script in Node. The changes of queues 14 and 15 to the script have not been run, so open the site in a browser before relying on it. The section "Publishing (not done here)" has the commands for the owner.
- `docs/PILOT-claude.md`, `docs/EVIDENCE-LABELS.md`, `docs/INACTIVE-REFS.md`, `docs/CHAIN-MUTATIONS.md`, `docs/FINDINGS-SAMPLE.md`, `docs/REPORT-POLISH.md`, `docs/PRIOR-ART-djcopp.md`, `docs/EXTRACT-FORMAT.md`, `docs/ARBOR-LINKS.md`, `docs/DESIGN.md`.
- `docs/PRE-PUBLIC-AUDIT.md`: the privacy, secret and hygiene audit before publishing, with what blocks it.
- `results/corpus/`: committed summaries of the corpus runs. No XML is committed.

## Open for David

1. Licence wording in the plan (outside the repository; `docs/REPORT-POLISH.md` proposes the row).
2. Extract v3 (queue 12): the target facts are now in the extract (version 3), and a recount from the extract alone equals the report's reference counts byte for byte, with no XML read (8.5 s, 0.39 GiB; `docs/EXTRACT-FORMAT.md`). Still open: whether Astra's reader moves to version 3 (it reads the version 2 projection, `--format-version 2`). Also whether a version 4 should carry what the duplicate-label check reads (each provision's `ctx`, `scope`, `parallel_run` and `alternative`), as Astra 13 asks. Without them, version 3 cannot recount duplicate groups: two sections labelled 1 give identical rows whether they share a table cell (1 group) or not (0 groups). Until then, duplicate labels are counted from the XML, and Astra's XML pass matches all 1,052 groups.
3. Expired targets: listed and proved apart from repealed ones; whether they are faults is open.
4. Arbortext links: the corpus has 40,745 host Arbortext entries (40,744 links and one `resourcepair` outside a link), counted, not checked. 1,912 instruments have no other host cross-reference; they hold 39,028 of the entries. `docs/ARBOR-LINKS.md` (queue 12) triages those 39,028: 77.2% point at a live element, 9.9% at a repealed or expired one, 12.8% nowhere in the corpus. Read as references, they would add 5,007 unverified occurrences referring to 2,126 distinct ids. The memo reads each link's kind from the normalized JSON, since version 3 does not carry it, and Astra 13's count from the raw XML agrees. Checking them is feasible as a separate list; a hand-checked sample should come first.
5. Targets outside the corpus: of the 13,608 unverified external references, 13,410 reference occurrences point at ids in no corpus file (5,578 distinct target ids); the other 198 are web addresses. B4 ties 5,812 of the 13,410 to a manifest work, most of them repealed or revoked. The report alone does not show why an id is absent. The XML of repealed and revoked works would let them be checked.
6. The Electoral Amendment Regulations 2001 are in force, but their XML returned HTTP 404, so the corpus has 8,890 of the 8,891 XML files expected.
7. Second reader: done by Astra 12. It agrees on finding versus false positive in 100 of 100 rows and on the exact verdict in 99 of 100. It read with the first reader's verdicts in view. Still open: larger samples, if the per-type intervals (3 to 6 rows per type in each sample) are to narrow.
8. Reprinted text in schedules outside the excluded blocks (DESIGN.md question 7).
9. The live server's version and paging policy (tested offline only; no request was made).
10. Publishing (queue 15). The explorer is ready to publish, but the history is not:
    - The audit (`docs/PRE-PUBLIC-AUDIT.md`) found that every commit made on this Mac stores a machine-local author and committer address (`<account>@<host>.local`). Only rewriting the history, or starting a new repository, removes it. The note sets out the choices.
    - The unattended run did not merge to `main`, push a `gh-pages` branch, change the visibility or turn on GitHub Pages. Its standing rules keep the repository private and its work on the `claude/` branch, and a change of visibility cannot be taken back.
    - The commands are in `docs/EXPLORER.md`, "Publishing (not done here)".
    - Before publishing, Astra's files need work. Its notes and tests still hold local paths (listed in the audit note). Its `tools/verify/site_check.py` still expects the private preview (`noindex` and seven pages), so it fails on the public build.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
