# Pilot on real PCO data: Claude's report (brief 2 and AUDIT-2)

Branch `claude/pilot-real-data`, draft PR #2. Everything here is a
structural check of legislative text: it is not legal advice, and the
generated data is not an official version of any legislation.

Inputs: the 25 pilot Acts (PCO XML) in `~/lean-nz-law-context/pilot/xml`,
read locally. No network request was made to any legislation.govt.nz host.
Raw XML is not committed; `tests/golden/pco/crimes-act-1961-excerpt.xml` is a
pruned excerpt.

Sections are added as pieces land. Each section gives before/after counts,
the commands that were run, their real output, what is verified and what is
not, and open questions.

## Item 2 (AUDIT-2 item 2): Lean scaling

### Result

All 25 pilot Acts now kernel-check, one Lean process per module, under a
6 GB guard. The largest is the Income Tax Act 2007: its check module takes
34 s and 3.6 to 3.9 GB peak RSS (two runs). Every other Act stays under
2.3 GB. Before this change, no real Act could be checked on this branch,
and the pilot's own encoding checked 15 of 25.

| Measure | Before (be2726e) | After (e34f0e0) |
|---|---|---|
| Acts kernel-checked | 0 of 25 (the corpus index aborts, see below) | 25 of 25 |
| Largest peak RSS, one process | n/a | 3,595 MB (ITA check module; 3,864 MB in a second run) |
| All 25 data modules, sequential | n/a | 18.8 s wall |
| All 25 check modules, sequential | n/a | 95.3 s wall |
| References that run the kernel's full search | every hint miss (flat positions) | 1 of 30,054 claims |

### What changed (merge rule f, review N27/N28, AUDIT-1 A7)

- **Chunks.** An instrument's targets are stored as a list of chunks of 250
  rows (`Instr.provs : List (List Prov)`), and references as chunks of 250.
  `set_option maxRecDepth 1000000` in every generated module, plus
  `maxHeartbeats 0` in check modules. Every proof is `decide +kernel`.
- **Two-level hints.** Each reference carries `(chunk, offset)`. A lookup
  walks at most 26 chunks plus 250 rows (ITA), not 6,493 rows.
- **Kernel-proved absence.** The hint is only a hint: when the row at the
  hint does not carry the target id, `resolveProv` searches every row of
  every chunk. `resolveProv_absent` proves that `absent` means no row
  carries the id. An absent target gets an out-of-range hint, so the
  search runs for exactly the absent references.
- **Per-chunk theorems.** One `decide +kernel` theorem per reference chunk
  (`<act>_i<k>_agrees`, `<act>_e<k>_agrees`). The whole-instrument
  agreement theorem is derived from them by rewriting, and the fault lists
  (`int_dangling`, `int_repealed`, `int_expired`, `ext_dangling`,
  `ext_repealed`, `ext_expired`, `ext_repealed_instr`) follow from
  `intWith_eq_claimed` / `extProvWith_eq_claimed` / `extInstrWith_eq_claimed`
  without evaluating the lookups again.
- **Per-instrument slices without a copy.** `Gen/Data/<Act>.lean` holds an
  Act's rows; `Gen/Check/<Act>.lean` holds its references and proofs and
  imports its own data module and the data module of every Act its external
  references point into. An external reference holds the target Act as a
  Lean constant, so the kernel checks it against that Act's own rows. There
  is no corpus index to keep in sync (the pilot's per-shard index was its
  memory blocker; N28).

### Per-Act measurements

Command (repo root; the work dir is scratch outside the repo):

```
python3 docs/review/bench_pilot.py ~/lean-nz-law-context/pilot/xml ~/lean-nz-law-context/work2/run3/bench2
```

Raw results: `results/pilot/lean-build.json`. Peak RSS is the `ru_maxrss`
of the `lean` process itself (the real binary, not lake or the elan proxy),
run with the generated module's own options. Each module is built in its own
process, one at a time, data modules first. Machine: macOS arm64, 10 CPUs,
24 GB (shared), Lean 4.23.0. Time and memory vary between runs; a first
scratch run gave the same picture (ITA 33.8 s, 3,864 MB).

| Act | target rows | kernel claims (int + ext) | ref chunks | hint misses | data module: wall, peak RSS | check module: wall, peak RSS, kernel |
|---|---:|---:|---:|---:|---:|---:|
| Income Tax Act 2007 | 6,493 | 10,552 + 125 | 44 | 0 | 3.4 s, 703 MB | 34.0 s, 3,595 MB, 29.8 s |
| Resource Management Act 1991 | 2,158 | 4,071 + 80 | 18 | 0 | 1.2 s, 423 MB | 11.4 s, 2,221 MB, 9.7 s |
| Education and Training Act 2020 | 2,324 | 1,999 + 207 | 9 | 0 | 1.4 s, 426 MB | 6.9 s, 1,452 MB, 5.73 s |
| Planning Act 2026 | 1,681 | 1,586 + 252 | 9 | 0 | 1.1 s, 376 MB | 5.7 s, 1,301 MB, 4.75 s |
| Companies Act 1993 | 1,187 | 1,627 + 27 | 8 | 0 | 0.7 s, 364 MB | 4.9 s, 1,209 MB, 4.27 s |
| Local Government Act 2002 | 2,363 | 1,312 + 66 | 7 | 0 | 1.2 s, 418 MB | 4.1 s, 1,092 MB, 3.46 s |
| Natural Environment Act 2026 | 858 | 891 + 220 | 5 | 0 | 0.7 s, 350 MB | 3.4 s, 929 MB, 2.83 s |
| Electoral Act 1993 | 943 | 1,080 + 19 | 6 | 0 | 0.6 s, 353 MB | 3.1 s, 901 MB, 2.56 s |
| Employment Relations Act 2000 | 1,013 | 1,006 + 34 | 6 | 1 | 0.7 s, 351 MB | 3.6 s, 1,207 MB, 3.07 s |
| Property Law Act 2007 | 743 | 707 + 79 | 4 | 0 | 0.6 s, 334 MB | 2.4 s, 805 MB, 1.85 s |
| Te Ture Whenua Maori Act 1993 | 696 | 566 + 56 | 4 | 0 | 0.7 s, 333 MB | 1.7 s, 767 MB, 1.38 s |
| Contract and Commercial Law Act 2017 | 811 | 432 + 10 | 3 | 0 | 0.6 s, 335 MB | 1.5 s, 623 MB, 1.07 s |
| Privacy Act 2020 | 418 | 366 + 30 | 3 | 0 | 0.6 s, 319 MB | 1.4 s, 620 MB, 0.909 s |
| Public Finance Act 1989 | 469 | 365 + 12 | 3 | 0 | 0.6 s, 318 MB | 1.4 s, 596 MB, 0.955 s |
| Crimes Act 1961 | 873 | 334 + 8 | 3 | 0 | 0.7 s, 349 MB | 1.3 s, 604 MB, 0.84 s |
| Land Transfer Act 2017 | 573 | 278 + 43 | 3 | 0 | 0.6 s, 319 MB | 1.3 s, 641 MB, 0.793 s |
| Health and Safety at Work Act 2015 | 583 | 297 + 31 | 3 | 0 | 0.6 s, 321 MB | 1.3 s, 641 MB, 0.84 s |
| Te Urewera Act 2014 | 386 | 254 + 24 | 3 | 0 | 0.3 s, 307 MB | 1.1 s, 591 MB, 0.684 s |
| Te Awa Tupua (Whanganui River Claims Settlement) Act 2017 | 340 | 183 + 63 | 2 | 0 | 0.6 s, 305 MB | 1.2 s, 518 MB, 0.568 s |
| Legislation Act 2019 | 366 | 254 + 9 | 3 | 0 | 0.3 s, 311 MB | 1.1 s, 530 MB, 0.602 s |
| Te Ture mō Te Reo Māori 2016 | 385 | 164 + 8 | 2 | 0 | 0.4 s, 305 MB | 0.9 s, 484 MB, 0.421 s |
| Treaty of Waitangi Act 1975 | 76 | 136 + 19 | 2 | 0 | 0.4 s, 288 MB | 0.5 s, 372 MB, 0.167 s |
| Official Information Act 1982 | 101 | 158 + 3 | 2 | 0 | 0.3 s, 290 MB | 0.7 s, 376 MB, 0.181 s |
| Constitution Act 1986 | 72 | 2 + 7 | 2 | 0 | 0.3 s, 288 MB | 0.2 s, 306 MB, 0.024 s |
| New Zealand Bill of Rights Act 1990 | 40 | 2 + 0 | 1 | 0 | 0.2 s, 285 MB | 0.2 s, 295 MB, 0.007 s |

"Target rows" are host structural targets (sections, subsections,
paragraphs, Parts, subparts, schedules, headings, crossheads, forms,
preambles, amendment-schedule groups, definitions, the Act root).
"Kernel claims" are host internal references plus external references
whose target id is in a loaded Act; external references to ids in no
loaded Act (4,323 plus 6 web links) are listed as unverified and are not
Lean claims.

### Full-search cost (absent references)

The census step resolves every claim's hint in Python, as the kernel does.
Over the 25 Acts: 1 hint miss (the Employment Relations Act's Schedule 1AA
clause 2(4) intref to DLM5160239, the corpus's one dangling reference), and
0 present targets whose hint misses their row. So the full search runs once
in the whole corpus.

Kernel time of one lookup, one Lean file per lookup, median of 3 runs
(`results/pilot/lean-build.json`, `search_cost`):

| Lookup | Kernel time |
|---|---:|
| ITA, hint hit on the last row (longest walk: 25 chunks + 242 rows) | 8 ms |
| ITA, full search for an absent PCO-shaped id (6,493 rows) | 2,850 ms |
| ERA, hint hit on the last row | 2 ms |
| ERA, full search for an absent PCO-shaped id (1,013 rows) | 328 ms |
| ERA, the real miss (`sch1AA:2/4` to DLM5160239) | 320 ms |

A full search costs about 0.3 to 0.45 ms per row, against 2 to 8 ms for a
whole hint-hit lookup. An absent id that differs from the row ids in its
first character is about twice as cheap to rule out (1,100 ms on ITA in a
first run of the script, since corrected), so the table uses PCO-shaped
probes. With flat positions and no hints, every reference would cost a
walk over the rows; with hints and no search, absence would be trusted
(AUDIT-1 A7).

### Options compared

| Option | Acts checked (of 25) | Peak memory | Wall time | Source |
|---|---|---|---|---|
| Skeleton encoding, as on this branch up to be2726e: one list literal per list, plain `decide`, the full corpus index in every shard | 0: the 25,952-row corpus index stops with "Stack overflow detected. Aborting." after 175.5 s (parsing alone took 172 s); every shard imports it | 758 MB at the abort | 175.5 s for the index | measured here |
| pilot.patch: 400-item chunks joined by `++`, both options, `decide +kernel`, per-Act local corpus index, flat positions, one shard per Act | 15; 5 stopped by the 6 GB guard (Property Law, Electoral, ERA, Natural Environment, LGA); 5 not attempted (Companies, E&T, Planning, RMA, ITA) | 0.7 to 4.7 GB for the 15 | 1 to 118 s each | `pilot/seqshards.log`, PILOT_NOTES 5.3; not re-run here |
| Canadian-style: chunks of 250 joined by `++`, both options, flat positions, corpus index, one theorem per list | synthetic 2,000 rows / 1,000 refs / 200 ext only | 8.1 to 9.2 GB | 63 to 105 s | REVIEW N27 (synthetic) |
| Two-level positions, one theorem per list | synthetic 20,000 rows / 10,000 refs | 10.8 GB | 214.8 s | REVIEW N27 (synthetic) |
| **This branch (e34f0e0)**: two-level hints with search fallback, per-chunk theorems, per-Act data modules | **25** | **3.6 to 3.9 GB** (ITA); 2.2 GB next | 34 s for ITA; 114 s for all 50 modules | measured here |

Per-Part sharding was not benchmarked: the reference chunks already split
every Act's claims into 250-reference kernel checks, whatever the Part
boundaries, and the largest data module (ITA, 6,493 rows) compiles in
3.4 s and 703 MB. Sharding an Act's rows by Part would only add
cross-shard lookups.

Before-run output (`work2/run3/scripts/old_bench.py`, be2726e exported with
`git archive`, one shard per Act):

```
{"file": "NzLaw/Corpus.lean", "rc": -6, "killed": null, "wall_s": 175.5, "peak_rss_mb": 758, "first_error": ""}
{"file": "Gen/Dlm224791.lean", "rc": 0, "killed": null, "wall_s": 0.4, "peak_rss_mb": 287, "first_error": ""}
{"file": "Gen/Dlm94203.lean", "rc": 0, "killed": null, "wall_s": 0.2, "peak_rss_mb": 289, "first_error": ""}
{"file": "Gen/Dlm327381.lean", "rc": 0, "killed": null, "wall_s": 1.9, "peak_rss_mb": 382, "first_error": ""}
```

The log of the corpus index ends with `parsing took 172s` and
`Stack overflow detected. Aborting.`

### Soundness notes

- **Rows.** Every host target row is in exactly one chunk, and `searchProv`
  flattens all chunks, so `resolveProv_absent` covers the whole Act: no gap
  between chunks.
- **Hints.** A wrong hint costs a search; it never changes an answer. The
  `auditProbe` theorems in `NzLaw/Basic.lean` are the AUDIT-1 A7 regression:
  a false "absent" claim at an out-of-range hint is rejected.
- **References.** Each reference chunk has its own kernel theorem, and the
  whole-list theorem is derived from all of them by rewriting, so every
  listed reference is checked. That every host reference of the Act is
  listed is a generator property, tested in Python
  (`test_chunks_cover_every_item_once_and_hints_point_at_the_row`); it is
  not proved in Lean. If a chunk were left out, Lean would still prove the
  fault lists over the chunks it was given, and only a fault in the missing
  chunk would make the generated statement fail.
- **Cross-Act references.** These are checked against the target Act's own
  rows and status, imported from its data module. There is no second copy
  of any Act's rows. Check modules import data modules only, so citations
  in both directions make no import cycle.
- **Unverified references.** External references to ids that no loaded Act
  carries are not Lean claims. The report lists them as unverified
  ("target id not in loaded corpus").
- **Axioms.** `#print axioms` on every generated fixture theorem gives
  `propext` and `Quot.sound` at most. There is no `sorry`, `native_decide`
  or `decide +native`, which the test suite checks with a regex over all
  Lean files.
- **Builds.** `lake build` builds modules in parallel, so for the whole
  pilot use `sh tools/check-shard.sh Gen/Check/<Act>.lean` one Act at a
  time, or `docs/review/bench_pilot.py`. The numbers above are for one
  process at a time.

### Open questions

- Peak RSS grows with the number of reference chunks in one module (ITA:
  44 chunks, 3.6 to 3.9 GB) even though each kernel check covers 250
  references. Elaboration data kept for the whole file is the likely cause.
  It is not measured; splitting ITA's check module in two would halve it if
  needed.
- Act citations (leg-title) and defined-term links are not Lean claims yet
  (AUDIT-2 item 5).

## AUDIT-3 item 1: references outside labelled provisions (N02, AUDIT-1 A6)

### Result

The parser change from the WIP commit 5f12e50 is kept as it was. A reference
that no labelled provision encloses is now sited at its innermost container
(a table cell, a schedule's empowering provision, a heading, Part-level text,
a form, the preamble), and it is host text unless a non-host block encloses
it. Before, all of these were dropped as non-host. This commit finishes it:

- **Excerpt.** `tests/golden/pco/crimes-act-1961-excerpt.xml` now keeps
  section 4A (`LMS170475`), which Schedule 1AA's empowering provision cites
  ("s 4A"). Section 4A sits directly under `<body>`, and the old pruning
  script only kept cited sections inside Parts. The script is now in the repo
  (`tests/golden/pco/make_excerpt.py`), and it fails if any cited target is
  missing. Against the old excerpt, the only differences are section 4A's
  label and heading and the wording of the header comment. The old scratch
  script reproduced the committed excerpt byte for byte. The parser is
  unchanged.
- **Fixture.** `fixtures/synthetic/normalized/DLM-SYN-HOST.json` is
  regenerated. Its one change is `"status": "live"` on the history-note
  entry of `non_targets`.
- **Counts by kind in every report.** `report.json` has a new
  `reference_counts` block, and `report.md` has a "References read, by kind"
  table. The block gives host and all references per element kind, what each
  kind is, and whether it is checked. Finding counts move whenever the site
  rule moves, so they are always stated next to these counts.
- **Test.** `test_references_outside_labelled_provisions_are_host_at_their_container`
  covers an empowering provision, a head1, a table cell, a pageref and a quoted
  paragraph inside `schedule.misc`.

Tests: 41/41 (40 before, plus the new test). `lake build` is green (11 jobs).

### Host references by kind, 25 pilot Acts

| Element | 58412a1 host | this commit host | change | all (both) |
|---|---:|---:|---:|---:|
| `intref` | 28,622 | 29,645 | +1,023 | 30,096 |
| `extref` | 5,761 | 6,642 | +881 | 23,437 |
| `leg-title` | 2,647 | 2,914 | +267 | 4,396 |
| `pageref` | 0 | 101 | +101 | 101 |
| `term` | 22,915 | 22,915 | 0 | 22,915 |
| `amending-provision` | 0 | 0 | 0 | 30,441 |
| host cross-references (intref + extref + leg-title) | 37,030 | 39,201 | +2,171 | |

No reference lost host status, and no reference changed kind or href (each
reference compared by instrument and place in `refs`). Every one of the
29,645 host intrefs is a Lean claim, and so are 1,452 extrefs (31,097 claims).

### Findings, with the counts they depend on

| List | 58412a1 | this commit | Depends on |
|---|---:|---:|---|
| dangling | 1 | 1 | host intref 29,645 + extref 6,642 |
| repealed provision | 241 | 276 | the same |
| expired provision | 6 | 7 | the same |
| type mismatch | 8 | 8 | host extref 6,642 |
| external unverified | 4,329 (4,323 id + 6 web) | 5,190 (5,161 id + 29 web) | host extref 6,642 |
| duplicate labels | 431 | 431 | provisions, not references |

The 35 new repealed rows sit at 18 `sch#empowering-prov`, 15 `sch#head1`
and 2 `sch#entry` sites. Split by the status of the citing site:

- 20 cite from live text. These are the 15 sections listed in the Part E
  heading of ITA Schedule 1, ITA Schedule 28's empowering provision (RD 66),
  two ITA Schedule 51 and 52 table cells, LGA 2002 Schedule 10 (s 85(2)) and
  Electoral Act 1993 Schedule 1 (s 14).
- 15 cite from the empowering provision of a schedule that is itself
  repealed. For example, Crimes Act Schedule 1 cites s 14(4), and Privacy Act
  2020 Schedules 7 and 9 cite ss 190 and 217. The schedule and the section it
  hangs off were repealed together.

The 1 new expired row is the Official Information Act 1982 Schedule 2
empowering provision ("s 38(5)"). The schedule and Part 6 are both expired.
Of all 276 repealed rows, 261 cite from live sites and 15 from repealed
ones. 6 of the 7 expired rows cite from live sites. Repealed labelled
provisions have empty bodies in the consolidations, so no labelled site is
repealed.

**Split by citing site (AUDIT-A2 addendum 2, the commit after this one).**
Every reference finding row now carries `site_status`, the status of the
text it cites from. The report summary counts each list by it:

| List (25 pilot Acts) | from live text | from repealed text | from expired text |
|---|---:|---:|---:|
| dangling | 1 | 0 | 0 |
| repealed provision | 261 | 15 | 0 |
| expired provision | 6 | 0 | 1 |
| type mismatch | 8 | 0 | 0 |

Non-host references (quoted, amending, history) are never on a finding
list, so there is no non-host column. AUDIT-A2 found Astra's 250 host intref
repealed rows to be a subset of Claude's 272 internal rows, and put every
difference down to source scope (Astra's deleted_site and nonhost sites).
The 15 repealed-site rows here are the part of that difference this split
makes visible. A row-by-row join with Astra's per-reference output has not
been done.

### Hand check: 10 of the 35 new repealed rows, against the raw XML

For each row, the reference was found by its place in document order and its
`href` matched. Its full ancestor chain was read for quote, amend and
deletion markers. The target element was found by `id`, and its own
`deletion-status` was read from the raw text.
(Scratch: `work2/run4/raw_check_batch.py`.)

| # | Act and site | Link → target | Target in the raw XML | Citing site | Verdict |
|---|---|---|---|---|---|
| 1 | ITA 2007 Sch 1, head1 "Part E" | CS 1 → DLM1512902 | `<prov deletion-status="repealed" id="DLM1512902">` CS 1 Withdrawals (subpart CS repealed too) | live | correct |
| 2 | ITA 2007 Sch 1, head1 "Part E" | OE 7 → DLM1519200 | `<prov deletion-status="repealed">` OE 7 BETA payment of income tax | live | correct |
| 3 | ITA 2007 Sch 15, empowering-prov | s DH 5 → LMS675456 | `<prov deletion-status="repealed">` DH 5 Key terms | Sch 15 repealed | correct, inside a repealed schedule |
| 4 | ITA 2007 Sch 28, empowering-prov | RD 66 → DLM1520164 | `<prov deletion-status="repealed">` RD 66 Complying fund rules | live | correct |
| 5 | ITA 2007 Sch 51, table entry | LC 9(2) → DLM1517991 | `<prov deletion-status="repealed">` LC 9 Tax credits for absentees | live | correct |
| 6 | ITA 2007 Sch 52 Part A, table entry (in insertwords) | RD 66(3)–(7), (13) → DLM1520164 | as row 4 | live | correct |
| 7 | LGA 2002 Sch 10, empowering-prov | 85(2) → DLM172332 | `<prov deletion-status="repealed">` 85 Use of special consultative procedure in relation to annual plan | live | correct |
| 8 | Electoral Act 1993 Sch 1, empowering-prov | s 14 → DLM308151 | `<prov deletion-status="repealed">` 14 Proceedings of Electoral Commission | live (its clauses are repealed) | correct |
| 9 | Crimes Act 1961 Sch 1, empowering-prov | s 14(4) → DLM328059 | `<prov deletion-status="repealed">` 14 Form of sentence in capital cases | Sch 1 repealed | correct, inside a repealed schedule |
| 10 | Privacy Act 2020 Sch 7, empowering-prov | s 190 → LMS23664 | `<prov deletion-status="repealed">` 190 Amendments to other enactments related to this subpart | Sch 7 repealed | correct, inside a repealed schedule |

10 of 10 are correct: each reference is in host text and each target is
repealed in the XML. 3 of the 10 cite from inside a repealed schedule. They
are true statements about the markup, but they are artefacts of a repeal
rather than drafting slips, which is why the report should split by the
citing site's status.

### pageref

`pageref` is not a cross-reference, and it is not in the host
cross-reference count. All 101 in the pilot are empty elements
(`<pageref href=... id=.../>`) in the third column of the contents table of
the Contract and Commercial Law Act 2017 Schedule 4 (the Sales Convention).
Each points at an Article heading (`head4`) of the Convention, and all 101
resolve to live host targets in the same Act. They are page-number links in
a table of contents. They stay on the reference list, so the counts show
them, but the report labels them "navigation" and checks nothing about them.

### Mutations

`audit/mutate.py` on the Crimes Act 1961 at this commit: M1 dangling +5,
**M2 dangling +3 (3/3; was 0/3 before N02)**, M3 repealed +10, M4 duplicate
labels +9 (one duplicated number, see item 4), M5 +1, M6 0 (leg-title, item 5).
M2 also gives repealed −1, because one mutated ref (Sch 1 empowering-prov
"s 14(4)") had pointed at a repealed provision.

Commands:

```
python3 tools/ingest.py ~/lean-nz-law-context/pilot/xml -o <work>/norm --classification pco
python3 tools/report.py <work>/norm -o <work>/rep
python3 ~/lean-nz-law-context/audit/mutate.py . ~/lean-nz-law-context/pilot/xml/act_public_1961_43_en_2026-09-23.xml <work>/mut
python3 tests/golden/pco/make_excerpt.py ~/lean-nz-law-context/pilot/xml/act_public_1961_43_en_2026-09-23.xml tests/golden/pco/crimes-act-1961-excerpt.xml
```

## AUDIT-3 items 2 and 3: unverified external references, and shared ids

### What changed

- **Full-corpus id index** (`tools/corpus_index.py`, `nzlaw/corpus.py`).
  Every id of every corpus file is recorded, with its element kind and
  class. The classes are host target, non-host target (quoted or amending
  text), non-target (history note, reference, defined term, table), and
  unparsed (a file the parser refuses, read by a plain scan). So an id
  that some corpus file carries, on any element, is never reported as
  "nowhere" (item 2c). The index also records history links: each history
  note's `amending-provision` href, with the one "(YYYY No N)", "(SR YYYY/N)"
  or "(LI YYYY/N)" identifier the note carries. It is gzip JSON written
  outside the repository. `report.py` and `generate.py` take it with
  `--corpus-index`.
- **Unverified references split by reason** (item 2a). The reasons are:
  the target id is in a corpus instrument that is not loaded (the row
  names it and what the element is there); the id is nowhere in the
  corpus; a web address; or a clash (several host copies). None of them is
  a Lean claim. The summary counts each reason.
- **Naming the instrument for "nowhere" ids from structure only** (item
  2b). There are two sources: a `document` attribute (synthetic fixtures
  only), or a corpus history note that links the id with exactly one
  instrument identifier. The identifier maps to a manifest work id. A row
  with neither stays "unresolved", listed and counted. Citation words are
  not read.
- **Shared-id rule** (item 3, AUDIT-A2 addendum 1). One host copy wins over
  any non-host or non-target copies, loaded or not. Two or more host copies
  are a clash: it is reported, no instrument is picked, and a reference to
  it is not a Lean claim. With no host copy anywhere, the first loaded
  copy decides (a finding), and otherwise the first unloaded copy. A copy
  in a refused file counts as "class unknown", so it is never ignored.
  `shared_ids` rows list every copy and the decision.
- **Direction mismatch** (AUDIT-A2 addendum 3). An intref whose target is a
  host target of another instrument, loaded or not, stays dangling. Its
  reason now reads "direction mismatch: …" and the row names the holder.

### The corpus index

```
python3 tools/corpus_index.py ~/lean-nz-law-context/corpus/xml \
    --manifest ~/lean-nz-law-context/corpus/manifest.jsonl -o <scratch>/corpus-ids.json.gz
{"files": 8890, "parsed": 8889, "refused": 1, "ids": 1471522, "shared_ids": 146, "history_links": 39449}
```

It took 66 s on this Mac and wrote 5.7 MB. The id count matches a plain
iterparse of all 8,890 files (1,471,522 distinct ids, 1,471,668 occurrences,
so 146 ids occur twice and none three times).

### 25 pilot Acts, with the index

Host references (unchanged): intref 29,645, extref 6,642, leg-title 2,914,
pageref 101 (navigation).

| List | Count | Notes |
|---|---:|---|
| dangling | 1 | ERA Sch 1AA cl 2(4) → DLM5160239: now "direction mismatch: intref target is in another corpus instrument (not loaded)", held by DLM5160201 (`act_public_2014_61`) |
| repealed provision | 276 | 261 from live text, 15 from repealed text |
| expired provision | 7 | 6 live, 1 expired |
| type mismatch | 8 | |
| external unverified, of host extref 6,642 | 5,190 | |
| … target id in an unloaded corpus instrument | 4,425 | the holder's element: 4,263 live host targets (3,739 prov, 283 part, 114 schedule, 94 subpart, 31 head1, 2 act), 158 repealed (149 prov, 9 part), 1 expired, 3 non-host copies |
| … target id nowhere in the corpus | 736 | 4 named by history links, 732 unresolved |
| … web address | 29 | |
| … clash | 0 | |
| shared ids touching a loaded Act | 74 | 43 decided by a host copy in a loaded Act (copies in amending Acts lose); 31 with no host copy anywhere (non-target elements in ITA 2007 and the Taxation (Limited Partnerships) Act 2008) |

These match AUDIT-3: 5,161 "not in loaded corpus" = 4,425 in the corpus
+ 736 nowhere. The 159 rows that point at repealed or expired provisions of
unloaded instruments are AUDIT-A2's "Astra resolves … 149 as repealed"
class. They stay unverified here because the instrument is not loaded, and
they become findings on a full-corpus run.

Lean claims are unchanged by the index on the pilot: 29,645 intref and
1,452 extref claims, and identical fault lists with and without it.

### Hand check: the 4 history-link attributions

For each one, every corpus history note that links the id was read, and the
citing words were compared by hand (the tool does not read them):

| Citing site | Link | Named by history links | Citing words (hand check only) | Verdict |
|---|---|---|---|---|
| Companies Act 1993 s 316B | section 2 → DLM328327 | Act 1993 No 126, Companies Act Repeal Act 1993 (repealed); 4 notes, e.g. "by section 2(2) of the Companies Act Repeal Act 1993 (1993 No 126)" | "… Companies Act Repeal Act 1993" | correct |
| Legislation Act 2019 Sch 1 cl 27(1)(a) | section 77(2) → DLM2998633 | Act 2012 No 119, Legislation Act 2012 (repealed); 35 notes | "… Legislation Act 2012" | correct |
| Legislation Act 2019 Sch 1 cl 36(2)(a) | sections 3 → DLM367228 | Act 1995 No 39, Department of Justice (Restructuring) Act 1995 (repealed); 8 notes | "… Department of Justice (Restructuring) Act 1995" | correct |
| Education and Training Act 2020 Sch 1 cl 48(5) | section 78(1) → LMS245981 | Act 2020 No 1, Education (Vocational Education and Training Reform) Amendment Act 2020 (repealed); 19 notes | "… Education (Vocational Education and Training Reform) Amendment Act 2020" | correct |

### What structure cannot do

Structure names the instrument for only 4 of the 736 nowhere rows (460
distinct ids). The rest are plain `<citation><extref>section N</extref> of
the X Act</citation>` markup. The Act's name is plain text, not an element
with an href: only 1 of the 736 has a `leg-title` sibling, and its href is
nowhere too. Neither `<amend>` nor `<amending-leg>` carries an instrument
attribute. Only 66 history-note `amending-provision` elements in the whole
corpus link any of the 460 ids, and they cover 4 distinct ids. Reading the
citation words would name most of the rest, but the rules exclude that, so
they are reported as unresolved: 732 rows, each listed.

### Tests

`tests/test_corpus.py` (6 tests) builds an index from 7 small files: a
principal Act, an amending Act carrying a copy of the principal's section
inside `<amend>`, a citing Act, two Acts sharing a host id, a history note
linking an id no file carries, and a file the parser refuses. They check
the following. The host copy wins, in any sort order, and is a Lean claim.
With the principal not loaded, the amending copy does not make the extref
dangling: it is unverified and names the principal. Without the index, the
quoted copy is all there is, and the row says so. Every unverified reason
is counted, and none is dropped. A refused file's id is never "nowhere".
Two host copies are a clash and not a claim. Tests: 47/47.

## AUDIT-3 item 4: duplicate labels (and AUDIT-A2 addendum 5)

### What changed

- **Key.** A duplicate is the same label twice in one instrument with the
  same context, the same inherited `xml:lang` and the same numbering scope.
  Before, the key had no language, so every section of a bilingual Act
  collided with its parallel text.
- **One finding per duplicated number.** When a duplicated key's scope
  prefix is itself duplicated (same context and language), the row goes
  into the `cascade` list of its top-most duplicated ancestor. A duplicated
  section number is one finding, and its subsections and paragraphs are
  listed under it.
- **Kind.** Each row is `live` (two or more copies live or not yet in
  force: a real duplicate number), `reused-after-repeal` (one live copy,
  the rest repealed or expired: the number was used again),
  `all-repealed` (no live copy) or `parallel-text`. The summary counts each
  kind. `parallel-text` is AUDIT-A2's "untagged parallel" class: a Māori
  and an English text without `xml:lang`, numbered alike. The parser marks
  two label-order shapes, at least 2 labels each, and reads no words. In
  the first, one container's labelled children run S and then S again
  (Ngāti Awa Claims Settlement Act 2005 preamble: recitals 1–53, then 1–53;
  Ngati Porou Claims Settlement Act 2012 s 7). In the second, two containers
  hold sections with the same run of labels (Mokomoko Act 2013: ss 3–7 in
  one Part, ss 3–7 in the next). The second shape counts sections only, so
  a repeated (a), (b) list is never filed as parallel text. These rows stay
  listed.
- **Scope rules in the parser.**
  - `head6` is a heading level like `head1`–`head5`: a structural target and
    a scope step. It occurs 1,461 times in the corpus and not in the pilot.
    It marks, among other things, the "Alternative A" and "Alternative B"
    texts of a treaty article (Civil Aviation Act 2023 Sch 8, Protocol
    Article XI), whose paragraphs are numbered afresh.
  - An id-less heading gets its own scope step. Before, two id-less
    headings of one level could share a step.
  - A preamble, and each of its `preamble-block`s, is a scope step. Its
    recitals are not sections: in 35 corpus files a recital label equals a
    section label, and the Mokomoko Act 2013's recitals (1)–(11) collided
    with ss 1–7. All 8 corpus preambles with two or more labelled blocks
    number each block afresh (parallel English and Māori versions); none
    runs on.
  - The label-paras that follow a `def-para` as its siblings take the
    definition's scope, up to the next `def-para`. ITA 2007 s YA 1 puts the
    (a), (b) of "creditor workout" and of "lines trust" there.
  - A later block that opens with its own lead-in text starts a new list. A
    block with no lead-in continues the list before it, so an (a) repeated
    there is still a duplicate. The pilot containers involved are listed in
    the hand check below.

### 25 pilot Acts

Host references (unchanged by this item): intref 29,645, extref 6,642,
leg-title 2,914 (cross-references 39,201), pageref 101 (navigation), term
22,915. The other finding counts are unchanged: dangling 1, repealed
provision 276, expired 7, type mismatch 8 (all against host intref +
extref), and external unverified 5,190 of host extref 6,642.

| Duplicate labels | Rows |
|---|---:|
| bb6f038 key (context, scope) | 431 |
| + language in the key | 93 |
| + cascades folded | 93 (no duplicated number with duplicated children in the pilot) |
| + sibling list rules (this commit) | **72** |
| … live | 0 |
| … reused after repeal or expiry | 61 |
| … all copies repealed | 11 |
| … parallel text | 0 |

| Act | bb6f038 | + language | this commit |
|---|---:|---:|---:|
| Te Ture mō Te Reo Māori 2016 | 338 | 0 | 0 |
| Employment Relations Act 2000 | 26 | 26 | 26 |
| Local Government Act 2002 | 13 | 13 | 13 |
| Privacy Act 2020 | 11 | 11 | 0 |
| Income Tax Act 2007 | 10 | 10 | 5 |
| Resource Management Act 1991 | 10 | 10 | 8 |
| Electoral Act 1993 | 8 | 8 | 8 |
| Education and Training Act 2020 | 4 | 4 | 4 |
| Property Law Act 2007 | 3 | 3 | 0 |
| Crimes Act 1961 | 3 | 3 | 3 |
| Public Finance Act 1989 | 3 | 3 | 3 |
| Legislation Act 2019 | 1 | 1 | 1 |
| Te Ture Whenua Maori Act 1993 | 1 | 1 | 1 |

All 338 Te Ture mō Te Reo Māori rows were a Māori provision and its English
parallel (`mi-NZ` and `en-NZ`), none a same-language pair.

Outside the pilot, the Civil Aviation Act 2023 had 7 rows at 58412a1 (Sch 8
Protocol Article XI, Alternatives A and B, and their paragraphs). It has 0
with the `head6` rule.

### Whole corpus, before item 7's fail-closed gate

All 8,890 corpus files with this commit's parser (1 refused):
1,134 rows. 412 are live (in 112 files), 459 reused after repeal, 50 all
repealed, and 213 parallel text. (Scratch: `work2/run4/dup_corpus.py`.)

The groups AUDIT-A2 hand-checked:

| Group | AUDIT-A2 | This commit |
|---|---|---|
| Medicines Act 1981 s 5A | true duplicate | live, 1 row |
| Local Electoral Amendment Act 2006 s 1 | true duplicate | live, 1 row |
| Electricity (Safety) Regulations 2010 Sch 8 r 30 | true duplicate | live, 1 row |
| Civil Aviation Act 2023 Sch 8 Art XI | tool error (alternatives) | 0 rows |
| Double Taxation Relief (Czech Republic) Order 2008 | tool error (unlabelled articles) | 0 rows |
| Mokomoko Act 2013 ss 1–7 | untagged parallel text | 7 rows, all `parallel-text` (11 before the preamble rule: its recitals collided with ss 1–7) |
| Rua Kēnana 2019 s 8 | untagged parallel text | `parallel-text`, 1 row |
| Public Bodies Leases Act 1969 Sch 1 cl 17 | undetermined (alternatives) | live, 1 row |

The 412 live rows are not triaged yet. By rough class: 155 in 37 files
have a note-mark label ("*1", "†3": markers on form fields, not list
numbers); 73 in 17 files sit in forms; 87 in 33 files in schedules; 90 in
34 files in the body; 4 in one preamble; and 3 in one table cell. Some of
the body rows come from markup the pilot does not have. For example, the
Overseas Investment Amendment Regulations 2018 explanatory note (`explnote`)
numbers its paragraphs 1–54, and they collide with regulations 1–21.
`explnote` is one of the 54 elements Astra found outside the pilot, and
item 7's fail-closed gate refuses such files instead of guessing.

### Hand check: the 21 "live" rows after the language key, against the raw XML

None of them is a duplicate number. Each comes from one of seven containers
(scratch: `work2/run4/entry_lists.py`, `sibling_runs.py`):

| Act and container | Rows | What the XML holds | Rule |
|---|---:|---|---|
| ITA 2007 s YA 1, the definitions para | 2 | (a), (b) after the def-para "creditor workout", and (a), (b) after "lines trust", all siblings of the def-paras | run-on after a def-para |
| ITA 2007 s YA 1, def-para DLM1522889 ("trustee") | 3 | "trust, in the definitions of … (a)–(c)", then "and trustee has a corresponding meaning and includes— (a)–(c)" | lead-in block |
| RMA 1991 Sch 3B, schedule.misc | 2 | "Policy 3: … (a)–(d)", then "Policy 5: … (a), (b)" | lead-in block |
| Privacy Act 2020 Sch 2, one table cell | 9 | "Information from Ministry of Education: (a)–(o)" (one para block per item), then "Information from Oranga Tamariki—Ministry for Children: (a)–(i)" | lead-in block (the first list's 14 lead-in-less blocks continue it) |
| Privacy Act 2020 Sch 4, one table cell | 2 | "Department of Corrections (access is limited to … (a)–(c)", then "Ministry of Justice (access is limited to— (a), (b)" | lead-in block |
| PLA 2007 Sch 1 form, and Sch 4 head2 DLM3027705 | 3 | the form's "*1" note marker, again in "(Alternative to be used if attorney is a body corporate)"; Sch 4 "This Part applies to … (a), (b)", then "Person A covenants … (a)–(c)" | lead-in block |

Sample of the 72 that remain: Crimes Act s 253 and s 254 (a live
"Designing, writing, or adapting software…" and a repealed "Qualified
exemption…" under each number), Electoral Act ss 55A–55E (live sections and
expired ones with the same numbers), LGA 2002 s 83B (two repealed sections,
"Interpretation" and a COVID-19 consultative-procedure section). Each is a
number really used twice in the consolidation. These are statements about
the markup, and the kind says which are live.

### Mutations

`audit/mutate.py` on the Crimes Act 1961: **M4 (duplicate section 8) +1
finding** (was +9 rows: the section, its subsections and paragraphs), M5
(duplicate paragraph label in one subsection) +1, M1 dangling +5, M2 +3, M3
repealed +10, M6 0 (item 5). The Crimes Act's own 3 rows are all reused
after repeal.

### What the scope rules cannot tell

A block that opens with words is a new list. If a drafter meant one list to
run on through a block with a lead-in and restarted it at (a) by mistake,
this check does not report it. A block with no words before its first item
continues the list, so a restart there is reported.

`parallel-text` is a shape, not a reading. A section block copied in by
mistake would have the same shape. It is listed under its own kind, not
dropped. A parallel text whose two versions differ in their run of labels
(one version has an extra item) does not have the shape, and its rows stay
`live`.

### Tests

`test_duplicate_labels_are_keyed_by_language_and_cascades_are_one_finding`
(parallel Māori and English text, a duplicated section with its cascade, a
number reused after repeal, head6 alternatives),
`test_lists_restart_after_a_definition_and_under_a_new_lead_in` (the two
sibling rules, and an (a) repeated in a lead-in-less block is still found),
`test_preamble_recitals_are_not_sections`,
`test_untagged_parallel_text_is_reported_as_such` (ss 1–2 twice is
parallel text, while one subsection number used twice stays live), and
`test_m4_a_duplicated_section_number_is_one_finding` on the golden excerpt.
Tests: 52/52.

### Re-checked by the next run

This item's code went in with the watchdog's WIP save c88297e, when run 4
hit its usage limit. Run 5 re-ran it before building on it: tests 52/52,
`lake build` green (11 jobs), and the pilot report reproduces every count
above (duplicate labels 72: 61 reused after repeal, 11 all repealed, 0 live,
0 parallel text; dangling 1, repealed 276, expired 7, type mismatch 8,
unverified 5,190 = 4,425 + 736 + 29). The corpus index was rebuilt with this
parser (`head6` is now a target): 8,890 files, 1,471,522 ids, 146 shared,
39,449 history links, as before. `audit/mutate.py` on the Crimes Act: M1 +5,
M2 +3, M3 +10, M4 +1, M5 +1, M6 0.
