# Pilot on real PCO data: Claude's report (brief 2 and AUDIT-2)

Branch `claude/pilot-real-data`, draft PR #2. Everything here is a
structural check of legislative text: it is not legal advice, and the
generated data is not an official version of any legislation.

Inputs: the 25 pilot Acts (PCO XML) in `<pilot>/xml`,
read locally. No network request was made to any legislation.govt.nz host.
Paths in angle brackets (`<pilot>`, `<corpus>`, `<scratch>`, `<local>`) are
local folders outside the repository: the pilot, the PCO's corpus XML and
manifest, scratch output, and other local files.
Raw XML is not committed; `tests/golden/pco/crimes-act-1961-excerpt.xml` is a
pruned excerpt.

Sections are added as pieces land. Each section gives before/after counts,
the commands that were run, their real output, what is verified and what is
not, and open questions.

Counts are over all host sites unless a table says otherwise. The current
pilot counts both ways (all host sites, and live sites only), next to
Astra's, are under "AUDIT-4 item 7" near the end.

**`lake build` does not build the pilot.** Its 11 jobs are the library and
the three synthetic fixtures committed under `Gen/`. The 25 pilot Acts'
Lean modules are generated outside the repository, and
`docs/review/bench_pilot.py` kernel-checks them, one `lean` process per
module. Where this file says "`lake build` green", that is all it means.

**Memory.** Peak RSS figures were measured on this Mac (macOS arm64)
unless marked Linux. The audits measured some of the same modules on a
Linux x86 box. The Linux figures are given beside the Mac ones, and a Linux
figure that is scaled from a Mac one is marked as an estimate.

## Item 2 (AUDIT-2 item 2): Lean scaling

### Result

All 25 pilot Acts now kernel-check, one Lean process per module, under a
6 GB guard. The largest is the Income Tax Act 2007: its check module takes
34 s and 3.6 to 3.9 GB peak RSS on this Mac (two runs). On the AUDIT-3
Linux box the same module (at 58412a1) took 5,281 MB. Every other Act stays
under 2.3 GB on this Mac. Before this change, no real Act could be checked on this branch,
and the pilot's own encoding checked 15 of 25.

| Measure | Before (be2726e) | After (e34f0e0) |
|---|---|---|
| Acts kernel-checked | 0 of 25 (the corpus index aborts, see below) | 25 of 25 |
| Largest peak RSS, one process | n/a | 3,595 MB on this Mac (ITA check module; 3,864 MB in a second run); Linux x86 (AUDIT-3, 58412a1): 5,281 MB |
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
python3 docs/review/bench_pilot.py <pilot>/xml <scratch>/run3/bench2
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

The memory column is this Mac. On the AUDIT-3 Linux box the ITA check
module took 5,281 MB (at 58412a1) and the RMA's 2,433 MB.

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
| **This branch (e34f0e0)**: two-level hints with search fallback, per-chunk theorems, per-Act data modules | **25** | **3.6 to 3.9 GB** (ITA, this Mac; 5.3 GB on the AUDIT-3 Linux box); 2.2 GB next | 34 s for ITA; 114 s for all 50 modules | measured here |

Per-Part sharding was not benchmarked: the reference chunks already split
every Act's claims into 250-reference kernel checks, whatever the Part
boundaries, and the largest data module (ITA, 6,493 rows) compiles in
3.4 s and 703 MB. Sharding an Act's rows by Part would only add
cross-shard lookups.

Before-run output (`docs/review/old_bench.py`, committed from scratch in
queue 05; be2726e exported with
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
- **Builds.** `lake build` builds only what is committed under `Gen/` (the
  synthetic fixtures), in parallel. The pilot is generated outside the
  repository: use `sh tools/check-shard.sh Gen/Check/<Act>.lean` one Act
  at a time, or `docs/review/bench_pilot.py`. The numbers above are for one
  process at a time.

### Open questions

- Peak RSS grows with the number of reference chunks in one module (ITA:
  44 chunks, 3.6 to 3.9 GB on this Mac, 5.3 GB on Linux) even though each kernel check covers 250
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

Tests: 41/41 (40 before, plus the new test). `lake build` is green (11
jobs: the library and the synthetic fixtures, not the pilot).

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
(`docs/review/raw_check_batch.py` and `raw_check.py`, committed from
scratch in queue 05.)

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
python3 tools/ingest.py <pilot>/xml -o <work>/norm --classification pco
python3 tools/report.py <work>/norm -o <work>/rep
python3 <local>/audit/mutate.py . <pilot>/xml/act_public_1961_43_en_2026-09-23.xml <work>/mut
python3 tests/golden/pco/make_excerpt.py <pilot>/xml/act_public_1961_43_en_2026-09-23.xml tests/golden/pco/crimes-act-1961-excerpt.xml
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
python3 tools/corpus_index.py <corpus>/xml \
    --manifest <corpus>/manifest.jsonl -o <scratch>/corpus-ids.json.gz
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
| shared ids touching a loaded Act | 74 | 43 decided by a host copy in a loaded Act (copies in amending Acts lose); 31 with no host copy anywhere: 30 in the Income Tax Act 2007 and Taxation (Limited Partnerships) Act 2008 pair (15 defined terms, 11 `ird.aids`, 2 cross-headings, 2 equations; non-target in ITA, unparsed in the refused 2008 file), and DLM5977537, a table that the Health and Safety at Work Act 2015 and the Fire and Emergency New Zealand Act 2017 both carry (corrected under AUDIT-4 item 5: this row first gave all 31 to the tax pair) |

These match AUDIT-3: 5,161 "not in loaded corpus" = 4,425 in the corpus
+ 736 nowhere. The 159 rows that point at repealed or expired provisions of
unloaded instruments are AUDIT-A2's "Astra resolves … 149 as repealed"
class. They stay unverified here because the instrument is not loaded, and
they become findings on a full-corpus run.

The 31 shared ids with no host copy, with the class and kind of every
copy, are listed by `docs/review/nohost_shared.py <report.json> <corpus
index>`. Two pilot reports are compared list by list with
`docs/review/diff_reports.py`; the "only … changed" statements about the
pilot report under AUDIT-4 rest on it.

With and without the index, on the pilot: 29,645 intref and 1,452
extref claims either way. Kernel claims and finding membership are
unchanged; row metadata changed (the ERA dangling row's direction-mismatch
reason and holder, and the unverified rows' reasons). (Wording corrected
under AUDIT-4 item 5; it first said "identical fault lists", which holds
for the claims and the rows on each list, not for every row's fields.)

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
repealed, and 213 parallel text. (Scratch: `work2/run4/dup_corpus.py`, now
`docs/review/dup_corpus.py`.) These counts are re-stated under AUDIT-4
item 1 below: note marks and unlabelled wrappers are no longer live, and
228 rows are.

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
| Public Bodies Leases Act 1969 Sch 1 cl 17 | undetermined (alternatives) | live, 1 row (`alternatives` after the cross-review fix, last section) |

This item did not triage the 412 live rows. Astra's review of this commit
did (codex/astra-tooling `docs/astra/REVIEW-CLAUDE-fcf050a.md`,
"Classification of live rows"; `results/astra/review-claude-fcf050a.json`,
`duplicates.causes`), and this report uses its classes. The classes are
of the live rows at c88297e. Queue 06 item 4 (below) maps those rows to
the later kinds. Each row gets the first class that matches, in this
order:

| Class (live rows at c88297e) | Rows at c88297e | Files at c88297e |
|---|---:|---:|
| note-mark: the label begins with an asterisk or dagger, or is a checkbox, bullet or dash used alone | 148 | 33 |
| form: any member is in a form | 74 | 18 |
| explanatory note: any member is in an `explnote` | 44 | 5 |
| schedule: any member is in a schedule | 95 | 36 |
| body: every member is in the body | 44 | 28 |
| other | 7 | 2 |
| **total, at c88297e** | **412** | |

AUDIT-4 item 1 below puts the same note-mark predicate in the code. A
class says where a pattern is. It does not decide whether a number is
wrong.

An earlier version of this paragraph gave a rough split of its own, with
155 note-mark rows in 37 files. That figure is withdrawn. It came from a
scratch script that was not committed, whose rule counted a label as a
note mark if it had any character other than an ASCII letter, digit, dot
or space. On the same 412 rows, that rule finds Astra's 148 and 7 more
that are numbers, not marks. Five are quoted (“(a) once, and “1 to “4 in
one schedule) and two are bracketed ((ii) and i)). 148 + 7 = 155. The
rule is now in `docs/review/note_mark_155.py`, so this can be checked:

```
python3 docs/review/dup_corpus.py <corpus>/xml <scratch>/dup-c88297e.json --commit c88297e
python3 docs/review/note_mark_155.py <scratch>/dup-c88297e.json
```

The first command runs this item's code (c88297e) over the corpus: 1,134
rows, 412 live in 112 files, as above. The second gives the whole
withdrawn split back (155 in 37 files with a "note-mark label", 90 in 34
in the body, 87 in 33 in schedules, 73 in 17 in forms, 4 in one preamble
and 3 in one table cell). Then it compares the two rules on the live rows
at c88297e: 148 rows in 33 files under Astra's, none that the rough rule
misses, and the 7 above.

Some rows come from markup the pilot does not have. For example, the
Overseas Investment Amendment Regulations 2018 explanatory note (`explnote`)
numbers its paragraphs 1–54, and they collide with regulations 1–21.
`explnote` is one of the 54 elements Astra found outside the pilot, and
item 7's fail-closed gate refuses such files instead of guessing.

### Hand check: the 21 "live" rows after the language key, against the raw XML

None of them is a duplicate number. Each comes from one of seven containers
(`docs/review/entry_lists.py`, `sibling_runs.py`, committed from scratch
in queue 05):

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

This item's code went in with the automatic work-in-progress save c88297e, when run 4
hit its usage limit. Run 5 re-ran it before building on it: tests 52/52,
`lake build` green (11 jobs, the fixtures only), and the pilot report reproduces every count
above (duplicate labels 72: 61 reused after repeal, 11 all repealed, 0 live,
0 parallel text; dangling 1, repealed 276, expired 7, type mismatch 8,
unverified 5,190 = 4,425 + 736 + 29). The corpus index was rebuilt with this
parser (`head6` is now a target): 8,890 files, 1,471,522 ids, 146 shared,
39,449 history links, as before. `audit/mutate.py` on the Crimes Act: M1 +5,
M2 +3, M3 +10, M4 +1, M5 +1, M6 0.

## AUDIT-3 item 5: Act citations (M6), defined-term links (M12), amendment links (M13)

### What changed

- **Act citations (`leg-title`) resolve like `extref`.** The href of an Act
  citation is the cited instrument's root id. Every root id is already a
  host target of its instrument (kind `act`), so the citation goes through
  the same id lookup as an `extref`. With the instrument loaded, it is a
  Lean `ExtRef` claim: the kernel checks the instrument's status (a
  citation of a repealed Act lands in `ext_repealed_instr`) and that the
  root id is one of its rows. Otherwise it is unverified with the same four
  reasons as an `extref`. An Act citation whose href is a loaded
  instrument's element other than its root is a type mismatch ("act
  citation points at a prov element, not an instrument"). An instrument
  citing itself ("This Act is the Companies Act 1993") is not. Rows carry
  `scope` `act-citation`, and the summary counts every list by reference
  kind (`by_reference_kind`).
- **Defined-term links (`term`)** are checked against the citing
  instrument's own elements. A live host `def-term` or `def-para` passes.
  The report lists the rest in `defined_term_faults`: absent (no element
  carries the id), a definition in another instrument (direction
  mismatch), an element that is not a definition, a definition in non-host
  text, and a repealed or expired definition. This is report only:
  `def-term` ids are not reference targets, so the Lean rows do not hold
  them.
- **Amendment links.** Each history note's `amending-provision` link is
  resolved by id (loaded instruments and, with `--corpus-index`, every
  corpus file). The parser now records the note's instrument identifiers
  on the link (`note_identifiers`: "(2019 No 4)", "(SR 2019/7)", "(LI
  2021/247)"; the note's structure, not citation words; `amending-leg`
  titles were not matched then, and queue 09 item 6 restored them as their
  own category). `amendment_faults` lists two kinds of fault:
  the note names one instrument, that instrument is loaded or in the
  corpus, and no element carries the id (dangling); or the id's one host
  copy is in a different instrument from the one the note names. Every
  other link is counted by outcome in `amendment_chains`, which is no
  longer a stub. Dates and repeal histories are still not checked.
- **A malformed href needs the corpus index.** An external reference or Act
  citation whose id is in no loaded instrument and is not DLM/LMS-shaped
  was "dangling, malformed-href" even without a corpus index. That was
  wrong once: 12 of the corpus's 1,471,522 ids are not DLM/LMS-shaped, and
  one of them is a root. The Criminal Proceeds (Recovery) Act 2009's root
  id is `BILL-SCDRAFT-7242`, and the Crimes Act s 244(b) and Companies Act
  s 366(1B)(c) cite it correctly. Without an index such a row is now
  unverified, with `id_shape` `other`. With the index, an id nowhere in the
  corpus and not DLM/LMS-shaped is still dangling. Intrefs are unchanged:
  they are always checked against their own instrument.

### 25 pilot Acts

Host references (unchanged): intref 29,645, extref 6,642, leg-title 2,914
(cross-references 39,201), pageref 101 (navigation), term 22,915. History
links read: 30,371 `amending-provision` links in history notes. Command as
before, with `--corpus-index` (rebuilt for this parser).

| List | Before | After | By kind, after |
|---|---:|---:|---|
| dangling | 1 | 1 | internal 1 |
| repealed provision | 276 | 276 | internal 272, external 4 |
| expired provision | 7 | 7 | internal 7 |
| repealed instrument | 0 | 0 | (no pilot Act cites a repealed loaded Act) |
| type mismatch | 8 | 8 | external 8; act-citation 0 |
| external unverified | 5,190 | **7,471** | external 5,190, act-citation 2,281 |
| … in an unloaded corpus instrument | 4,425 | 6,439 | + 2,014 Act citations (1,923 Act roots, 90 regulation roots, 1 not-in-force Act) |
| … nowhere in the corpus | 736 | 1,003 | + 267 Act citations |
| defined-term faults (new) | n/a | **63** | absent 27, repealed definition 34, non-host definition 1, direction mismatch 1 |
| amendment faults (new) | n/a | **8** | 8 identifier mismatches, 0 dangling |
| duplicate labels | 72 | 72 | |

Act citations: 633 point at a loaded Act's root (630 another pilot Act, 3
the citing Act itself) and are Lean claims, all live. None points at a
non-root element.

Lean claims: 29,645 internal (unchanged) and 2,085 external, up from 1,452
by the 633 Act citations. 1 hint miss (the ERA ref, as before); every
present target's hint lands on its row. `docs/review/bench_pilot.py`: all 50
modules (25 data, 25 check) build with rc 0, one `lean` process at a time,
under the 6 GB guard. The largest is the ITA check module, at 52.2 s and
3,770 MB peak RSS on this Mac; the rest are at or under 2,166 MB (RMA).
On Linux, AUDIT-5 measured the same module (at 1edf99b) at 5,484 and
5,785 MB (`/usr/bin/time -v`) and 5,545 MB (`bench_pilot.py`), which it
puts at 89 to 96% of the guard (89 to 94% of 6,144 MB). AUDIT-6 measured
it again on Linux at 1edf99b: 6,116,368,384 bytes (5,833 MiB,
`/usr/bin/time -v`), 95% of the guard.
Item 6 below has the table.

Amendment links, by outcome: 882 resolved in a loaded Act, 29,108 in a
corpus instrument that is not loaded, 372 nowhere with the note naming an
instrument outside the corpus, 1 nowhere with no single identifier, 8
faults.

### Hand check against the XML

**All 8 amendment faults** are notes whose identifier contradicts their
link, and each is a statement about the published note (structural, not
legal advice):

| Act, provision | Note (abridged) | Link's target | Verdict |
|---|---|---|---|
| ITA 2007 s IQ 3 | "… by section 126 of the Taxation (Consequential Rate Alignment and Remedial Matters) Act 2009 (2009 No 34)" | DLM2226641, a section of act_public_2009_63 | 73 notes in the ITA link DLM2226641. The 72 others all say "(2009 No 63)". This one's identifier is wrong. (Corrected in queue 05: this said "70 other notes".) |
| LGA 2002 subpart 1A, ss 161A, 161B, 161C (4 notes) | "… by section 14 of the Legislation (Repeals and Amendments) Act 2019 (LI 2021/247)" | LMS265638, a section of act_public_2019_59 | The identifier is a legislative instrument's, while the Act cited is 2019 No 59. The note and its link disagree. Whether "(LI 2021/247)" was meant as the commencement order is undetermined. |
| ETA 2020 s 540 (3 notes) | "… by section 31(3) of the Education and Training Amendment Act 2023 (2020 No 45)" | LMS823959, a section of act_public_2023_45 | The Act named is 2023 No 45. "(2020 No 45)" is wrong. |

**Defined-term faults**, checked in the ITA XML
(`docs/review/check_terms.py <ITA xml> <report.json> <corpus index>`):
- The 27 absent links are four terms, not one. This section first said
  they were all "unit trust"; AUDIT-5 found the error, and the script
  confirms its split:

  | Links | Term | Target id | Live definitions of the same words (def-term ids) |
  |---:|---|---|---|
  | 19 | "unit trust" (ss CD 9, CD 10, CD 16, CD 22, CD 30, CQ 5 and others) | DLM1522892 | LMS448031, DLM1522918, DLM4332278 |
  | 4 | "out-of-town secondment" (ss CW 16B, CW 16C, CW 16E, CZ 30) | DLM6442269 | DLM6439783, DLM7212512 |
  | 3 | "IFRS 4" (ss CR 4 and ED 3 → DLM2534317; s DW 4 → DLM2534316) | DLM2534317 (2), DLM2534316 (1) | LMS222703 |
  | 1 | "non-resident owning body" (s FE 1) | DLM6442266 | DLM7219660, DLM7209212 |

  No corpus file carries any of the five target ids. Each set of words has
  a live definition in the Act under another id, so each link points at a
  definition id that is no longer there.
- 4 of the 34 repealed-definition links: ss CW 3C ("bright-line acquisition
  date"), CW 13 ("Venture Investment Fund"), CX 48C ("government screen
  production payment") and DB 30 ("specified mineral"). Each is live text
  linking a `def-term` inside a repealed `def-para`, and no other `def-term`
  with those words exists in the Act. Whether the live text still needs the
  definition is a legal question and undetermined here.

### Mutations

- `audit/mutate.py` on the Crimes Act (no corpus index): M1 +5, M2 +3,
  M3 +10, M4 +1 and M5 +1 are unchanged. M6 (leg-title → `AUDITFAKEACT`)
  gives dangling +0 and external unverified +1 ("nowhere", `id_shape`
  `other`). The script counts only dangling, repealed and duplicate rows,
  so its table shows M6 as 0. The audit's expectation was "some fault +1
  (unverified at least)". The same mutant reported **with** the corpus
  index gives dangling +1, "malformed-href", scope `act-citation`. Its
  baseline has 0 dangling rows either way. Between the two malformed-href
  rules, one intermediate run flagged the correct `BILL-SCDRAFT-7242`
  citation as dangling; that run is why the rule changed.
- Astra's `tools/mutation/run.py` (at 9a9b678) against this tree: **13 of
  14 caught**. M6 is external_unverified +1 (no corpus index, PCO-shaped
  fresh id), M12 is defined_term_faults +1, and M1–M5, M7–M11 and M14 are
  as before. M13 is missed: its history note has no "(YYYY No N)"
  identifier, so the amending instrument is unnamed, and an id in no loaded
  instrument cannot be told apart from a link into an amending Act outside
  the corpus. It is counted as "nowhere; the note names no single
  instrument", not a fault.
- M13 on real data (`docs/review/m13_real.py`, with the corpus
  index; re-run at 3a6ed75 with the same result): the Crimes Act s 1(3) note "… by section 13 of the Crimes
  Amendment Act 2019 (2019 No 4)" was re-pointed from LMS22756 to a fresh
  id. Result: amendment faults 0 → 1, "dangling: the instrument the note
  names is in the corpus and carries no element with this id".

### Tests

`tests/test_links.py` (5 tests): Act citations as Lean claims (the citing
Act's own root included); a repealed loaded Act in `ext_repealed_instr`;
an Act citation of a provision is a type mismatch; nowhere is unverified;
with a corpus index, a malformed href is dangling while a
`BILL-SCDRAFT-7242`-style root is found. Defined-term links: live via
def-term and via def-para; repealed; absent; not a definition; another
instrument's. Amendment links: resolved, dangling with the named Act
loaded, identifier mismatch, named outside the corpus, unnamed; and with
the named Act not loaded nothing is a fault. Tests: 57/57.

## AUDIT-3 item 6: Lean memory headroom (recorded, not split)

(Split since: see "AUDIT-4 item 3" below. The ITA's largest module now
peaks at 1,698 MB on this Mac, and at 1,826 MB on Linux, measured by the
auditor (AUDIT-6).)

Re-measured at 1177a5c, after items 1, 2 and 5, with the same script and
the same 6 GB guard, one `lean` process per module. Raw results:
`results/pilot/lean-build-1177a5c.json`. The e34f0e0 file is kept for
comparison.

| Measure | e34f0e0 (this Mac) | 1177a5c (this Mac) | AUDIT-3 (Linux x86, 8 CPUs) |
|---|---:|---:|---:|
| Acts kernel-checked | 25 / 25 | 25 / 25 | 25 / 25 |
| Internal claims | 28,622 | 29,645 | 29,645 (at 5f12e50) |
| External claims | 1,432 | 2,085 (+633 Act citations) | 1,452 |
| ITA check module, peak RSS | 3,595 MB (3,864 MB second run) | 3,770 MB | 5,281 MB (58412a1), 5,636 MB (5f12e50); AUDIT-5 at 1edf99b (the same module as 1177a5c): 5,484 and 5,785 MB (`/usr/bin/time -v`), 5,545 MB (bench); AUDIT-6 at 1edf99b: 5,833 MiB (`/usr/bin/time -v`) |
| ITA check module, wall | 34.0 s | 52.2 s | 97.7 s, 99.0 s |
| Largest other check module | 2,221 MB (RMA) | 2,166 MB (RMA) | 2,433 MB (RMA) |
| All check modules, sequential wall | 95.3 s | 164.7 s | 265 s |

The machine is shared, so wall times vary between runs. Peak RSS is more
stable.

**Platform difference.** The same module needs about 1.4 to 1.5 times the
memory on the audit's Linux x86 box (5,281 / 3,595 = 1.47). On this
macOS arm64 machine, ITA uses 61% of the guard (3,770 of 6,144 MB). Scaled
by that ratio, it would be about 5.5 to 5.7 GB on the Linux box, 90 to 93%
of the guard. That was an estimate: this run had no Linux machine. AUDIT-5
later measured it there at 1edf99b, whose ITA module is the same as
1177a5c's: 5,484 and 5,785 MB (`/usr/bin/time -v`) and 5,545 MB (bench),
ratios 1.45 to 1.53 against this Mac's 3,770 MB. AUDIT-6 measured it there
again: 6,116,368,384 bytes, 5,833 MiB (`/usr/bin/time -v`), 95% of the
guard and 1.55 times this Mac's figure. So the unsplit module varies by
about 6% between Linux runs. Item 5 added 43 external claims to ITA (125 to 168), a 0.4%
increase in its claims.

**Not split.** Splitting ITA's check module into several modules (groups
of reference chunks, each in its own process, with a final module that
imports them and derives the whole-instrument theorems by rewriting) is
the fix if Linux runs must stay under 6 GB. It was not done in this run.
AUDIT-3 item 6 allows either a split or recording the difference, and
this run spent its budget on item 7 and the Astra cross-review. Whether
memory falls in proportion to the chunks per module is undetermined: it
was not measured. Every other Act stays at or under 2.2 GB on this Mac
(2.4 GB on Linux).

## AUDIT-3 item 7: the full corpus, fail-closed (and AUDIT-A2 addendum 4)

### What changed

- **Vocabulary gate.** `parse_xml.check_vocabulary` refuses a document
  with any element or attribute name outside the vocabulary, before
  reading it. The vocabulary is every name in the 25 pilot Acts, the
  synthetic fixtures and the golden excerpt (130 elements, 52 attributes),
  plus the names the parser handles by rule: `head6`, `footnote` and
  `deletewords`, and the attributes `in.amend`, `sr.no` and `bill.no`. That
  is 133 elements and 55 attributes. The refusal names every unknown name,
  with its count and the nearest id. The value checks (`deletion-status`,
  `quote`, `in.amend`) and the link check (an `href` on an element the
  parser does not read) still refuse as before. They now also record the
  element, the attribute and value, and the id.
- **Ingest keeps going.** `tools/ingest.py` records every refusal and
  carries on to the next file. It writes the refusals to
  `<out>.refusals.json` (file, reason, element and attribute names, id,
  message), with a summary, prints the counts, and exits 2 if any file was
  refused. `--recursive` reads subdirectories: the corpus has one
  subdirectory per kind. A file that is not well-formed, and a second file
  with the same root id, are also refusals.
- **The corpus id index** (`tools/corpus_index.py`) still indexes every id
  of every file.
  - A file refused for unseen names: the index still classifies the ids
    outside the unseen markup with the checked rules. How the parser
    reads an element depends only on the element and its ancestors. Ids in
    or under the unseen markup get the class `unparsed`
    (`parse_xml.unvetted_ids`).
  - The root's own name and attributes do not count. They say what the
    instrument is (a `regulation`, its gazette dates), not which text is
    the host's.
  - A file refused for any other reason gets a plain scan, and all its ids
    are `unparsed`.
- **Findings that rest on an unparsed copy say so.**
  - An intref whose target is only in another instrument's unparsed markup
    is dangling. Its reason says the target is "in markup the parser
    refuses".
  - An amendment link can have its id's only copy in another instrument's
    unparsed markup while its note names a different instrument. Such a
    link is listed as *undetermined*. It is not a fault.

### Full corpus

`python3 tools/ingest.py <corpus>/xml --recursive
--classification pco -o <scratch>/corpus-norm --quiet` exits 2.

| Files | Count |
|---|---:|
| Read | 8,890 |
| Normalized | 1,281 (all public Acts) |
| Refused | 7,609 |
| … for unseen markup (an element or attribute name) | 7,609 |
| … for an unseen value, a link on an unread element, not well-formed, or an id collision | 0 |

**Refused files.**

- 1,711 of the 2,992 Acts are refused.
- All 5,898 PCO secondary instruments are refused. Their root element,
  `regulation`, is not in the pilot.
- Every refusal comes from the vocabulary check, which runs first. A file
  can also hold an unseen value or link, which its refusal does not show.
  The corpus index found one such file: secondary-legislation_pco-drafted_2016_225
  has a `quote.in` with an `href`. It is the file Astra lists under
  `quote_in_href`.

The list of every refusal, grouped into 384 distinct sets of unknown
names, with each file and its nearest id, is
`results/corpus/refusals.json`. It holds names and file names only, no
XML.

| Element | Files | Attribute | Files |
|---|---:|---|---:|
| `regulation` | 5,898 | `gazette-only`, `imperial`, `sr.type` | 5,898 |
| `promulgation` | 5,884 | `date.gazetted` | 5,896 |
| `gazette-date` | 5,883 | `date.signed` | 5,422 |
| `pursuant` | 5,882 | `rule-after`, `rule-before` | 4,709 |
| `issue-authority` | 5,877 | `auto.number` | 4,389 |
| `explnote` | 4,709 | `series` | 4,010 |
| `gg` | 4,369 | 17 `atidlm:` attributes | 2,025 to 2,032 |
| `made`, `made.at`, `made.present` | 4,289 to 4,330 | `prospective.consolidation` | 1,637 |
| `atidlm:link`, `atidlm:linkcontent`, `atidlm:metadata`, `atidlm:resourcepair` | 2,025 | `hard.copy.reprint`, `sonz`, `description` | 683 to 684 |
| `explnote.subhead2` | 1,984 | `instructing.office`, `date.instructed` | 554, 447 |

139 files are refused for one name only: `title.former` 67,
`preamble.headlev2` 18, `conv.front` 13, `sig.officer` 9, `auto.number` 8,
`authorisation` 7, `subscript` 6, and 11 for six other names.

### Against Astra's markup.json (AUDIT-A2 addendum 4)

| | Astra | Refused here |
|---|---:|---|
| New elements | 54 | 52: Astra's list without `footnote` and `head6`. The parser has rules for both: footnotes are non-host text, and `head6` is a heading level. |
| New attributes | 51 | 44: Astra's list without seven names, in three groups. `in.amend` is read on every element. `sr.no`, `stage` and `terminated` are read on the root, and the fixtures use them. `xmlns:atict`, `xmlns:atidlm` and `xmlns:dctm` are namespace declarations, which ElementTree does not report as attributes; the `atidlm:` and `atict:` names they declare are refused. |
| Names refused here that Astra does not list | — | 0 |
| New element/attribute pairs | 280 | 122 have a refused element and 56 a refused attribute. The other 102 pair two known names: `deletion-status` on `para`, `quote` on `subpart`, `id` on `head6`, `xml:lang` on `preamble`. The gate goes by name. The parser reads six attributes (`id`, `href`, `deletion-status`, `quote`, `in.amend`, `xml:lang`) the same way on every element, and reads none of the others (table layout, `toc`, `prov-type`). 50 of these pairs occur in 163 of the 1,281 normalized files. |
| New values | 63 attributes | The normalized files have two new values of attributes the parser reads. `deletion-status="spent"` occurs in 3 Acts and is read as expired; for example act_public_2010_37 s 15, whose note says "spent, on 1 November 2010". `act.type="private"` occurs in 1 Act and is not read. The other new values are layout (`cols`, `morerows`, `year.imprint`). |

### The corpus index

| | Before item 7 | Item 7 |
|---|---:|---:|
| Files | 8,890 | 8,890 |
| Parsed (ingest normalizes them) | 8,889 | 1,281 |
| Refused, classified outside the unseen markup | — | 7,608 |
| Refused, plain scan | 1 | 1 (the `quote.in` file) |
| Distinct ids | 1,471,522 | 1,471,522 |
| Id copies with class `unparsed` | that file's | 242,949 |
| Shared ids, history links | 146, 39,449 | 146, 39,449 |

The unparsed copies, counted under the outermost unknown name:

| Source of unparsed ids | Ids | Files |
|---|---:|---:|
| Regulations' instrument attributes, repeated below the root (`gazette-only`, `imperial`, `sr.type`, the gazette dates, `series`) | about 212,000 | 5,457 |
| `prospective.consolidation` | 23,717 | 1,161 |
| `explnote` | 17,837 | 4,709 |
| Drafting-office attributes on Parts of Acts: `date.instructed`, `instructing.office` | 16,007 | 153 |
| Drafting-office attributes on Parts of Acts: `hard.copy.reprint`, `description`, `sonz` | 9,388 | 529 |
| End matter: `pursuant` | 7,797 | 2,562 |
| End matter: `promulgation` | 2,570 | 2,564 |

### 25 pilot Acts

Ingest read 25 files, normalized 25 and refused none. The normalized JSON
is byte-identical to item 5's. The report with the item 7 index differs
from item 5's only where a holder copy is now unparsed:

- **Amendment faults: 8 become 7.** The ITA s IQ 3 link to DLM2226641
  (note: "(2009 No 34)") is now *undetermined*.
  - The id's only copy is s 126 of act_public_2009_63, inside a Part that
    carries `date.instructed` and `instructing.office`.
  - Item 5's hand check found a real mismatch: the 72 sibling notes say
    2009 No 63 (73 notes link the id; this said 70 before queue 05).
  - The fail-closed index cannot say whether that copy is the 2009 No 63
    Act's own provision, so the link is listed in the report, not counted.
- **Dangling: 1, the same row.** It is ERA Sch 1AA cl 2(4) →
  DLM5160239. Its reason now says the target is in markup the parser
  refuses, because the same Part attributes are on act_public_2014_61.
- **Unverified: 7,471, the same rows.** 74 rows now have holder class
  `unparsed` (85 in all).
- **Shared ids: 74.** 30 decisions change, from "first loaded copy" (a
  non-host copy in a loaded Act) to "unparsed copy, not loaded". No
  reference points at those ids.
- **Lean claims are the same set under both indexes:** 29,645 internal
  references, and 2,045 distinct external claims
  (`docs/review/claims_compare.py`; re-run in queue 05 with the same
  result).

### Mutations

- `audit/mutate.py` on the Crimes Act gives M1 +5, M2 +3 (repealed −1),
  M3 +10, M4 +1 and M5 +1. M6 gives 0 dangling without an index; the
  citation is unverified.
- Astra's `tools/mutation/run.py` catches 13 of 14, the same as at item 5.
  M13 is missed because its note has no identifier.
- Every mutated file passes the gate.

### Not done

- **The vocabulary is not extended.** A full-corpus Lean run would cover
  only the 1,281 normalized Acts. To extend the vocabulary, decide name by
  name what an element is (host text or not, a target or not) and what an
  attribute means. The tables above give the order:
  1. the regulations' front and end matter (`regulation`, `promulgation`,
     `gazette-date`, `pursuant`, `issue-authority`, `made*`, `gg`);
  2. `explnote` (non-host text: "not part of the regulations");
  3. the instrument attributes repeated below the root;
  4. the Arbortext link metadata (`atidlm:`, 2,025 files).
- The 1,281 normalized Acts were not built in Lean in this run.

### Tests

`tests/test_ingest_gate.py` has 5 tests:

- A refusal names every unknown element and attribute.
- The vocabulary holds the names handled by rule.
- The CLI reads 5 files (good, unseen markup, unseen value, broken, id
  collision), writes 1, lists 4 refusals and exits 2.
- `unvetted_ids` returns only ids in or under unseen markup.
- The corpus index classifies a refused file outside its unseen markup,
  and a dangling reason says when the other copy is unparsed.

Tests: 62/62.

## Cross-review fix: a clause given twice with "or" between (Astra 9a9b678)

The cross-review of Astra's tooling (`docs/review/ASTRA-9a9b678.md`)
hand-checked 10 of Astra's duplicate-label groups. One of them showed a
false positive in Claude's check: Public Bodies Leases Act 1969 Sch 1 cl 17.
The form of lease gives clause 17 in two versions, one for each kind of
lease, with a line that reads only "or" between them:

```xml
<prov id="DLM4340917" toc="no"><label denominator="yes">17</label>…</prov>
<para><text><emphasis style="italic"><emphasis style="bold">or</emphasis></emphasis></text></para>
<prov id="DLM4340918" toc="no"><label denominator="yes">17</label>…</prov>
```

Astra's tool calls the group `alternatives`. AUDIT-A2 left it undetermined.
Claude's check called it a `live` duplicate.

### What changed

- **Parser.** Take a labelled child (`prov`, `subprov`, `label-para`)
  whose previous sibling is a `para` or `text` that reads only "or".
  Case and emphasis are ignored. If the sibling before that has the same
  label, the child's provision record gets `"alternative": true`. No other
  record has the field.
- **Duplicate check.** It has a new kind, `alternatives`: every copy after
  the first carries that mark. It is tested before the status kinds, as
  `parallel-text` is. `duplicate_labels_by_kind` has a new key.

### Effect

The rule was run on the whole corpus (8,890 files) with the parser's own
test (`docs/review/or_exact.py`; re-run in queue 05 with the same
result). It marks 7 elements:

- 1 is this clause.
- 4 are label-paras "2A" inside an `amend` block of act_public_2025_49.
  That is non-host text, and the duplicate check reads host provisions only.
- 2 are label-paras "7" in PCO forms (2002/261, 2025/205), which the gate
  refuses.

31 "or" lines sit between label-paras with different numbers. They mark
nothing.

- **The 1969 Act:** one row, `sch1` 17, DLM4340917 and DLM4340918. Its kind
  is now `alternatives` (it was `live`).
- **25 pilot Acts:** the normalized JSON is byte-identical to the item 7
  run. The report only adds `"alternatives": 0`. `Gen/*` is unchanged, so
  no Lean build was needed.
- **Not covered:** a PCO form shape where each copy sits in its own `para`,
  and the "or" is that para's first `text`
  (`<para><text>or</text><label-para><label>1</label>…`, form G 1 in
  2025/205). Those files are refused, so the rule makes no decision about
  them.

### Tests

`test_two_versions_of_a_clause_with_or_between_are_alternatives` checks
three things:

- the two "or" copies are marked;
- a third copy with no "or" line before it keeps its group `live`;
- an "or" line between (a) and (b) marks nothing.

The fixture report was regenerated; the only change is the new zero row.

Tests: 63/63.

## AUDIT-4 item 1: duplicate labels finished (note marks, Astra's M27 to M30, the corpus script)

### Where the work is

The duplicate-label code went in with the automatic work-in-progress save c88297e. It
was re-checked and committed with its own message in fcf050a ("Key
duplicate labels by language and numbering scope; one finding per
number"). History is not rewritten, so c88297e stays in the log, and
fcf050a is the commit that describes it. This item adds what AUDIT-4 asked
for on top of it. The pilot target holds: **72 rows = 0 live + 61 reused
after repeal + 11 all repealed.**

### What changed

- **Note marks are not list numbers.** A duplicate group whose label is a
  note mark is kind `note-mark`, not `live`. A note mark is a label that
  starts with an asterisk or a dagger (`*1`, `*(a)`, `†3`), or a checkbox,
  bullet or dash used alone (`□`, `•`, `—`, `–`, `-`). The predicate is
  Astra's, word for word (`review_duplicates.classify` at 8600dd4), so the
  two tools count the same rows. A quoted number (`“1`) and a bracketed
  numeral (`(ii)`) are still numbers.
- **Unlabelled wrappers number nothing.** A `prov` with an id and an empty
  label is kept as a provision record (it is a reference target), but it
  carries no number. A group in which fewer than two copies carry a label
  of their own is kind `unlabelled`. This is Astra's request 2 at fcf050a
  ("excluding empty direct labels from counts of repeated numbers"). The
  Age of Majority Act 1970 schedule is an example.
- Both kinds are tested first, before `parallel-text`, `alternatives` and
  the status kinds. Their rows stay listed with their cascades, for review.
  They are not counted as live. `duplicate_labels_by_kind` has two new
  keys.
- **The corpus script is in the repository**: `docs/review/dup_corpus.py`
  (it was `work2/run4/dup_corpus.py`). It runs the parser and the
  duplicate check on one file at a time. It tries each file with the
  fail-closed vocabulary gate first and, if the gate refuses it for
  unseen markup, again without the gate, the way the corpus index reads
  it. So one run gives the counts both ways. It writes every row, with
  its file name, to a JSON file outside the repository: names and ids, no
  XML.

### 25 pilot Acts

Duplicate labels: 72 = 0 live + 61 reused after repeal + 11 all repealed;
0 note-mark, 0 unlabelled, 0 parallel text, 0 alternatives. No pilot group
has a note-mark or empty label. Against the previous report, the only
change is the two new zero keys in the summary. The normalized JSON and
`Gen/*` are unchanged, so no Lean build was needed.

### Whole corpus, re-stated

```
python3 docs/review/dup_corpus.py <corpus>/xml <scratch>/dup-corpus.json
```

110 s on this Mac. 8,890 files: 8,889 read, 1 refused even without the
gate (secondary-legislation_pco-drafted_2016_225, the `quote.in` with an
`href`), and 1,281 admitted by the gate.

| Kind | All 8,889 read files, before (c88297e code) | All 8,889, now | 1,281 gate-admitted files, before | 1,281 gate-admitted, now |
|---|---:|---:|---:|---:|
| live | 412 | **228** | 49 | **31** |
| reused after repeal | 459 | 459 | 277 | 277 |
| all repealed | 50 | 49 | 34 | 34 |
| parallel text | 213 | 213 | 149 | 149 |
| alternatives | 0 | 2 | 0 | 1 |
| note-mark | — | 148 | — | 2 |
| unlabelled | — | 35 | — | 15 |
| **rows** | **1,134** | **1,134** | **509** | **509** |

The rows are the same 1,134 groups as before, joined by file, context,
language, scope and ids. Only their kinds moved:

| From | To | Rows |
|---|---|---:|
| live | note-mark | 148 |
| live | unlabelled | 34 |
| all repealed | unlabelled | 1 (act_public_2002_40: two repealed wrappers with no label) |
| live | alternatives | 2 (Public Bodies Leases Act 1969 Sch 1 cl 17; Family Court Rules 2002 form clause 7, a file the gate refuses) |

Both of the first two counts equal Astra's, which are of the live rows at
c88297e (Astra reviewed fcf050a, whose rows are c88297e's; queue 06 item
4): 148 note-mark rows under the same predicate, and 34 live rows that
Astra files as "unlabelled provision".

The 228 live rows are in 80 files (112 before). By rough location: 91 in
the body, 73 in forms, 57 in schedules, 4 in a preamble and 3 in a table
cell. Only 31 are in files the gate admits (16 files).

### Astra's 20 hand-checked groups (REVIEW-CLAUDE-fcf050a), now

| Astra's verdict | Groups | Now |
|---|---:|---|
| true duplicate | 6 | all 6 still `live` (Summary Proceedings Act 1957 s 2(1)(jn), Family Court Act 1980 s 11(1)(gd), Medicines Act 1981 s 5A, Charities Act 2005 s 31(5), Local Electoral Amendment Act 2006 s 1, Electricity (Safety) Regulations 2010 r 30) |
| tool error | 11 | 4 no longer live: Sharemilking Agreements Act 1937 (`•`), Oranga Tamariki Rules 1989 (`*1`) and Mental Health (Forms) Regulations 1992 (`□`) are `note-mark`; Age of Majority Act 1970 is `unlabelled`. 7 stay `live`; 6 of them are in files the gate refuses (the Local Legislation Act 1932–33 lists, Māori Television Service recitals, the Building Regulations 1992 "Clause" labels, the National Provident Fund order of 1993 (its pursuant paragraph and its explanatory note each have an (a)), the Employment Court "To" lines, the Overseas Investment 2018 explanatory note). The 7th is the Law Reform Act 1936, whose long-title list collides with section 1. |
| undetermined | 3 | Public Bodies Leases Act 1969 cl 17 is `alternatives`; Extradition Regulations 1999 `*1` is `note-mark`; Family Proceedings Rules 1981 form 1 stays `live` (the gate refuses the file) |

So no true duplicate is lost, and the rule removes the marker class
without touching numbers.

Astra later changed one verdict (codex/astra-tooling 86a11e0, its brief 5:
"Reclassify #137 (SR 1999/238, `*1`) as a tool error, to match #105").
The Extradition Regulations 1999 `*1` is a form marker like the Oranga
Tamariki Rules' one. Astra's 20 verdicts are now 6 true duplicates, 12
tool errors and 2 undetermined. Of the 12 tool errors, 5 are no longer
`live` here (4 `note-mark`, 1 `unlabelled`) and 7 stay `live`. Astra's
4e3f1b3 review gives the same split. This code already had #137 as
`note-mark`, so no kind changes.

### Tests

- `test_astra_m27_to_m30_language_and_cascade` runs Astra's own probe
  documents through the parser and the duplicate check, in several
  orders. M27: an English and a Māori section 1 are no duplicate. M28: two
  Māori section 1s are one group. M29: with English, Māori and English,
  the group is the two English ids, whichever language comes first. M30: a
  section number used twice, with a subsection 1 under each, is one
  finding, and the subsections are its cascade.
- `test_note_marks_and_unlabelled_wrappers_are_not_list_numbers`: `□`,
  `*1` and `†3` used twice are `note-mark`; two id-bearing wrappers with no
  label are `unlabelled` and stay reference targets; a quoted `“1` and a
  section number used twice stay `live`.

Tests: 65/65 (63 before). The committed fixture report gains the two zero
rows.

Added after the queue-04 addendum: `test_true_lower_level_collisions_stay_live_defects`.
It copies the shapes of three of Astra's confirmed true duplicates from
the corpus XML: two paragraphs (jn) in one definition in the Summary
Proceedings Act 1957 s 2(1), inserted by two different Acts; two
paragraphs (gd) in the Family Court Act 1980 s 11(1); and two subsections
5 in the Charities Act 2005 s 31. All three stay `live` defects. The
controls are a (gd) used once in another subsection and a single (jm),
which are not duplicates, and `*1` used twice at the same level, which
is `note-mark`. Tests: 71/71.

Added in the queue-04 addendum's closing run:
`test_astra_m35_to_m50_numbering_scope_controls`. Astra's numbering
probes M35 to M50 passed against this pipeline, but its own suite did not
have them (the addendum's point). The test runs the same 16 documents
(`astra_numbering_cases()` in `tests/test_parse.py`) through the parser
and the duplicate check, and checks the exact kinds and ids Astra
expects.

- **Six boundaries:** two `head6` headings, two id-less `head3`
  headings, a preamble before a section, two preamble blocks, a list
  after each of two definitions, and a later block with its own lead-in.
  Each keeps two alike labels apart. Its control, the same document
  without the boundary, still finds the collision.
- **Parallel text:** the run 1, 2 given twice, in one parent or across
  Parts, is two `parallel-text` rows. If the second run ends at 3, one
  `live` row is left.

`docs/review/numbering_mirror.py` checks two things:

- **The documents are Astra's.** Against `numbering_cases` at e6e5922
  (where Astra added them) and at 35b8fd4, the documents and expected
  rows are 16/16 identical, once the empty attribute slot in Astra's
  `<prov id="DLM41" >` is closed up.
- **The test can fail.** With every provision's scope emptied, the six
  boundary cases fail and the ten others pass. The parallel-text pairs
  rest on the run shape, not the scope.

Astra's own runner for these probes also gives 16/16 against this tree.
It is run as `docs/review/astra_mutation.py numbering`, a new mode,
using Astra's tools at 35b8fd4. Tests: 75/75.

## AUDIT-4 item 6 and the Astra note: `insertwords` stays host text

No code changed. `insertwords` has always been inline text to this parser
(host unless an amending or quoted block encloses it), and AUDIT-4 rules
that this is right. Two things were added:

- **Regression test** `test_insertwords_in_live_text_is_host_text`. A
  reference inside `<insertwords>` in a provision body is host, resolves
  and is a Lean claim; an extref there is listed as unverified. A
  reference inside `<amend>…<insertwords>` is not host and is on no list.
- **`docs/review/ASTRA-8600dd4.md`** (with `results/review/astra-8600dd4.json`)
  records the Astra commit read (8600dd4, tree 6e087db) and confirms the
  one finding: at 9a9b678 Astra left every reference inside `insertwords`
  out of its host counts, and Astra fixed this in 6e30a4c. In the 25 pilot
  Acts, 9,191 of the 9,204 `insertwords` elements are outside every
  amending or quoted block. Claude's host references inside them are
  1,679 intref, 553 extref and 392 Act citations, and 7 repealed-provision
  rows and 402 unverified extref rows cite from them. These are the exact
  amounts Astra's brief 4 predicted the fix would close.

Tests: 66/66.

## AUDIT-4 item 3: the Income Tax Act check module, split

### What changed

- **Part modules** (`tools/nzlaw/generate.py`, fdaadd5). An instrument
  with more than `REF_CHUNKS_PER_MODULE` = 12 reference chunks gets part
  modules `Gen/Check/<M>/Part<k>.lean`. The chunks are cut, in order, into
  the fewest runs of at most 12, of even size: the Income Tax Act 2007's
  45 chunks (44 internal, 1 external) become 12, 11, 11 and 11; the
  Resource Management Act 1991's 18 become 9 and 9. A part holds its
  chunks' list definitions and their `decide +kernel` agreement theorems.
  It imports `NzLaw.Basic`, the instrument's own data module and the data
  modules its external chunks point into.
- `Gen/Check/<M>.lean` imports every part. It states the same
  whole-instrument agreement theorems as before, proved by `simp only`
  rewriting with the parts' chunk theorems, and the same seven fault-list
  theorems. `NzLaw/Checked.lean` imports only these main modules.
- An instrument with 12 chunks or fewer keeps its one module, byte for
  byte: 23 of the 25 pilot Acts and every synthetic fixture. The committed
  `Gen/*` files did not change.
- `tools/check-shard.sh` builds each import with its own `lake build`,
  one after another, so the parts never run side by side.
  `docs/review/bench_pilot.py` builds each part in its own process, then
  the main module, one row each. The generator has a
  `--chunks-per-module` flag.

### The same claims

- `test_a_split_check_module_states_the_same_declarations` splits the
  synthetic host fixture into one reference per chunk and two chunks per
  module. The parts plus the main module declare exactly the definitions
  and theorems of the single module, text for text.
- The same comparison on the 25 pilot Acts
  (`docs/review/split_equiv.py <normalized dir>`, over the generated
  text): ITA 101 declarations and RMA 47, identical; the other 23 are not
  split.
- Lean: every data, part and main module of the 25 Acts kernel-checks
  (exit 0). Negative control on a split fixture: one claim in a part
  changed to `repealed` makes `decide` report the proposition false, and
  the build fails.

### Memory on this Mac (macOS arm64)

```
python3 docs/review/bench_pilot.py <pilot>/xml <scratch> --limit-mb 6144 --no-search-cost
```

Raw results: `results/pilot/lean-build-fdaadd5.json`, written from the
bench folder by `docs/review/lean_build_json.py`. One `lean` process
at a time; peak RSS is `ru_maxrss`.

| Module | Chunks | 1177a5c, one module (Mac) | fdaadd5, split (Mac) | Linux, split: measured by the auditor (AUDIT-6, 3a6ed75) |
|---|---:|---:|---:|---:|
| ITA Part0 | 12 | | 1,553 MB, 18.5 s | **1,826 MB** |
| ITA Part1 | 11 | | 1,509 MB, 16.9 s | 1,737 MB |
| ITA Part2 | 11 | | **1,698 MB**, 15.6 s | 1,697 MB |
| ITA Part3 (with the external chunk) | 11 | | 1,622 MB, 14.9 s | 1,814 MB |
| ITA main (imports the parts) | 0 | | 876 MB, 5.3 s | about 1,038 MB |
| **ITA, largest process** | 45 | **3,770 MB**, 52.2 s | **1,698 MB** | split: **1,826 MB** (Part0). One module, measured at 1edf99b: 5,484 to 5,785 MB (AUDIT-5), 5,833 MiB (AUDIT-6) |
| RMA Part0 / Part1 / main | 9 / 9 / 0 | 2,166 MB, 19.8 s | 1,249 / 1,299 / 644 MB | |
| Largest unsplit module (Education and Training Act 2020) | 11 | 1,517 MB | 1,491 MB | 1,675 MB |
| Largest process, all 25 Acts | | 3,770 MB | **1,698 MB** (28% of the 6,144 MB guard) | **1,826 MB**; all 56 processes under 4 GB |
| All check processes, sequential wall | | 164.7 s | 208.3 s | |

Memory does not fall in proportion to the chunks. A part pays a fixed
cost for its imports (the ITA's main module, with no chunks, peaks at
876 MB), plus roughly 60 to 80 MB per chunk. The total wall time rises by
about a quarter, because each part loads its imports again; the machine
is shared, so wall times vary.

### Linux: measured by the auditor (AUDIT-6)

This run had no Linux machine, and neither had the queue 04 and 05 runs.
The Linux column above is AUDIT-6's measurement at 3a6ed75 (queue 06
item 2). The auditor ran `bench_pilot.py --limit-mb 6144` on a Linux x86
box with 8 CPUs. The split is fdaadd5's: ITA's 45 chunks in parts of 12,
11, 11 and 11. The generated text of all 56 modules is byte-identical from
42db77e (the pipeline of 3a6ed75) to 40f0660 (queue 06 item 2, below).

- The largest process is ITA Part0 at **1,826 MB**. The parts are
  1,826 / 1,737 / 1,697 / 1,814 MB, and the main module is about 1,038 MB.
- The next largest Act is the Education and Training Act 2020, at
  1,675 MB.
- All 56 processes are under 4 GB, so the ≤ 4 GB target holds on Linux.

This section used to estimate the largest part at about 2.6 GB (1,698 ×
1.53, the worst ratio seen for the unsplit module). That was too high. For
the largest process the Linux/Mac ratio is 1.08 (1,826 / 1,698), not 1.5.

The unsplit module is still the high-water mark on Linux. At 1edf99b
AUDIT-5 measured it at 5,484 and 5,785 MB (`/usr/bin/time -v`) and
5,545 MB (`bench_pilot.py`). AUDIT-6 measured 6,116,368,384 bytes
(5,833 MiB, `/usr/bin/time -v`), 95% of the 6 GiB guard. Against this
Mac's 3,770 MB that is 1.45 to 1.55 times.

## AUDIT-4 item 4: clash reporting (Astra's M20, M21 and M33)

### What changed

- **M20: a cited clash among files that are not loaded is listed.** When
  a loaded reference cites an id that two or more corpus files hold as a
  host target, and none of them is loaded, the clash was decided (the
  reference is unverified, no instrument is picked) but `shared_ids` had
  no row for it and `summary.host_id_clashes` did not count it.
  `shared_ids` now also lists every id a lookup decided is a clash. A
  clash row has `holders`: every instrument with a host copy, sorted.
  `host_id_clashes` counts these rows as before. A clash that no loaded
  instrument carries and no loaded reference cites is still not listed:
  it says nothing about the loaded instruments.
- **M21: an internal clash names no single holder.** An intref whose
  target is a host target of several other instruments stays dangling,
  as before (the Lean claim is absent). The row used to name the first
  copy's instrument as `holder`. It now has no `holder` and lists every
  candidate in `holders`. Defined-term links get the same rule, and the
  extref clash rows now list host copies only, sorted.
- **M33: the unverified list has a site-status subtotal.**
  `summary.by_site_status` now covers `external_unverified_refs` as well
  as the five finding lists, and the report's site-status table has a
  row for it. These rows are still not findings:
  `references_with_findings` does not count them.
- The report's Corpus section states the number of shared ids and of
  clashes.

### 25 pilot Acts

Against the report before this item (same normalized JSON, same corpus
index), the only change is the new subtotal. `shared_ids` stays at 74
rows, `host_id_clashes` at 0, and no finding row changed. The pilot has
no clash to report, so the M20 and M21 fixes change no pilot row.

| Unverified rows, by citing site | All host sites | Live sites only | Repealed sites |
|---|---:|---:|---:|
| `extref` | 5,190 | **5,148** | 42 |
| of which in a corpus instrument that is not loaded | 4,425 | 4,384 | 41 |
| of which nowhere in the corpus | 736 | 735 | 1 |
| of which a web address | 29 | 29 | 0 |
| Act citations (`leg-title`) | 2,281 | 2,279 | 2 |
| **All unverified** | **7,471** | **7,427** | **44** |

The `extref` split is the one AUDIT-4 expected (5,148 live, 42
repealed), and Astra's live-site counts at 8600dd4 (unloaded 4,384,
nowhere 735, web 29).

### Tests

`tests/test_corpus.py`, three new tests, each run over reordered inputs:
the loaded instruments in different orders, and two corpus file orders
(the twin holding the id sorts first or second).

- `test_m20_a_cited_clash_among_unloaded_files_is_listed_and_counted`:
  one `shared_ids` row with holders `Q` and `R`, `host_id_clashes` 1, the
  unverified row lists both holders and names none alone; the other
  shared-id rows are the same in every order. Control: with only the
  principal Act loaded, nothing cites the clashing id, and it is not
  listed.
- `test_m21_an_internal_clash_names_no_single_holder`: the intref is
  dangling with the clash reason, `holder` absent, `holders` `Q`, `R`,
  whether neither, one or both twins are loaded, and without a corpus
  index.
- `test_m33_unverified_rows_have_a_site_status_subtotal`: an extref from
  an expired schedule into a file that is not loaded gives
  `{"expired": 1}` for the unverified list and no finding; with the
  target loaded it is a repealed-provision finding from expired text.

All three fail on the code before this item (12 failing subtests and 2
errors). Astra's own probe documents for M15 to M34 (its
`tools/mutation/review.py` as at 9a9b678, run against this tree through
the CLIs by `docs/review/astra_mutation.py probes`) are now all caught,
20 of 20; M20, M21 and M33 were the three misses among them.

Tests: 70/70. The fixture report gains the unverified site-status row and
the shared-id sentence; nothing else changed.

## AUDIT-4 item 7: every count two ways

### What changed

- **Report.** `summary.live_sites` repeats the summary's reference counts
  over live sites only: a reference whose citing site is inside a
  repealed or expired provision or schedule is left out (a
  not-yet-in-force site counts as live). It covers the five finding
  lists, the references on any of them (each once), the unverified list
  with its reasons and unresolved rows, defined-term link faults (with
  reasons) and amendment link faults, each also by reference kind.
  `reference_counts.by_kind` has `host_live_site` next to `host` and
  `all`, and `host_cross_references_live_site` sits next to
  `host_cross_references`.
- **report.md.** The summary table has two columns, "All host sites" and
  "Live sites only". The by-kind table gives "all / live" in each cell,
  and the references-read table has a "Host, live sites only" column.
  Duplicate labels and duplicate ids are about provisions, not citing
  sites, so they have no live-site column. Their kinds already say which
  groups are live.
- **`docs/review/counts_both_ways.py`** prints the table below from a
  `report.json`. Given Astra's review JSON, it prints Astra's own counts
  beside it.

Earlier sections of this file count all host sites unless a table says
otherwise. The table below is the current pilot, both ways.

### 25 pilot Acts, both ways, with Astra

```
python3 docs/review/counts_both_ways.py <report.json> <astra results/astra/review-claude-fcf050a.json at 8600dd4>
```

The report is `tools/report.py` on the pilot's normalized JSON, with the
full corpus index. Astra's columns are its own counts at 8600dd4
(`totals.astra_all` and `totals.astra`). "—" means that Astra does not
count it.

| Count | Claude, all host sites | Claude, live sites only | Astra, all | Astra, live |
|---|---:|---:|---:|---:|
| host `intref` | 29,645 | 29,598 | 29,645 | 29,598 |
| host `extref` | 6,642 | 6,595 | 6,640 | 6,593 |
| host `leg-title` (Act citations) | 2,914 | 2,912 | 2,914 | 2,912 |
| host `pageref` (navigation) | 101 | 101 | 101 | 101 |
| dangling | 1 | 1 | 1 | 1 |
| repealed provision | 276 | 261 | 276 | 261 |
| expired provision | 7 | 6 | 7 | 6 |
| repealed instrument | 0 | 0 | — | — |
| type mismatch | 8 | 8 | 8 | 8 |
| references on any finding list, once | 292 | 276 | — | — |
| unverified `extref` | 5,190 | 5,148 | 5,190 | 5,148 |
| … in a corpus instrument not loaded | 4,425 | 4,384 | 4,425 | 4,384 |
| … … whose element there is repealed | 151 | 150 | 158 | 157 |
| … … whose element there is expired | 1 | 1 | 1 | 1 |
| … nowhere in the corpus | 736 | 735 | 736 | 735 |
| … … named by a history link | 4 | 4 | 4 | 4 |
| … … unresolved | 732 | 731 | 732 | 731 |
| … web address | 29 | 29 | 29 | 29 |
| … clash | 0 | 0 | 0 | 0 |
| unverified Act citations | 2,281 | 2,279 | — | — |
| defined-term link faults | 63 | 63 | — | — |
| amendment link faults | 7 | 7 | — | — |

Two differences, both explained:

- **`extref` 6,642 against 6,640.** Astra leaves out the two front-matter
  extrefs that Claude counts as host references (Astra's `front` total
  is 2, both live).
- **Unloaded and repealed, 151 against 158.** For 74 of the 4,425
  unloaded rows, the holder's copy is in markup Claude's parser refuses
  (class `unparsed`, fail-closed under AUDIT-3 item 7), so Claude does
  not read its status. A plain scan of those 74 elements
  (`docs/review/unparsed_holders.py`, own or inherited `deletion-status`)
  finds 67 live, 6 repealed and 1 revoked. 151 + 7 = 158, Astra's
  count. The 7 are 4 Resource Management Act 1991 references into the
  Soil Conservation and Rivers Control Amendment Act 1959, 2 Te Ture
  Whenua Maori Act 1993 references into the Maori Purposes Acts 1969
  and 1970, and 1 Legislation Act 2019
  reference to a revoked Part of the Legislation (Publication)
  Regulations 2021.

Every other count agrees exactly, both ways.

### Tests

`test_references_outside_labelled_provisions_are_host_at_their_container`
now also checks both ways. Schedule 2 is repealed, so its intref drops
out of the live-site host count (3 of 4) and of the live-site
repealed-provision count (1 of 2). The fixture report gains the new
columns; its counts are the same both ways, since no fixture reference
cites from repealed text. Tests: 70/70.

## AUDIT-4 item 8: Act citations (M6), defined-term links (M12), amendment links (M13)

### Where they stood

The three features went in at 1177a5c (AUDIT-3 item 5, above). Astra's
review of c88297e and fcf050a counted M6, M12 and M13 as misses ("no
whole-Act signal", "no term signal", "no amendment signal"). Both trees
are older than 1177a5c, so they had none of the three features.

Astra's mutation runner as at 8600dd4 (`tools/mutation/run.py`, the Crimes
Act with its control Act "Mutation Act 2001"), run by
`docs/review/astra_mutation.py runner` against this tree before this
item: M6 caught (external unverified +1), M12 caught (defined-term
faults +1), and M13 missed. The M13 probe's
history note links the control Act "by section 1 of the Mutation Act
2001" with an `amending-leg` but no "(2001 No N)" identifier, and the
check named the amending instrument only by an identifier.

### What changed

- **SL identifiers.** Secondary legislation made since 2021 is numbered
  "(SL 2024/195)". The parser read "(SR …)" and "(LI …)" but not "(SL …)",
  so 34 history links in the 25 pilot Acts had no identifier. They now
  have one. `identifier_work_id` maps "SL 2025/260" to the manifest's
  `secondary-legislation_pco-drafted_2025_260`, the same pattern as SR and
  LI. The corpus index reads them too: its history links rise from 39,449
  to 43,324.
- **A note with no identifier is named by its amending-leg title.**
  (Removed in 406377f, queue 05 item 5; measured over the corpus in queue
  06 item 1, below.) Each
  amending-provision link now carries `note_amending_legs`, the titles of
  its note's `amending-leg` elements. When the note has no identifier at
  all and exactly one amending-leg title, that title names the amending
  instrument if exactly one loaded instrument or corpus file has it (case,
  spacing and diacritics folded). The `amending-leg` element is the
  note's own field for the amending instrument, not words in running
  text. A note with several identifiers, several titles or a title that
  two instruments share names nothing, as before. Fault rows say how the
  instrument was named (`named_by`: `identifier` or `amending-leg title`),
  and `amendment_chains.named_by` counts the links each way.

### 25 pilot Acts

Re-ingested, and reported with the rebuilt corpus index:

| History links | Count |
|---|---:|
| named by one identifier | 30,176 (34 of them by an SL identifier, new) |
| named by the amending-leg title (no identifier) | 8 (new) |
| naming nothing | 187 (186 notes with neither, e.g. "by section 53(a)." within the same Act; 1 title no single instrument has) |
| **all** | **30,371** |

The amendment outcomes and the 7 amendment faults are unchanged: each of
the 42 newly named links resolves to the instrument its note names. The
fault rows gain `named_by`. No other list changed. The new history links
in the index name none of the 736 nowhere extref ids (still 4 named, 732
unresolved).

### Astra's probes

| Run against this tree | Caught |
|---|---:|
| `run.py` at 8600dd4, M1 to M14 (Crimes Act, live mutations) | 14 / 14 (M13: amendment faults +1) |
| `review.py` probes, M15 to M34 (as at 9a9b678; M20, M21, M33 fixed under item 4) | 20 / 20 |

So all 34 of Astra's original expectations are now met (28 of 34 at
fcf050a).

### Tests

- `test_m13_a_note_with_no_identifier_names_its_instrument_by_its_amending_leg`:
  with "Mutation Act 2001" loaded, the note's link to an id it lacks is a
  dangling fault named by the amending-leg title. Controls: a link to an
  element the Act has resolves; with two instruments of that title,
  nothing is named and nothing is a fault; notes with identifiers are
  named by them.
- `test_sl_identifiers_name_secondary_legislation`: "(SL 2024/195)" is
  read, maps to its manifest work id, and a link whose target is in
  another Act is an identifier mismatch.

Both fail on the code before this item. Tests: 73/73. The synthetic
fixture's normalized JSON gains `note_amending_legs` on its one
amending-provision link, and the fixture report gains `named_by`. `Gen/*`
is unchanged: history links are not Lean claims.

## Astra's request 3 (fcf050a): lists under unnumbered subprovisions

### What changed

An element that could carry a number but carries none (a `subprov` or
`prov` with an empty label, for example) now starts its own numbering
space for what it holds. Two unnumbered subprovisions that introduce
separate (a), (b) lists ("Loans:", "Powers:") are two lists, not one
list numbered twice. The element's own record keeps the enclosing
scope, so two id-bearing wrappers with no label are still grouped as
`unlabelled`. A label repeated inside one unnumbered subprovision is
still a duplicate. This is the negative control Astra's request 3 asks
for. Astra counted the Local Legislation Act 1932–33 s 30 lists as a tool
error of this kind.

### Effect

- **25 pilot Acts:** no change in rows or kinds (72 = 0 live + 61 + 11).
  Two Employment Relations Act rows (s 31(aa), s 80(bb), both reused
  after repeal) gain an `unnumbered:` step in their scope. The generated
  Lean is byte-identical (57 files compared, `docs/review/gen_same.py`).
- **Whole corpus** (`docs/review/dup_corpus.py` before and after, rows
  joined by file, context, language, label path and ids with
  `docs/review/dup_join.py`): 1,134 rows become 1,091. 43
  live rows go, and nothing else changes kind. The note-mark count stays
  148, but not row for row: 2 note-mark rows go (SR 2010/123, "*(a)" and
  "*(b)"), and 2 note-mark groups split in two (SR 2008/310 "□", 4 → 2 + 2;
  SR 2021/188 "8./□", 10 → 3 + 7). This was given here first as "4
  note-mark rows are regrouped"; queue 06 item 4 (`docs/review/dup_map.py`)
  has the exact moves. Live: 228 → **185** over all 8,889 read files,
  31 → **24** in the 1,281 gate-admitted files. Checked by hand among the
  admitted files: the Ngāti Rāhiri Tumutumu Claims Settlement Act 2026
  s 10 apology lists, (a) to (c) in English and again in te reo Māori.
  Each list is under its own unnumbered subprovision. Neither carries a
  language tag (the `mi-NZ` subprovisions beside them are empty), so the
  parallel-text rule could not tell them apart; these were 3 live rows.
  And the Age of Majority Act 1970 Schedule 3: its two unnumbered clauses
  hold subclauses labelled "2(1)" and "2", and "2" and "3". These were 2
  live rows: the two "2"s, and the second "3" with the numbered clause 3
  (DLM396861). The two unnumbered clauses themselves are still one
  `unlabelled` row, the example given under item 1.
- **Astra's 20 hand-checked groups:** the 6 true duplicates stay `live`.
  Of the 11 tool errors, 5 are no longer live (the Local Legislation Act
  1932–33 s 30 lists now). With Astra's later reclassification of #137
  (the Extradition Regulations 1999 `*1`, a `note-mark` here, see item 1)
  that is 6 of 12. The 6 left are the Law Reform Act 1936
  long-title list, the Māori Television Service recitals, the Building
  Regulations "Clause" labels, the National Provident Fund order's
  (a)s, the Employment Court "To" lines and the Overseas Investment 2018
  explanatory note. All but the Law Reform Act are in files the gate
  refuses. Request 1 (a separate numbering space for long titles and
  explanatory notes) is not done; it is the next step for these.

### Tests

`test_lists_under_separate_unnumbered_subprovisions_are_separate`: two
lists under unnumbered subprovisions, and the subclauses of an unnumbered
clause beside a clause 2, are not duplicates; a (b) repeated within one
unnumbered subprovision is one `live` row with no cascade. It fails on
the parser before this change. Tests: 74/74.

## Queue-04 addendum: the open points, and a closing check

The queue-04 addendum (written after fcf050a) lists what was still open in
AUDIT-4 item 1 and says that items 2 to 8 are not moot. The 03 run did
most of it. This run found two gaps and closed them (15e0550: the 155
figure; 42db77e: Astra's M35 to M50 in this suite), then re-checked
everything at 42db77e. No file in `tools/`, `Gen/`, `NzLaw/`, `fixtures/`
or `results/` changed between 90d364f and 42db77e, so the pipeline checked
is the one the 03 run finished with.

### AUDIT-4 item 1: the addendum's four open points

| Open point | Commits | Result |
|---|---|---|
| Commit `dup_corpus.py`, or whatever produced the ~155 figure, or drop the figure | 4e3f1b3, 15e0550 | `docs/review/dup_corpus.py` was committed in 4e3f1b3. The 155 came from a second scratch script that was never committed. The figure is withdrawn and the 412 live rows at c88297e use Astra's six classes, which are classes of those rows at c88297e (AUDIT-3 item 4 above). The old rule is in `docs/review/note_mark_155.py`, which shows 148 + 7 = 155. |
| Tests that mirror M27 to M30. Astra's M35 to M50 passed, but this suite did not have them | 4e3f1b3, 42db77e | `test_astra_m27_to_m30_language_and_cascade` and `test_astra_m35_to_m50_numbering_scope_controls`, both on Astra's own documents |
| Parser handling of note marks and empty labels | 4e3f1b3, e54163c | Kinds `note-mark` (Astra's predicate: 148 corpus rows) and `unlabelled` (35). An unnumbered container starts its own numbering space. |
| True lower-level collisions stay defects, with controls | 79fb26a, e54163c | `test_true_lower_level_collisions_stay_live_defects`. Summary Proceedings Act 1957 s 2(1)(jn), Family Court Act 1980 s 11(1)(gd) and Charities Act 2005 s 31(5) stay `live`. Controls: (gd) once, (jm) once, and `*1` twice (`note-mark`). Also the negative control for lists under separate unnumbered subprovisions. |

The live rows are not triaged again, as the addendum says. The classes and
the 20 hand checks are Astra's, with #137 reclassified (item 1 above).

### AUDIT-4 items 2 to 8

| Item | Commits | Checked again at 42db77e |
|---|---|---|
| 2 Fail-closed full-corpus run | 53123f5 (re-run in 9e566ed) | Same result: exit 2; 8,890 read, 1,281 normalized, 7,609 refused, all for unseen markup. The refusal list matches `results/corpus/refusals.json` exactly: 52 element and 44 attribute names with the same file counts, and the same 384 signatures with the same files. |
| 3 Lean memory: the ITA check module split | fdaadd5, 3a17c73 | All 25 pilot Acts kernel-check (`docs/review/bench_pilot.py <pilot xml> <scratch> --limit-mb 6144 --no-search-cost`). 56 modules (25 data, 25 check, 6 parts) are built one `lean` process at a time. Every one returns 0 and none is killed. There are 29,645 internal and 2,085 external kernel claims and 336 uses of `decide +kernel`, with no `sorry`, `axiom` or `native_decide`. The largest process is an ITA part at 1,610 MB on this Mac (1,698 MB at 3a17c73). On Linux, measured by the auditor at 3a6ed75 (AUDIT-6; the same generated modules): 1,826 MB (ITA Part0), all 56 under 4 GB (AUDIT-4 item 3 above). |
| 4 Clash reporting (M20, M21, M33) | 6a4e16a | Astra's M20, M21 and M33 are caught |
| 5 Wording in this file | 280cdca | (wording only) |
| 6 `insertwords` stays host text | 9e566ed | `test_insertwords_in_live_text_is_host_text` passes |
| 7 Counts both ways | 6ad420b, 9f4b9ff | Pilot report unchanged (below) |
| 8 M6, M12, M13 | 1177a5c (M6, M12), 35e8ac5 (M13) | Astra's M6, M12 and M13 are caught |

### Astra's 50 probes against 42db77e

These use Astra's tools at 35b8fd4. That is Astra's latest commit, and its
reviews go up to Claude's 79fb26a:

```
python3 docs/review/astra_mutation.py runner .git 35b8fd4 . <scratch>/runner
python3 docs/review/astra_mutation.py probes .git 35b8fd4 . <scratch>/probes.json
python3 docs/review/astra_mutation.py numbering .git 35b8fd4 . <scratch>/numbering.json
```

| Set | Caught |
|---|---:|
| runner, M1 to M14 (mutations of the Crimes Act) | 14 / 14 |
| probes, M15 to M34 | 20 / 20 |
| numbering, M35 to M50 | 16 / 16 |

When the addendum was written (at fcf050a), 28 of the first 34 were caught.

### Pilot at 42db77e

The run is `tools/ingest.py`, then `tools/corpus_index.py` over the whole
corpus, then `tools/report.py` with the index.

- **Index:** 8,890 files, 1,471,522 ids, 146 shared ids, 43,324 history
  links.
- **Duplicate labels:** 72 = 0 live + 61 reused after repeal + 11 all
  repealed. There are 0 note-mark, 0 unlabelled, 0 parallel-text and 0
  alternatives rows. This is the addendum's target.
- **Other lists:** dangling 1, repealed 276, expired 7, type mismatch 8,
  unverified 7,471, amendment faults 7, defined-term faults 63, host id
  clashes 0.
- **Against the 03 run:** `docs/review/diff_reports.py` against its last
  pilot report, made with the e54163c code, shows no difference in any
  key.

Tests: 75/75. `lake build`: green (11 jobs: the library and the synthetic
fixtures; the pilot is checked by `bench_pilot.py` above).

### Not done here

- **Linux memory for the split ITA modules.** This machine runs macOS,
  and no Linux machine was available. The run gave an estimate of about
  2.6 GB (the worst Linux/Mac ratio seen, 1.53). The auditor has since
  measured it on Linux at 3a6ed75: 1,826 MB, a ratio of 1.08 (AUDIT-6;
  queue 06 item 2).
- **M13 by title.** When a history note has no identifier, 35e8ac5 names
  its instrument by the amending-leg title (8 pilot links). Astra asks
  that such a link stay unresolved, and queue 05 item 5 asks for
  structure only, never titles. That is left to queue 05.
- **Astra's request 1 at fcf050a, and two smaller asks.** Request 1 asks
  for numbering spaces of their own for long titles and explanatory
  notes. Request 2 asks for a review category for the Employment Court
  "To" lines. Request 3 asks that the Building Code's heading codes be
  reported instead of the generic "Clause" label. None of these is among
  the addendum's open points. Of the rows they affect, all but the Law
  Reform Act 1936 are in files the gate refuses.

## Queue 05 (AUDIT-5) item 0: corrections, and the scripts behind them

AUDIT-5 found five things to correct in this file and in the cross-review
of Astra at 9a9b678. Each is fixed where it was stated:

- **The 27 absent defined-term links** (AUDIT-3 item 5) are four terms,
  not all "unit trust": 19 "unit trust" → DLM1522892, 4 "out-of-town
  secondment" → DLM6442269, 3 "IFRS 4" (DLM2534317 twice, DLM2534316 once)
  and 1 "non-resident owning body" → DLM6442266.
  `docs/review/check_terms.py` prints the split from the pilot report. No
  corpus file carries any of the five ids, and each term has a live
  definition in the Act under another id.
- **"70 other notes" is 72.** 73 history notes in the ITA link DLM2226641.
  72 say "(2009 No 63)" and one, s IQ 3, says "(2009 No 34)".
- **ITA memory.** Each Mac figure now has the Linux figure beside it, or
  an estimate marked as one. AUDIT-5 measured the unsplit module at
  1edf99b on Linux: 5,484 and 5,785 MB (`/usr/bin/time -v`) and 5,545 MB
  (bench), 1.45 to 1.53 times this Mac's 3,770 MB.
- **`lake build`** (11 jobs) builds the library and the synthetic fixtures,
  not the pilot. The opening of this file and the README now say so.
- **Scripts.** Every scratch script a claim in this file or in
  `docs/review/ASTRA-9a9b678.md` rested on is committed:
  - `docs/review/astra-9a9b678/`: the cross-review chain (xreview,
    hand_absent, hand_dups, parity_pick, parity_check, parity_targeted*,
    claude_only, write_review), with `rerun.py`;
  - `docs/review/`: `check_terms.py`, `m13_real.py`, `or_exact.py`,
    `claims_compare.py`, `vocab.py`;
  - also in `docs/review/`, as they were run, the older AUDIT-2 and
    AUDIT-3 scripts this file cited: `old_bench.py`, `raw_check.py`,
    `raw_check_batch.py`, `entry_lists.py`, `sibling_runs.py`.

Reruns at 3a6ed75 (the pipeline is unchanged since 90d364f):

| Script | Inputs | Result |
|---|---|---|
| `astra-9a9b678/rerun.py` | Astra's tree at 9a9b678 from git; run 5's pilot JSON, report and index at 53123f5 | every output identical to run 5's but one `hand_dups.json` row, which parses with today's parser: PBLA 1969 cl 17 is `alternatives` since faede67. From run 5's rows, `write_review.py` writes `ASTRA-9a9b678.md` and its JSON byte for byte, with the four corrected sentences |
| `check_terms.py` | ITA XML, pilot report, corpus index | the split above |
| `vocab.py` | pilot XML, fixtures, golden excerpt | 130 elements, 52 attributes, the same JSON as run 5 |
| `claims_compare.py` | run 5's pilot JSON, both indexes | 29,645 internal and 2,045 external claims under each; 0 differ |
| `or_exact.py` | the corpus | 8,890 files, 7 marked, the same 7 |
| `m13_real.py` | Crimes Act, corpus index | amendment faults 0 → 1, the dangling link named by "(2019 No 4)" |

## Queue 05 item 1: the ITA split, checked against 1edf99b

The split landed in the 03 run (fdaadd5, 3a17c73), so it was not redone.
Its acceptance points were checked with `docs/review/split_accept.py`. The
script generates the pilot's Lean from one normalized folder twice: with
the generator at 1edf99b, from `git archive`, and with this tree's.

| Acceptance point | Result |
|---|---|
| The same IntRef and ExtRef rows | 29,645 IntRef and 2,085 ExtRef rows (2,045 distinct), the same multisets, keyed by citing instrument |
| Theorem statements a superset of 1edf99b's 386 | 386 and 386: every statement is the same (the split adds modules, not theorems) |
| `Gen/Data` byte-identical | 25 of 25 files |
| No new `sorry`, `axiom` or `native_decide` | none in the 57 generated files |
| ≤ 4 GB per module on Linux | met, measured by the auditor on Linux at 3a6ed75 (AUDIT-6): largest process ITA Part0, 1,826 MB; all 56 processes under 4 GB. This run had no Linux machine. On this Mac the largest part is 1,698 MB (3a17c73) or 1,610 MB (42db77e) |

These are structural checks, not legal advice.

## Queue 05 item 2: the vocabulary, decided name by name

Every element and attribute name the 8,890 corpus files use outside the
AUDIT-4 vocabulary has been decided one at a time: 52 elements and 44
attributes. The decisions are tables in `tools/nzlaw/parse_xml.py`
(`DECIDED_ELEMENTS`, `DECIDED_ATTRIBUTES`). Each name gets one row in
`docs/DESIGN.md`, generated by `docs/review/vocab_table.py`, and one test in
`tests/test_vocabulary.py`, on a minimal synthetic fixture. Each element test
puts a probe reference inside the element and checks how it is read. Each
metadata attribute test checks that the normalized output is the same with
and without the attribute.

| Measure | AUDIT-4 vocabulary | Decided vocabulary | Script |
|---|---:|---:|---|
| Files normalized (of 8,890) | 1,281 | **8,889** | `tools/ingest.py` |
| Files refused | 7,609 (all unseen markup) | 1: SR 2016/225, `unread-href` | `tools/ingest.py` |
| Citation hrefs in refused files (of 568,298) | 243,958 | 2,172 (0.4%), all in SR 2016/225 | `vocab_survey.py`, `refusal_reasons.py` |
| Citation hrefs under unseen markup | 115,112 (20.3%) | **0** | `vocab_survey.py --vocabulary audit4` / `current` |
| Ids under unseen markup | 242,892 | 0 | `vocab_survey.py` |
| Unparsed id copies in the corpus index | 242,949 | 5,863, all in SR 2016/225 | `tools/corpus_index.py` |

The 1,281 files read before are byte-identical now. So are the 25 pilot Acts'
normalized JSON and generated Lean (82 files, `docs/review/pilot_same.py`
against the bench at 1b280c2's tree).

**Refusals keep every reason.** `UnknownMarkup.reasons` and the refusal
list's `reasons` hold every problem a file has, the vocabulary first and then
each element in document order. Before, the parser stopped at the first one.
Under the AUDIT-4 vocabulary SR 2016/225 lists `unseen-markup` (3 element
names, 6 attribute names) and then `unread-href` on its `quote.in`
(DLM6955623). Now it lists only the second (`docs/review/refusal_reasons.py`).
That `href` is a link the parser would drop, so the file stays refused.
`results/corpus/refusals.json` keeps its AUDIT-3 schema and adds a
`refusals` list, one row per file with its `reasons`
(`docs/review/compact_refusals.py`). All 139 files refused before for a
single name are read now.

**Regulation front and end matter.**

- `regulation` is an instrument root with `act`'s status rules:
  `instrument_status` reads `date.terminated`, `terminated` and `stage` on
  any root. Of the 5,897 regulations read, 4,868 are in force and 1,029 are
  not in force (`stage="not-in-force"`).
- `pursuant`, the enacting words, is host text, like an Act's long title and
  preamble. It is a site container (`body#pursuant`) with its own numbering
  scope.
  - Its empowering-provision references are host references. Of the 10,781
    citation hrefs under it, 11 are in old-regulation skeletons; the brief's
    10,770 are the rest.
  - Checked by reference id against the normalized output, every `extref`
    (4,890), `intref` (58) and `leg-title` (2,763) under it is host, except
    one `leg-title` in an `amends-note`. The 25 `amending-provision` links are
    in history notes, so they are non-host. 3,079 reference elements have no
    id to check by. `docs/review/vocab_counts.py` gives these figures.
- `promulgation` (issuing authority, Gazette date, administering office) is
  publication information: non-host, block `promulgation`. Its children
  `gazette-date` and `issue-authority` inherit that, which puts 4,755
  citation hrefs and 965 links outside the host.
- `gg`, `made`, `made.at`, `made.present` and `title.former` sit in the
  cover, which is non-host. None holds a reference.
- `sig.officer` (in the signature block) holds no reference.
- `authorisation` is a form's own words: host text, read through, with
  1,564 citation hrefs in 267 files.

**Explanatory notes** are non-host (block `explnote`; "not part of the
regulations"), and so are their six child elements. Counted on their own,
they hold:
- 10,935 `extref`, 3,458 `intref` and 2,962 `leg-title` hrefs;
- 15 `amending-provision` links;
- 4,688 Arbortext links.

By id, all 10,877 with an id are non-host.

**Instrument attributes repeated below the root** are metadata: `series`,
`gazette-only`, `imperial`, `sr.type`, `date.gazetted`, `date.signed`,
`rule-after`, `rule-before` and `auto.number`. There is one test for each.
- An empty label marked `auto.number="yes"` stays an empty label, as every
  empty label does.
- 2,200 of the 2,202 empty auto-numbered subprovision labels belong to their
  section's only subprovision, which is printed without a number. The other
  1,067 label `item`s, which the parser does not read as provisions, and two
  label lone schedules (`docs/review/vocab_counts.py`).

**Drafting-office attributes** (`date.instructed`, `instructing.office`,
`hard.copy.reprint`, `sonz`, `description`) are metadata. Once the files that
carry them on Parts are read, the corpus index classifies their ids again.
On the pilot (`docs/review/report_diff.py`, 1b280c2's index against this
one):
- The ITA s IQ 3 amendment row (DLM2226641, the note names Act 2009 No 34,
  the target is in act_public_2009_63) is an identifier-mismatch fault again:
  amendment faults 7 → 8, undetermined 1 → 0.
- The ERA dangling row's reason is back to "intref target is in another
  corpus instrument (not loaded)".

Everything else in the report is unchanged, except two kinds of rows that
now name the class of the copy in the other file instead of `unparsed`:
- 74 unverified external rows;
- 48 shared-id rows.

Lean claims are unchanged.

**`prospective.consolidation`** is `F` on all 3,685 occurrences, in 1,637
files: 556 Act roots, 1,077 regulation roots, and Parts, schedules and
explanatory notes. `F` says the version is not a prospective consolidation.
So whether the text is in force is decided as before, by the root's `stage`
and `date.terminated`. Any other value refuses the file (`unseen-value`). So
does a non-empty `prospective.consolidation.based.on` or `.base.version`,
which are empty in all 678 files that carry them.

**Arbortext link metadata.**
- Census (`docs/review/atidlm_census.py`):
  - 51,609 `atidlm:link` elements in 2,025 files, each with exactly one
    resource pair whose `atidlm:sourceXmlId` is the link's own
    `atidlm:xmlId`;
  - by the kind they stand for: 32,737 `extref`, 7,934 `leg-title`, 7,565
    `intref`, 3,373 `amending-provision`.
- The link stands where the reference element would be: 48,542 sit in a
  `citation`, 3,061 in a `history-note`. No link is inside, around or beside
  a reference element whose `href` carries its target. So every link is in
  the new class `link-metadata-only`: 51,609, plus one stray `resourcepair`
  in SL 2014/179's prov DLM4891492 (an `extref` to DLM142994).
- Every link classifies, so no file is refused for one.
- Each is read as a reference of kind `atidlm:link` with `ref_kind`
  `link-metadata-only` (`docs/review/vocab_counts.py`):
  - 40,758 host and 10,852 non-host;
  - they are counted, and their targets located, but they are not Lean
    claims or cross-reference findings.

Where the targets are:

| Link kind | Host target of the citing instrument | Other id of the citing instrument | Id of another corpus file | In no corpus file |
|---|---:|---:|---:|---:|
| `intref` (7,565) | 7,544 (live 7,391, repealed 150, expired 3) | 14 | 2 | 5 |
| `extref` (32,738) | 1 | 0 | 26,525 | 6,212 |
| `leg-title` (7,934) | 0 | 0 | 5,861 | 2,073 |
| `amending-provision` (3,373) | 15 | 0 | 1,880 | 1,478 |

The five `intref` links whose target is in no corpus file are four in SR
2006/50 (DLM370310 to DLM370312) and one in SR 2007/75 (DLM431868).

**Tests and gates.**
- 163 tests pass: 76 before, plus 87 vocabulary tests.
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts.
  29,645 internal and 2,085 external kernel claims; peak RSS 1,611 MB (ITA
  Part2).

These are structural checks, not legal advice.

## Queue 05 item 3: the full-corpus report, reconciled with Astra's baseline (8600dd4)

### The run

`tools/report.py` with the corpus index, over every normalized file: 8,889
instruments (SR 2016/225 is the one file the gate refuses). One process was
enough, so no chunks were needed:

```
python3 docs/review/peak_rss.py python3 tools/report.py <corpus-norm> \
    --corpus-index <corpus-ids.json.gz> -o <out>
rc 0  wall 36.2 s  peak 4.63 GiB
```

The full report is 10.5 MB of rows and is not committed. Its summary is
`results/corpus/report-summary.json` (`docs/review/report_summary.py`).
That file holds the counts of each list by scope, reason and citing-site
status. A second run gave a byte-identical report.

| Finding | All citing sites | Live citing sites |
|---|---:|---:|
| dangling | 341 (269 internal, 60 external, 12 Act citations) | 340 |
| repealed provision | 8,548 (2,075 internal, 6,469 external, 4 Act citations) | 8,170 |
| expired provision | 109 (74 internal, 35 external) | 106 |
| type mismatch | 294 (249 extrefs into their own instrument, 45 Act citations not at a root) | 294 |
| unverified external | 14,036: 13,375 nowhere in the corpus, 463 in SR 2016/225 (the refused file), 198 web addresses, 0 clashes | 14,034 |
| amendment faults | 91 | 86 |
| defined-term faults | 63 | 63 |
| duplicate labels | 1,047 rows, 141 `live` (below) | |
| host id clashes | 1 | |
| references with findings | 9,284 | 8,902 |

Host references read: 207,512 `intref` (206,739 at live sites), 170,012
`extref` (169,938) and 34,955 Act citations (34,947). There are 174,545
history-note amendment links. 168,436 resolve in a loaded instrument and
91 are faults. For 5,830 the target is nowhere and the note names an
instrument the corpus does not hold. For 162 the note names no single
instrument, and 26 hit only a non-host or non-target copy. 52 links are
named by the amending-leg title, which item 5 replaces. Until then the
report's own note ("Titles are never matched") is wrong on those 52.
(Queue 06 item 5, below: 146 of the 162 now name a local or private Act
outside the corpus, and 24 of the 174,545 links are in `amends-note`
elements, not history notes.)

### Reconciliation, reference by reference

`docs/review/corpus_reconcile.py` imports Astra's resolver unchanged from
`git archive 8600dd4 tools` (`tools/verify/links.py`: `Index`, `walk`,
`source_scope`). It runs that resolver over the corpus as Astra's
`baseline.py` does. Each `intref` and `extref` is then joined to Claude's
normalized reference at the same document position, with tag and href
checked:

- 8,889 files joined, 0 misaligned;
- 1 file not read by Claude (SR 2016/225);
- Astra's own counts reproduce `results/astra/dangling-baseline.json` at
  8600dd4 exactly, for every metric that file has.

The output is `results/corpus/reconcile-astra-8600dd4.json`. For every
difference it gives the cause, the tags of the targets, Claude's citing
sites, the part of the front matter where that applies, and three
examples.

Scopes are each side's own. Claude's "host" is a host reference at a live
or not-yet-in-force site, and "deleted site" is a host reference at a
repealed or expired site. **Astra on Claude's scope** is Astra's outcome
over exactly Claude's references for that row.

| Metric | Claude | Astra | Astra on Claude's scope | Astra's baseline (8600dd4) |
|---|---:|---:|---:|---:|
| host `intref` | 206,739 | 207,710 | 206,739 | 207,710 |
| host `intref`, truly absent | 73 | 73 | 73 | 73 |
| host `intref`, absent locally, found elsewhere | 107 | 110 | 110 | 110 |
| host `intref`, repealed target | 1,700 | 1,501 | 1,501 | 1,501 |
| host `intref`, repealed or revoked target | 1,700 | 1,708 | 1,700 | — |
| host `intref`, expired or spent target | 71 | 71 | 71 | — |
| host `intref`, target in quoted or amending text | 55 | 320 | 320 | 320 |
| host `intref`, target not a structural element | 31 | 17 | 37 | 17 |
| host `extref` | 169,938 | 162,444 | 169,938 | 162,444 |
| host `extref`, absent from the corpus | 10,241 | 9,694 | 10,241 | 9,694 |
| host `extref`, repealed or revoked target | 6,466 | 6,345 | 6,494 | — |
| deleted-site `intref` | 773 | 780 | 773 | 780 |
| deleted-site `extref` | 74 | 74 | 74 | 74 |

The 73 truly absent references are the same 73 on both sides, reference by
reference. They include SR 1980/215's DLM71432 and DLM71610, one row each.

Every difference, with its cause:

| Metric | Only in | Refs | Cause | Class |
|---|---|---:|---|---|
| host `intref` | Claude | 291 | in a convention's end matter (`conv.end`) set out in a schedule. Claude reads the scheduled convention as the instrument's text; Astra leaves out `conv.end` as end matter | definitional |
| host `intref` | Claude | 131 | in front matter: 85 in "made under" (`pursuant`) paragraphs, 46 in preambles. Claude reads both as host text; Astra leaves out `front` | definitional |
| host `intref` | Claude | 16 | in a signature block inside a schedule or form. Claude reads it as form text; Astra leaves out every `signature-block` | definitional |
| host `intref` | Astra | 1,409 | in SR 2016/225, which Claude's gate refuses (`quote.in` with an `href`) | definitional (gate) |
| found elsewhere | Astra | 3 | the target's only copy is quoted text in another instrument (Court Martial Appeals Act 1953 s 20(2); Sentencing Act 2002 s 137C(1), twice). Claude reports "target is quoted/amending text" and names the holder; Astra reports "found elsewhere". Both report the reference | definitional |
| repealed target | Claude | 198 | the target is revoked. Claude reads `revoked` as repealed (and `spent` as expired); Astra counts revoked separately | definitional |
| repealed target | Claude | 1 | front matter | definitional |
| repealed or revoked | Claude / Astra | 1 / 9 | front matter / SR 2016/225 | definitional |
| quoted or amending | Astra | 268 | the target is an amendment-schedule group (`schedule.amendments.group1`), e.g. "Part A" of the Fair Trading Act 1986's repeal schedule, cited from s 49(2). Claude has read the groups as the instrument's own structure since AUDIT-2. Astra's walk marks everything inside `schedule.amendments` as embedded. Astra's own list of structural kinds includes `schedule.amendments.group1` to `group3`, which its walk can then never return as structural | **bug (Astra)**, by Astra's own kinds |
| quoted or amending | Claude | 3 | the 3 "found elsewhere" references above | definitional |
| not a structural element | Claude | 20 | front matter: "made under" paragraphs that point at the explanatory note (17), a convention (2) or the end matter (1) | definitional |
| not a structural element | Astra | 6 | the target is the citing instrument's own root (`act` 3, `regulation` 3). Claude reads it as a reference to the whole instrument; Astra's structural kinds have no root | definitional |
| host `extref` | Claude | 7,951 | front matter: 7,824 in "made under" paragraphs, 126 in preambles, 1 in a long title | definitional |
| host `extref` | Claude | 35 / 29 | signature blocks in forms / convention end matter | definitional |
| host `extref` | Astra | 521 | SR 2016/225 | definitional (gate) |
| host `extref` | Claude | 1 (now 0) | inside struck-out words (SR 1999/238 form EA 4). Claude read them as host text | **bug (Claude), fixed here** |
| absent from the corpus | Claude / Astra | 571 / 24 | front matter (562 "made under", 9 preamble) / SR 2016/225. In the shared scope the two sets are identical | definitional |
| `extref` repealed or revoked | Claude | 149 / 2 | "made under" paragraphs / convention end matter | definitional |
| `extref` repealed or revoked | Claude | 1 | the target is an amendment-schedule group, as above | **bug (Astra)** |
| `extref` repealed or revoked | Astra | 18 | the target is in SR 2016/225. Claude cannot read its status ("target id in an unloaded corpus instrument"); all 463 such rows point into that file | definitional (gate) |
| `extref` repealed or revoked | Astra | 11 | the target is the long title of a repealed Act. Claude reports "href points at a non-target element (kind long-title)"; Astra checks deletion status before element kind | definitional |
| `extref` repealed or revoked | Astra | 2 | SR 2016/225 | definitional (gate) |
| deleted-site `intref` | Astra | 7 | SR 2016/225 | definitional (gate) |

One naming point, not a count: a reference in a labelled paragraph of a
preamble or "made under" paragraph carries the site `body:<label>` (1,647
of the 7,951 front-matter extrefs). The container is not named, so "(b)"
of a preamble reads like a body provision "b". This is Astra's request 1
(own numbering spaces for long titles and front matter), not done here.

### The bug, fixed: struck-out words

The corpus has 7,725 `struckoutwords` elements. All but one are empty
markers. The exception is the Extradition Regulations 1999 (SR 1999/238)
form EA 4: "any officer or
security officer within the meaning of
`<struckoutwords>`section 3(1) of the Corrections Act
2004`</struckoutwords>`". Words an amendment struck out are not current
text, so a reference in them is not the instrument's reference.
`struckoutwords` is now a non-host block (`struck-out`). `insertwords`
stays host text (AUDIT-4 item 6).

- Normalized corpus before and after (`diff -rq`): one file differs,
  DLM289932.json (SR 1999/238). One reference in it changed: ref 46, from
  `host: true`, `operative` to `host: false`, `struck-out`.
- Report (`docs/review/report_diff.py`): every list and every summary
  value is the same, because the reference had no finding.
  `reference_counts` loses one host `extref` (170,013 → 170,012).
- Duplicates: unchanged, 1,047 rows and 141 `live` (`dup_join.py`).
- Test: `test_struck_out_words_are_not_the_host`. A reference inside
  struck-out words is non-host; one inside `insertwords` is host; an
  empty marker changes nothing.

Two labels in `reference_counts` are also corrected:

- `atidlm:link` and the stray `resourcepair` (item 2) had the role
  "unknown". They are now "link metadata", not checked.
- `amending-provision` said "in history notes, never host text". The
  corpus has 127 in host text: 114 in bodies, 13 in schedules. 58 are in
  the Taxation (International Taxation, Life Insurance, and Remedial
  Matters) Act 2009 alone; one is in SR 2008/125's "made under"
  paragraph. The label now says that outside history notes they are
  counted but not checked. The committed fixture report changes in that
  one line.

### Duplicates, restated with the kinds from queue 03

`docs/review/dup_corpus.py` over all 8,890 files. In each run, 8,889 are
read; SR 2016/225 is refused even with the gate off.

| Kind | c88297e | AUDIT-4 item 1 | fcf050a request 3 | now (item 2, and item 3's fix) |
|---|---:|---:|---:|---:|
| live | 412 | 228 | 185 | **141** |
| reused after repeal | 459 | 459 | 459 | 459 |
| all repealed | 50 | 49 | 49 | 49 |
| parallel text | 213 | 213 | 213 | 213 |
| alternatives | 0 | 2 | 2 | 2 |
| note-mark | — | 148 | 148 | 148 |
| unlabelled | — | 35 | 35 | 35 |
| **rows** | **1,134** | **1,134** | **1,091** | **1,047** |

From fcf050a to now, 44 live rows go and nothing else changes
(`docs/review/dup_join.py`). `docs/review/dup_explnote.py` checks each of
the 44: in all 44, one of the two labels is in the regulation's
explanatory note. Item 2 made the explanatory note non-host, so it
numbers on its own. The rows by file:

- 21 in SR 2018/154 (Overseas Investment Amendment Regulations 2018)
- 10 in SR 2020/162
- 8 in SR 2020/110
- 3 in SR 1993/34
- 2 in SR 2023/70

In SR 1993/34 and SR 2023/70 the other label is in the "made under"
paragraph.

Astra's 20 hand-checked groups (`fixtures/astra/duplicate-checks.json`,
read with `git show`), found among the rows by
`docs/review/dup_astra20.py`. A group is matched by the element at its
`first_element` position, by label and by id:

| Astra's verdict | Groups | Live at c88297e | Live at fcf050a | Live now |
|---|---:|---:|---:|---:|
| true duplicate | 6 | 6 | 6 | **6** |
| tool error | 12 | 12 | 6 | **4** |
| undetermined | 2 | 2 | 1 | **1** |

All 6 true duplicates stay `live`. Two tool errors are new this time,
both explanatory-note collisions: SR 1993/34, whose "made under"
paragraph and explanatory note each have an (a), and SR 2018/154. The 4
tool errors still live:

- the Law Reform Act 1936 long-title list against s 1;
- the Māori Television Service Act 2003 recitals, Māori and English
  restarting at 1 in one preamble block;
- the Building Regulations 1992 "Clause" labels;
- the Employment Court "To" lines (2 rows).

These are Astra's requests 1 to 3 at fcf050a, not done here. The
undetermined one still live is the Family Proceedings Rules 1981 form,
two paragraphs that both start at 1.

The 141 live rows are in 60 files: 53 in forms, 42 in bodies, 39 in
schedules, 4 in preambles and 3 in table cells. Twelve of them are
Astra's checked groups above (6 true duplicates, 5 tool-error rows, 1
undetermined). The other 129 have not been checked by hand. The Family
Court Rules 2002 hold 25 of them, all in forms. So live has fallen from
412 to 141. It is not yet at Astra's 6: Astra's three open requests
would remove 5 more rows, and the other 129 rows need hand checks first.

### Gates

- Tests: 164 pass (163 before, plus the struck-out words test).
- Pilot (`docs/review/pilot_same.py` against item 2's run): 82 of 82
  files identical. That is 25 normalized JSON files, 56 Lean files and
  `Checked.lean`; the pilot has no struck-out words with content.
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts.
  29,645 internal and 2,085 external kernel claims; peak RSS 1,683 MB (ITA
  Part3).

These are structural checks, not legal advice.

## Queue 05 item 4: the full corpus in Lean

### The run

`docs/review/bench_corpus.py` is `bench_pilot.py` for the whole corpus. It
uses the same `Lean` runner:

- the real `lean` binary, one process at a time;
- a process is killed past 6,144 MB resident (polled every 0.2 s) or after
  1,800 s.

Generation is streamed, one instrument in memory at a time, with the
generator's own functions, and with the corpus index as the report uses it.
On the pilot, the streamed generator writes the same 56 files as
`nzlaw.generate.generate`, byte for byte (`--check-against`).

The input is the normalized corpus of item 3: 8,889 instruments, 2,992 Acts
and 5,897 secondary instruments (SR 2016/225 is refused at ingest). That
makes 17,794 modules: a data module and a check module per instrument, plus
16 check parts (13 in Acts, 3 in regulations). Acts come first:

| Phase | Jobs | Data modules | Check modules | rc 0 | Lean wall time |
|---|---|---:|---:|---:|---:|
| Acts | 0 to 6,425 | 3,421: the 2,992 Acts and the 429 secondary instruments they cite | 3,005: 2,992 and 13 parts | 6,426 | 3,502.7 s |
| secondary | 6,426 to 17,793 | 5,468 | 5,900: 5,897 and 3 parts | 11,368 | 3,575.1 s |

Where it stopped:

- **Run 1** had a 1.8-hour limit (`--max-hours 1.8`). It stopped cleanly
  and printed: `stopped: --max-hours 1.8 reached before job 16400 of 17794
  (Gen/Check/Lms118284)`. By then every Acts job was done (6,426), and so
  were all 5,468 secondary data modules and 4,506 of the 5,900 secondary
  check modules. No module had failed.
- **Run 2** resumed from the ledger (`build.jsonl`) at job 16,400. It did
  the other 1,394 and recorded the run complete.
- **One module was built again.** Runs 1 and 2 read the corpus as
  normalized before 5fcdf53's struck-out fix. The fixed corpus changes one
  Lean file: the check module of the Extradition Regulations 1999 (SR
  1999/238). It loses one `ExtRef`, the claim made by the struck-out words
  in form EA 4 (`schSchedule#form:EA 4` → DLM294857). That module was built
  again (`--rerun Gen/Check/Dlm289932`): rc 0. Then all 17,794 built
  sources were compared with what 5fcdf53's code generates from the fixed
  corpus. None differ.

### Results

From `results/corpus/lean-build-summary.json` as committed then. Queue 09
item 5 (below) replaced it with the 8,890-file build.

- **Every module rc 0.** All 17,794 modules returned 0. None was killed by
  the memory guard, none timed out and none was skipped. So there is no
  failure to name.
- **All 8,889 instruments fully checked**, meaning every check module and
  part returned 0.
- **Kernel claims.** There are 207,512 `IntRef` claims, one for each host
  `intref` the report reads. This build made 190,930 `ExtRef` claims. That
  is the 170,012 host `extref` plus the 34,955 Act citations, less the
  14,036 unverified ones (nowhere in the corpus, in SR 2016/225, or web
  addresses), less one Act citation with an empty href. These are all the
  claims generated. Queue 05 item 5 (below) added one claim, the Maori
  Purposes Act 1981's extref that became dangling. So
  `lean-build-summary.json` recorded 190,931 (14,035 unverified) until
  queue 09 item 5 rebuilt the corpus at 8,890 files, with 191,965 claims.
- **Wall time.** The 17,794 `lean` processes, run one at a time, took
  7,077.8 s of wall time (1 h 58 min) and 5,094.0 s of CPU. These totals
  count the first row of the two modules built again. Counted by the latest
  row, as the summary counts, they are 7,078.6 s and 5,094.2 s
  (`docs/review/build_ledger.py`, queue 09 item 5). The median
  module took 0.3 s and 39 took over 5 s. Generation and the runner's own
  overhead are not included. Other Python work ran on the machine at the
  same time (never a second `lean`). So the slowest walls include waiting:
  the Food Act 2014 took 21.5 s for 7.6 s of CPU, and the Fast-track
  Approvals Act 2024 took 18.4 s for 7.2 s.
- **No `sorry`, `axiom` or `native_decide`** outside comments in any of
  the 17,794 generated files.

The ten largest peaks (macOS `ru_maxrss`) are all under a third of the
6,144 MB guard:

| Module | Instrument | Peak RSS | Wall |
|---|---|---:|---:|
| Gen/Check/Dlm147087 | Oranga Tamariki Act 1989 | 1,889 MB | 12.2 s |
| Gen/Check/Dlm6292900 | Financial Markets Conduct Regulations 2014 | 1,823 MB | 10.6 s |
| Gen/Check/Lms170674 | Education and Training Act 2020 | 1,783 MB | 12.3 s |
| Gen/Check/Dlm2136500 | Search and Surveillance Act 2012 | 1,760 MB | 9.8 s |
| Gen/Check/Dlm142994 | Family Court Rules 2002 | 1,737 MB | 7.8 s |
| Gen/Check/Dlm1512300/Part3 | Income Tax Act 2007 | 1,653 MB | 12.1 s |
| Gen/Check/Dlm6783102/Part1 | Social Security Act 2018 | 1,565 MB | 9.6 s |
| Gen/Check/Dlm1512300/Part4 | Income Tax Act 2007 | 1,556 MB | 8.5 s |
| Gen/Check/Dlm1400100 | Taxation (International Taxation, Life Insurance, and Remedial Matters) Act 2009 | 1,532 MB | 12.4 s |
| Gen/Check/Dlm7309400 | Health and Safety at Work (Hazardous Substances) Regulations 2017 | 1,521 MB | 7.5 s |

### Gates

The gates ran on the committed tree (5fcdf53 and this item's files).

- Tests: 164 pass.
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts.
  29,645 internal and 2,085 external kernel claims; peak RSS 1,614 MB (ITA
  Part3).

These are structural checks, not legal advice.

## Queue 05 item 5: amendment links named by structure only (M13)

### What changed

35e8ac5 (AUDIT-4 item 8, above) named the instrument of a history note
with no identifier by its `amending-leg` title. That fallback is gone, and
no title is matched anywhere now. This closes "M13 by title" under the
queue-04 addendum's "Not done here". A note names its amending instrument
by structure only:

- **Its one identifier**: "(2019 No 4)", "(SR 1999/238)", "(LI …)" or
  "(SL …)", as before. A note with two or more identifiers names nothing,
  as before. That holds even when the note also links a root id, as 13
  corpus notes do.
- **With no identifier, the one instrument whose root id the note links.**
  The links read are the href of a `leg-title`, and the href of any element
  inside a `citation` other than the `amending-provision` itself. A link
  names an instrument when it is the root id of a loaded instrument or of a
  corpus file (from the corpus index). Links to two instruments name
  nothing, and so do links that are not root ids.

Each amendment link now carries those hrefs, in `note_cited_hrefs` (which
replaces `note_amending_legs`). `amendment_chains.named_by` counts
`identifier`, `cited root` and `nothing`. A fault named by a root carries
`note_cited_root`.

**Absent external references now use Astra's `cited_root` evidence.** Take
an `extref` whose id is nowhere in the corpus. It may sit in a New Zealand
`citation` whose `leg-title` hrefs give exactly one root id
(`citation_titles` on the reference). A nested citation gives none, and so
do two leg-titles or a leg-title with no href. With one root id, the
reference is attributed to that instrument (basis `cited-root`):

- if that instrument is loaded, the reference is dangling
  (`absent-from-named-instrument`) and is an `ExtRef` claim;
- if it is a corpus file that is not loaded, the reference stays
  unverified and names the instrument, with evidence `cited-root`.

This needs a corpus index. Without one, "nowhere" means only "in no loaded
instrument".

Astra's M20, M21 and M33 were closed in queue 03 (6a4e16a). They are
unchanged here.

### Effect

Before is 85be3cf, after is this item. Both use the same corpus index.

| Amendment links | Pilot (25 Acts) | Corpus (8,889 instruments) |
|---|---:|---:|
| all | 30,371 | 174,545 |
| named by one identifier | 30,176 | 172,956 |
| named by an amending-leg title (before) | 8 | 52 |
| named by a cited root (after) | 0 | 0 |
| naming nothing | 187 → 195 | 1,537 → 1,589 |
| faults | 8 | 91 |

Every amendment outcome count is the same before and after, pilot and
corpus. None of the title-named links was a fault, and a link that resolves
needs no name. The title-named links are now counted as naming nothing.

The new rule names nothing in the real corpus.
`docs/review/note_roots.py` reads every history note in the corpus XML
that holds an amending-provision link. It finds 1,465 notes with no
identifier, holding 1,496 links. None of them has a `leg-title`, a
`citation` or an Arbortext leg-title link to a root id. The rule is there
for notes that do link their instrument, as the tests show.

`cited_root` changes one corpus reference: Astra's one host case. The
Maori Purposes Act 1981, s 10 (`body:10`), cites "14(2)" as
`extref href="DLM202952"`. That sits in a citation whose leg-title links
DLM202921, the root of the Maori Land Amendment and Maori Land Claims
Adjustment Act 1926. DLM202952 is nowhere in the corpus. The 1926 Act is
loaded, so the reference is now dangling: it is absent from the instrument
its citation names. It was unverified ("nowhere in the corpus"). The
corpus report moves by that one row: dangling 341 → 342 (live 340 → 341),
unverified 14,036 → 14,035 (`results/corpus/report-summary.json`). Nothing
else in the report changes.

In Lean, the Maori Purposes Act 1981 check module gains that `ExtRef`. Its
kernel claim is `extProvWith .absent dlm53323_exts = [("body:10",
"DLM202921#DLM202952")]`. Generated from this item's code, the corpus
differs from item 4's built sources in that one file. It was built again
with `bench_corpus.py --rerun`: rc 0, 314 MB. All 17,794 sources then
match this item's code byte for byte. Every module returns 0, and the
claims are now 207,512 `IntRef` and 190,931 `ExtRef`: queue 05 item 4's
190,930 plus this one (`results/corpus/lean-build-summary.json`, at 8,889
files; queue 09 item 5 gives the 8,890-file build).

The normalized JSON changes only in the three keys.
`docs/review/norm_fields_diff.py` drops `note_amending_legs`,
`note_cited_hrefs` and `citation_titles` and compares the rest:

- 8,889 of 8,889 corpus files are otherwise identical. 179,138 link
  records carry `note_cited_hrefs` (2,821 non-empty), and 4,066 `extref`
  carry `citation_titles`.
- On the pilot, 25 of 25 files are otherwise identical. 30,441 link
  records (1,678 non-empty) and 17 `extref` carry the new keys. The 56
  pilot Lean files and `Checked.lean` are identical
  (`docs/review/pilot_same.py`).

### Astra's 50 probes

Astra's `tools/mutation/review.py` at 35b8fd4 was taken by `git archive`,
read-only, and run with `--numbering` against this tree. Its output is
`results/review/mutations-astra-35b8fd4.json`. Two runs gave identical
output.

| Probes | Caught |
|---|---:|
| M1 to M34 | 33 of 34 (55 of 56 injected) |
| M35 to M50 (`--numbering`) | 16 of 16 |

**M13 is missed by design.** The probe's history note links its control
Act only by text: `<amending-leg>Mutation Act 2001</amending-leg>`, with
no href, no `leg-title`, no `citation` and no "(2001 No N)". Under the
brief's rule ("structure only, never titles") such a note names no
instrument. The broken link is counted under "nowhere; the note names no
single instrument" (unnamed +1). It is not reported as a fault, and
`review.py` reads only the fault list. The same probe with the title in a
`leg-title href` to the Act's root, or in a `citation`, is a dangling
fault named by `cited root` (the tests below).

On real data, M13 is still caught where the note has an identifier.
`docs/review/m13_real.py` points one Crimes Act note's amending-provision
link at a fresh id. That note is "… by section 13 of the Crimes Amendment
Act 2019 (2019 No 4)". The result is amendment faults 0 → 1, named by
identifier "Act 2019 No 4": "the instrument the note names is in the
corpus and carries no element with this id".

### Tests

- `test_m13_a_note_with_no_identifier_is_named_by_structure_only`
  replaces the title test.
  - The probe note's title names nothing: `named_by` is identifier 4,
    cited root 0, nothing 1, and the outcome is unnamed 1.
  - With a `leg-title href` to the Mutation Act's root, the link is a
    dangling fault named by `cited root`. A `citation` href does the same.
  - Controls: a link to an element the Act has resolves. Roots of two
    instruments name nothing, and so does an href that is not a root. A
    note with an identifier is named by the identifier, whatever root it
    links.
- `test_an_absent_extref_is_named_by_its_citations_root`.
  - With the corpus index and the named Act loaded, the reference is
    dangling (`absent-from-named-instrument`, basis `cited-root`) and is
    in the Lean `ext_dangling` list.
  - Without an index, it is unverified and unnamed.
  - With the Act in the corpus but not loaded, it is unverified and names
    the Act.
  - Controls: two leg-titles, a leg-title with no href, a nested citation
    and a non-root href all give basis `none`.

### Gates

- Tests: 165 pass. That is 164 before, less the title test, plus the two
  above.
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts.
  29,645 internal and 2,085 external kernel claims; peak RSS 1,708 MB (ITA
  Part2).

These are structural checks, not legal advice.

## Queue 05 item 6: amendment chains (dates, deletions, versions)

### What is checked

`tools/nzlaw/chains.py` reads the history notes the parser keeps on each
provision. Its findings are descriptive. They are listed in the report
(`amendment_chain_findings`, with the note's text as the excerpt). They
are not Lean claims and not counted as faults.

**Which notes are read** (added by queue 09 item 3, AUDIT-7 section 5).
The parser files a note under the nearest enclosing provision record
(`prov`, `subprov`, `label-para`; `nearest_host` in
`tools/nzlaw/parse_xml.py`). The checks read only notes filed under a host
provision. None of the three checks reads a note outside every host
provision. These are:

- the notes of Parts, subparts and schedules, and of schedule paragraphs
  and forms, which make no provision record;
- the notes of the body element itself;
- the notes in end-matter copies of other instruments;
- the notes in the front matter (cover, long title, preamble);
- the notes in non-host text, including non-operative matter.

The cross-review counted 19,752 such notes in the 8,889 files read then
(`docs/review/ASTRA-35b8fd4.md`, section 4.1, with a table by holder):

- 12,317 in schedules;
- 6,395 on Parts, subparts and the body element;
- 666 in end-matter copies;
- 374 in the front matter.

The report now gives the count, as
`amendment_chains.chain_checks.notes_outside_provisions`. Over the 8,890
files, 20,068 of 186,767 history notes (10.7%) are outside provisions, and
166,699 are read:

| | Notes outside provisions |
|---|---:|
| the cross-review's count, 8,889 files | 19,752 |
| SR 2016/225, read since queue 07 item 0 (851 notes, 631 on provisions) | +220 |
| notes of provisions that became non-operative matter, non-host since `39efc2b` | +96 |
| **now, 8,890 files** | **20,068** |

The extract has every one of the 186,767 notes as a `note` row (19,347 of
them with no enclosing `prov`, so `provision_id` is null). The chain checks
still read only the 166,699.

1. **Dates.** A note's commencement date is the first date in its
   `amendment-date`, or with none, "on d Month yyyy" in its text. A "with
   effect on" date is retrospective and never used. Ten corpus notes mark
   that retrospective date as their `amendment-date` ("inserted (with effect
   on 25 October 1989), on 19 December 1995"). For those, the text's "on"
   date is used.
   - **commencement**: the note has no such date.
   - **assent** / **signature**: the date is before the amending
     instrument's assent (an Act's `date.assent`) or signature (secondary
     legislation's `date.signed`). The amending instrument is the corpus
     work of the note's single identifier, or with none, the one corpus file
     holding its amending-provision link. (Since queue 09 item 1, below, an
     identifier binds only when the link or the note's text bears it out.)
     The corpus index now records each
     root's dates (`tools/corpus_index.py`, `dates`). Rebuilt, the index is
     otherwise identical to item 5's: same ids, history, works and file
     entries. All 2,992 Acts have an assent date. 5,422 of 5,898 secondary
     instruments have a signed date.
   - **after-version**: the date is after the version's `date.as.at`.
2. **Deletions.**
   - **deleted-unrecorded**: a provision marked repealed, revoked, expired
     or spent has no note recording a deletion that names it. A name counts
     if it names the provision, one containing it, a list or range holding
     it ("Sections 26 to 28", "Subsections (1)-(4)"), or a Part with the
     sections it comprises. PCO copies "Part 1 (sections 2 to 60) was
     repealed" onto each of those sections, and the note's
     `amended-provision` holds only "1". Notes on the provision and those
     above it are read first, then every note in the instrument. The parser
     keeps the notes of provisions, not those of Parts and schedules. So a
     deleted provision inside a deleted Part or schedule with no note of its
     own is counted as not checked, not as a finding.
   - **deletion-live** / **deletion-missing**: conversely, a note recording
     a deletion names provisions that the text marks deleted (themselves or
     through a container). A later note (by date) that inserts or replaces
     them also counts. Otherwise the provision is in force (live), or not
     in the text (missing). A subsection missing from a repealed section is
     not a finding: the section's repeal removed it.
   - Names are read as label paths ("Section 24(2)(ka)", "DB 55(3)",
     "Schedule 1 clause 3(2)", "Schedule clause 9" in an unlabelled schedule,
     "This section"), lists, ranges, and Parts that list their sections.
     Older forms are read too: "Subsection 2(1)" (absolute), "Subsection 6"
     (the holder's), "Section 18(1) proviso paragraph (b)". A bare
     "Repealed, as from …" names its holder, but only when the holder is
     itself marked deleted. On a provision in force, such a note can be
     about a subsection (Forests Amendment Act 1960 s 2). Definitions,
     headings, "This Act" and "Second section 30A" are not read, and are
     counted as such.
3. **Versions.**
   - **not-monotone**: the dates of one provision's amendment notes, in
     document order, are neither all rising nor all falling. PCO lists the
     note that made the current text first ("inserted", "replaced",
     "renumbered"), then the amendments, newest first in recent versions and
     oldest first in older ones. So the sequence leaves out notes that
     insert, replace or delete, PCO's editorial changes and commencements
     ("sections 8 to 21 brought into force").

### Results

From this item's code over item 5's normalized JSON (pilot and corpus),
with the rebuilt index.

| | Pilot (25 Acts) | Corpus (8,889 instruments) |
|---|---:|---:|
| history notes on provisions | 28,478 | 166,164 |
| **commencement**: no date | 20 | 210 |
| checked against the amending instrument's date | 27,927 | 150,251 |
| &nbsp;&nbsp;assent / signature | 27,902 / 25 | 129,240 / 21,011 |
| &nbsp;&nbsp;found by identifier / by link holder | 27,762 / 165 | 149,302 / 949 |
| not checked: identifier outside the corpus | 490 | 12,151 |
| not checked: amending instrument with no signed date | 0 | 2,333 |
| not checked: no identifier and no link; several identifiers; no single link holder | 40; 0; 1 | 610; 501; 108 |
| **assent**: before the Act's assent | 61 | 255 |
| **signature**: before signature | 0 | 3 |
| **after-version** (of which PCO editorial changes) | 6 (6) | 375 (281) |
| deleted provisions | 2,700 | 24,086 |
| &nbsp;&nbsp;recorded on it or above / elsewhere in the instrument | 2,687 / 0 | 23,509 / 2 |
| &nbsp;&nbsp;not checked: in a deleted Part or schedule | 0 | 37 |
| &nbsp;&nbsp;**deleted-unrecorded** | 13 | 538 |
| &nbsp;&nbsp;&nbsp;&nbsp;no note at all on it or above | 11 | 434 |
| &nbsp;&nbsp;&nbsp;&nbsp;a deletion note whose name is not read | 1 | 50 |
| deletion notes | 4,165 | 28,189 |
| &nbsp;&nbsp;naming deleted provisions | 2,524 | 22,596 |
| &nbsp;&nbsp;restored by a later note | 0 | 2 |
| &nbsp;&nbsp;**deletion-live** | 1 | 61 |
| &nbsp;&nbsp;**deletion-missing** | 1 | 24 |
| &nbsp;&nbsp;not checked (name not read; names another provision; schedule Part; two provisions on the path) | 1,639 | 5,506 |
| amendment sequences (falling / rising / constant) | 1,049 (849 / 1 / 199) | 7,366 (5,832 / 88 / 1,437) |
| **not-monotone** | 0 | 9 |
| findings | 102 | 1,475 |

The not-checked reasons are counted one by one in
`amendment_chains.chain_checks` (report and `report-summary.json`).
Queue 06 item 5 (below) reads local and private Act identifiers, which
moves the corpus column: 150,248 dated (946 by link holder), identifier
outside the corpus 12,392, no identifier and no link 472, no single link
holder 8. In the pilot: 491 outside the corpus, 0 with no single holder.

What the findings are, from the hand-check and the samples:

- **assent**: mostly retrospective provisions, for example tax Acts that
  apply "as from" a date before assent. They are listed, not called
  defects.
- **deleted-unrecorded**: 356 of the 434 with no note at all are in six
  Statutes Amendment Acts (1936, 1940 and 1945–1948). Their sections are
  marked repealed with an empty body, and no history note sits on them,
  their Part or the Act. In the pilot, 11 of the 13 have no note at all:
  ITA schedule 28 and 29 items and Companies Act schedule 4.
- **deletion-live**: 37 of the 61 are Misuse of Drugs Amendment Act 2005
  sections, each with "repealed, on 18 July 2013" and no `deletion-status`.

Each fix made while building the check moved the corpus counts by a known
amount.

- Counting a deletion as recorded only when a note names the exact
  provision gave 2,091 unrecorded. Reading Parts with their sections,
  ranges, lists, "This section", unlabelled schedules and old notes
  without a colon brought this to 604.
- Not checking provisions in deleted Parts or schedules took it to 567.
- Reading the further old forms took it to 538.
- Leaving editorial, renumbering and commencement notes out of the
  sequences took not-monotone from 13 to 9.

### Hand-check of 20

`docs/review/chain_handcheck.py` picks 20 corpus findings: evenly spaced
within each check, in a fixed order. For each, it reads the instrument's
PCO XML directly, without the parser. It records the note's text (found by
id), the holder's and its ancestors' `deletion-status`, and what the check
rests on:

- for assent and signature, the amending instrument's root date, read from
  that instrument's own XML file;
- for after-version, the root `date.as.at`;
- for deleted-unrecorded, every note on the holder and above it;
- for the converse checks, the holder's labelled descendants.

Output: `results/review/chain-handcheck-corpus.json`.

| # | Check | Instrument, provision | What the XML shows | Verdict |
|---|---|---|---|---|
| 1 | assent | Conservation Act 1987 s 33 | "amended, on 1 July 1989" by the Public Finance Act 1989; its `date.assent` 1989-07-26 | as reported (retrospective) |
| 2 | assent | Taxation (Maori Organisations, …) Act 2003 s 75 | "Subsection (24) was repealed, as from 26 March 2003" by 2003 No 122, assent 2003-11-25 | as reported (retrospective) |
| 3 | assent | GST Amendment Act (No 2) 1995 s 3 | "substituted, as from 11 August 1995" by 1996 No 159, assent 1996-09-02 | as reported (retrospective) |
| 4 | signature | Retirement Villages Act 2003 s 2(1) | in force 1 May 2007 by SR 2006/296; that order's `date.signed` is 2008-09-25 | as reported; a signed date after the order's own year and use looks like a metadata error |
| 5 | signature | Court Martial Appeals Act 1953 s 1(2) | in force 1 March 1955 by SR 1955/41, `date.signed` 1955-04-04 | as reported |
| 6 | commencement | Official Information Amendment Act 1987 s 7 | "Subsection (1) was repealed by section 57(2) of the … Act 1987": no date | as reported |
| 7 | commencement | Statutes Amendment Act 1936 s 3 | "The words Her Majesty have been updated for the words His Majesty.": no date | as reported |
| 8 | after-version | Fireguards Regulations 1958 r 7 | version as at 1970-12-31; "replaced, on 1 January 1971" | as reported |
| 9 | after-version | Taxation (Relief, Refunds and Miscellaneous Provisions) Act 2002 s 52 | `date.as.at` 2002-10-17 on a file whose note repeals Part 1 "as from 1 April 2005" | as reported |
| 10 | after-version | National Water Conservation (Rakaia River) Order 1988 cl 2 | as at 2023-12-23; PCO editorial change on 24 September 2025 | as reported (editorial) |
| 11 | deleted-unrecorded | Lawyers and Conveyancers Act (Lawyers: Conduct and Client Care) Rules 2008, schedule | an unlabelled provision, revoked; no note on it or above | as reported |
| 12 | deleted-unrecorded | Statutes Amendment Act 1946 s 33 | repealed, empty body; no note on it, its Part or the Act | as reported |
| 13 | deleted-unrecorded | Dairy Industry Restructuring Act 2001 s 98(1)(b) | (b) repealed; the notes on s 98 say "(b): replaced, on 27 July 2012" and "does not apply on and from 30 November 2012" | as reported |
| 14 | deleted-unrecorded | Te Ture Whenua Maori Act 1993 s 30A | "Second section 30A: repealed, on 26 September 2004" | **reader limit**: the note exists, and "Second section 30A" is not read (counted as a deletion note not read) |
| 15 | deletion-live | Cadastral Survey Act 2002 s 50 | "Section 50: expired, on 2 June 2003, by section 51."; no `deletion-status` | as reported |
| 16 | deletion-live | Misuse of Drugs Amendment Act 2005 s 45 | "Section 45: repealed, on 18 July 2013"; no `deletion-status`; as at 2013-07-18 | as reported |
| 17 | deletion-missing | Income Tax Act 2007 s EX 20C | the note repeals EX 20C(9B); the section has (9) and no (9B) | as reported |
| 18 | deletion-missing | Resource Management Amendment Act 1993 s 87 | "Section 87(b) was repealed"; s 87 has no labelled parts and is not marked deleted | as reported |
| 19 | not-monotone | Fisheries (Challenger Area Commercial Fishing) Regulations 1986 r 12A(3)(c) | three "amended" notes dated 2020, 1992, 2008 in that order | as reported |
| 20 | not-monotone | Forests Act 1949 s 64(5) | 1993, 1996, 1987 | as reported |

19 of 20 are as reported, and 1 is a reader limit. Earlier rounds of the
same script, on the code before the fixes above, found three problems:

- Crown Forest Assets Act s 2(1): an `amendment-date` holding the
  retrospective date. The fix is the date rule above; it removed 6 assent
  findings.
- Financial Service Providers Act sch 1AA cl 2: "ceased to apply" was
  counted as a deletion, but the clause stays in the text. It is no longer
  counted (1 note).
- Auckland City Endowments and Reserves Act 1875 sch 2 cl 1: the deletion
  is recorded on the repealed schedule, whose notes the parser drops. Such
  provisions are now not checked.

### Machine-readable output, for Astra's E3

- `results/corpus/amendment-chain-findings.jsonl.gz` holds the 1,475
  corpus rows, one JSON object per line. Each has a stable `key`:
  instrument id, check, holder path, and note id or amended provision.
  Rows are sorted by key, and the gzip is deterministic: two runs give the
  same bytes. It is written by `docs/review/chain_rows.py`.
- Row fields:
  - every row: `instrument_id`, `instrument_title`, `check`, `reason`,
    `holder_id`, `holder_path`, `holder_status`; and, for a single note,
    `note_id`, `note_date`, `excerpt`;
  - assent and signature: `amending_work_id`, `amending_title`,
    `amending_found_by`, `amending_assent_date` or
    `amending_signature_date`;
  - after-version: `version_as_at`, `operation`;
  - deleted-unrecorded: `deletion_status`, `notes_above`,
    `deletion_notes_above`, `deletion_notes_not_read`;
  - deletion-live and deletion-missing: `named_path`, and `named_status`
    for deletion-live;
  - not-monotone: `amended_provision`, and `notes` (each note's id, date and
    excerpt).
- `results/corpus/report-summary.json`, `amendment_chains.chain_checks`,
  gives every count in the table above, including what was not checked
  and why. Apart from the chain keys and the todo text, the summary is
  identical to item 5's.

To reproduce (paths outside the repo are the corpus and scratch):

```
python3 tools/corpus_index.py CORPUS_XML --manifest MANIFEST -o IDS.json.gz
python3 tools/report.py CORPUS_NORM --corpus-index IDS.json.gz -o REP
python3 docs/review/report_summary.py REP/report.json results/corpus/report-summary.json
python3 docs/review/chain_rows.py REP/report.json results/corpus/amendment-chain-findings.jsonl.gz
python3 docs/review/chain_handcheck.py REP/report.json CORPUS_XML IDS.json.gz -o results/review/chain-handcheck-corpus.json
```

**What I read of Astra's.** I did not read Astra's E3 code or outputs. While
looking for the auditor's own numbers, I did read lines 62–76 of
AUDIT-6.md. Lines 63 and 65 summarize Astra's E3 counts: for example 1,254
"date inversion" rows, and 330 bindings before assent. The definitions here
come from the corpus surveys and hand-checks above. They differ from
Astra's: for one, the version check accepts either order and leaves out the
note that made the text. Reconciling the two is item 8's job.

**The auditor's numbers.** The AUDIT-5 pilot pass (27,732 identifier
matches, 7 mismatches, 292 nowhere) is about amendment links: item 5's
outcome counts, which this item does not change. AUDIT-6 withdraws its
"175 without exactly one identifier", because its regex missed SL
identifiers.

### Tests

`tests/test_chains.py` has 14 tests, over three synthetic instruments:

- a principal Act and its amending Act, with the corpus index built from
  both;
- an old Act with a Part note copied onto its sections, a range, "This
  section", a subsection range, "Clause 11.2", a Part note without its
  sections, a deleted Part, and an unlabelled schedule;
- the name and date readers on their own.

`test_pipeline` now expects the new todo text.

### Gates

- Tests: 179 pass (165 before, 14 new).
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts.
  29,645 internal and 2,085 external kernel claims; peak RSS 1,644 MB (ITA
  Part3). The generated Lean files and `Checked.lean` are byte-identical to
  item 5's run. History notes are not Lean claims.

## Queue 05 item 7: te reo parity as Lean claims

### The pairs are Astra's, reproduced read-only

Which nodes form a Māori run, and which its English run, is Astra's
pairing: `tools/verify/parallels.py` at 8600dd4.
`docs/review/tereo_runs.py` imports it unchanged from
`git archive 8600dd4 tools`, as item 3 did with Astra's resolver. It wraps
Astra's `compare` to record each pair's two node lists, then runs Astra's
`analyse` on the 38 files.

- Every instrument's pairs, undetermined list and outcome are identical to
  Astra's committed `results/astra/parity.json`. The script stops if they
  are not.
- With `--all` it analyses all 8,890 files, as Astra's build does. That
  gives the same 38 instruments, outcomes, pair count and tag count.
- Each node is recorded as Astra names it: its id, or `tag#n` in document
  order. The output is `results/corpus/tereo-runs.json`: one line per pair,
  with Astra's difference records.

The counts are the brief's:

- 38 instruments and 115 pairs. In 67 pairs Astra finds no difference
  ("same structure").
- Astra's classes: numbered structure 3 instruments / 6 records; paragraph
  breaks 5 / 5; headings 17 / 35; empty elements 5 / 8.
- The Public Audit Act 2001 and Te Awa Tupua (Whanganui River Claims
  Settlement) Act 2017 have no pair. They stay undetermined.
- Untagged parallel texts are Astra's E4. They are not looked for here.

### What is claimed

`tools/tereo_parity.py` (with `nzlaw.tereo`) lists the labels of each run.
That means every element with a non-empty `label` child, in document order.
Each label is recorded with:

- its depth (labelled ancestors inside the run);
- its tag;
- its text (NFC, spaces collapsed);
- whether it is shown as written (`denominator="no"`);
- the number compared.

The number is the label, except in three cases:

- a container word is removed: Te Wāhanga, Wāhanga, Te Āpitihanga,
  Āpitihanga, Part or Schedule;
- the language labels "Whakaritenga ki te reo Māori" and "Provisions in
  English" become one shared number;
- a subsection or paragraph label shown as written with its brackets,
  "(b)", becomes the bare "b" (see the markup note below).

Labels inside a definition (`def-para`) are kept per definition. Each
language lists its definitions in its own alphabetical order, so
definitions are compared in any order, each with its position. Notes,
history, contents, footnotes and editorial notes are skipped.

`NzLaw/TeReo.lean` defines `Label`, `Label.sound`, `Run` and `labelsMatch`.
`labelsMatch` holds when:

- both runs are sound: each compared number comes from its label by one of
  the rules above, so the kernel checks the numbers too, not only Python;
- the keys outside definitions (depth, tag, number) are equal, in order;
- the definitions are a permutation of each other (`List.isPerm`).

The file also has eight synthetic theorems:

- container words, definitions in any order, and written brackets all
  match;
- brackets that are not written, or on a section, do not match;
- a swapped order, a number that does not come from its label, and a moved
  definition do not match.

`NzLaw.lean` imports it, so `lake build` and CI check it: 12 jobs, 11 before.

Each pair whose labels match gets one theorem,
`labelsMatch pairN_mi pairN_en = true := by decide +kernel`, in a module per
instrument. The modules carry labels from the corpus. Like the pilot's,
they are written outside the repository (`tools/tereo_parity.py --lean
DIR`) and built by `docs/review/tereo_lean.py`.

### Results

| Astra's outcome for the pair | Pairs | Labels match | Match, definitions in another order | No labels | Labels differ | Lean claims |
|---|---:|---:|---:|---:|---:|---:|
| same structure | 67 | 49 | 2 | 16 | 0 | 51 |
| differences in other classes only | 44 | 44 | 0 | 0 | 0 | 44 |
| numbered-structure differences | 4 | 0 | 0 | 0 | 4 | 0 |
| **total** | **115** | **93** | **2** | **16** | **4** | **95** |

- **Same structure.** Every one of the 51 same-structure pairs with labels
  has a claim. The 16 without labels have nothing to claim, so they get no
  theorem:
  - 14 pairs in Te Ture Haeata ki Parihaka 2019 (4 language runs of one
    unlabelled node each, 10 parallel table columns);
  - Te Arawa Lakes Settlement Act 2006 pair 1;
  - Whakahau Mātauranga (Te Wānanga o Raukawa) 2023 pair 4.
- **Other classes.** The 44 pairs whose Astra differences are only in
  headings, paragraph breaks or empty elements all have matching labels.
  They get claims too: the claim is about labels only, and their Astra
  records stay findings.
- **Labels differ** in exactly Astra's four numbered-structure pairs:
  - Hineuru Claims Settlement Act 2016, pairs 1 and 2: the English
    subsections are numbered on from the Māori ones (10 and 16 against 1).
    Astra calls this a numbering offset.
  - Whakatōhea Claims Settlement Act 2024, pair 2. In subsection (7), Māori
    paragraphs (a)–(d) against English (a)–(b), and the English (a) has
    subparagraphs (i)–(iii). In subsection (11), (a)–(c) against (a)–(b).
    Astra has 3 records.
  - Te Ture Whakatupua mō Te Kāhui Tupua 2025/Taranaki Maunga Collective
    Redress Act 2025, pair 4: Māori (a)–(c) against English paragraphs
    with no labels.
- **Number rules used.** Container words on 40 labels in 6 pairs (Te Ture mō
  Te Reo Māori 2016, Te Ture mō te Hararei Tūmatanui o te Kāhui o Matariki
  2022 and Whakahau Mātauranga 2023, 2 pairs each). The language label on
  4 labels in 2 pairs. Written brackets on 5 labels in 1 pair.
- **Definitions in another order.** Te Ture mō Te Reo Māori 2016 pair 1
  has 24 definitions a side, and Whakahau Mātauranga 2023 pair 1 has 14.

The findings are Astra's 54 difference records, with Astra's classes, and
the 4 label differences: 58 in all. Each label difference names its first
differing label.

**A markup note, not a finding.** In Ngāti Tamaoho Claims Settlement Act
2018 pair 3, the English paragraph labels are written "(b)" to "(f)" with
`denominator="no"`. The Māori ones are a bare "b" to "f" with
`denominator="yes"`.

- `docs/review/tereo_labels.py` (`results/review/tereo-labels.json`)
  counts the labels of the 38 instruments' files and lists this pair's
  labels as marked up.
- `denominator="yes"` is on every kind of label: 24,713 paragraphs, 16,322
  subsections, 4,935 sections, and parts and schedules. All 46,841 are bare
  ("1", "a"); none is bracketed. The stylesheet supplies the brackets that subsections and
  paragraphs are published with.
- These 5 are the only bracketed labels written out with
  `denominator="no"`. 46 more start with an opening quotation mark, "“(a)",
  which the rule leaves as they are.
- So the two runs render alike. The rule's first version had no bracket
  rule and listed this pair as a label difference. The hand-check of the raw
  XML showed it is markup only.
- PCO's stylesheet is not in this repository, and legislation.govt.nz is
  not fetched. The bracket rule is therefore read from the markup, and it is
  narrow: written brackets, subsections and paragraphs only.

### Lean build

`docs/review/tereo_lean.py` (`results/corpus/tereo-lean-build.json`):

- It generates the modules again and requires the result to equal the
  committed `results/corpus/tereo-parity.json`, with every module's sha256.
- It builds each module with the real `lean` binary and bench_pilot's
  runner, one process at a time, under the 6,144 MB guard.
- Result: 35 modules, all rc 0, 95 theorems; peak RSS 401 MB; 12.7 s wall,
  1.05 s of kernel time. No `sorry`, `axiom` or `native_decide`. Lean
  4.23.0.
- Negative controls: the smallest module was compiled twice more with its
  first English label changed. Once the label and number both changed;
  once the number alone, so it no longer comes from its label. `decide`
  refuted both (rc 1).

### Report

The stub is replaced:

- `tools/report.py --parity results/corpus/tereo-parity.json` adds a "Te reo
  parity" section for the loaded instruments, matched by root id. It has the
  table above, Astra's classes, the undetermined instruments and the
  findings, and the summary gains a row (`te_reo_parity_findings`).
- Without `--parity`, the section says it was not run and where the corpus
  results are. That is how the fixture report reads.

The corpus summary was regenerated with `--parity`:

- In `results/corpus/report-summary.json`, only the parity section and its
  summary row differ from item 6's.
- `report_summary.py` now keeps the parity findings as counts by source and
  category. The rows are in `tereo-parity.json`.

**Memory.** The corpus report peaks at 6.79 GiB RSS (6.80 GiB without
`--parity`). Item 3 measured 4.63 GiB. The rise came with item 6's chain
checks, whose run I did not measure. It is a Python process, not Lean, but
it is above the 6 GB the Lean runs keep under. It is not fixed in this
item. Fixed in queue 09 item 4 (below): at 8,890 files the report now
peaks at 2.34 to 2.38 GiB, and the report is byte-identical.

To reproduce (paths outside the repo are the corpus and scratch):

```
git archive --output=ASTRA.tar 8600dd4 tools    # unpack into ASTRA/
git show 8600dd4:results/astra/parity.json > PARITY.json
python3 docs/review/tereo_runs.py ASTRA/tools CORPUS PARITY.json results/corpus/tereo-runs.json --all
python3 tools/tereo_parity.py results/corpus/tereo-runs.json CORPUS results/corpus/tereo-parity.json
python3 docs/review/tereo_lean.py results/corpus/tereo-runs.json CORPUS results/corpus/tereo-parity.json WORK results/corpus/tereo-lean-build.json
python3 tools/report.py CORPUS_NORM --corpus-index IDS.json.gz --parity results/corpus/tereo-parity.json -o REP
python3 docs/review/report_summary.py REP/report.json results/corpus/report-summary.json
```

**What I read of Astra's.** I read and ran, unchanged, Astra's
`tools/verify/parallels.py` and `tools/nzlaw/parity.py` at 8600dd4. I also
read Astra's `results/astra/parity.json` at 8600dd4. I did not look at
Astra's E4 (untagged parallel texts).

### Tests

`tests/test_tereo.py` has 10 tests over a synthetic bilingual Act. The
Act has a Part pair with definitions in another order and a history note;
a language-label pair with a written "(b)"; an unlabelled pair; a matching
subsection pair; and a pair whose subsections are in another order. The
tests cover:

- anchors;
- number rules;
- run labels;
- the four statuses;
- the Python twin of `labelsMatch` against the Lean examples;
- the generated Lean;
- chunking;
- the tool's summary and findings;
- the report section, with only the loaded instruments.

`test_pipeline` now expects "not run".

### Gates

- Tests: 189 pass (179 before, 10 new).
- `lake build`: green, 12 jobs.
- `bench_pilot.py`, on the final tree: 56 modules, all rc 0, none killed,
  25 of 25 Acts. 29,645 internal and 2,085 external kernel claims; peak RSS
  1,617 MB (ITA Part3). The generated Lean files and `Checked.lean` are
  byte-identical to item 6's run.
- `docs/review/tereo_lean.py`: 35 modules, 95 theorems, all rc 0; both
  negative controls refuted.

These are structural checks, not legal advice.

## Queue 06 (AUDIT-6) item 1: the M13 title route, measured

### Decision, and what was already done

AUDIT-6 found that 35e8ac5 named a history note's amending instrument by
its one `amending-leg` title (8 pilot links), against queue 05's rule
"structure only, never titles". The parent's decision (2026-12-15) is to
keep such a fallback only as its own, separately counted category. The
queue-06 brief adds: skip the code if queue 05 item 5 already removed the
title route, and record the measurement.

Queue 05 item 5 removed it (406377f, above), so no code changes here.
(Queue 09 item 6, below, restores the route as its own category: this
paragraph describes the state between 406377f and that item.)
Titles are never matched. `amendment_chains.named_by` counts
`identifier`, `cited root` and `nothing`. A link whose note names its
instrument only by title text counts as `nothing`, never as `identifier`.
History links are report-only, not Lean claims, so no Lean claim depends
on the title route either way.

### The measurement, reproduced

`docs/review/m13_titles.py` reads every history note in the 8,890 corpus
files and keeps the notes that have an `amending-provision` href and no
identifier (`note_identifiers`). There are 1,347 such notes: 1,128 have
no `amending-leg` and 219 have one distinct amending-leg text. For each
link it asks which instrument the title would name, and whether the
link's target is there (host holders from the corpus index):

```
python3 docs/review/m13_titles.py <corpus>/xml \
    <corpus>/manifest.jsonl IDS.json.gz results/review/m13-titles.json
```

`IDS.json.gz` is the corpus index from `tools/corpus_index.py` (queue 05
item 6). The output lists every named link with its outcome.

| Title rule | Links named | Target in the named work | Nowhere | In another work |
|---|---:|---:|---:|---:|
| 35e8ac5's: one distinct amending-leg text; title unique among the 8,890 corpus files | 52 | 52 | 0 | 0 |
| AUDIT-6's: one `amending-leg` element; title unique among the 35,913 manifest works | **53** | **49** | **4** | **0** |
| one distinct text; title unique in the manifest | 55 | 51 | 4 | 0 |

The first row is the "52" of queue 05 item 5's table, and the second is
AUDIT-6's 53 / 49 / 4 / 0, exactly. The two differ by these links:

- **−1:** SR 1967/198, note DLM4245901, "Conservation Act 1987". The
  title is unique among corpus files. The manifest also gives it to three
  agency-drafted notices, so the title is not unique there.
- **−2:** SR 2000/185, notes LMS1590731 and LMS1590746. Each has two
  `amending-leg` elements, both "Incorporated Societies Act 2022". That is
  one distinct text but two elements.
- **+4:** titles of works the in-force corpus does not hold. They are
  Trustee Act 1956 (two notes in the Act 1938/20, DLM305825), Education
  Amendment Act 1990 (Act 1961/48, DLM212679) and Niue Amendment Act 1971
  (Act 1966/38, DLM405398). All four targets are nowhere in the corpus.

So 52 − 1 − 2 + 4 = 53. Under either rule no title names the wrong
instrument: 0 links have their target in another work. The 49 or 52
matching links resolve by id whatever names them, so removing the route
changed no outcome. The 4 nowhere links count as "nowhere; the note names
no single instrument" now, and would have been "named outside the corpus"
under the manifest rule.

### Tests

`test_titles_never_name_the_amending_instrument` covers the three cases
the brief names, each with the titled instruments loaded and in a corpus
index:

- two `amending-leg` titles in one note;
- a title that two instruments share;
- a title whose instrument is of another year ("Mutation Act 2001" against
  a loaded "Mutation Act 2002").

Each stays unnamed: `named_by` is identifier 4, cited root 0, nothing 1.
Control: when the link's target is in the titled Act, the link resolves
and still counts as `nothing`, never `identifier`. Under the current rule
titles are not read at all, so these pass by construction. They guard
against any title route added later. 35e8ac5's own rule also named
nothing in these three cases.

### Gates

- Tests: 190 pass (189 before, 1 new).
- `bench_pilot.py` at 40f0660 (the pipeline is unchanged by this item):
  56 modules, all rc 0, none killed, 25 of 25 Acts. 29,645 internal and
  2,085 external kernel claims; peak RSS 1,644 MB (ITA Part3, this Mac).

These are structural checks, not legal advice.

## Queue 06 (AUDIT-6) item 2: the ITA split on Linux, measured by the auditor

The Linux figures for the split modules were an estimate in this file
("about 2.6 GB" in AUDIT-4 item 3, "about 2.4 to 2.5 GB" in queue 05
item 1). No Claude run had a Linux machine. AUDIT-6 measured them, and
every place that gave the estimate now gives the measurement, labelled
"measured by the auditor on Linux", beside this Mac's figures:

- AUDIT-3 item 6;
- AUDIT-4 item 3, the table and its Linux section;
- the queue-04 closing check;
- queue 05 item 1.

AUDIT-6's run used 3a6ed75, `bench_pilot.py --limit-mb 6144`, and a
Linux x86 box with 8 CPUs. The modules are the same as on this Mac. The
generated Lean (`proj/Gen`, 56 modules, and `Checked.lean`) is
byte-identical between this Mac's bench at 42db77e (the 3a6ed75 pipeline)
and at 40f0660: `diff -rq` of the two `proj/Gen` folders finds no
difference. The Mac runs are in `results/pilot/lean-build-42db77e.json`
and `results/pilot/lean-build-40f0660.json` (`docs/review/lean_build_json.py`
on each bench folder). "MB" here is `ru_maxrss / 2^20`, as the bench
prints it: MiB.

| Module | Mac, 42db77e | Mac, 40f0660 | Linux, 3a6ed75: measured by the auditor | Linux / Mac |
|---|---:|---:|---:|---:|
| ITA Part0 | 1,500 MB | 1,601 MB | **1,826 MB** | 1.14 to 1.22 |
| ITA Part1 | 1,597 MB | 1,465 MB | 1,737 MB | 1.09 to 1.19 |
| ITA Part2 | 1,610 MB | 1,549 MB | 1,697 MB | 1.05 to 1.10 |
| ITA Part3 | 1,538 MB | 1,644 MB | 1,814 MB | 1.10 to 1.18 |
| ITA main | 886 MB | 972 MB | about 1,038 MB | 1.07 to 1.17 |
| Education and Training Act 2020 (largest unsplit) | 1,326 MB | 1,384 MB | 1,675 MB | 1.21 to 1.26 |
| Largest process, 56 modules | 1,610 MB | 1,644 MB | **1,826 MB**; all 56 under 4 GB | 1.11 to 1.13 |

AUDIT-6 gives the ratio as 1.08: its 1,826 MB against the 1,698 MB of
3a17c73's Mac run, the largest Mac figure for the split. Against
the two Mac runs of identical modules above, it is 1.05 to 1.26 per
module. The same modules vary by up to 9% between runs on this Mac
(Part1: 1,597 and 1,465 MB). In every case the ratio is well under the
1.45 to 1.55 measured for the unsplit module.

**Unsplit ITA on Linux, for comparison** (1edf99b):

- AUDIT-5: 5,484 and 5,785 MB (`/usr/bin/time -v`), and 5,545 MB
  (`bench_pilot.py`);
- AUDIT-6: 6,116,368,384 bytes, 5,833 MiB (`/usr/bin/time -v`), 95% of
  the 6 GiB guard.

The same module varies by about 6% between Linux runs. On this Mac it
was 3,770 MB.

### Gates

- No code changed. Tests: 190 pass.
- `bench_pilot.py` at 40f0660 (above): 56 modules, all rc 0, none killed,
  25 of 25 Acts; 29,645 internal and 2,085 external kernel claims; peak
  1,644 MB (ITA Part3, this Mac).

These are structural checks, not legal advice.

## Queue 06 (AUDIT-6) item 3: the six run7 scripts, committed

The queue-04 addendum run left six scripts in `work2/run7` that claims
rested on. They are now in `docs/review/run7/` with their code unchanged.
Each opens with a one-line docstring, the claim it backs and the command
used. `docs/review/run7/README.md` has the table and the reruns.

| Commit | Claims | Scripts |
|---|---|---|
| 15e0550 | 148 + 7 = 155 on the 412 live rows of c88297e; tests 74/74 at that commit's own tree | `reconcile_155.py` (the committed `note_mark_155.py` gives the same); `export_commit.py` |
| 42db77e | the M35-M50 documents are Astra's, 16/16 at e6e5922 and 35b8fd4; with scopes emptied the six boundary cases fail | `same_numbering_docs.py`, `flatten_scope.py` (both folded into the committed `numbering_mirror.py`) |
| 3a6ed75 | "Pilot at 42db77e" figures; refusal list identical to `results/corpus/refusals.json` | `pilot_summary.py`, `compare_refusals.py` |

Every script was run again, and each gives the result its claim quotes.
For the two 3a6ed75 scripts the input was regenerated from the exported
42db77e tree. The regenerated pilot `report.json` is byte-identical to
the 04 run's. The fail-closed refusal list matches 42db77e's committed
one: 52 elements, 44 attributes, 384 signatures, 0 file lists differing.

Nothing a committed claim needs is left only in run7's `bench`,
`corpus-norm` or `pilot` folders. They regenerate, and run7's bench
figures are in `results/pilot/lean-build-42db77e.json`. David may delete
them. This run deleted nothing.

This is separate from queue 05 item 0's scripts (xreview.py and the
others), which are in `docs/review/astra-9a9b678/` and `docs/review/`.

### Gates

- No pipeline code changed. Tests: 190 pass.
- `bench_pilot.py` at 40f0660: 56 modules, all rc 0, 25 of 25 Acts (item 2).

These are structural checks, not legal advice.

## Queue 06 (AUDIT-6) item 4: the duplicate rows from c88297e to 3a6ed75, row by row

AUDIT-6 (discrepancy 2) asked for the change between the two tips as a
table. At c88297e there are 1,134 rows, 412 of them live. At 3a6ed75 there
are 1,091, 185 of them live. AUDIT-6 computed 412 − (185 + 148 note-mark +
35 unlabelled + 2 alternatives) = 42 rows missing from the new totals.
Joining by file and id set, it found 18 rows only at c88297e and 1 only at
3a6ed75, so it could not tell merges from drops.

`docs/review/dup_map.py` (new) joins the rows of two `dup_corpus.py` runs
in two passes:

1. File, context, language, label path and ids: the same group.
2. For the rows left over, file, context, language and label path only:
   the same label with other members. One old row meeting several new rows
   is a split. Several old rows meeting one new row is a merge. An old row
   with no new row is no longer a duplicate.

Every old row lands in exactly one cell.

### The table: 1,134 rows at c88297e to 1,091 at 3a6ed75

| Old kind \ new kind | live | note-mark | unlabelled | alternatives | reused-after-repeal | all-repealed | parallel-text | no longer a duplicate | Old rows |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| live | 185 | 146 | 34 | 2 | | | | 45 | 412 |
| reused-after-repeal | | | | | 459 | | | | 459 |
| all-repealed | | | 1 | | | 49 | | | 50 |
| parallel-text | | | | | | | 213 | | 213 |
| (split part) | | 2 | | | | | | | |
| **new rows** | **185** | **148** | **35** | **2** | **459** | **49** | **213** | | **1,134 old, 1,091 new** |

- **Groups merged: 0. Groups split: 2,** both now note-mark groups. SR
  2008/310 "□": 4 members became 2 + 2. SR 2021/188 "8./□": 10 members
  became 3 + 7. The second part of each split is a new row ("split part").
- **45 live rows are no longer duplicates.** They are in 18 files (6 Acts,
  12 SRs). Two of them were note marks by then, SR 2010/123 "*(a)" and
  "*(b)".
- **1 all-repealed row is now unlabelled:** Act 2002/40, two repealed
  wrappers with no label.
- The 459 reused-after-repeal rows and the 213 parallel-text rows do not
  move.

**AUDIT-6's 42.** The 412 live rows went 185 + 146 + 34 + 2 + 45. The new
totals AUDIT-6 subtracted hold 3 rows that are not one-for-one moves of
those 412. The 148 note-mark rows include the 2 split parts, and the 35
unlabelled rows include the row that was all-repealed. So 42 = 45 − 2 − 1,
and every row is accounted for.

**AUDIT-6's 18 and 1** are distinct keys of file and id list. 46 of the 47
old rows behind them have no ids at all (their members carry no `id`), so
several rows of one file share one key. Counted as rows, 47 rows of
c88297e have no row with the same file and ids at 3a6ed75: the 45 no
longer duplicates and the 2 groups that split. 4 rows of 3a6ed75 have no
such row at c88297e: the 4 parts of the 2 splits. 47 − 4 = 43 = 1,134 −
1,091. `dup_map.py` prints this join as well.

### Astra's six classes at c88297e, followed to 3a6ed75

Astra's classes are classes of the 412 live rows at c88297e. Astra
reviewed fcf050a, and `dup_map.py` finds fcf050a's 1,134 rows identical
to c88297e's: same groups, same kinds. `--classes` joins Astra's
`duplicates.live` rows (`results/astra/review-claude-fcf050a.json`, read
with `git show`) to the c88297e live rows by file, label path and scope.
All 412 join, none is left over, and the per-class rows and files come
out as Astra's:

| Astra's class (live rows at c88297e) | Rows at c88297e | Files at c88297e | live at 3a6ed75 | note-mark | unlabelled | alternatives | no longer a duplicate |
|---|---:|---:|---:|---:|---:|---:|---:|
| note-mark | 148 | 33 | | 146 | | | 2 |
| form | 74 | 18 | 53 | | | 1 | 20 |
| explanatory note | 44 | 5 | 44 | | | | |
| schedule | 95 | 36 | 42 | | 34 | 1 | 18 |
| body | 44 | 28 | 39 | | | | 5 |
| other | 7 | 2 | 7 | | | | |
| **total, at c88297e** | **412** | | **185** | **146** | **34** | **2** | **45** |

So the 148 note-mark rows at 3a6ed75 are not Astra's 148 at c88297e
row for row: 146 of Astra's are there, 2 are gone, and 2 split parts are
new. At HEAD (below) one class differs from this table: the 44
explanatory-note rows are no longer duplicates, so 141 rows stay live and
89 are no longer duplicates.

### Which commit made each change

Each step below is `dup_corpus.py --commit` at the two commits, joined by
`dup_map.py`. A step that moves nothing has every row in the same group,
with the same kind.

| Commit | Rows after | What moved |
|---|---:|---|
| c88297e | 1,134 | (start: 412 live, 459 reused, 50 all-repealed, 213 parallel text) |
| fcf050a, then 53123f5 | 1,134 | nothing |
| faede67 | 1,134 | 2 live → alternatives (a clause given twice with "or") |
| 1edf99b | 1,134 | nothing |
| 4e3f1b3 | 1,134 | 148 live → note-mark, 34 live → unlabelled, 1 all-repealed → unlabelled |
| 35e8ac5 | 1,134 | nothing |
| e54163c | 1,091 | 43 live and 2 note-mark rows no longer duplicates; 2 note-mark groups split in two |
| 3a6ed75 | 1,091 | nothing |
| 1b280c2 | 1,091 | nothing |
| 82bed04 | 1,047 | 44 live rows no longer duplicates: Astra's 44 explanatory-note rows, once `explnote` is not a host |
| 40f0660 | 1,047 | nothing |
| 2078856 | 1,057 | 10 new rows, all in SR 2016/225 (High Court Rules 2016), now read: 7 reused-after-repeal (rr 5.6, 29.1 to 29.6), 2 live and 1 note-mark (in Schedule 1 forms) |
| 11eefe3 | 1,057 | nothing |
| 39efc2b | 1,052 | 5 rows no longer duplicates: their copies are in a treaty's convention end, now non-operative matter and not host (International Energy Agreement Act 1976, 3 note-mark rows; Double Taxation Relief (Spain) Order 2006, 2 live rows) |
| 717b9d5 | 1,052 | nothing |
| queue 09 item 2 | 1,052 | 11 parallel-text → reused-after-repeal, the same groups (below) |

Each row covers the commits since the row above. "Nothing" means no row
moved over those commits, not that no code changed. When this item was
done, the commits after 40f0660 (this queue's items 1 to 3) changed
nothing under `tools/`, so HEAD's rows were 40f0660's: 1,047 rows, 141
live. Queue 09 item 2 added the rows after 40f0660, over the same 8,890
files (`results/review/dup-map-steps-09.json`).

Outputs: `results/review/dup-map-c88297e-3a6ed75.json` (the table, the
moves, every row of pass 2 and the class table) and
`results/review/dup-map-steps.json` (every step above, and c88297e to
40f0660 whole). Names, label paths and ids only, no XML. To reproduce
(`C` is the corpus XML, `S` a scratch folder outside the repository):

```
python3 docs/review/dup_corpus.py C S/dup-SHA.json --commit SHA      # for each commit in the table
git show origin/codex/astra-tooling:results/astra/review-claude-fcf050a.json > S/astra-review-fcf050a.json
python3 docs/review/dup_map.py S/dup-c88297e.json S/dup-3a6ed75.json \
    --classes S/astra-review-fcf050a.json --out results/review/dup-map-c88297e-3a6ed75.json
python3 docs/review/dup_map.py S/dup-c88297e.json S/dup-fcf050a.json S/dup-53123f5.json S/dup-faede67.json \
    S/dup-1edf99b.json S/dup-4e3f1b3.json S/dup-35e8ac5.json S/dup-e54163c.json S/dup-3a6ed75.json \
    S/dup-1b280c2.json S/dup-82bed04.json S/dup-40f0660.json \
    --classes S/astra-review-fcf050a.json --no-details --out results/review/dup-map-steps.json
```

Each `dup_corpus.py` run takes about 75 seconds.

### "At c88297e", and the retired 155

- The six-class table under AUDIT-3 item 4 now says its classes, rows and
  files are of the live rows at c88297e, and so does the comparison of
  the two rules below it. So do the paragraph on Astra's counts under
  AUDIT-4 item 1 ("Whole corpus, re-stated") and the closing-check row of
  the queue-04 addendum. These are all the places the six classes appear
  outside Astra's own files.
- The e54163c note under "Astra's request 3" said "4 note-mark rows are
  regrouped". It now gives the exact moves: 2 note-mark rows go, and 2
  note-mark groups split.
- `docs/review/note_mark_155.py` now opens by saying it is the retired
  rule: 155 = Astra's 148 + 7 real numbers ("“1" in sch 3 of SR 2000/210
  and six more). The 7 are listed there.

### Gates

- No pipeline code changed. Tests: 190 pass.
- `bench_pilot.py` at 40f0660: 56 modules, all rc 0, 25 of 25 Acts (item
  2). The Lean input is unchanged since.

These are structural checks, not legal advice.

## Queue 06 (AUDIT-6) item 5: format variants and local and private Acts in amendment links

AUDIT-6 found two kinds of row in Astra's work-conflict list that are not
plain mismatches. In 3, a regulation's history note writes "(2005 No 171)"
for SR 2005/171. In 3, a note names the private Act "(1996 No 1 (P))", and
its link is in the public Act 1996 No 1. The brief asks how the pipeline
reads these, and for tests of both and of SL links. Queue 05 item 6 added
none, so this item does.

### How the pipeline read them before

- **"(2005 No 171)"** was read as the public Act 2005 No 171. The three
  links are in forms 2, 7 and 19 of Schedule 7 of the Radiocommunications
  Regulations 2001 (SR 2001/240). Each points into SR 2005/171 (DLM334394),
  the Radiocommunications Amendment Regulations 2005. So they were 3 of the
  corpus's 91 faults: "the note names Act 2005 No 171, but its link's
  target is in secondary-legislation_pco-drafted_2005_171".
- **"(1996 No 1 (P))"** was not read at all. The pattern for "(YYYY No N)"
  needs ")" straight after the number, so a note that named only a local or
  private Act had no identifier. Its link was then judged only by where its
  id is. The Maori Purposes Act 1979 has three such notes, on s 21(3), (4)
  and (7). Each says "amended, on 24 April 1996, by section 34(1) of Te
  Runanga o Ngai Tahu Act 1996 (1996 No 1 (P))". Their link, DLM373324, is
  s 34 of the Conservation Amendment Act 1996, the public Act 1996 No 1. So
  the links resolved, and the chain check dated the three notes against the
  Conservation Amendment Act's assent (found by link holder).

### The rules now

- **Local and private Acts keep their series.** "(YYYY No N (L))" and
  "(YYYY No N (P))" are read as "Act YYYY No N (L)" and "Act YYYY No N (P)",
  with or without a space before the letter ("(1951 No 21(L))"). They name
  the works `act_local_YYYY_N` and `act_private_YYYY_N`, never the public
  `act_public_YYYY_N`. The corpus holds public Acts only: the manifest lists
  no local or private work. So the link of such a note is either nowhere in
  the corpus, and the note names an instrument outside it, or in a corpus
  file, and then it is a mismatch. The corpus index reads these identifiers
  too: 67 more ids are named by their history notes (43,324 → 43,391).
- **A format variant is not a fault.** In a note of secondary legislation,
  "(YYYY No N)" whose link's one holder is SR YYYY/N is a format variant
  (`act_form_variant`). The link counts as resolved and is listed in
  `amendment_chains.format_variants`. The same note in an Act, a note with
  another number, and the "(P)" form all stay mismatches. The chain check
  uses the same rule: it dates such a note against the regulation's
  signature, found by "format variant".
- **Every link by series.** `amendment_chains.by_series` counts the links
  by the series of the note's one identifier: Act, Act (L), Act (P), SR, LI
  or SL, or "nothing" when the note names no single instrument. The
  outcomes are resolved, format variant, mismatch, dangling (the named
  instrument is in the corpus and lacks the id), nowhere, and other. Other
  means the id is held only as a non-host copy, by several hosts, or by a
  file the parser refuses. The report's Markdown prints the table.

Amendment links are report-only. No Lean claim reads them, and the
generated Lean is unchanged (Gates).

### Tests, and the mutations they catch

Four new tests. 194 pass (190 before).

| Test | What it pins |
|---|---|
| `test_an_act_form_number_in_a_regulation_is_a_format_variant` | "(2005 No 171)" in a regulation whose link is in SR 2005/171: a format variant, listed, not a fault. Controls: the same note in an Act, "(2005 No 172)" and "(2005 No 171 (P))" are mismatches; "(SR 2005/171)" resolves with no variant. |
| `test_local_and_private_act_numbers_keep_their_series` | "(1996 No 1 (P))", "(2003 No 1(P))" and "(2001 No 02 (L))" keep their letter, in the identifier, the work id and the series. A "(P)" note whose link is in the loaded public Act of that number is a mismatch, with and without a corpus index; an "(L)" note whose link is nowhere names an instrument outside the corpus. The index keeps "(L)" in its history vote, and gives no vote for an id whose notes name both the public and the private Act. |
| `test_sl_links_resolve_mismatch_dangle_or_point_nowhere` | SL links reach each outcome (resolved, mismatch, dangling, nowhere), and `by_series` adds up to the link count. |
| `test_an_act_form_number_in_a_regulation_finds_the_regulation` (`test_chains.py`) | the chain check dates the note against the regulation's signature, found by "format variant" (15 checks); in an Act the same note is "identifier outside the corpus". |

`docs/review/amend_series_mutations.py` (new) patches the code in memory
three ways and runs these tests and the SL identifier test:

| Mutation | Fails |
|---|---|
| none | nothing (5 of 5 pass) |
| plain numbers: "(1996 No 1 (P))" and "(2001 No 2 (L))" read as nothing, as before this item | the local and private test, the variant test (its "(P)" control) |
| strip the letter: read as the public "Act 1996 No 1" | the local and private test, the variant test |
| no variant: `act_form_variant` always false | the variant test, the chain test |

### Corpus and pilot, before and after

Before is afc63d5 and after is this item, each over the same XML with its
own index. The rows that move:

| | Corpus before | Corpus after | Pilot before | Pilot after |
|---|---:|---:|---:|---:|
| amendment links | 174,545 | 174,545 | 30,371 | 30,371 |
| named by one identifier / by nothing | 172,956 / 1,589 | 173,105 / 1,440 | 30,176 / 195 | 30,177 / 194 |
| faults | 91 | 91 | 8 | 8 |
| &nbsp;&nbsp;"(2005 No 171)" in SR 2001/240 | 3 | 0 (format variants) | | |
| &nbsp;&nbsp;"(1996 No 1 (P))" with its link in the public Act | 0 | 3 | | |
| nowhere: the note names an instrument outside the corpus | 5,830 | 5,976 | 372 | 373 |
| nowhere: the note names no single instrument | 162 | 16 | 1 | 0 |
| chain check: dated against the amending instrument | 150,251 | 150,248 | 27,927 | 27,927 |
| &nbsp;&nbsp;of which found by link holder | 949 | 946 | 165 | 165 |
| not dated: identifier outside the corpus | 12,151 | 12,392 | 490 | 491 |
| not dated: no identifier and no link | 610 | 472 | 40 | 40 |
| not dated: no identifier, and the link has no single corpus holder | 108 | 8 | 1 | 0 |

- **Faults stay 91.** The 3 format variants leave and the 3 "(P)" notes
  come in.
- **149 more links are named by one identifier.** 146 named no single
  instrument and now name a local or private Act outside the corpus. The
  other 3 are the Maori Purposes Act notes, which resolved before and are
  now faults.
- **In the chain check, 241 more notes give an identifier outside the
  corpus.** 138 had no identifier and no link, and 100 had no single corpus
  holder. The other 3 are the Maori Purposes Act notes, which were dated
  against the Conservation Amendment Act 1996. A run of that one Act, old
  code against new, shows them move: found by link holder 3 → 0, identifier
  outside the corpus 0 → 3, and 3 faults.
- **One external reference is no longer unresolved.** The Local Government
  Amendment Act 1992, s 72(2)(b), cites "19(6)" (DLM77330). That id is s 19
  of the Auckland Aotea Centre Empowering Act 1985. The three history notes
  that link it say "(1985 No 9 (L))", so the reference now names that local
  Act, outside the corpus. Unresolved 13,268, live 13,266 (one fewer each).
- **The format variants are not chain-checked in the corpus.** They are
  notes on Schedule 7 forms, not on provisions, and the chain check reads
  provisions' notes (found by "format variant": 0). The chain test covers
  the rule.
- **The pilot moves by one link.** The Income Tax Act 2007, s CZ 35, note
  LMS173417, names "(2018 No 2 (L))", the New Plymouth District Council
  (Waitara Lands) Act 2018. Its link LMS136093 is nowhere in the corpus. The
  pilot's other "(L)" note, the Resource Management Act 1991 Schedule 9
  "(1994 No 4 (L))", is in an amendment schedule, which the report does not
  read. `docs/review/diff_reports.py` finds no other difference in the
  pilot report: the same 8 faults, and the same rows in every list.
- The corpus amendment-chain rows
  (`results/corpus/amendment-chain-findings.jsonl.gz`, 1,475 rows) are
  byte-identical. `results/corpus/report-summary.json` is regenerated.

### Set beside AUDIT-6's own count

`docs/review/amend_series.py` (new) reads every amending-provision link
inside a history note in all 8,890 files, as AUDIT-6 did. It uses the
parser's `note_identifiers` and the corpus index's holders. It then gives
each link the parser's block by walking the file with the parser's own
`apply_block`. For all 8,889 parsed files, the walk's count of history-block
links equals the normalized JSON's.

| Series | AUDIT-6 | This pass | Read by the report | The report's outcome (`by_series`) |
|---|---|---|---:|---|
| Act | 144,102: 138,579 match, 42 mismatch, 5,481 nowhere | 144,110: 138,587 match, 3 format variant, 39 mismatch, 5,481 nowhere | 143,100 | 137,679 resolved + 18 other, 3 format variant, 35 mismatch, 5,356 nowhere + 9 dangling |
| Act (L) | (under no identifier) | 77, all nowhere | 76 | 76 nowhere |
| Act (P) | (under no identifier) | 78: 3 mismatch, 75 nowhere | 73 | 3 mismatch, 70 nowhere |
| SR | 9,490 | 9,490: 9,195 match, 29 mismatch, 266 nowhere | 9,126 | 8,827 resolved + 6 other, 29 mismatch, 261 nowhere + 3 dangling |
| LI | 9,991: 9,794 match, 4 mismatch | 9,991: 9,794 match, 4 mismatch, 193 nowhere | 9,783 | 9,586 resolved, 4 mismatch, 193 nowhere |
| SL | 11,210: 11,182 match, 7 mismatch, 21 nowhere | 11,210: 11,182 match, 7 mismatch, 21 nowhere | 10,947 | 10,917 resolved + 2 other, 7 mismatch, 20 nowhere + 1 dangling |
| no identifier | 1,375 | 1,220 | 1,212 | named by nothing: 1,440 (1,424 resolved, 16 nowhere), with the 24 links below |
| several | 222 | 214 | 204 | |
| **all** | **176,390** | **176,390** | **174,521** | **174,545** |

In "this pass", match means a holder of the id is the named work, in any
role. Over the links the report reads, the report's resolved and other
together are this pass's matches (Act 137,697, SR 8,833, LI 9,586, SL
10,919). Its nowhere and dangling together are this pass's nowhere, and
its mismatches are this pass's (`the_report_reads` in the output). So every
series agrees with the report in count, outcome by outcome.

Every difference from AUDIT-6 is accounted for:

- AUDIT-6's no identifier holds the 155 local and private Act links: 1,220
  + 77 + 78 = 1,375. Its pattern, like the parser's before this item, does
  not read "(1996 No 1 (P))".
- AUDIT-6 counts a note that writes its one identifier twice as "several".
  Six notes do, holding 8 links, for example "(1988 No 48)" twice in three
  notes of the Act 1948/40. All 8 match. So 144,110 − 8 = 144,102, 138,587 −
  8 = 138,579 and 214 + 8 = 222.
- AUDIT-6's 42 Act mismatches are this pass's 39 and the 3 format variants.
- AUDIT-6 calls its 1,375 and 222 notes. They are links: only so do the six
  figures add up to 176,390.

**SL.** This pass gives AUDIT-6's 11,210, 7 and 21 exactly. The report reads
10,947 of the 11,210, and the 263 it does not read all match. All 7
mismatches and all 21 nowhere are read. In the report the 21 are 20 nowhere
(the SL the note names is not in the corpus) and 1 dangling (it is, and
lacks the id). The 7 mismatches:

- Gas Governance (Compliance) Regulations 2008, provisions 3 and 4: "SL
  2023/289", links in SL 2022/289;
- Gambling (Harm Prevention and Minimisation) Regulations 2004, provisions
  9 and 10: "SL 2023/83", links in 2023/82;
- Immigration (Visa, Entry Permission, and Related Matters) Regulations
  2010, Schedule 6: "SL 2024/181", link in 2022/203;
- Crown Minerals (Petroleum Fees) Regulations 2016, Schedule 2: "SL
  2025/189", link in 2024/54;
- Corrections Amendment Regulations 2022, provision 6: "SL 2022/77", link in
  2022/79.

The dangling one is the Immigration and Protection Tribunal Regulations
2010, provision 15 (LMS1600495).

**What the report does not read.** 1,869 history-note links are not read:

- 853 are in SR 2016/225, the file the parser refuses;
- 1,016 sit in a history note inside a non-host block, so the parser files
  them under that block: skeleton 611, schedule-amendments 200, cover 143,
  amend 58, quote 4. The amendment check reads history-block links only.

The report also reads 24 links that are in no history note. Each is an
amending-provision inside a `citation` in an `amends-note` (inside
`notes`), whose `amends-affect` cites the enactment a provision amends. The
24 are in 22 files: 18 Acts and 4 regulations, in versions dated 2007 to
2017. The parser files `notes` and `amends-note` under the history block,
and their notes give no identifier, so the 24 count under "nothing". This
is not new with this item, and it is recorded here, not changed. So the
report reads 176,390 − 1,869 + 24 = 174,545.

### Outputs and commands

`results/review/amend-series.json` holds the pass's tables, the Act-form
mismatches and variants, the notes that write one identifier twice, the
blocks, and the walk check. It has counts, ids and file names, no XML. To
reproduce (`C` is the corpus XML, `M` its manifest, `P` the 25 pilot Acts,
`S` a scratch folder outside the repository):

```
python3 tools/corpus_index.py C --manifest M -o S/ids.json.gz
python3 tools/ingest.py C --recursive --classification pco -o S/corpus-norm
python3 docs/review/peak_rss.py python3 tools/report.py S/corpus-norm --corpus-index S/ids.json.gz \
    --parity results/corpus/tereo-parity.json -o S/corpus-rep
python3 docs/review/report_summary.py S/corpus-rep/report.json results/corpus/report-summary.json
python3 docs/review/chain_rows.py S/corpus-rep/report.json results/corpus/amendment-chain-findings.jsonl.gz
python3 docs/review/amend_series.py C S/ids.json.gz S/corpus-norm results/review/amend-series.json
python3 docs/review/amend_series_mutations.py
python3 tools/ingest.py P -o S/pilot-norm
python3 tools/report.py S/pilot-norm --corpus-index S/ids.json.gz -o S/pilot-rep
```

"Before" is the same commands with the afc63d5 tools (`git archive afc63d5
tools`, unpacked in S), then `docs/review/report_diff.py` and
`docs/review/diff_reports.py` on the two reports. The committed
`report-summary.json` was made by tools identical to afc63d5's
(`git diff a9f789c..afc63d5 -- tools/` is empty), so its diff is the corpus
before and after.

The corpus report ran with rc 0 in 27.7 s, peak 6.63 GiB. That is a Python
process, not Lean, and is the known peak of queue 05 item 7 (6.79 GiB
there). The raw pass ran with rc 0 in 29.1 s, peak 1.03 GiB, and a second
run wrote a byte-identical `amend-series.json`.

### Gates

- Tests: 194 pass (190 before, 4 new).
- `bench_pilot.py` at this item: 56 modules, all rc 0, none killed, 25 of
  25 Acts; 29,645 internal and 2,085 external kernel claims; peak 1,642 MB
  (ITA Part3, this Mac). The generated Lean (`proj/Gen` and `Checked.lean`)
  is byte-identical to the 40f0660 bench's (`diff -rq`).

These are structural checks, not legal advice.

## Queue 06 (AUDIT-6) item 6: Astra's 12 disagreeing groups, and the pilot against E5

Queue 05 item 8 cross-reviewed Astra at 35b8fd4 (`docs/review/ASTRA-35b8fd4.md`).
Its section 1 ran the four checkers this item names, `amendments.py`,
`repealed.py`, `alignment.py` and `timeline.py`, with `--check`: all rc 0.
That part is not repeated. Two pieces were not done, and are now section
12 of that file, from `docs/review/astra_35b8fd4_groups.py` (new) and
`results/review/astra-35b8fd4-groups.json`.

- **The 12 repeated-label groups.** Astra's E4 finds the two members
  different in 12 of Claude's 213 parallel-text groups (9 in order and
  counts, 3 in counts only). Each was read in the XML.
  - 11 are a repealed section beside a later live section with the same
    label: Fisheries Act 1996 ss 186JA–186JI (subpart 1A, repealed on 23
    December 2023 and inserted again on 1 October 2026) and Local
    Government (Auckland Council) Act 2009 ss 79 and 80 (Part 6, repealed
    on 24 August 2023 and inserted again on 23 December 2023). Astra is
    right. Claude's kind should be reused-after-repeal: the parser's
    "sections" rule pairs two containers with the same run of section
    labels without looking at their status (Claude bug 6 there).
  - 1 is the Maniapoto Claims Settlement Act 2022 s 10(g): the Māori text
    and its English text, where the English adds a translation of the
    quoted words (2 paragraphs against 3). Claude's parallel-text is right.
  - Of all 213 parallel-text rows, 202 are all live, and 11 pair a live
    member with a repealed one: exactly those 11. Requiring equal statuses
    would make parallel-text 202 and reused-after-repeal 470. Not changed
    here: the brief asks for the verdicts, and duplicate rows are
    report-only. Fixed in queue 09 item 2 (below), at 8,890 files.
- **The pilot's 276 repealed and 7 expired references against E5.** The
  rows of Claude's pilot report at live citing sites are exactly E5's
  pilot rows whose target is in the 25 Acts: 261 and 6. The rest is scope.
  Claude also lists 15 + 1 references from repealed or expired provisions.
  E5 also has 157 + 1 extrefs into works outside the 25, which the pilot
  report lists as unverified (target in an unloaded instrument).

### Gates

- No pipeline code changed. Tests: 194 pass.
- `bench_pilot.py` at item 5: 56 modules, all rc 0, 25 of 25 Acts. The
  Lean input is unchanged since.

These are structural checks, not legal advice.

## Queue 07 (parser coverage) item 0: SR 2016/225, the last refused file

The corpus ingest at 82bed04 read 8,889 of 8,890 files. The one refusal was
SR 2016/225 (`secondary-legislation_pco-drafted_2016_225_en_2026-09-04.xml`),
reason `unread-href`: `<quote.in href="DLM6174502" id="DLM6955623">`. It sits
in Schedule 1 (DLM6953078), in form DLM6953109, in a labelled paragraph,
inside `insertwords` and a `citation`. Its text is the bilingual title "Te Ture
mō Te Reo Māori 2016/the Māori Language Act 2016". `DLM6174502` is the root id
of that Act (`act_public_2016_17`).

### Decision

The file is admitted. A `quote.in` that carries an `href` is read as a
reference of kind `quote.in` (`ref_kind` `quoted-citation`), with its href and
id, instead of the file being refused. `quote.in` stays a non-host block, as
before (`NON_HOST_TAGS`): the reference is recorded with `host: false` and
block `quote`, so it is never one of the host's own references and never a
Lean claim. The report counts it under its own kind ("quoted citation", not
checked).

The gate is not loosened beyond that. Only `quote.in`, and only an attribute
named exactly `href`. Any other element that carries a link attribute (a block
`quote`, an `emphasis`) is still refused with `unread-href`.

Why read it, not refuse it: the link is structure (a root id), the element
around it is already decided (quoted text, non-host), and the link is kept
rather than dropped. Refusing the file lost all 5,863 of its ids, 7,433
provisions and 3,025 other references, and it is the one Māori-language
instrument outside the te reo parity work.

### Results

- Full corpus ingest (`python3 tools/ingest.py <corpus xml> --recursive
  --classification pco -o <scratch>`): 8,890 read, **8,890 normalized, 0
  refused**, rc 0. `results/corpus/refusals.json` regenerated with
  `docs/review/compact_refusals.py` (exit code 0, no signatures).
- The 8,889 JSON files normalized before are byte-identical to the queue 06
  item 5 run (tools unchanged since 8419e8e). The only new file is
  `DLM6959800.json` (SR 2016/225): 5,863 ids (1,710 targets + 4,153
  non-targets), 7,433 provisions (all host), 3,026 references (the 3,025 the
  file held before plus the `quote.in`). The id counts are the auditor's
  5,863 and the class split Astra's (419,674 − 417,964 targets, 1,051,994 −
  1,047,841 non-targets).
- Not rebuilt here: the full-corpus report (`results/corpus/report-summary.json`
  is still the 8,889-file run of queue 05 item 3) and the full-corpus Lean
  run (queue 05 item 4, 8,889 instruments). Admitting the file can change
  other instruments' external claims, because its ids are now loaded targets.
  Both stay with queue 05.

### Tests

`tests/test_ingest_gate.py`: the two-reasons test now uses an `emphasis` with
an href as its refused link; three new tests: a `quote.in` with an href (SR
2016/225's shape) is a non-host reference of kind `quote.in`, its id stays a
non-target, and the report counts it as a quoted citation outside the host's
cross-references; a `quote.in` without an href is not a reference; a `quote`
or `emphasis` with an href is still refused. With the rule switched off
(`QUOTED_LINK_TAGS` empty) the first test fails.

### Gates

- Tests: 197 pass (194 before, 3 new).
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts; peak
  1,603 MB (ITA Part2, this Mac). The generated Lean (`proj/Gen`,
  `Checked.lean`) is byte-identical to the queue 06 item 5 bench.

These are structural checks, not legal advice.

## Queue 07 (parser coverage) item 2: Claude's canonical extract

`tools/extract.py` writes the canonical extract of `docs/EXTRACT-FORMAT.md`
from `tools/ingest.py`'s JSON and its refusal list. The corpus manifest gives
each file its work id. The output goes outside the repository: gzip shards of
at most 1,000,000 uncompressed bytes and a manifest with each shard's rows and
sha256. Only the manifest is committed (`results/extract/manifest.json`, with
`results/extract/totals.json`). A regenerated extract is checked against it
with `tools/extract_check.py NEW/manifest.json --expect
results/extract/manifest.json`, which compares every shard's uncompressed hash.

### What the parser now records

The extract needs facts the normalized JSON did not hold, so
`parse_instrument` adds them. Nothing it wrote before changed:

- every id, provision and reference gets its document position (`order`);
- a reference gets its site: the nearest enclosing element that is the root
  or of a target kind and has an id (`site_target`);
- a provision without a `label` child is marked (`label_missing`);
- the document gains `notes` (every `history-note`: id, nearest `prov` id,
  identifiers in text order, `amending-leg` titles, `amendment-date`s),
  `maori_tags` (every element whose own `xml:lang` is `mi-NZ`) and
  `lang_attr` (the root's own `xml:lang`).

A refused file's record in the refusal list now carries its root's kind, id
and `xml:lang` (`null`s if it is not well-formed), so its file record can be
written. JSON written before these fields existed is refused by the emitter
(exit 2), not read as if it had none.

Over all 8,890 files, the new JSON minus the added fields equals the item 0
run's JSON in every file (`work2` script `new_fields_only.py`; 0 files
differ). The reports and the Lean generation read the same data as before.

### Results

- Ingest: 8,890 read, 8,890 normalized, 0 refused; 134 s, peak 1.3 GB.
- Extract: 3,998,343 lines (header and 3,998,342 records) in 736 shards; 42
  to 45 s, peak 0.8 GB. `tools/extract_check.py` finds 0 problems. Two runs
  wrote the same bytes in all 736 shards and the manifest. A third run, after
  the last code change, differs from them only in shard 0, which holds the
  header with the new code hash.
- The totals, with the baseline and Astra's extract beside them, are in
  `docs/EXTRACT-FORMAT.md` ("Claude's extract"). Ids 1,471,668, host
  provisions 1,145,232 and references 822,473 are the baseline's 8,889-file
  numbers plus SR 2016/225's. Against Astra's extract at 41a4de9 every id,
  note and language-row count is equal and so is the provision total. The
  reference total is one higher (the quote.in). Host provisions are 2,726
  higher and host references 446 higher. Item 3 classifies these row by row.

### Tests

`tests/test_extract.py` gains five emitter tests: the synthetic fixtures give
the golden extract `tests/golden/extract/synthetic.jsonl` (written by
`docs/review/make_extract_golden.py`; the header's code hash is a
placeholder there); the same input gives the same bytes, and a manifest is
checked against an expected one; a refused file (unseen markup, not
well-formed, a collision) gives only its file record, and work ids come from
the manifest; one invented Act covers the cases the spec settles (site of a
reference in an id-less subsection or a definition, an Arbortext link, a
quoted link, repeated and private-Act identifiers, a repeal over a
not-in-force subsection, a schedule inside amending text, a note outside
every provision and one whose nearest provision has no id, a provision with
no id or no label, a Māori span with no id); old JSON and counts that do not
add up are refused. Ten deliberate breaks of the emitter or the parser's new
fields were tried. Eight failed at least one test at once. One was a no-op,
because rows are sorted by document position anyway, so it proves nothing.
One, a note keeping an outer section's id, first survived; the invented Act
gained the case that catches it, and it now fails.

### Gates

- Tests: 205 pass (200 before, 5 new).
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts; peak
  1,625 MB. The census (25,952 target rows; 29,645 internal and 2,085
  external claims) and all 59 generated Lean files are byte-identical to the
  item 0 bench.

These are structural checks, not legal advice.

## Queue 07 (parser coverage) item 3: the two extracts, row by row

`docs/review/compare_extracts.py A B -o OUT` joins two canonical extracts and
puts every difference in one class from the spec's fixed list.
`docs/review/check_extract_diffs.py` then reads the XML again for every
difference row and says whose value is the spec's. The full write-up, with
the 26-row hand check and the reconciliation with Astra's classifier, is
`docs/review/EXTRACT-COMPARE.md`. The counts are in
`results/extract-compare/`.

### Result (Astra's extract at 41a4de9 as A, Claude's as B)

- Both read all 8,890 files. 387,063 differences in six classes;
  **unclassified 0**:
  - `ref site_id differs` 380,117, where the spec agrees with Claude;
  - `lang id differs` 3,133 (Claude);
  - `provision host differs` 2,726 (Astra);
  - `provision path differs` 640 (Claude);
  - `ref host differs` 446 (Astra);
  - `ref extra` 1 (the quote.in).
- Every id, note, label, status, kind, href and file field agrees.
- The XML check matched all 387,063 rows to their elements. In each row,
  exactly one side has the spec's value. The host rows are all non-operative
  matter (`conv.end`, `signature-block`, `skeleton="yes"`), which Claude's
  parser does not yet set apart (item 4 of the queue 06 addendum A6). The
  site, lang-id and path rows are Astra's extract following the draft where
  the spec chose otherwise.
- Hand check: 26 rows, all six classes and every reason, read in the raw
  file text by a tag scan with no XML library
  (`docs/review/handcheck_extract_diffs.py`). All 26 are as described.
- Astra's classifier compared against an adapter over Claude's 82bed04 JSON.
  Each of its classes maps onto this comparison. The one count that differs
  between the two comparisons with the same cause, `ref host differs` 447
  against 446, is a reference in struck-out words in SR 1999/238. Claude's
  parser has read it as non-host since 5fcdf53, after 82bed04.

### Changes made on the way

- The validator and the manifest checks moved from
  `tools/nzlaw/extract_format.py` to `tools/nzlaw/extract_validate.py`. The
  first module decides an extract's bytes and is hashed into its
  `parser_revision`, so a change to a check no longer changes the extract.
  The move changed the hash once. The extract was regenerated, and against
  the item 2 manifest only the header shard differs (`extract_check.py
  --expect` reported exactly that), so `results/extract/` was updated.
- `check_manifest` crashed with a `KeyError` on a manifest in the draft's
  schema (Astra's). It now lists the missing keys as problems and still
  checks the hashes and row counts the manifest does hold.

### Tests

`tests/test_extract.py` gains five tests:
- an extract against itself has no difference;
- each kind of difference gets its class: label, path, href, id kind, lang
  id, `root_lang`, a missing note and an extra id, plus a file read by one
  side only and a file only one side has;
- a field one side never carries goes to the schema list;
- a field only some rows carry, an unknown field and a line that is not
  JSON are unclassified (exit 1), and an unreadable input exits 2;
- a manifest in another schema is reported, not a crash.

Three deliberate breaks of the comparison were each caught: no pairing in
a replaced run, a partly missing field taken as schema, and one side's rows
not counted for a file read by one side only.

### Gates

- Tests: 210 pass (205 before, 5 new).
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts; peak
  1,571 MB. The census and all 59 generated Lean files are byte-identical to
  the item 2 bench.

These are structural checks, not legal advice.

## Queue 07 (parser coverage) item 4: fallback (c), not triggered

Fallback (c), the Parliamentary Counsel Office's published markup spec,
applies only if normalized files fall below 8,800. They were 8,889 at the
end of queue 06 and are 8,890 of 8,890 since item 0, so no fallback work was
done.

`docs/review/PCO-MARKUP-SPEC.md` records, from the brief:
- the auditor's findings: the PCO page, and the guide and DTD zip it links;
- the licence: the DTD is treated as CC BY, with attribution to PCO. Neither
  the PDF nor the DTD is committed;
- the auditor's approximate coverage check;
- what to do if the fallback is ever triggered.

Nothing was fetched. No request went to any legislation.govt.nz host.

`docs/review/corpus_element_names.py` checks the coverage numbers against the
local corpus (28 s, peak 144 MB):
- The 8,890 files use 184 distinct element names, the auditor's number.
- All 184 are in `KNOWN_ELEMENTS`. The vocabulary has one more name,
  `deletewords`, which no corpus file uses.
- All 13 names the auditor found undeclared in the DTDs do occur.
- The largest is the Arbortext link markup: 51,609 links in 2,025 files. A
  vocabulary taken from the DTD alone would refuse these. So the DTD is a
  cross-check, not a replacement for the decided vocabulary.

If the fallback is ever triggered, the next step is to compare the DTD's and
the guide's names with `DECIDED_ELEMENTS` and `DECIDED_ATTRIBUTES` and
record every difference.

### Gates

- Tests: 210 pass. No code the tests or the extract use changed.
- `bench_pilot.py --limit-mb 6144 --no-search-cost`: 56 modules, all rc 0,
  none killed, 25 of 25 Acts; peak 1,656 MB; 476 s, against 145 s for the
  item 3 bench. The census and all 59 generated Lean files are
  byte-identical to the item 3 bench.

These are structural checks, not legal advice.

## Queue 06 addendum A6: non-operative matter, and the representation gaps

The addendum (from AUDIT-A6) has six items. Items 1 and 2 were done in
queue 07: SR 2016/225 is read since 2078856 (8,890 of 8,890 files; item 0
above names it as the one Māori-language instrument outside the te reo
parity work), and the canonical extract since 3cecb4f and 11eefe3. Item 5,
the merge of `codex/astra-tooling`, is the next commit.

### Item 4: non-operative matter

The parent decision of 2026-12-15: "convention end matter, signature
blocks, skeleton=yes content and struck words are NOT host. Report them as
a separate "non-operative" class in every count".

- **Parser** (`tools/nzlaw/parse_xml.py`): `conv.end` and `signature-block`
  are non-host blocks, and so is an element with `skeleton="yes"` (the
  attribute is checked: any value but `yes` or `no` refuses the file).
  With `struckoutwords` they are `NON_OPERATIVE_BLOCKS`. A block of another
  kind inside one of them wins (amending text in a convention's annex stays
  amending text), so the class holds only what would be host but for the
  rule. Targets and definitions inside non-operative matter stay ones a host
  reference may land on (`resolvable`): the Takeovers Code in SR 2000/210 is
  a `conv` whose `conv.end` holds the Code's own schedules, which host
  clauses cite. Making them non-host targets turned 117 such host references
  into "dangling: target is in non-host text" on a first run; that run was
  dropped. A non-operative provision keeps its own history notes.
- **Report** (`tools/nzlaw/faults.py`, `tools/nzlaw/report.py`): the
  references table has a non-operative column, a new provisions table splits
  host, non-operative and other non-host, and a "Non-operative matter"
  section gives the class by block and what each check finds when it reads
  the class alone, as if it were host text.
- **Extract**: format version 2 adds `non_operative` to `provision` and
  `ref` records (`docs/EXTRACT-FORMAT.md`, "Non-operative matter"). The
  validator and the comparison still read version 1.
- **Tests**: `NonOperativeMatterTests` (`tests/test_vocabulary.py`) and the
  new extract tests in `tests/test_extract.py`.

Before and after, over the corpus's normalized JSON: 77 of 8,890 files
change. 2,726 provisions and 446 references go from host to non-host (the
447th non-operative reference, in struck words, was non-host before). 601
targets and 596 non-targets keep `host: true` and only name their new block.
96 history entries move with their provisions from the host list to the
non-host one. No other field changes. On the 50 files that hold non-operative
provisions, duplicate-label findings go from 54 to 49: the two live
duplicates in the Double Taxation Relief (Spain) Order 2006 (schedule
paragraphs a and b) and three note-mark duplicates in the International
Energy Agreement Act 1976 now sit in non-operative matter. Read alone, the
class gives exactly those five.

Corpus counts by block are in `docs/EXTRACT-FORMAT.md`. A structural
observation for review, not legal advice: PCO marks more than treaties as
`conv`. The Takeovers Code's schedules (347 provisions, 112 references, 74
history notes) and the Wi Pere Trust's constitution (136 provisions, 18
notes) are in `conv.end`, and New Zealand amendments change them. Under the
decision they are non-operative. The class keeps them visible, and a host
reference into them still resolves.

### Items 3, 4 (paths, root language) and 6

Each point is checked in Claude's extract and written down in
`docs/EXTRACT-FORMAT.md`, "Decisions": the Cook Islands note DLM316987 holds
both events; note LMS1624741 holds SL 2026/92; all 186,767 notes are rows
(19,347 outside any `prov` with an id); a site is the nearest enclosing target
with an id, not only a provision; 3,425 `lang` rows in 38 files; the
schedule-restart path; both root language fields. None was a gap in the
extract: AUDIT-A6's counts came from an adapter's projection of the JSON. No
document says "3,001 files" (item 6).

### Verification

- Tests: 222 pass.
- `bench_pilot.py --limit-mb 6144`: 56 modules, all rc 0, 25 of 25 Acts;
  peak 1,643 MB; 163 s. The generated Lean is byte-identical to the queue 07
  bench. In the pilot the class is one `skeleton="yes"` paragraph (Income Tax
  Act 2007 s FE 2(1)(cd)), with no reference, and the targets in two Acts'
  convention end matter keep `host: true`.
- Corpus ingest: 8,890 read, 8,890 normalized; 120 s, peak 1.3 GB.
- Extract: two extracts from two separate ingest runs are byte-identical
  (788 shards and the manifest); the validator finds no problem.
- Against Claude's version 1 extract: 3,172 differences, all `host` (2,726
  provisions, 446 references). Against Astra's at 4de6617: byte-identical in
  all 736 shards once `non_operative` is dropped
  (`docs/review/match_manifest.py`; `docs/review/EXTRACT-COMPARE.md`).
- Not rebuilt here: the full-corpus report (`results/corpus/`), which queue
  09 brings to 8,890 files.

These are structural checks, not legal advice.

## Queue 09 (AUDIT-7) item 1: amendment-chain bugs

AUDIT-7 found four bugs in the chain checks of queue 05 item 6 (above).
Each fix has its own commit and a test that fails on the code before it.
Counts are over the 8,890 corpus files. B0 is a fresh ingest, index and
report at 88e0985. The committed `results/corpus/` files are regenerated
once, after the four fixes.

### Bug 1: an assent date bound by identifier alone

Before this fix, a note's single identifier chose the amending instrument,
and nothing else was looked at. The note's date was then compared with that
instrument's assent or signature date. When the identifier in a note is
wrong, as in "section 413 of the Criminal Procedure Act 2011 (2013 No 81)",
the date was compared with an unrelated Act's assent.

**The rule now** (`tools/nzlaw/chains.py`, `_Dates.amending`):

- **Binding.** An identifier binds only when a second piece of evidence
  bears it out. Either the note's amending-provision link has that
  instrument as its one corpus holder (confirmed by link), or the
  instrument's title is in the note's text (confirmed by title).
- **Title matching.** Titles are compared after folding case, accents,
  apostrophes and punctuation. So "Taxation Accrual Rules and Other
  Remedial Matters) Act 1999", with a bracket missing, still names its Act.
- **Format variant.** In a note of secondary legislation, "(YYYY No N)" is
  also tried as SR or SL YYYY/N, under the same rule. This is the format
  variant of queue 06 item 5.
  - If that instrument is outside the corpus and the link has no corpus
    holder, the note is not compared, and it is counted under its own
    reason.
  - There are 5 such notes: the "(2017 No 29)" notes in the Health
    Entitlement Cards Amendment Regulations 2016.
- **Outside the corpus.** An identifier whose instrument is outside the
  corpus is "identifier outside the corpus", as before.
- **New class.** Anything else is the new **identifier-mismatch** class. It
  is a row in the findings, and no date is ever compared. The row gives:
  - the note's identifier;
  - the instrument it names, and that instrument's title;
  - the link's holder;
  - the note's amending-leg.
- **Unchanged cases.**
  - A note with no identifier is bound by its link's one holder.
  - A note with several identifiers is not compared (bug 2 is about their
    dates).

**The audit's rows.** `docs/review/chain_binding.py` lists B0's assent and
signature rows whose bound title is not in the note's full text, comparing
with only case and accents folded. There are 13 assent rows and 1 signature
row.

- The audit's 13 are the 13 assent rows.
- The log's 12 are those 13 less the Taxation Accrual note, whose title
  lacks a bracket.
- 5 are in the "(2017 No 29)" form.

| Instrument, provision | Notes | Bound at B0 | What the note names | Now |
|---|---|---|---|---|
| Parole Regulations 2002 r 3 | DLM5445003 | Legal Services Amendment Act (No 2) 2013 | Criminal Procedure Act 2011 (2013 No 81); link in 2011 No 81 | identifier-mismatch |
| Taxation Review Authorities Act 1994 ss 2, 13, 13A | LMS976287, LMS976651, LMS976666 | Firearms Prohibition Orders Legislation Amendment Act 2024 | Charities Amendment Act 2023 (2024 No 34); link in 2023 No 34 | identifier-mismatch (3) |
| Tax Administration Act 1994 s 80 | LMS1019911 | Regulatory Systems (Economic Development) Amendment Act 2025 | Taxation (Annual Rates for 2023–24, …) Act 2024 (2025 No 11); link in 2024 No 11 | identifier-mismatch |
| Evidence Act 2006 s 95 | LMS1617829, LMS1617830 | Secondary Legislation Confirmation Act 2026 | Crimes Legislation (Stalking and Harassment) Amendment Act 2025 (2026 No 72); link in 2025 No 72 | identifier-mismatch (2) |
| Health Entitlement Cards Amendment Regulations 2016 r 4 | DLM7214916 to DLM7214920 | Outer Space and High-altitude Activities Act 2017 | Health Entitlement Cards Amendment Regulations 2017 (2017 No 29); no link | not compared: format variant, SR 2017/29 outside the corpus (5) |
| Taxation (Simplification and Other Remedial Matters) Act 1998 s 64 | DLM433045 | Taxation (Accrual Rules and Other Remedial Matters) Act 1999 | the same Act, a bracket missing | assent, as before (confirmed by title) |
| Court Martial Appeals Act 1953 s 1 | DLM1947600 | Courts-Martial Appeals Act Commencement Order 1955 | "Courts Martial Appeals Act Commencement Order 1955 (SR 1955/41)" | signature, as before (confirmed by title) |

**The 52 identifier-mismatch rows** are listed in
`results/review/chain-binding.json`.

- 29 have a link into another instrument.
- 22 have no link, and an amending-leg that names another instrument.
- 1 has neither: Telecommunications (TSO, Broadband, and Other Matters)
  Amendment Act 2011 s 2(2), DLM4193703. Its text is "an Order in Council
  (SR 2011/302) having been made under section 36", which names the order
  by number only.

7 of the 52 were the assent rows above. At B0 the other 45 were compared
with the date of the instrument their identifier names, and gave no
finding.

**Counts, B0 → now:**

| | B0 | Now |
|---|---:|---:|
| notes compared | 150,788 | 150,731 |
| found by identifier | 149,842 | 149,785 |
| &nbsp;&nbsp;of which confirmed by link / by title | | 147,947 / 1,838 |
| found by link holder | 946 | 946 |
| not compared: identifier-mismatch / format variant outside the corpus | | 52 / 5 |
| assent rows / signature rows | 255 / 3 | 243 / 3 |
| findings | 1,485 | 1,525 |

`docs/review/chain_diff.py` compares the two reports row by row:

- 12 assent rows leave.
- 52 identifier-mismatch rows arrive.
- 246 assent and signature rows gain only the new field
  `amending_confirmed_by`.

`docs/review/summary_diff.py` compares two report summaries key by key.

**Tests.** `IdentifierBindingTests` in `tests/test_chains.py` has three
tests, and all three fail on the code before the fix:

- An identifier contradicted by its link is a mismatch row, not an assent
  row.
- "(2017 No 29)" in a regulation:
  - it is not compared when SR 2017/29 is outside the corpus;
  - "(2017 No 5)", whose text names SR 2017/5 by its title, is compared
    with that regulation's signature (a format variant).
- Binding is confirmed by title (an apostrophe folded) and by link, and the
  counts are checked.

`results/fixtures/report.json` gains the new check's text and the
`confirmed_by` counts (link 0, title 0).

### Bug 2: only a note's first amendment date was read

Before this fix a note had one date: the first "d Month yyyy" in its first
`amendment-date` element. Two things followed.

- When that element held no date ("amended", "Section 9"), the note was
  undated, even though a later `amendment-date` held one. These are the
  audit's 4 notes.
- A note that records several events was read as its first event only.
  "Section 85B was inserted, as from 17 October 1960, by ... (1960 No 32)
  and repealed, as from 1 January 1967, by ... (1966 No 39)" (Cook Islands
  Amendment Act 1957, DLM316987) had the operation "inserted": the repeal
  was not seen, and the note's two identifiers kept it out of every date
  comparison ("several identifiers").

The code landed in the automatic save `21a335e` when the queue 09
run stopped at its usage limit. This run re-checked it from a fresh
ingest, index and report at that commit (gates below) before writing it up.

**The rule now:**

- **Events** (`history_events`, `tools/nzlaw/parse_xml.py`). A note with
  more than one `amending-operation`, or more than one `amendment-date`,
  gets a list of events. A new event begins at each `amending-operation`
  after the first. Each event has its operation, the text of each of its
  `amendment-date` elements, its first `amending-provision` link, its first
  `amending-leg`, and its own text. Five corpus notes mark a date as an
  operation ("inserted, on `<amending-operation>`5 December
  1951`</amending-operation>`"): such an element is a date of its event, not
  a new event. Every other note is its own single event, and its normalized
  JSON is unchanged.
- **Dates** (`event_dates`, `note_dates`, `tools/nzlaw/chains.py`). Every
  `amendment-date` of every event is read. An element with no date in it is
  skipped. With no dated element, an event's date is "on d Month yyyy" in
  its own text, never "with effect on", as before. The note's commencement
  date is its first event's first date. The after-version check reads the
  note's latest date.
- **Whose event** (`subject_events`). An event is about the provision the
  note names when it is the first, when only "and" joins it to the one
  before ("Section 85B was inserted, ... and repealed, ..."), or when its
  own subject is the note's provision ("... (SR 1965/128). Section 84A was
  repealed", "This section was repealed", "It was further amended"). A later
  event with a subject of its own ("..., and paragraph (d) was repealed",
  "These words were in turn substituted") is about something else. Only
  events about the note's provision decide whether the note records a
  deletion (and on what date) or restores the provision.
- **Assent and signature.** Each dated event is bound to its own amending
  instrument by bug 1's rule, from the identifiers, link and text of that
  event. Events of one note bound to the same instrument are compared
  once, at their earliest date. A finding row names the event compared
  (`event`, its number) and lists all the note's dated events (`events`:
  operation and dates). Since queue 10 item 1 it also gives the date
  compared (`compared_date`; below).

**Corpus counts, after bug 1 → after bug 2** (8,890 files; reports at
`6094348` and `21a335e`; `docs/review/summary_diff.py` on their summaries;
note counts from `docs/review/note_events.py`):

| | After bug 1 | After bug 2 |
|---|---:|---:|
| history notes on provisions | 166,699 | 166,699 |
| notes with events (by number of events: 1 / 2 / 3 / 4 / 5 / 6) | | 311 (16 / 203 / 69 / 17 / 4 / 2) |
| &nbsp;&nbsp;of which several events, one of them undated | | 57 |
| dated notes / undated (**commencement** rows) | 166,489 / 210 | 166,493 / 206 |
| dated events | | 166,852 |
| notes with more than one date | | 260 |
| compared with the amending instrument's date | 150,731 | 150,939 |
| &nbsp;&nbsp;confirmed by link / by title | 147,947 / 1,838 | 147,988 / 2,005 |
| not compared: several identifiers | 509 | 408 |
| not compared: identifier outside the corpus | 12,393 | 12,638 |
| not compared: no identifier and no link / no single link holder | 472 / 8 | 477 / 9 |
| not compared: same instrument as an earlier event of the note | | 5 |
| **assent** rows / **signature** rows | 243 / 3 | 250 / 3 |
| deletion notes | 28,305 | 28,317 |
| &nbsp;&nbsp;named provisions deleted in the text / restored later | 22,704 / 2 | 22,709 / 4 |
| &nbsp;&nbsp;**deletion-missing** | 24 | 25 |
| deleted provisions recorded on them or above / elsewhere | 23,624 / 2 | 23,629 / 1 |
| **deleted-unrecorded** (with a deletion note not read) | 548 (50) | 544 (52) |
| findings | 1,525 | 1,525 |

The 260 notes with more than one date are the 260 that the cross-review of
Astra 35b8fd4 listed as "several dates in the note; Claude takes the first"
(`docs/review/ASTRA-35b8fd4.md`, section 4.2).

**Which rows changed** (`docs/review/chain_diff.py`, the bug 1 report
against the bug 2 report): 8 rows leave, 8 arrive, and 3 keep their key
with fields changed.

- Leave, **commencement** (4): the audit's four notes. Each has a first
  `amendment-date` with no date and a second with one. Adoption Act 1955
  s 2(1) (DLM4720832: "amended", then 24 September 1965); Geneva
  Conventions Act 1958 s 9 (DLM318067: "Section 9", then 10 July 1987);
  Maori Community Development Act 1962 s 7 (DLM341091); Tax Administration
  Act 1994 s 120O (DLM355331).
- Leave, **deleted-unrecorded** (4): Cook Islands Amendment Act 1957
  ss 83A, 84A and 85B, and Statutes Amendment Act 1945 s 78. Each note
  inserts or amends the section and then repeals it. The repeal is read
  now.
- Arrive, **assent** (7). Each note has two or three events, each by its
  own Act, so it had several identifiers and was never compared. Now each
  event is compared with its own Act:
  - Government Superannuation Fund Amendment Act 1969 ss 2, 5 (three
    notes), 7 and 8 (6 rows). Each is the first event, dated before its
    Act's assent: "as from 20 April 1972" by the Government
    Superannuation Fund Amendment Act 1972, assented 20 October 1972.
  - Industrial and Provident Societies Act 1908 s 20 (DLM144651), event 3:
    words substituted "as from 1 July 1989" by the Public Finance Act 1989,
    assented 26 July 1989.

  These are retrospective commencements, like most assent rows: listed,
  not called defects.
- Arrive, **deletion-missing** (1): University of Otago Amendment Act 1961
  s 2, DLM334209: "Subsection (2) was inserted by ... and repealed, as from
  1 January 1991, by ...". The repeal is read now. In the raw XML s 2 has
  one unlabelled subsection holding repealed definitions and no subsection
  (2), so the row is like the 24 before it.
- Fields changed (3):
  - Residential Tenancies Amendment Act 1992 ss 3 and 7 (deleted-unrecorded)
    now count a deletion note above them that is not read: "This section
    substituted section 19(1)(b) of the principal Act. It was repealed, as
    from 1 May 1996, ...". The repeal ("It") is read. The note's name is
    not a label path. Reader limit.
  - Local Government Act 2002 s 253(a), LMS1456084, "amended, on 1 July
    2025, on 27 August 2025" (assent): the row now lists both dates. The
    date compared is unchanged (1 July 2025, against assent on 26 August
    2025). Which date governs is still undetermined (cross-review section
    10a).

**Tests.** `EveryEventTests` in `tests/test_chains.py` has five tests over
notes modelled on the corpus: DLM316987 (C1), the University of Otago
Amendment Act 1961 note DLM334259 (U1), DLM318067 (G1), a paragraph list
with a later event of its own (P1), Cook Islands Act 1957 s 84A (K1), and a
date marked as an operation (D1).

- Four fail on the bug 1 code (`6094348`, run with a shim for the new
  `note_dates` import; `work2` scratch). They test: event by event, each
  event against its own Act, a dateless first element, and a later event
  with its own subject.
- The fifth is a control: a date marked as an operation is not a new
  event. It passes on both.

**Gates** (at `21a335e`, this run):

- Fresh ingest: 8,890 read, 8,890 normalized, 0 refused; 123 s, peak
  1,221 MB.
- Index: content identical to the index at `88e0985` (decompressed sha256
  equal); 125 s, peak 783 MB.
- Report: 40 s, peak 6,413 MB. `report.json` and `report.md` are
  byte-identical to the stopped run's bug 2 report.
- Extract: the parser change alters no extract row. Only the header's
  `parser_revision` changes, in shard 0. `results/extract/manifest.json`
  carries the new hash; `extract_check.py --expect` finds 0 problems.
- `bench_pilot.py` (the stopped run, same code): 56 modules, all rc 0, 25
  of 25 Acts, 29,645 internal and 2,085 external claims, peak 1,675 MB. Its
  59 Lean files are byte-identical to bug 1's bench. History notes are not
  Lean claims.
- Tests: 407 pass (402 after bug 1, 5 new).
- `results/fixtures/report.json` gains the two new commencement counts
  (`dated_events` 1, `notes_with_several_dates` 0).

### Bug 2, finished (queue 10 item 1, AUDIT-8)

AUDIT-8 found the bug 2 code (`21a335e`) working but not finished. It had
no section here, no row diff, no regenerated results and no hand check of
the moved rows. `f48ea59` wrote the section above and the row diff, and
`717b9d5` regenerated the results. This part adds three things: the hand
check, which led to one change in the rows; the named test; and the
extract check.

**The audit's 11 and 11.** AUDIT-8 saw 11 rows leave and 11 arrive, with
findings still 1,525. These are the 8 rows that leave, the 8 that arrive
and the 3 rows whose fields change (above). A diff of whole rows counts a
changed row on both sides. The counts are the audit's: assent 243 → 250,
commencement 210 → 206, deleted-unrecorded 548 → 544, deletion-missing
24 → 25.

**Hand check against the XML.** `docs/review/bug2_handcheck.py` re-reads
the XML with ElementTree, not with the parser, for five notes:

- three of the seven assent rows that arrived, each of a different shape;
- the deletion-missing row that arrived;
- DLM316987.

For each note it records:

- the note's marked-up parts, in document order;
- each "(YYYY No N)" in the text, with the named Act's root `date.assent`,
  read from that Act's own file;
- the corpus files that hold each `amending-provision` link;
- the holder's `deletion-status`, and the labelled elements inside it;
- the note's rows, and the holder's rows that name no note.

The output is `results/review/bug2-handcheck.json`.

| Note | Provision | What the XML has | Verdict |
|---|---|---|---|
| DLM392072 | Government Superannuation Fund Amendment Act 1969 s 2 | Two events. (1) Amended "as from 20 April 1972" by s 2(2) of 1972 No 33. The link DLM406581 is in 1972 No 33, assented 20 October 1972. (2) Substituted "as from 1 November 1976" by s 3(3) of 1976 No 30, assented 1 November 1976. | Assent row on event 1, as reported. Event 2 falls on its Act's assent day, so it gives no row. |
| DLM392305 | the same Act, s 7 | Five events. (1) to (4) are "as from 15 April 1976", by s 13 of 1976 No 30 (links in that Act), assented 1 November 1976. (5) "The third proviso was omitted, as from 1 April 1988", by 1988 No 19. Its leg reads "Government Superannuation Amendment Act 1988", without "Fund". Its link DLM128787 is in 1988 No 19, assented 28 March 1988. | One assent row, as reported: events 1 to 4 are compared once. Event 5 is bound by its link and falls after its Act's assent. Its subject is the proviso, so it does not delete s 7. |
| DLM144651 | Industrial and Provident Societies Act 1908 s 20 | Three events. (1) "as from 1 April 1964", by 1963 No 46. (2) "as from 1 April 1978", by 1977 No 65. Both Acts are outside the corpus. (3) "as from 1 July 1989", by s 83(7) of the Public Finance Act 1989 (1989 No 44). The link DLM163167 is in that Act, assented 26 July 1989. | Assent row on event 3, as reported. The row's own dates did not show this (below). |
| DLM334209 | University of Otago Amendment Act 1961 s 2 | "Subsection (2) was inserted by … (1989 No 156) and repealed, as from 1 January 1991, by … (1990 No 60)". Both Acts are outside the corpus, and neither link has a corpus holder. Section 2 has no `deletion-status`. It has one unlabelled subprov holding paragraphs (a), (b), (a), (b) and (c), and no subsection (2). | Deletion-missing, as reported, like the 24 before it. |
| DLM316987 | Cook Islands Amendment Act 1957 s 85B | Two events: inserted "as from 17 October 1960" by 1960 No 32, and repealed "as from 1 January 1967" by 1966 No 39. Both Acts are outside the corpus. Section 85B, in Part 3, has `deletion-status="repealed"`. | No row on the note or on the section. The repeal records the deletion. Neither date can be compared, as neither Act is in the corpus. |

DLM316987 is in the Cook Islands Amendment Act 1957 (`act_public_1957_103`),
not the Cook Islands Act 1957. The comments in `tests/test_chains.py` now
say so.

**What the hand check changed: the date compared.** An assent or signature
row gave `note_date`, the note's first date, beside the amending Act's
date. Its reason read "the note's commencement date is before the amending
Act's assent". So for DLM144651 the row read "1964-04-01, amending assent
date 1989-07-26". The date compared was event 3's, 1 July 1989, and the
row showed it only in its list of events. Also, when two events of one
note are bound to the same Act, they are compared once, at the earlier
date, and the row did not give that date at all.

The change (`tools/nzlaw/chains.py`, `tools/nzlaw/report.py`):

- Every assent and signature row gives `compared_date`, the date compared.
  `note_date` is unchanged.
- The two reasons now read "the earliest date of the note's events by the
  amending Act is before that Act's assent" and "the earliest date of the
  note's events by the amending instrument is before it was signed".
- `report.md` adds "compared *date*, event *n*" when the date compared is
  not the note's first.

Nothing is compared differently. The corpus report at this code (8,890
files; report under the memory check, rc 0, 2.45 GiB) gives:

- `docs/review/chain_diff.py`, against the committed rows: no row leaves
  and none arrives. All 253 assent and signature rows change, in
  `compared_date` and `reason` only.
- In 252 of the 253, `compared_date` equals `note_date`. DLM144651 is the
  one that differs.
- `docs/review/summary_diff.py`: the summary changes in the two reasons
  only.

`results/corpus/amendment-chain-findings.jsonl.gz`,
`results/corpus/report-summary.json` and the fixture report (the two
reasons) are regenerated. `ComparedDateTests` has two tests, and both fail
on the code before:

- I1, shaped like DLM144651, gives event 3's date;
- M1 has two events by one Act, the later one dated earlier, and gives that
  earlier date.

**The named test.** `test_cook_islands_note_dlm316987_inserted_in_1960_and_repealed_in_1967`
(`EveryEventTests`, note C1) checks:

- the two events and their dates;
- that both events are about s 85B;
- that each binds its own Act, by identifier, confirmed by title;
- that the note records the deletion, and gives no row.

**The extract.** No parser change since `6094348` moved an extract row.
`docs/review/extract_rows_since.py` checks a fresh extract at `f7db0b2`
against `git show 6094348:results/extract/manifest.json`. This run changes
no file the extract's revision hashes.

- 787 of the 788 shards are byte-identical.
- The first shard is identical once the old `parser_revision` is put back
  into its header line.

So only the header changed, as AUDIT-8 saw. There was one slip. The
automatic save `21a335e` regenerated `results/extract/manifest.json`
but not `totals.json`. From `21a335e` to `875610f`, `totals.json` kept
`6094348`'s `parser_revision`. `8989427` regenerated both, and every later
parser change has regenerated both in its own commit. History is not
rewritten.

### Bug 3: words omitted were read as the deletion of the provision

Before this fix, any note whose operation was "omitted" was a deletion
note, whatever was omitted. One note shows the problem. In the Rural
Intermediate Credit Amendment Act 1931, s 3 has note DLM209573: "In
subsection (1) the words the Corporation or (as amended by section 11 of
the Rural Intermediate Credit Amendment Act 1946) were omitted by section
45(2) of the State Advances Corporation Act 1965; and the word association
was substituted …".

- The note's text before "were" is longer than its name element "(1)" plus
  120 characters, so its name was read as "(1)": subsection (1) of s 3.
- Subsection (1) is in force, so the note gave a deletion-live row.

**The rule now** (`removes_words`, `removing_words`, `tools/nzlaw/chains.py`):

- **Words removed.** A deleting event about the note's provision removes
  words when the subject of its operation (the text before the operation)
  is "the words", "the word" or "the expression". The subject may stand
  alone or be placed by "In …":
  - "The words returnable in the said Court were omitted";
  - "In subsection (4) the expression or section 46 was omitted".
- **Partial deletion.** A note whose only deletion removes words records a
  partial deletion. The provision stays in the text, so the note is an
  amendment of it, not a deletion note.
  - It is counted as `partial_deletions_words_removed` with the
    deletion-note counts.
  - It is never compared with the text's deletion status.
  - Like any amendment, it may enter the provision's version sequence.
- **Still a deletion.** A subject that names a provision first is still a
  deletion of that provision. "Subsection (3), and the words … in
  subsection (2), were repealed" deletes subsection (3).
- **Why not the broader rule.** The automatic save `00b642d` had a
  broader rule: "the words" anywhere before the operation.
  - On the corpus it gives the same 10 notes.
  - But it reads the last example as words only, and so loses the repeal
    of subsection (3). The control test below fails on it.

**The 10 notes** (`docs/review/partial_deletions.py`;
`results/review/partial-deletions.json` has the text of each):

| Instrument | Provision | Note | Subject of "omitted" |
|---|---|---|---|
| Industrial and Provident Societies Act 1908 | s 15 | DLM144637 | In paragraph (c)(iii) the words |
| Declaratory Judgments Act 1908 | s 3 | DLM176500 | The words |
| Rural Intermediate Credit Amendment Act 1931 | s 3 | DLM209573 | In subsection (1) the words (the bug's row) |
| Maori Housing Amendment Act 1938 | s 27 | DLM224977 | The words |
| Tokelau Amendment Act 1963 | s 1 | DLM348208 | The word |
| Government Superannuation Fund Amendment Act 1972 | s 6 | DLM406591, DLM406593, DLM406595 | In subsection (4), (5), (6)(b) the expression |
| Tokelau Amendment Act 1974 | s 1 | DLM425930 | The word |
| Local Government Amendment Act 1989 | s 25D | DLM142084 | The expression |

- Before the fix, 9 of the 10 were deletion notes whose name is not a
  label path, so they were not checked. The 10th is DLM209573.
- The broader rule of `00b642d` picks out no other note in the corpus
  (`broad_only` 0).
- Two other notes have an "omitted" event about their provision. Both omit
  a definition:
  - "Minister: omitted" (Life Insurance Amendment Act 1920 s 7,
    DLM193433);
  - "Administering authority: inserted …, and omitted" (Cook Islands
    Amendment Act 1957 s 76, DLM316930).

  They stay deletion notes. They are not checked, because a definition's
  name is not a label path, the same as "Section 2(1) colour of right:
  repealed".

**Corpus counts, after bug 2 → after bug 3.** Over the 8,890 files, with
the same normalized files and index (`21a335e`), comparing the two reports
with `summary_diff.py`:

| | After bug 2 | After bug 3 |
|---|---:|---:|
| deletion notes | 28,317 | 28,307 |
| partial deletions (words removed) | | 10 |
| deletion notes not checked: the amended provision is not a label path | 4,557 | 4,548 |
| **deletion-live** | 61 | 60 |
| findings | 1,525 | 1,524 |

No other count changes: none of the dates, deleted provisions or version
sequences.

**Which rows changed** (`docs/review/chain_diff.py`):

- One row leaves, the bug's: deletion-live, Rural Intermediate Credit
  Amendment Act 1931 s 3, note DLM209573, named `body:3/1`.
- No row arrives, and no row changes.

**Tests.** `PartialDeletionTests` in `tests/test_chains.py` uses five notes:

- W1, modelled on DLM209573, with its two events;
- W2, shaped like DLM406591;
- W3, shaped like DLM176500;
- X4, a repeal of a subsection that the text has in force;
- X5, a repeal of subsection (3) together with words of subsection (2).

There are two tests:

- `test_words_omitted_from_a_subsection_are_a_partial_deletion` fails on
  the bug 2 code (`f48ea59`), where W1, W2 and W3 are deletion notes.
- `test_a_subsection_repealed_with_words_is_still_a_deletion`:
  - fails on `f48ea59`, where W1's deletion-live row joins X4's;
  - fails on `00b642d`, where X5 is read as words only and s 5(3) becomes
    a deleted-unrecorded row.

Both old trees ran with a shim for the new `removing_words` import
(`work2` scratch). The other 23 chain tests pass on both.

**Gates** (this run):

- Report over the corpus: rc 0, 89 s, peak 5,380 MB.
- `results/fixtures/report.json` and `report.md` gain the new counter (0).
- Tests: 409 pass (407 after bug 2, 2 new).
- `bench_pilot.py --limit-mb 6144`: 56 modules, all rc 0, none killed, 25
  of 25 Acts. 25,952 target rows, 29,645 internal and 2,085 external
  claims, 1 hint miss. The largest `lean` process is 1,453 MB (Education
  and Training Act 2020); the whole bench peaks at 1,640 MB, in 423 s. The
  generated Lean is byte-identical to bug 2's bench. History notes are not
  Lean claims.

### Bug 4: a repeal marked on a provision's only, unlabelled subsection

Before this fix, a provision was deleted in the text only when it, or a
provision, Part or schedule above it, carried a deletion status. Income Tax
Act 2007 s MB 14 has none. Its body is one `subprov` with an empty label,
an empty paragraph and `deletion-status="repealed"`. Its note DLM7225562,
"Section MB 14: repealed, on 30 March 2017, …", therefore named a section
read as in force, and gave a deletion-live row.

The parser makes a provision record only for a labelled element (or a
`prov` with an id). The unlabelled subsection has no record, and its status
reached only its own descendants, so nothing the chain checks read held it.

**The rule now:**

- **Parser** (`body_deletion_status`, `tools/nzlaw/parse_xml.py`). Take a
  `prov` with no `deletion-status` of its own, inside nothing deleted.
  When its `prov.body` holds exactly one `subprov`, that subprov has no
  label (or an empty one), and it carries a `deletion-status`, the
  provision's record gains `body_deletion_status` with that value.
  - Nothing else in the record changes, and no other code reads the new
    field.
  - The record's `status` stays `live`: the reference checks and the Lean
    claims are unchanged.
- **Chain checks** (`marked_deletion`, `tools/nzlaw/chains.py`). The
  deletion status the text marks on a provision is its own or, when it has
  none, its body's. The deletion checks read that:
  - whether a note's named provision is deleted in the text;
  - whether a provision is a deleted one that needs a note recording it
    (`deletions.marked_on_its_body` counts these);
  - the provision a bare "Repealed, as from …" note names.

  A deleted-unrecorded row for such a provision says
  `deletion_marked_on: its one unlabelled subsection`.
- **Not widened.** A section whose labelled subsections are each repealed,
  with no status of its own, stays in force. Each labelled subsection is
  its own record with its own status. There are 6 such sections in the
  corpus, and their notes record each subsection's repeal, not the
  section's.

**The corpus has 11 such provisions, not 1.** `docs/review/body_deletions.py`
scans the raw XML: 11 unmarked `prov` elements whose body is one
unlabelled, deleted `subprov`, each with no text left. The scan's output is
`results/review/body-deletions.json`, with each provision's notes.

| Instrument | Provision | Body's status | The note recording it |
|---|---|---|---|
| Animal Welfare Act 1999 | s 201 | expired | DLM1859822 "Section 201: expired, on 1 January 2006, by section 202." |
| Cadastral Survey Act 2002 | s 50 | expired | DLM2392902 "Section 50: expired, on 2 June 2003, by section 51." |
| Land Transport Management Act 2003 | s 114 | repealed | LMS1607383, repealed on 7 May 2026 |
| Social Workers Registration Act 2003 | s 43 | repealed | LMS636361, repealed on 28 October 2021 |
| Income Tax Act 2007 | s MB 14 | repealed | DLM7225562, repealed on 30 March 2017 (the audit's row) |
| Waitaha Claims Settlement Act 2013 | s 55 | repealed | LMS635563, repealed on 28 October 2021 |
| Food Act 2014 | s 214 | repealed | LMS564344, repealed on 28 October 2021 |
| Rights for Victims of Insane Offenders Act 2021 | s 29 | repealed | LMS631896, repealed on 21 December 2021 |
| Resource Management (National Environmental Standards for Commercial Forestry) Regulations 2017 | r 77A; Sch 3 cl 3, cl 4 | revoked | LMS1624698, LMS1624805, LMS1624806, revoked on 4 June 2026 |

- Each of the 11 had a deletion-live row before the fix.
- The audit counted 1 because only MB 14 was one-sided in the cross-review.
  - All 11 rows are in the 1,475 committed rows of `6bdae76`
    (`results/corpus/amendment-chain-findings.jsonl.gz`), which the
    cross-review compared.
  - The cross-review names its 11 Claude-only deletion-live rows
    (`docs/review/ASTRA-35b8fd4.md`, section 8, lines 11 to 19). MB 14 is
    the only one of these 11 provisions among them.
  - So the other 10 were among the 50 rows that both tools reported
    ("deletion note, element in force", section 4.3). Astra's E3 reads
    these 10 sections as in force too.

**Corpus counts, after bug 3 → after bug 4.** Over the 8,890 files, from a
fresh ingest and index at this code, compared with `summary_diff.py`:

| | After bug 3 | After bug 4 |
|---|---:|---:|
| deleted provisions | 24,211 | 24,222 |
| &nbsp;&nbsp;of which marked on their body | | 11 |
| &nbsp;&nbsp;recorded (on it or above) | 23,630 (23,629) | 23,641 (23,640) |
| deletion notes naming provisions deleted in the text | 22,709 | 22,720 |
| **deletion-live** | 60 | 49 |
| findings | 1,524 | 1,513 |

**Which rows changed** (`docs/review/chain_diff.py`):

- 11 deletion-live rows leave, the 11 provisions above.
- No row arrives. In particular no deleted-unrecorded row arrives: each of
  the 11 is recorded by its own note.
- No row changes.

**Tests.** `BodyDeletionTests` in `tests/test_chains.py` uses four
sections:

- s 17, shaped like MB 14, with its two notes;
- s 18, whose one unlabelled subsection is in force;
- s 19, whose one subsection is labelled and repealed;
- s 20, marked on its body, with no note.

There are three tests:

- `test_a_repeal_marked_on_the_only_unlabelled_subsection_deletes_the_provision`
  (the records' new field, and no row for M1) fails on the bug 3 code
  (`875610f`).
- `test_a_provision_deleted_on_its_body_needs_a_note_recording_it` (s 20 is
  deleted-unrecorded; counts) fails on `875610f`.
- `test_an_unlabelled_subsection_in_force_or_a_labelled_one_does_not` is a
  control: ss 18 and 19 stay deletion-live. It passes on both.

Two older tests compare the whole `deletions` count and gain the new key
(0); on `875610f` they fail by that key only.

**Gates** (this run):

- Fresh ingest: 8,890 read, 8,890 normalized, 0 refused; 244 s, peak
  1,117 MB. Against the bug 2 ingest (`norm_fields_diff.py … 
  body_deletion_status`), no file differs beyond the new field: 11 objects
  carry it.
- Index: content identical to the bug 2 index (decompressed sha256 equal);
  137 s, peak 770 MB.
- Report: rc 0, 39 s, peak 7,461 MB (this Mac's `ru_maxrss` for the same
  report has ranged from 4.9 to 7.5 GB today; item 4 measures it properly).
- Extract: two runs from this ingest are byte-identical (788 shards and
  the manifest). Against the committed manifest, only the header's
  `parser_revision` and so shard 0 differ, so no extract row changed.
  `results/extract/manifest.json` and `totals.json` carry the new revision.
  `totals.json` had still carried an older revision than the manifest,
  with the same counts. `extract_check.py --expect` finds 0 problems.
- `results/fixtures/report.json` and `report.md` gain the new counter (0).
- Tests: 412 pass (409 after bug 3, 3 new).
- `bench_pilot.py --limit-mb 6144`: 56 modules, all rc 0, none killed, 25
  of 25 Acts. 25,952 target rows, 29,645 internal and 2,085 external
  claims, 1 hint miss. The largest `lean` process is 1,656 MB (Income Tax
  Act 2007, Part 3 check); the whole bench peaks at 1,656 MB, in 164 s. The
  generated Lean is byte-identical to bug 3's bench: the new field is read
  only by the chain checks.

### After the four fixes: the committed rows, regenerated

The corpus report was rerun at `8989427`:

- over the bug 4 ingest and index (8,890 files, 0 refused);
- with `--parity results/corpus/tereo-parity.json`;
- rc 0, 37 s, peak 7,279 MB.

From it:

- `docs/review/chain_rows.py` rewrote
  `results/corpus/amendment-chain-findings.jsonl.gz`: 1,475 rows became
  1,513.
- `docs/review/report_summary.py` rewrote `results/corpus/report-summary.json`.

**Which rows changed.** `docs/review/chain_diff.py` compared the
committed rows of `6bdae76` (8,889 files) with the new ones: 32 rows leave,
70 arrive and 248 change. Each change comes from exactly one step:

| Step | Rows after | Leave | Arrive | Change |
|---|---:|---|---|---|
| Committed (`6bdae76`) | 1,475 | | | |
| SR 2016/225 parsed (queue 07 item 0) | 1,485 | | 10 deleted-unrecorded, all in the High Court Rules 2016 | |
| Bug 1 | 1,525 | 12 assent | 52 identifier-mismatch | 246 assent and signature rows gain `amending_confirmed_by` |
| Bug 2 | 1,525 | 4 deleted-unrecorded, 4 commencement | 7 assent, 1 deletion-missing | 3 (below) |
| Bug 3 | 1,524 | 1 deletion-live (DLM209573) | | |
| Bug 4 | 1,513 | 11 deletion-live | | |

Bug 2 changes three rows:

- One assent row gains `events`: Local Government Act 2002 s 253, note
  LMS1456084, which has two amendment dates.
- Two deleted-unrecorded rows, Residential Tenancies Amendment Act 1992
  ss 3 and 7, now count a deletion note above them that is not read.

The assent row that gains `events` is one of bug 1's 246, so 248 rows
change in all.

The B0 report (`88e0985`) differs from the committed rows only by the 10
High Court Rules rows (`chain_diff.py`). So no code between `6bdae76` and
`88e0985` moved a chain row.

| Check | Committed | Now |
|---|---:|---:|
| after-version | 375 | 375 |
| assent | 255 | 250 |
| commencement | 210 | 206 |
| deleted-unrecorded | 538 | 544 |
| deletion-live | 61 | 49 |
| deletion-missing | 24 | 25 |
| identifier-mismatch | | 52 |
| not-monotone | 9 | 9 |
| signature | 3 | 3 |
| **total** | **1,475** | **1,513** |

Of the 253 assent and signature rows now, 208 bind their amending instrument
by link and 45 by title.

**The rest of the summary** is now at 8,890 files:

- loaded 8,889 → 8,890;
- refused 1 → 0;
- unparsed copies 5,863 → 0.

The summary also gains counts committed since it was last cut: the
non-operative counts and the `quote.in` kind. Every list length and
reference count now equals queue 10's figure at `6094348`, except the
chain findings, which are 1,525 → 1,513 by bugs 3 and 4:

- duplicate labels 1,052;
- dangling 342;
- expired provision refs 109;
- repealed provision refs 8,582;
- unverified external 13,608;
- type-mismatch 294;
- amendment faults 91;
- defined-term faults 63;
- host cross-references 414,195 (413,333 at live sites);
- non-operative cross-references 383;
- `quote.in` 1.

Item 5 below takes these up again.

## Queue 09 (AUDIT-7) item 2: parallel text only between containers of one status

This is bug 6 of the cross-review of Astra 35b8fd4
(`docs/review/ASTRA-35b8fd4.md`, section 12.1; queue 06 item 6 above).

The parser's "sections" rule (`tools/nzlaw/parse_xml.py`, in
`walk_children`, and the marking after the walk) gave a parallel run to any
two containers holding the same run of section labels, whatever their
status. `duplicate_kind` (`tools/nzlaw/faults.py`) lets parallel-text win
before the status rules. So a repealed section beside a later live section
with the same label was called parallel text. 11 groups were affected:

- **Fisheries Act 1996, ss 186JA to 186JI (9 groups).** Part 9A has a
  repealed subpart 1A (LMS894292) beside a later live one (LMS1691521).
- **Local Government (Auckland Council) Act 2009, ss 79 and 80
  (2 groups).** There is a repealed Part 6 (DLM3338659) beside a live one
  (LMS933006).

**The rule now.**

- A run of the "sections" shape carries its container's status. Two runs
  pair only when their labels and their containers' statuses are both
  equal.
- A repealed container beside a live one with the same run is a number
  used again after a repeal. `duplicate_kind`'s status rules then decide,
  as for any other copies.
- The "halves" shape (one container whose labels run S and then S again)
  is a single container, so it is unchanged.
- A copy repealed on its own inside a parallel run is not changed. The
  corpus has no such group: all 202 parallel-text groups left have every
  member live.

**Corpus counts, 8,890 files.** `docs/review/dup_corpus.py` was run at
`717b9d5` (before) and with this tree (after), and `docs/review/dup_map.py`
joined the two:

| Kind | Before | After |
|---|---:|---:|
| live | 141 | 141 |
| reused-after-repeal | 466 | **477** |
| all-repealed | 49 | 49 |
| parallel-text | 213 | **202** |
| alternatives | 2 | 2 |
| note-mark | 146 | 146 |
| unlabelled | 35 | 35 |
| **rows** | **1,052** | **1,052** |

- 11 rows go from parallel-text to reused-after-repeal, each in the same
  group as before. The cross-review projected 459 → 470 over the 8,889
  files read then. SR 2016/225's 7 reused-after-repeal rows make the
  difference (queue 10's 466 → 477).
- Every other row is the same group, with the same kind.
- No group is merged or split.
- Joined by file and id list, no key is on one side only.

The corpus report agrees (`summary_diff.py`). Only
`duplicate_labels_by_kind` parallel-text (213 → 202) and
reused-after-repeal (466 → 477) change. The chain rows, the references and
every other count are unchanged.

**The records.** 98 records in 9 instruments lose their `parallel_run`.
`norm_fields_diff.py … parallel_run` finds nothing else different.

- 22 of the 98 are the members of the 11 groups.
- The other 76 had been paired across different schedules or contexts,
  where their labels never share a numbering scope. Examples:
  - Customs and Excise Act 2018 Sch 5 and the repealed Sch 5A, cls 1 to 9;
  - Education and Training Act 2020 Sch 1 and the repealed Schs 14, 21 and
    25.

  So they were in no duplicate row before, and are in none now.
- The 9 instruments are:
  - Education and Training Act 2020 (34);
  - Fisheries Act 1996 (18);
  - Customs and Excise Act 2018 (18);
  - Companies Act 1993 (8);
  - Animal Welfare (Cost Recovery) Regulations 2015 (6);
  - Local Government (Auckland Council) Act 2009 (4);
  - Marine and Coastal Area (Takutai Moana) Act 2011 (4);
  - Criminal Procedure Act 2011 (4);
  - Greater Christchurch Regeneration Act 2016 (2).

**Astra's E4.** `docs/review/parallel_status.py` (new) joins E4's saved
verdicts to the new parallel-text rows by work and label path. The verdicts
are in `results/astra/alignment.json`, `claude_groups`: E4's member-by-member
check of Claude's 213 groups.

- 11 of E4's 213 groups are no longer parallel text: the 11 above, where
  E4 found the members different.
- Of the 202 left, E4 agrees with 201.
- E4 finds 1 different (counts only): Maniapoto Claims Settlement Act 2022
  s 10(g). This is the Māori text and its English text, and Claude's
  parallel-text is right there (section 12.1).

So E4 should now disagree in 1 group, not 12. This is a projection from
Astra's saved verdicts; the rerun is Astra's to make. Before the fix, the
groups' members' statuses were 202 live and 11 "live + repealed"; after it,
202 live.

**Test.** `test_parallel_text_needs_two_containers_of_one_status` in
`tests/test_parse.py` is the probe. It uses Part 9A with two subparts 1A,
each holding ss 186JA and 186JB:

- a repealed subpart then a live one, and a live one then a repealed one:
  both give reused-after-repeal;
- the controls, two live subparts and two repealed ones: both give
  parallel-text.

The test fails on `717b9d5`, where the mixed pairs are parallel-text. The
controls pass on both.

**Outputs.**

- `results/review/dup-map-queue09-item2.json`: the `dup_map.py` table and
  moves.
- `results/review/parallel-status.json`: the rows that left parallel-text,
  the members' statuses, and the E4 projection.
- `results/review/dup-map-steps-09.json`: the steps from 40f0660 to this
  item, added to the "Which commit made each change" table of queue 06
  item 4. From 40f0660 (1,047 rows, SR 2016/225 refused) to 717b9d5 (1,052
  rows):
  - 2078856 adds 10 rows in SR 2016/225;
  - 39efc2b removes 5 rows in two treaties' convention ends, now
    non-operative matter.

All three hold names, labels, ids and statuses, no XML. In them, "working
tree" is this commit's tools. To reproduce (`C` is the corpus XML, `S` a
scratch folder outside the repository):

```
python3 docs/review/dup_corpus.py C S/dup-SHA.json --commit SHA   # 40f0660, 2078856, 11eefe3, 39efc2b, 717b9d5
python3 docs/review/dup_corpus.py C S/dup-item2.json
python3 docs/review/dup_map.py S/dup-717b9d5.json S/dup-item2.json --out results/review/dup-map-queue09-item2.json
python3 docs/review/dup_map.py S/dup-40f0660.json S/dup-2078856.json S/dup-11eefe3.json S/dup-39efc2b.json \
    S/dup-717b9d5.json S/dup-item2.json --no-details --out results/review/dup-map-steps-09.json
python3 docs/review/parallel_status.py S/dup-717b9d5.json S/dup-item2.json results/astra/alignment.json \
    --out results/review/parallel-status.json
```

Each `dup_corpus.py` run takes about 2 minutes.

**Gates** (this run):

- Fresh ingest: 8,890 read, 8,890 normalized, 0 refused; 130 s, peak
  1,123 MB.
- Index: content identical to bug 4's (decompressed sha256 equal); 134 s,
  peak 773 MB.
- Report: rc 0, 38 s, peak 7,220 MB.
- `results/corpus/report-summary.json`: regenerated; the two counts above.
- Extract:
  - Against the committed manifest, only the header's `parser_revision`
    and so shard 0 differ. No extract row changed (`parallel_run` is not
    in the extract).
  - `results/extract/manifest.json` and `totals.json` carry the new
    revision.
  - `extract_check.py --expect` finds 0 problems.
- Tests: 413 pass (412 before, 1 new).
- `bench_pilot.py --limit-mb 6144`: 56 modules, all rc 0, none killed, 25
  of 25 Acts. 25,952 target rows, 29,645 internal and 2,085 external
  claims, 1 hint miss. The largest `lean` process is 1,612 MB (Income Tax
  Act 2007); the whole bench peaks at 1,644 MB, in 180 s. The generated Lean
  is byte-identical to bug 4's bench: `parallel_run` is read only by the
  duplicate check.

## Queue 09 (AUDIT-7) item 3: notes outside provisions, and the amends-note links

### The notes the chain checks do not read

Queue 05 item 6 ("Which notes are read", above) now says which notes the
chain checks skip, and how many.

- `chain_checks` (`tools/nzlaw/chains.py`) counts every history note in
  the instruments' `notes` lists, the same notes as the extract's `note`
  rows. It sets them against the notes it reads, those on host provision
  records.
- The summary gains `notes_outside_provisions`:
  - `history_notes`;
  - `on_provisions`;
  - `outside_provisions`;
  - `instruments_without_a_notes_list`, for normalized JSON written before
    the list existed (none now);
  - a note saying what the outside notes are.
- The Markdown report's "History notes read" line gives the same counts.

Over the 8,890 files, the report at this commit gives 186,767 history
notes: 166,699 on provisions and **20,068 outside them**.

- The cross-review's 19,752 at 8,889 files, plus SR 2016/225's 220, plus
  the 96 notes that moved out of the host list with their non-operative
  provisions at `39efc2b`, gives 20,068.
- Report: rc 0, 40 s, peak 6,789 MB.
- `summary_diff.py` against the committed summary finds only the new
  counts.

**Test.** `NotesOutsideProvisionsTests` in `tests/test_chains.py` uses an
Act with three notes:

- one on a section, which is read;
- one on a Part;
- one on a schedule.

The Part's and the schedule's notes are counted as outside provisions, and
neither gives a row. A copy of the instrument without its notes list is
counted under `instruments_without_a_notes_list`, not as having no notes
outside provisions.

`results/fixtures/report.json` and `report.md` gain the counts (1, 1, 0).

### The 24 amends-note links: listed, and no longer read as history links

Queue 06 item 5 ("What the report does not read", above) found 24 links
that the amendment check read although they are in no history note. It
recorded them and changed nothing. AUDIT-7 asks for them to be listed, and
fixed or the reason given. They are now listed and no longer read.

**What they are.** Each is an `amending-provision` inside
`notes/amends-note/amends-affect/citation`.

- PCO puts an `amends-note` on a provision of an amending Act or
  regulation, mostly its s 3, "Principal Act". The note says what the
  instrument amends and when that took effect.
- `amends-effective` holds the authority and date ("OIC SR 2011/194",
  "2011-07-01").
- `amends-affect` cites the amended enactment ("Hazardous Substances and
  New Organisms Act 1996").
- The parser files `notes` and `amends-note` under the history block. So
  the amendment check read the citation as a history note's link: the
  provision that amended this one. It is the reverse: the enactment this
  instrument amends.
- The note gives no identifier, so each link was named by nothing.
  - 22 targets are an Act's or a regulation's root id in the corpus, and
    were counted as resolved.
  - 2 are nowhere in the corpus.
  - No fault arose, but the amendment counts held 24 links that are not
    amendment history.

**The list.** `docs/review/amends_note_links.py` (new) reads every corpus
file that holds an `amends-note`. `results/review/amends-note-links.json`
gives, for each link:

- the file, its work and title;
- the provision that holds the note;
- the ids of the `amends-note` and its `notes` (PCO gives none);
- what the XML says: the `amends-effective` and `amends-affect` text;
- what the pipeline read: the reference's block, its note identifiers, its
  `in_history_note` mark, and the corpus files that hold the linked id.

There are 24 links in 22 files (18 Acts and 4 regulations, in versions
dated 2007 to 2017):

| Instrument | Provision | Links | `amends-affect` (the enactment amended) |
|---|---|---:|---|
| Wildlife Amendment Act 1996 | s 6 | 1 | Wildlife Act 1953 |
| Sentencing Amendment Act 2007 | s 3 | 2 | Sentencing Act 2002 (one note lists the sections in force) |
| Policing (Constable's Oaths Validation) Amendment Act 2009 | s 3 | 1 | Policing Act 2008 |
| Tariff Amendment Act 2009 | s 3 | 2 | Tariff Act 1988 (two dates) |
| Biosecurity Amendment Act 2009 | s 3 | 1 | Biosecurity Act 1993 |
| Animal Welfare Amendment Act 2010 | s 3 | 1 | Animal Welfare Act 1999 |
| Hazardous Substances and New Organisms Amendment Act 2011 | s 3 | 1 | Hazardous Substances and New Organisms Act 1996 |
| Imports and Exports (Restrictions) Amendment Act 2011 | s 3 | 1 | Imports and Exports (Restrictions) Act 1988 |
| Summary Proceedings Amendment Act 2011 | s 47 | 1 | Summary Proceedings (Vehicle Seizure) Amendment Act 2009 |
| Weathertight Homes Resolution Services (Financial Assistance Package) Amendment Act 2011 | s 3 | 1 | Weathertight Homes Resolution Services Act 2006 |
| Smoke-free Environments (Controls and Enforcement) Amendment Act 2011 | s 18 | 1 | Smoke-free Environments Regulations 2007 |
| Limited Partnerships Amendment Act 2012 | s 3 | 1 | Limited Partnerships Act 2008 |
| Mutual Assistance in Criminal Matters Amendment Act 2012 | s 3 | 1 | Mutual Assistance in Criminal Matters Act 1992 |
| Sugar Loaf Islands Marine Protected Area Amendment Act 2012 | s 3 | 1 | Sugar Loaf Islands Marine Protected Area Act 1991 |
| Trade Marks Amendment Act 2012 | s 3 | 1 | Trade Marks Act 2002 |
| Crown Pastoral Land (Rent for Pastoral Leases) Amendment Act 2012 | s 3 | 1 | Crown Pastoral Land Act 1998 |
| Friendly Societies and Credit Unions Amendment Act 2012 | s 3 | 1 | Friendly Societies and Credit Unions Act 1982 |
| Tax Administration Amendment Act 2013 | s 3 | 1 | Tax Administration Act 1994 |
| Animal Welfare (Records and Statistics) Amendment Regulations 2009 | r 3 | 1 | Animal Welfare (Records and Statistics) Regulations 1999 |
| Bail Amendment Act 2011 Commencement Order 2011 | cl 2 | 1 | Bail Amendment Act 2011 |
| Fisheries Regulations Revocation Order 2011 | cl 3 | 1 | eight sets of Fisheries regulations of 1986, one of them linked |
| Ngāti Whātua Ōrākei Claims Settlement Act Commencement Order 2013 | cl 2 | 1 | Ngāti Whātua Ōrākei Claims Settlement Act 2012 |

**The fix.**

- **Parser.** Each `amending-provision` reference now records
  `in_history_note`:
  - true inside a `history-note`;
  - false elsewhere: in an `amends-note`, or in host text such as "This Act
    amends the …".
- **Amendment check.** `amendment_links` reads only the links in a history
  note. A link in the history block but in no history note is counted as
  `outside_history_notes` and not read. The Markdown report says so after
  "Amendment links read".
- Normalized JSON written before the field existed is read as before.
- The corpus index never held these links. Its history links come from
  `history-note` elements only (`tools/nzlaw/corpus.py`), and the rebuilt
  index is byte-identical to the one before the fix.

Nothing in the XML is at fault: the `amends-note` is PCO's own structure
for this, and the misreading was the pipeline's.

**What moved, over the 8,890 files.** `summary_diff.py` against the
committed summary finds only these moves, all in `amendment_chains`:

| Count | Before | After |
|---|---:|---:|
| `links` (read) | 175,398 | 175,374 |
| `outside_history_notes` (new) | — | 24 |
| `named_by.nothing` | 1,450 | 1,426 |
| `by_series.nothing.resolved` | 1,434 | 1,412 |
| `by_series.nothing.nowhere` | 16 | 14 |
| outcome "resolved in a loaded instrument" | 169,288 | 169,266 |
| outcome "nowhere; the note names no single instrument" | 16 | 14 |

The 22 links that resolved and the 2 that went nowhere left their counts.
No fault count moved, because none of the 24 gave a fault.

The two that point nowhere are the Smoke-free Environments (Controls and
Enforcement) Amendment Act 2011's link to the Smoke-free Environments
Regulations 2007, and the Fisheries Regulations Revocation Order 2011's link
to one of the 1986 Fisheries regulations it revokes. Neither linked
instrument is in the corpus.

`in_history_note` is the only change to the normalized JSON:
`norm_fields_diff.py` finds no other difference in any of the 8,890 files.
The field is on 179,991 objects, and 179,450 of them are true. The false
ones include the 24, and links in host text or schedules that the check
never read, because their block is not "history".

**Test.** `test_an_amends_note_link_is_not_read_as_a_history_link` in
`tests/test_links.py` builds an Act whose s 3 holds two links to the same
enactment:

- one in the section's text ("This Act amends the …");
- one in an `amends-note`.

Both are marked `in_history_note` false. Neither is read as a history link
(`links` 0, `outside_history_notes` 1), nothing is named, and there is no
fault. The fixture instrument's history-note links are all marked true and
are still read (5, with none outside). Without the parser and check changes
the test fails.

`results/fixtures/report.json` gains `outside_history_notes` (0), and
`DLM-SYN-HOST.json` gains the field.

### Gates

- Tests: 415 pass.
- Ingest: 8,890 files, none refused, 137 s, peak 1,315 MB.
- Corpus index: rebuilt in 134 s (peak 782 MB). Uncompressed, it is
  byte-identical to the item 2 index (sha256 `3033ca81…`).
- Extract: 3,998,343 rows in 788 shards. `extract_check.py --expect` finds
  only the expected two problems: the new parser revision, and shard 0,
  which carries it. `totals.json` changes only in `parser_revision`.
- Report: rc 0, 42 s, peak 6,791 MB.
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts, and
  the census is unchanged. The largest Lean process was 1,669 MB (ITA), and
  the whole bench took 176 s. The generated Lean is byte-identical to the
  item 2 bench.

These are structural checks, not legal advice.

## Queue 09 (AUDIT-7) item 4: the report's memory

`tools/report.py` held every normalized instrument in memory at once. At
8,890 files it peaked at 6.55 and 6.71 GiB on this Mac in two runs at
`2153987`, and AUDIT-8 measured 6.94 GiB on Linux at `6094348`. It now
reads the instruments one at a time and peaks at 2.34 to 2.38 GiB. The
report is byte-identical.

### Where the memory went

`docs/review/report_mem_stages.py` loads the report's inputs the old way
and prints the peak after each stage. macOS figures for a process of this
size vary by a few hundred MiB from run to run, so the full mode was run
three times:

| Stage | Peak, instruments as written | Peak, slimmed (`for_report`) |
|---|---:|---:|
| corpus id index (`CorpusIds`) | 692 MiB | 692 MiB |
| + all 8,890 instruments in one list | 4,734 to 4,939 MiB | 3,858 MiB |
| + the `CorpusIndex` over them | 6,185 to 6,648 MiB | 5,000 MiB |

So the instruments themselves were most of the peak, and the index built
over them added 1.1 to 1.9 GiB. Dropping fields could not reach 4 GiB
while every instrument stayed in memory.

### What changed

`tools/nzlaw/instruments.py` (new) does it in two steps.

1. **The loader drops the fields no check reads** (queue 10 item 3's first,
   cheap step). `for_report` removes:
   - the top-level `api`, `defs`, `lang_attr`, `maori_tags`, `number`,
     `stage`, `terminated` and `year`;
   - from every provision, target, non-target, reference and tree node:
     `order` (document positions), `site_id` and `site_target` (reference
     sites), `link_id`, `link_kind`, `link_source`, `ref_id`, `ref_kind`,
     `heading` and `maori_spans`;
   - the history notes' contents. The report reads only how many notes an
     instrument has (queue 09 item 3), so it keeps `notes_count`, and
     `chains.notes_count` reads either form.

   Short values that recur in every record (kind, block, status, context,
   language, the labels of paths and scopes) are kept once each
   (`sys.intern`). With every instrument still in memory
   (`docs/review/report_slim_list.py`), the peak is 5.06 GiB. That is
   1.5 GiB less, but above 4 GiB.
2. **The instruments are streamed.** `InstrumentStore` keeps each slimmed
   instrument as a `marshal` blob compressed with `zlib`. All 8,890 take 69
   MiB. Iterating the store gives the instruments one at a time, as new
   dicts, in the order `load_instruments` gives (path order, then a stable
   sort by id). A check that loops over them holds one at a time. What it
   keeps across instruments stays in memory: the id index, the counters and
   the rows. `tools/report.py` reads the instruments through the store.

The checks used to sort the instruments by id at the start of each loop,
which would load a whole store at once. They now call `in_id_order`, which
leaves a store as it is and sorts a list as before. This is in nine places:
the index, five checks and two diagnostic helpers in `faults.py`, and
`chain_checks`. The only other change to the checks is that `chain_checks`
reads the number of notes through `notes_count`.

The cost is time. A corpus run reads the store 16 times: 15 in
`build_report`, because each check loops over the instruments, and 1 for
the parity section. `docs/review/report_mem_stages.py ... store` counts the
passes and times one: 2.2 s over the 822,473 references. Building the
store takes 20 s. So a run takes 82 s instead of 40 s.

### The same report

Every run wrote the same `report.json` (sha256 `27f3fb6d…`) and
`report.md` (sha256 `831eca6a…`), measured with `docs/review/peak_rss.py`:

| Run | Revision | Peak | Wall |
|---|---|---:|---:|
| `tools/report.py`, every instrument in memory | `2153987` | 6.55 GiB, 6.71 GiB | 39 s, 40 s |
| `report_slim_list.py`, every instrument in memory, slimmed | `75225b5` | 5.06 GiB | 43 s |
| `tools/report.py` with the store | `75225b5` | 2.34, 2.37, 2.38 GiB | 81 to 82 s |

The 2.34 GiB run was made just before the commit. Its code differed from
`75225b5` only in one docstring.

Why nothing else changes:

- Every row is built from named fields. No record is copied whole into the
  report, so dropping a field no check names cannot change a row.
- No check writes into an instrument or compares objects from different
  instruments, so new dicts on each pass give the same answers.
- The store's order is the list's order, and `in_id_order` does not sort it.

**Tests.** `tests/test_instruments.py` (10 tests):

- The store gives the loader's order on every pass. Equal ids keep their
  order, as in a stable sort. Each pass gives new dicts.
- The fixture report written from the store is byte-identical to the
  committed `results/fixtures/report.json` and `report.md`. Full, slimmed
  and stored instruments give one report.
- `for_report` drops exactly the listed fields and keeps everything else.
- No report module names a dropped field as a string. A check that starts
  reading one fails this test, so the loader cannot drop it silently.
- The memory check's exit codes, and the record (next).

### The recorded peak and the check

`results/corpus/report-memory.json` records the command, the revision
(`75225b5`), the platform (`darwin-arm64`, Python 3.14.3), the 8,890
files, the peak (2,544,910,336 bytes, 2.37 GiB), the wall time and the
report's sha256. It also lists the runs above as `before`.

`docs/review/report_memory.py NORM IDS PARITY OUT` runs the report, measures
its peak as `peak_rss.py` does, and compares it with the record for its
platform:

- exit 1 if the report fails, or peaks more than 10% above the record;
- exit 2 if there is nothing to compare: no record for the platform, or a
  different number of files;
- `--write` records the run instead.

Run at `75225b5` against the record: "ok: peak 2.38 GiB, recorded 2.37 GiB
(75225b5), limit 2.61 GiB", rc 0. The audit's Linux box has no record yet,
so there the first run gives exit 2 until `--write` records one.

`README.md` now gives the peak and the check.

### Gates

- Tests: 425 pass (415 before, 10 new).
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts. The
  largest Lean process was 1,666 MB (ITA), and the bench took 163 s. The
  generated Lean and the census are byte-identical to the item 3 bench.
- Extract: unchanged. No parser file changed.

### Astra's recount from the extract (queue 10 item 3)

Queue 10 item 3 asked for Astra's streaming recount to be read when it
landed. It landed in two steps:

- Astra 10 (`e076791`, `docs/astra/EXTRACT-REPORT.md`) recounts the
  report's reference findings and duplicate labels from the canonical
  extract, under 1 GiB.
- Astra 11 adds the `73b17bf` duplicate rule.

The reader takes one file at a time. It counts once from the extract
alone, and once with a pass over each XML file for the target facts that
version 2 of the extract does not carry.

This run used Astra's reader unedited, on a fresh extract at `f7db0b2`.
Both of its results equal Astra's committed runs
(`results/astra/brief10/extract-only.json` and
`results/astra/brief11/extract-report-73b17bf.json`). The extract alone
took 13 s at 303 MB. With the XML it took 38 s at 380 MB. The report takes
2.37 to 2.45 GiB.

`docs/review/astra_recount_compare.py` sets the recount beside the report
summary, number by number and by reference kind:

| Number | Report | Extract alone | With XML |
|---|---:|---:|---:|
| host cross-references | 414,195 | 414,195 | 414,195 |
| at live sites | 413,333 | 413,333 | 413,333 |
| dangling | 342 | 296 | 342 |
| expired target | 109 | 91 | 109 |
| repealed target | 8,582 | 7,708 | 8,582 |
| unverified external | 13,608 | 13,613 | 13,608 |
| type mismatch | 294 | 294 | 294 |
| non-operative cross-references | 383 | 383 | 383 |
| duplicate labels | 1,052 | not counted | 1,052 |

With the XML pass, every number agrees with the report, kind by kind (the
script's count of differences is 0). That includes each kind of duplicate
label: parallel-text 202 and reused-after-repeal 477 (item 2).

The extract alone gets the cross-reference counts, the type mismatches
and the non-operative count. It misses the findings that need facts about
the target:

- whether an id can be resolved: an embedded copy in an amendment
  schedule, or non-operative matter;
- a status inherited from above a target that is not a provision;
- the citation around a leg-title;
- the numbering scope of a duplicate label.

Astra's "Fields that would remove the XML dependency" lists them. So the
extract leads to a lean report only with those fields added, as an extract
version 3. That is a format decision for David. Until then a recount needs
the XML pass, as Astra's does. The report has been under the brief's 4 GiB
since `75225b5`, and its growth check stands. Nothing is changed here.

These are structural checks, not legal advice.

## Queue 09 (AUDIT-7) item 6: the M13 title route, restored as its own category

The parent's decision (2026-12-15, AUDIT-6 discrepancy 1) keeps the title
route, but only as its own, separately counted category. Queue 06 item 1
(above) only recorded the measurement, because queue 05 item 5 (406377f)
had removed the route. This item restores it:

- counted apart from identifier matches everywhere, in the tables and in
  the Lean claims;
- the 4 title links that point nowhere reported in that category, never
  merged into identifier-matched counts;
- three tests: two amending-leg titles in one note stays unnamed; a title
  shared by two manifest instruments stays unnamed; a title that is a corpus
  instrument in a different year stays unnamed.

Queue 10 (AUDIT-8) item 4 adds that the chain checks' "confirmed by title"
is not this route, and that three categories stay apart in every table.

### The rule

A history note's `amending-provision` link is named in this order:

1. by the note's one instrument identifier ("(2019 No 4)", "(SR 2019/7)");
2. with none, by the one instrument whose root id the note's `leg-title` or
   `citation` elements link (cited root, AUDIT-5 item 5);
3. with neither, by the title route. The note must have exactly one
   `amending-leg` element, its text must not be empty, and exactly one of
   the 35,913 manifest works must have that title. Titles are compared
   case-, space- and diacritic-insensitively (`nzlaw.cite.fold`), so
   "Mutation Act 2002" is not "Mutation Act 2001".

Otherwise the note names nothing. This is AUDIT-6's rule, the second row
of the queue 06 item 1 table.

Where it is read:

- **`parse_xml.py`.** Each `amending-provision` reference in a history note
  now records `note_amending_legs`, the text of each of the note's
  `amending-leg` elements. This is the only change to the normalized JSON.
  `norm_fields_diff.py` finds no other difference in any of the 8,890
  files. 179,991 references carry the field, and 178,143 are not empty.
- **`corpus.py`.** Built with the manifest, the corpus index keeps
  `titles`: each folded title such a note gives, with the manifest works
  that carry it.
  - `CorpusIds.title_work` gives the one work, or nothing when no work or
    several carry the title.
  - Over the corpus there are 30 such titles. One of them, "Conservation Act
    1987", is carried by four works (the Act and three agency-drafted
    notices), so it names nothing.
  - An index built without the manifest has no titles, and the route names
    nothing.
  - The rest of the index is unchanged: files, ids, history links and works
    are identical to the item 3 index.
- **`faults.py`.** `note_names` tries the route last, and `amendment_links`
  counts it apart.

### Counted apart, everywhere

- `amendment_chains.named_by` gains `amending-leg title`, beside
  `identifier`, `cited root` and `nothing`.
- `by_series` gains an `amending-leg title` row.
- A title-named link that points nowhere has its own outcome: "nowhere; the
  note's one amending-leg title names an instrument that is not in the
  corpus". It is merged neither into the identifier's "the note names an
  instrument that is not in the corpus" nor into "the note names no single
  instrument".
- A fault row of a title-named link has `named_by` "amending-leg title" and
  `note_amending_leg`. A mismatch reads "the note's one amending-leg title,
  T, names W, but its link's target is in H". There are none in the corpus.
- `report.md` gains a table, "How each link's note named its instrument",
  with one row per category.
- **Chain checks.** The assent binding (`nzlaw.chains`, queue 09 item 1)
  never uses the title route. It binds a note by its identifier, confirmed
  by the link's holder or by the note's text giving that instrument's title.
  A note with no identifier is bound by its link's one corpus holder. The
  amendment section's "Not checked" text (`todo`) now says so, where it
  said "Titles are never matched".
- **Lean claims.** History links are report-only. `resolve_instrument`
  reads `intref`, `extref`, `leg-title` and `term` references, and an
  `amending-provision` never becomes a Lean claim. So no Lean claim is
  named by title and none is counted as an identifier match. The generated
  Lean is byte-identical (Gates).

The three categories that queue 10 names, with what each counts:

| Category | Chain checks: assent comparisons checked (one per note and amending instrument) | Amendment links |
|---|---:|---:|
| named by identifier, confirmed by link | 147,988 | not split |
| named by identifier, confirmed by title | 2,005 | not split |
| named by identifier (the link is then checked against it) | 149,993 in all | 173,948 |
| named by amending-leg title alone (no identifier) | 0: never used | **53** |
| bound by the link's one holder (no identifier) | 946 | not used |
| cited root | not used | 0 |
| nothing | not counted | 1,373 |

The amendment check does not confirm an identifier: the link is the thing
it checks against the identifier's instrument. So it has one identifier
row, and the chain checks' two confirmations do not apply there.

### What moved, over the 8,890 files

`summary_diff.py` against the item 4 summary finds only these moves, all in
`amendment_chains` (and the index's new title count):

| Count | Before | After |
|---|---:|---:|
| `named_by.nothing` | 1,426 | 1,373 |
| `named_by.amending-leg title` (new) | — | 53 |
| `by_series.nothing.resolved` | 1,412 | 1,363 |
| `by_series.nothing.nowhere` | 14 | 10 |
| `by_series.amending-leg title`: resolved / nowhere (new) | — | 49 / 4 |
| outcome "nowhere; the note names no single instrument" | 14 | 10 |
| outcome "nowhere; the note's one amending-leg title names an instrument that is not in the corpus" (new) | — | 4 |
| `corpus.index.amending_leg_titles` (new) | — | 30 |

Three texts changed with them: the amendment check's `note`, the
section's "Not checked" text (`todo`), and the `amending-provision` row of
the reference table.

Nothing else moved:

- `links` stays 175,374 and `named_by.identifier` 173,948.
- The outcome "resolved in a loaded instrument" stays 169,266. The 49
  links resolved by id before, and now count under their title as well.
- No fault: `findings` stays 91, and no fault row names a title.
- The chain checks are unchanged.

So about 49 of the 53 qualifying links are recovered, as the brief
expected: all 49 resolve in the work their title names. The 4 that point
nowhere are reported in the title's own outcome.

### The same 53 links as AUDIT-6's measurement

`docs/review/title_route_links.py` (new) walks the references the check
reads and asks `note_names` how each note names its instrument. For every
link named by title it lists the file, the title, the work it names, the
target and where the corpus index holds it. It then sets that list beside
`m13_titles.py`'s rows for AUDIT-6's rule, which read the XML directly:

```
python3 docs/review/m13_titles.py <corpus>/xml \
    <corpus>/manifest.jsonl IDS.json.gz results/review/m13-titles.json
python3 docs/review/title_route_links.py NORM IDS.json.gz results/review/m13-titles.json \
    results/review/title-route-links.json
```

The result is the same 53 links, by file and target id: 53 in both, none
on one side only. 49 match the work the title names, 4 are nowhere, and 0
are in another work. The 4 nowhere links are the ones queue 06 item 1
listed:

- Trustee Act 1956, two notes in Act 1938/20 (DLM305825);
- Education Amendment Act 1990, Act 1961/48 (DLM212679);
- Niue Amendment Act 1971, Act 1966/38 (DLM405398).

The rerun of `m13_titles.py` gives the same rows and counts (52; 55;
53 / 49 / 4 / 0). Only its note counts moved: 1,347 notes with no
identifier became 1,192, and 219 with one distinct amending-leg text
became 64. The 155 that left carry a local or private Act number, such as
"(2001 No 2 (L))", which the reader has recognised since queue 06 item 5.
None of them was named by title before.

### Tests

`test_titles_never_name_the_amending_instrument` guarded against any title
route. It is replaced by three tests in `tests/test_links.py`. The corpus
index in each is built with a manifest:

- `test_the_title_route_names_only_a_title_one_manifest_work_has`: the
  brief's three cases, each with the titled instrument loaded and in the
  index.
  - two `amending-leg` titles in one note;
  - a title two manifest works share;
  - a title that is a corpus instrument of another year ("Mutation Act
    2001" against a loaded "Mutation Act 2002").

  Each stays unnamed, with and without the index: `named_by` is identifier
  4, cited root 0, amending-leg title 0, nothing 1. The link to an id
  nowhere is "names no single instrument". Control: when the link's target
  is in the titled Act, it resolves and is still named by nothing.
- `test_the_title_route_is_its_own_category`: the M13 note, with exactly
  one manifest work titled "Mutation Act 2001".
  - The link into that Act resolves, counted under `amending-leg title` in
    `named_by` and `by_series`. The identifier series row is unchanged.
  - With the Act loaded and lacking the id, the link is a dangling fault
    named by the title (`note_amending_leg`, no identifier).
  - With the target in another work, it is the title's mismatch.
  - With the work in the manifest only, the outcome is the title's own
    "nowhere". The identifier's "names an instrument that is not in the
    corpus" keeps its own link.
  - An index built without the manifest names nothing.
- `test_the_index_keeps_the_titles_that_could_name_an_instrument`: only the
  note with no identifier gives a title. Another work's title is not kept.
  The titles survive a save and load.

The named_by assertions of the earlier M13, cited-root and amends-note
tests now include `amending-leg title`: 0. In the fixtures,
`results/fixtures/report.json` and `report.md` gain the new outcome, the
`named_by` row and table, and the new texts. `DLM-SYN-HOST.json` gains
`note_amending_legs`.

### Gates

- Tests: 427 pass (425 before; one test replaced by three). That run came
  before a last edit to the report's "Not checked" text. ae3ee13 therefore
  committed a fixture report with the old sentence, and two tests fail at
  ae3ee13: `test_the_report_from_the_store_is_the_committed_report` and
  `test_generator_matches_committed_files_and_has_no_forbidden_tactics`.
  94d365f regenerates the fixture report, which differs only in that
  sentence, and all tests pass again. The corpus summary in ae3ee13 was
  generated after the edit and is current.
- Ingest: 8,890 files, none refused, 140 s, peak 1,311 MB. Only
  `note_amending_legs` differs from the item 3 normalized JSON.
- Corpus index: 145 s, peak 767 MB. It is identical to the item 3 index
  except for the new `titles`.
- Extract: 44 s, peak 786 MB. `extract_check.py --expect` finds only the
  expected two problems: the new parser revision, and shard 0, which
  carries it. `totals.json` changes only in `parser_revision`, so the
  rows are unchanged.
- Report: rc 0, 91 s. `report_memory.py` against the record gives "ok:
  peak 2.37 GiB, recorded 2.37 GiB (75225b5), limit 2.61 GiB".
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts. The
  largest Lean process was 1,581 MB (ITA). The bench took 178 s, run
  beside the item 5 corpus build. The generated Lean, `Checked.lean` and
  the census are byte-identical to the item 4 bench.

These are structural checks, not legal advice.

## Queue 10 (AUDIT-8) item 4: two source typos are not identifier mismatches

Queue 09 item 1 (bug 1) binds a note's identifier to an amending
instrument only when the note bears it out: the link's holder is that
instrument, or the note's text gives its title. Otherwise the note is an
`identifier-mismatch` row and no date is compared. AUDIT-8 found that two
of the 52 rows are typos in the published text, not mismatches. Both are
in the Reserves and other Lands Disposal and Public Bodies Empowering Act
1922 (`act_public_1922_50`), and both have a stray "x" after the year of the
Act the identifier names:

| Note | Section | The note's words | Identifier | Its Act in the corpus |
|---|---|---|---|---|
| DLM195799 | 47 | "Subsection (1A) was inserted, as from 6 November 1924, by section 47(b) Reserves and other Lands Disposal and Public Bodies Empowering Act 1924x (1924 No 55)." | Act 1924 No 55 | Reserves and other Lands Disposal and Public Bodies Empowering Act 1924 |
| DLM196187 | 101 | "... pursuant to section 7(1) Decimal Currency Act 1964x (1964 No 27)." | Act 1964 No 27 | Decimal Currency Act 1964 |

Neither note's link has a corpus holder, so only the title can bear the
identifier out. `names_title` matched whole words, and "1964x" is not
"1964".

**Which fix: the fold.** The brief offers either the fold or a reason of
their own, and asks which was chosen.

- The fold is chosen. `title_key` (`tools/nzlaw/chains.py`) drops one
  letter written straight after a four-digit year (18xx, 19xx, 20xx) when
  a note's text is compared with a title. Both notes are now bound to the
  Act their identifier names, confirmed by title, and their dates are
  compared.
- A reason of their own would have left both notes unchecked, although
  nothing in them disagrees except the typo.

The fold is narrow:

- it applies to titles only. `name_key`, which also compares provision
  designations ("Section 2001A" against "Section 2001B"), keeps every
  letter;
- two letters ("1964xy") or a digit ("19645") after the year are not
  folded.

**A third row in that Act stays.** DLM196705 (section 110) reads "...
pursuant to section 7(1) Decimal Currency Act 1964x (1924 No 55)". Its
identifier names the Reserves Act of 1924, and its text names the Decimal
Currency Act 1964. That is a real disagreement between identifier and
text, with or without the fold, so it stays an `identifier-mismatch` row.

### What moved, over the 8,890 files

`summary_diff.py` against the item 6 summary, and `chain_diff.py` between
the two reports:

| Count | Before | After |
|---|---:|---:|
| chain findings | 1,513 | 1,511 |
| `identifier-mismatch` rows (and `assent.not_checked` for that reason) | 52 | 50 |
| `assent.confirmed_by.title` | 2,005 | 2,007 |
| `assent.found_by.identifier` | 149,993 | 149,995 |
| `assent.checked` (against an assent date) | 150,939 (129,462) | 150,941 (129,464) |

`chain_diff.py` finds exactly the two rows above leaving, none arriving,
and no row changed. Nothing else in the summary moved.

Two committed files hold the rows:

- `docs/review/chain_rows.py` rewrites
  `results/corpus/amendment-chain-findings.jsonl.gz`: 1,513 rows become
  1,511. 875ed88 left this file out, and the next commit adds it. Before
  that, the committed file was byte-identical to the rows of the item 6
  report.
- `results/review/chain-binding.json` stays as bug 1's record of its 52
  `identifier-mismatch` rows. It compares the reports from before and
  after bug 1. Two of its rows, DLM195799 and DLM196187, are now bound.

The expected counts were 50 identifier-mismatch rows and 2 confirmed by
title. Both hold: the two are counted in `confirmed_by.title`, as notes and
not as rows. A bound note gives a row only when a date disagrees, and
neither does:

- DLM195799 is dated 6 November 1924, the day the 1924 Act was assented
  to (the corpus index: assent 1924-11-06), so it is not before it.
- DLM196187 is dated 10 July 1967. The Decimal Currency Act 1964 was
  assented to on 3 November 1964.

### Tests

`YearLetterTests` in `tests/test_chains.py`:

- `test_a_letter_after_the_year_is_dropped_for_titles_only`: "1964x" reads
  as "1964" in a title. "1964xy" and "19645" do not, a section label such
  as "12A" keeps its letter, and `name_key` keeps "2001A" apart from
  "2001B".
- `test_the_typos_bind_and_a_real_disagreement_stays_a_mismatch`: four
  notes shaped like the Act's.
  - T1 and T3 are the two typos, and both bind, confirmed by title.
  - T2 is DLM196705's disagreement, and T4 has two letters after the year.
    Both stay mismatches.
  - Two comparisons are checked, and neither is before assent.

With `names_title` as it was, the second test fails, because T1 and T3 are
mismatches too.

### Gates

- Tests: 429 pass (427 before, 2 new).
- No parser change, so no re-ingest and no extract change. The report ran
  on the item 6 normalized corpus and index: rc 0, 87 s, and
  `report_memory.py` gives "ok: peak 2.4 GiB, recorded 2.37 GiB
  (75225b5), limit 2.61 GiB".
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts. The
  largest Lean process was 1,620 MB (ITA), and the bench took 173 s, run
  beside the item 5 corpus build. The generated Lean, `Checked.lean` and
  the census are byte-identical to the item 6 bench.

These are structural checks, not legal advice.

## Queue 09 (AUDIT-7) item 7: addendum 08, where each point stands

Item 7 asks for the status of each point of queue 06 addendum A6 (addendum
08), without repeating finished work.

- **Item 1, SR 2016/225: done** in 2078856. 8,890 of 8,890 files are read.
- **Item 2, the canonical extract: done**, with two checks the brief asks
  for.
  - *`tools/compare_extracts.py`.* Queue 07 item 3 asked for the comparison
    at `docs/review/compare_extracts.py A B -o OUT`, and it has been there
    since ab92990. Addendum 08 asks only for the extract itself ("so Astra's
    classifier can compare extract to extract"), and Astra compares with its
    own classifier. So the addendum does not want a second copy under
    `tools/`, and none is added.
  - *The non-operative class* (parent decision, 2026-12-15) is a separate
    field in the extract and in every count. The extract (version 2,
    39efc2b) marks each provision and reference `non_operative`. The report
    counts the class apart everywhere, here at 8,890 files:

    | Where | Count |
    |---|---|
    | `provision_counts.non_operative` | 2,726: convention end matter 2,696, signature blocks 27, skeleton content 3, struck words 0 |
    | `reference_counts`, `non_operative` by kind | 447: intref 307, extref 65, leg-title 11 (the 383 cross-references), pageref 51, atidlm:link 13 |
    | `reference_counts.non_operative_by_block` | convention end 394, signature blocks 52, skeleton 0, struck words 1 |
    | `non_operative.if_read_as_host` (what each check would give if the class were host) | duplicate labels 5, external unverified 2, repealed-provision references 2, every other check 0; 96 history notes on its provisions |

    Every finding list leaves the class out, and these counts keep it
    visible.
- **Items 3 and 4: done.** Each point is a row of the Decisions section of
  `docs/EXTRACT-FORMAT.md`, with its rule, what the extract holds, and its
  test. The rows cover:
  - multi-event notes;
  - note citations after the `amending-leg`;
  - notes outside provisions;
  - site ids;
  - per-element language;
  - non-operative matter;
  - label paths in inserted schedules;
  - root language;
  - "3,001 files".

  Two cells named work that was still open, and now say where it was
  done:
  - The multi-event row said the check read only a note's first date
    (queue 09 bug 2). That was fixed in 21a335e and f48ea59, and DLM316987
    is a named test.
  - The notes-outside-provisions row said the checks' skip was queue 09
    bug 5. Since 007bad0 (queue 09 item 3) the report counts those notes.
- **Item 5, the merge: done** in 88e0985. Astra's branch has moved since,
  from 4de6617 to 0a66131: five commits, all inside Astra's owned paths.
  As the brief's last step, it is merged again (section below). By then it
  had reached 50df51b, three commits more, and 17a7b83 merges that.
- **Item 6, "3,001 files": done.** No document says "3,001 files", as the
  Decisions section records.

These are structural checks, not legal advice.

## Queue 09 (AUDIT-7) item 5: the full-corpus numbers at 8,890 files

SR 2016/225 has been read since 2078856, so the corpus is 8,890 of 8,890
files. The brief asks for the report and the full-corpus Lean build to be
rerun at 8,890 files, for the two ExtRef counts in this file to agree, and
for the te reo parity check and its Lean claims to be rerun. Queue 10
(AUDIT-8 item 5) gives the auditor's own run at 6094348, and says its
figures are the ones that hold where the two briefs differ.

### The report

`results/corpus/report-summary.json` has been rewritten by each item of
this queue. It now reads:

| Count | Queue 09 expected | Queue 10, at 6094348 | Now | Why now differs |
|---|---:|---:|---:|---|
| files | 8,890 | 8,890 | 8,890 | |
| duplicate labels | 1,057 | 1,052 | 1,052 | Queue 09's figure predates the non-operative class (39efc2b). Read as host, non-operative matter would add 5 (`non_operative.if_read_as_host`). |
| … parallel-text / reused-after-repeal | | 213 / 466 | 202 / 477 | item 2 (73b17bf): the 11 groups of live and repealed containers |
| unverified external references | 13,610 | 13,608 | 13,608 | 2 are in non-operative matter |
| host cross-references | 414,577 | 414,195 | 414,195 | 382 cross-references in non-operative matter. Of the 383 now counted there, the one in struck words was already not host. |
| … at live sites | | 413,333 | 413,333 | |
| non-operative cross-references | | 383 | 383 | |
| `quote.in` references | 1 (new kind) | | 1 | SR 2016/225's quoted title; not host |
| dangling references | 342 | 342 | 342 | |
| expired-provision references | | 109 | 109 | |
| repealed-provision references | | 8,582 | 8,582 | |
| type mismatches | | 294 | 294 | |
| amendment faults | 91 | 91 | 91 | |
| defined-term faults | 63 | 63 | 63 | |
| chain findings | | 1,525 | 1,511 | item 1 bugs 2 to 4, and queue 10 item 4 (above) |

The chain findings by check:

| Check | 6094348 | Now | Moved by |
|---|---:|---:|---|
| assent | 243 | 250 | bug 2: +7 |
| identifier-mismatch | 52 | 50 | queue 10 item 4: −2 |
| signature | 3 | 3 | |
| commencement | 210 | 206 | bug 2: −4 |
| after-version | 375 | 375 | |
| deleted-unrecorded | 548 | 544 | bug 2: −4 (over its four checks, bug 2 moves 8 rows out and 8 in, and changes 3) |
| deletion-live | 61 | 49 | bug 3: −1; bug 4: −11 |
| deletion-missing | 24 | 25 | bug 2: +1 |
| not-monotone | 9 | 9 | |
| **total** | **1,525** | **1,511** | −14 |

Every other figure in queue 10's list is reproduced. Items 3, 4 and 6
changed `amendment_chains` but no count in this table:

- item 3 stopped reading 24 amends-note links (175,398 → 175,374) and
  counts the 20,068 history notes outside host provisions (of 186,767);
- item 4 changed the report's memory, not its output;
- item 6 named 53 links by title (named_by.nothing 1,426 → 1,373).

The amendment faults stay 91 throughout.

### The ExtRef claims, reconciled

This file said both 190,930 and 190,931. Both were right, at different
times:

- 190,930 is the queue 05 item 4 build: 170,012 host `extref` plus 34,955
  Act citations, less 14,036 unverified, less one Act citation with an
  empty href.
- Queue 05 item 5's `cited_root` made one more reference a claim: the
  Maori Purposes Act 1981 s 10 extref, which became dangling (unverified
  14,036 → 14,035). So `lean-build-summary.json` recorded 190,931.

Both passages now say this.

At 8,890 files the same decomposition gives:

| | Count |
|---|---:|
| host `extref` | 170,471 |
| host Act citations (`leg-title`) | 35,103 |
| less unverified (13,410 nowhere in the corpus, 198 web addresses) | −13,608 |
| less Act citations with an empty href | −1 |
| **`ExtRef` claims** | **191,965** |

The one empty href is in the Public Service (Digital Executive Board
Disestablishment) Order 2026, `body:3`, "Public Service Act 2020".

That is exactly the census of the 8,890-file Lean build. `bench_corpus.py`
generates every module before building and prints: `census: 8890
instruments, 208621 IntRef and 191965 ExtRef claims`. The `IntRef` claims
are the 208,621 host `intref`. The build's results follow below.

### Te reo parity, rerun

The report now holds the 8,890th file, so the te reo check ran again.

- `docs/review/tereo_runs.py --all`, with Astra's tools at 8600dd4: 8,890
  files, 38 instruments, 115 pairs, and "reproduces parity.json". Its
  output is byte-identical to `results/corpus/tereo-runs.json`.
- `tools/tereo_parity.py`: 58 findings and 95 Lean claims in 35 modules.
  The output is byte-identical to `results/corpus/tereo-parity.json`.
- `docs/review/tereo_lean.py` (CORPUS is the corpus root, as the runs
  file gives `xml/…` paths):
  - it generates the modules again and requires the result to equal the
    committed `tereo-parity.json`;
  - 35 of 35 modules rc 0, and 95 theorems checked;
  - no `sorry`, `axiom` or `native_decide`;
  - both negative controls rejected (rc 1);
  - peak 380 MB, 9.4 s.

  Every module, its size, its theorems and its result equal the
  committed record. Only the timings and peaks differ, and
  `results/corpus/tereo-lean-build.json` is this rerun's.

SR 2016/225 is a Māori-language instrument, but it is not one of Astra's
38. Astra's pairing has no pair in it, so nothing moves.

### Gates (this part)

- Tests: 429 pass.
- No code changed since the queue 10 item 4 bench (56 modules rc 0, 25 of
  25 Acts).
- The report figures are those of the committed summary (875ed88). The
  te reo files are byte-identical, and the te reo Lean check is as above.

These are structural checks, not legal advice.

### The full-corpus Lean build

`docs/review/bench_corpus.py`, unchanged since 85be3cf, built the corpus
again at 8,890 files. It used the same `Lean` runner as before: the real
`lean` binary, one process at a time, each killed past 6,144 MB resident or
after 1,800 s.

**The sources.** They were generated at the start of the build from item
3's normalized corpus and its id index, with 75225b5's code (item 4). Item 6
and queue 10 item 4 then changed the code, but neither changes a generated
file. The current code (`tools/` is unchanged since 875ed88) generated the
corpus again, from item 6's normalized corpus and index:

- `bench_corpus.py NORM GEN_NOW --check-against BUILD/proj/Gen` prints
  `Gen files: 17796 here, 17796 there, 0 differ or missing`;
- the census and `NzLaw/Checked.lean` are byte-identical.

So the build checks what HEAD generates.

The 8,890 instruments are 2,992 Acts and 5,898 secondary instruments. They
make 17,796 modules: a data module and a check module per instrument, plus
16 check parts (13 in Acts, 3 in regulations). Acts come first:

| Phase | Jobs | Data modules | Check modules | rc 0 | Lean wall time |
|---|---|---:|---:|---:|---:|
| Acts | 0 to 6,426 | 3,422: the 2,992 Acts and the 430 secondary instruments they cite | 3,005: 2,992 and 13 parts | 6,427 | 2,461.1 s |
| secondary | 6,427 to 17,795 | 5,468 | 5,901: 5,898 and 3 parts | 11,369 | 3,085.0 s |

The 430th secondary instrument the Acts cite is the High Court Rules 2016
(SR 2016/225), cited by 61 Acts. So its data module is built with the Acts.

Where it stopped:

- **Run 1** had a 1.6-hour limit. It stopped cleanly and printed: `stopped:
  --max-hours 1.6 reached before job 17735 of 17796
  (Gen/Check/Dlm7324100)`. By then every Acts job was done (6,427). So were
  all 5,468 secondary data modules and 5,840 of the 5,901 secondary check
  modules. No module had failed.
- **Run 2** resumed from the ledger (`build.jsonl`) at job 17,735. It did
  the other 61: the 58 largest secondary check modules and the 3 regulation
  parts. Then it recorded the run complete.
- No module was built twice (`results_superseded_by_a_rerun`: 0).

### Results

From `results/corpus/lean-build-summary.json`, now this build's:

- **Every module rc 0.** All 17,796 modules returned 0. None was killed by
  the memory guard, none timed out and none was skipped, so there is no
  failure to name.
- **All 8,890 instruments fully checked** (2,992 Acts, 5,898 regulations),
  meaning every check module and part returned 0.
- **Kernel claims.** There are 208,621 `IntRef` and 191,965 `ExtRef`
  claims, all the claims generated. They are the census of "The ExtRef
  claims, reconciled" (above).
- **The new instrument and the struck-out module**, both named by the
  brief:
  - The High Court Rules 2016 (SR 2016/225) make 1,416 `IntRef` and 644
    `ExtRef` claims. Their data module returned 0 (1.1 s, 398 MB), and so
    did their check module (7.4 s, 1,462 MB).
  - The 8,889-file build had to build the Extradition Regulations 1999's
    check module (`Gen/Check/Dlm289932`) again after 5fcdf53. Here it was
    built from HEAD's sources with the rest: rc 0, 0.4 s, 364 MB, 3
    `IntRef` and 102 `ExtRef` claims.
- **Wall time.** `docs/review/build_ledger.py` gives the totals. The 17,796
  `lean` processes took 5,546.1 s of wall time (1 h 32 min) and 4,396.5 s
  of CPU. The median module took 0.2 s and 40 took over 5 s; the slowest
  three took 10.2 s each. On the slowest modules, wall and CPU agree to
  within half a second, so there was little waiting. Beside the build ran
  only short Python checks, about three minutes together: the source
  comparison above, and `census_diff.py` and `non_operative_claims.py`
  below. Generation and the runner's own overhead are not included: run 1
  took 5,797 s in all and run 2 took 116 s.
- **No `sorry`, `axiom` or `native_decide`** outside comments in any of
  the 17,796 generated files.
- **Memory.** Run 1's largest process, at 3,226 MB, was the Python one
  that generates the sources and runs the build. No `lean` process went
  above 2,073 MB.

The ten largest peaks (macOS `ru_maxrss`):

| Module | Instrument | Peak RSS | Wall |
|---|---|---:|---:|
| Gen/Check/Dlm147087 | Oranga Tamariki Act 1989 | 2,073 MB | 10.0 s |
| Gen/Check/Dlm6292900 | Financial Markets Conduct Regulations 2014 | 1,853 MB | 10.2 s |
| Gen/Check/Lms170674 | Education and Training Act 2020 | 1,807 MB | 10.2 s |
| Gen/Check/Dlm142994 | Family Court Rules 2002 | 1,789 MB | 8.0 s |
| Gen/Check/Dlm2136500 | Search and Surveillance Act 2012 | 1,733 MB | 8.3 s |
| Gen/Check/Dlm1400100 | Taxation (International Taxation, Life Insurance, and Remedial Matters) Act 2009 | 1,732 MB | 10.2 s |
| Gen/Check/Lms1035805 | Planning Act 2026 | 1,620 MB | 8.3 s |
| Gen/Check/Dlm1512300/Part3 | Income Tax Act 2007 | 1,528 MB | 9.9 s |
| Gen/Check/Dlm7309400 | Health and Safety at Work (Hazardous Substances) Regulations 2017 | 1,500 MB | 7.6 s |
| Gen/Check/Dlm6783102/Part0 | Social Security Act 2018 | 1,494 MB | 8.5 s |

The largest peak is about a third of the 6,144 MB guard.

Peaks move from one build to the next by more than the claims explain. Of
the 17,794 modules both builds made, 14,894 peaked lower than in the
8,889-file build and 342 higher. The Taxation (International Taxation, Life
Insurance, and Remedial Matters) Act 2009 is one of the higher ones: its
claim counts did not change, yet it peaked at 1,532 MB before and 1,732 MB
now. The Oranga Tamariki Act 1989 gained one `ExtRef` claim and went from
1,889 MB to 2,073 MB.

### What changed since the 8,889-file build

`docs/review/census_diff.py` compares, instrument by instrument, this
build's census with the census of the 8,889-file build (the build
`lean-build-summary.json` recorded until now):

| | `IntRef` | `ExtRef` | Modules |
|---|---:|---:|---:|
| the 8,889-file build | 207,512 | 190,931 | 17,794 |
| SR 2016/225, the High Court Rules 2016 (read since 2078856) | +1,416 | +644 | +2 |
| claims in 97 other instruments on the High Court Rules | | +463 | |
| non-operative matter (39efc2b), in 21 and in 12 instruments | −307 | −73 | |
| **this build** | **208,621** | **191,965** | **17,796** |

- **The High Court Rules.** With `--gen`, the script counts the `ExtRef`
  claims, in every generated check module, on an instrument the newer build
  added. 464 claims, in 98 check modules, are on the High Court Rules:
  - 463 are in 97 other instruments, which now import its data module.
    While SR 2016/225 was refused, those references were unverified.
  - 1 is in the Rules themselves, counted in their 644.
- **Non-operative matter.** `docs/review/non_operative_claims.py` reads
  each instrument's non-operative matter alone, as the report's
  `non_operative_view` does, and resolves it with the build's index. Read
  as host, the matter would make 307 `IntRef` and 74 `ExtRef` claims, none
  of them on the High Court Rules. Instrument by instrument, each change in
  this row equals what that instrument's non-operative matter would claim,
  with one exception: the 74th `ExtRef`, the struck-out `extref` in form EA
  4 of the Extradition Regulations 1999 (`schSchedule#form:EA 4` →
  DLM294857). 5fcdf53 had already taken that one out of the host before the
  8,889-file census (queue 05 item 4, above).
  The 307 are item 7's 307 non-operative `intref`. The 73 are item 7's 65
  `extref` and 11 `leg-title`, less the 2 unverified and the struck-out
  one.
- No other change since then moves a claim count.

**The 8,889-file build's times, recounted.** `build_ledger.py` on that
build's ledger reproduces the queue 05 item 4 figures: median 0.3 s, 39
modules over 5 s, and the Food Act 2014's 21.5 s of wall for 7.6 s of CPU.
Its totals are 7,078.6 s of wall and 5,094.2 s of CPU when each module is
counted by its latest row, as the summary counts. The text there gives
7,077.8 s and 5,094.0 s, which count the first row of the two modules built
again. It now says so.

### Gates (the build)

- Tests: 429 pass.
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts, peak
  RSS 1,670 MB (the Income Tax Act 2007). Gen, `NzLaw/Checked.lean` and the
  census are identical to the queue 10 item 4 bench's.
- No code under `tools/` changed. This part adds three scripts under
  `docs/review/` (`build_ledger.py`, `census_diff.py`,
  `non_operative_claims.py`), the new `lean-build-summary.json`, and this
  text.

These are structural checks, not legal advice.

## The scripts behind this queue's claims

Each claim in the sections above that is not a test or a report count rests
on a committed script under `docs/review/`:

| Script | Claim |
|---|---|
| `title_route_links.py` | queue 09 item 6: the report's 53 title-named links are AUDIT-6's 53 |
| `m13_titles.py` | queue 09 item 6: AUDIT-6's rule, 53 / 49 / 4 / 0, rerun at 8,890 files |
| `m13_moved_notes.py` | queue 09 item 6: the 155 notes that left "no identifier" carry a local or private Act number (155 such notes) |
| `index_compare.py` | queue 09 item 6: the index equals the item 3 index in every key but `titles` |
| `chain_diff.py`, `summary_diff.py`, `chain_rows.py` | queue 10 item 4: exactly two rows leave; the committed rows rewritten |
| `note_and_dates.py` | queue 10 item 4: the notes' words, and the two Acts' assent dates from the corpus index |
| `typo_without_fold.py` | queue 10 item 4: the binding test fails with titles compared as before (rc 0 when it fails) |
| `result_strings.py` | queue 10 item 7 (README): the longest string in any committed JSON result was 760 characters, a history note. Since queue 10 item 1's hand check it is 858: the whole note DLM392305 in `results/review/bug2-handcheck.json`. The chain rows (`.jsonl.gz`) keep at most 240 characters of a note |
| `bug2_handcheck.py` | queue 10 item 1: five notes of bug 2 read in the raw XML (`results/review/bug2-handcheck.json`) |
| `extract_rows_since.py` | queue 10 item 1: no extract row has moved since `6094348`, only the header's `parser_revision` |
| `astra_recount_compare.py` | queue 10 item 3: Astra's recount with the XML equals the report summary in every headline number, by reference kind; from the extract alone, the cross-reference, type-mismatch and non-operative counts |
| `extref_census.py` | queue 09 item 5: 170,471 + 35,103 − 13,608 − 1 = 191,965 `ExtRef` claims, with the one empty href named |
| `bench_corpus.py` | queue 09 item 5: the full-corpus Lean build and its summary; `--check-against`: HEAD's code generates the built sources byte for byte |
| `build_ledger.py` | queue 09 item 5: the build's wall and CPU totals, median, modules over 5 s and largest peaks, and the 8,889-file build's recounted |
| `census_diff.py` | queue 09 item 5: the claims added and lost since the 8,889-file build, and the 464 claims on the High Court Rules (`--gen`) |
| `non_operative_claims.py` | queue 09 item 5: non-operative matter read as host makes 307 `IntRef` and 74 `ExtRef` claims. Per instrument, these are the claims the build lost, except one struck-out `extref` that 5fcdf53 had already taken out of the host. |
| `merge_check.py` | queue 09 item 7 and queue 10 item 6: the merge 17a7b83 (and 88e0985 before it) takes Astra's version of every Astra-owned path and Claude's of every other |

These are structural checks, not legal advice.

## Queue 09 (AUDIT-7) item 7 and queue 10 (AUDIT-8) item 6: Astra's branch merged again

Both briefs end the same way: if `codex/astra-tooling` has moved since the
merge, merge it again as before. That means a normal merge commit, with no
rebase and no force push, Claude's version of every non-owned path, and a
record in STATUS. It had moved, so it is merged again in 17a7b83.

**What came in.** The branch was fetched just before the merge, at 50df51b.
Since 88e0985 merged 4de6617, it has eight commits:

- Astra 10: 4ebf763, b44d10e, e076791, 9e539a2 and 0a66131.
- Astra 11: eaeeb3b, 2e671ee and 50df51b. Astra marked brief 11 done at
  15:08, after 50df51b.

They change 36 paths, all inside Astra's `OWNED.txt`:

- `docs/astra/`;
- `results/astra/`;
- `tests/test_astra_*`;
- `tools/verify/`.

The merge keeps them exactly as Astra wrote them. There were no conflicts,
as Astra did not change README.md or docs/DESIGN.md this time. Those two
files keep Claude's version, which already holds the one version the
previous merge made.

**Checks.**

- `docs/review/merge_check.py OWNED.txt 17a7b83` passes:
  - the merge changes 36 paths from Claude's side (7a5ab05), all
    Astra-owned;
  - it differs from Astra's side (50df51b) in 214 paths, and none is
    Astra-owned except the two shared files.

  On 88e0985 the script gives the 223 paths that merge's message gives,
  and passes too.
- Full discovery with the pilot set (`NZW_PILOT_DIR`): 451 tests, no
  failure, error or skip. Before the merge, plain discovery gave 429.
- `bench_pilot.py` on the merged tree: 56 modules, all rc 0, 25 of 25
  Acts, peak RSS 1,612 MB. Gen and the census are identical to 7a5ab05's
  bench.
- Before the real merge, `git merge-tree --write-tree` gave the same tree
  (e225575).

**What I did with Astra's files.** No Astra path was edited, and no Astra
file was copied into Claude's. I read Astra's `docs/astra/BINDING-6094348.md`
(b44d10e). It agrees with queue 10 item 4 about the three notes in the
Reserves and other Lands Disposal and Public Bodies Empowering Act 1922 that
cite "…Act 1964x" or "…Act 1924x":

- in DLM196187 and DLM195799, removing the trailing x makes the title agree
  with the numbered work;
- in DLM196705, the title and the annual number still point at different
  works.

Astra corrects no source text, and neither does item 4: the fold is made
only when titles are compared.

These are structural checks, not legal advice.

## Queue 10 (AUDIT-8): where each item stands, and the closing check

The brief is `10-addendum-A8.md`, from AUDIT-8. Most of it was done during
the queue 09 run, whose STATUS lines name each item. This run checked
every item against the brief and did what was still missing, in items 1
and 3. Then it checked the whole.

| Item | The brief | Done in |
|---|---|---|
| 1 | Finish bug 2: the section, the row diff, a hand check of three new assent rows and the new deletion-missing row, DLM316987 as a named test, and the extract rows unchanged. Then bugs 3 and 4. | `f48ea59` (section, row diff), `875610f` (bug 3), `8989427` (bug 4), `717b9d5` (rows regenerated). This run, `b8bcecf`: the hand check, `compared_date`, the named test and the extract check. |
| 2 | Parallel text only between containers of one status: 213 → 202 and 466 → 477, with nothing else moving | `73b17bf`. Astra's recount with the `73b17bf` rule agrees kind by kind (`1ed2439`). |
| 3 | The report's memory: drop unread fields, stream, record the peak, add a 10% check; read Astra's recount | `75225b5` and `62a8144`. This run, `1ed2439`: Astra's recount. |
| 4 | The two typo rows | `875ed88` and `f846c68`: identifier-mismatch 52 → 50, confirmed by title 2,005 → 2,007. |
| 5 | The full-corpus numbers at 8,890 files | `eb7b6de` (report) and `7a5ab05` (Lean: 17,796 modules, all rc 0). |
| 6 | Ownership after the merge; merge Astra again if it moved | `17a7b83` merged Astra at `50df51b`. At the end of this run `origin/codex/astra-tooling` is still at `50df51b`, so there is nothing to merge. No Astra-owned path, and neither shared file (README.md, docs/DESIGN.md), has changed since `17a7b83`. |
| 7 | Source and licence in README.md | `4c5a6f1`, with "licence statement to be confirmed". PCO-MARKUP-SPEC.md records the XML data page, the guide and the DTD zip, but not the copyright page's address, and no other file in the repository records it either. Open for David. |

### The counts, against AUDIT-8's figures at `6094348`

This run's report at the final code (8,890 files) gives the committed
summary. Every figure equals AUDIT-8's except these:

| | AUDIT-8 (`6094348`) | Now | Moved by |
|---|---:|---:|---|
| chain findings | 1,525 | 1,511 | |
| &nbsp;&nbsp;assent | 243 | 250 | bug 2: +7 |
| &nbsp;&nbsp;identifier-mismatch | 52 | 50 | item 4: −2 |
| &nbsp;&nbsp;commencement | 210 | 206 | bug 2: −4 |
| &nbsp;&nbsp;deleted-unrecorded | 548 | 544 | bug 2: −4 |
| &nbsp;&nbsp;deletion-live | 61 | 49 | bug 3: −1; bug 4: −11 |
| &nbsp;&nbsp;deletion-missing | 24 | 25 | bug 2: +1 |
| duplicate labels: parallel-text | 213 | 202 | item 2 |
| duplicate labels: reused-after-repeal | 466 | 477 | item 2 |

Unchanged:

- chain findings: signature 3, after-version 375, not-monotone 9;
- duplicate labels 1,052: live 141, note-mark 146, all-repealed 49,
  unlabelled 35, alternatives 2;
- dangling 342; expired provision refs 109; repealed provision refs 8,582;
- unverified external 13,608; type-mismatch 294;
- amendment faults 91; defined-term faults 63;
- host cross-references 414,195 (413,333 at live sites);
- non-operative cross-references 383.

### The closing check

The brief's verification list, run in `work2/run15`, one heavy process at
a time.

**The pipeline at `f7db0b2`, where this run started:**

- Fresh ingest: 8,890 read, 8,890 normalized, 0 refused (121 s, 1,327 MB).
- Index: its content equals the queue 09 item 6 index (decompressed sha256
  equal; 128 s, 778 MB).
- Extract, written twice: the two runs are byte-identical (789 files).
  `extract_check.py --expect results/extract/manifest.json` finds 0
  problems in each (3,998,343 lines).
- Report, under `docs/review/report_memory.py`: rc 0, 2.37 GiB, 79 s,
  against a limit of 2.61 GiB. Its summary and chain rows equal the
  committed ones byte for byte.

**At the final code** (`b8bcecf`; `1ed2439` and this commit change no
pipeline code):

- The report: rc 0, 2.45 GiB, 78 s, under the same limit. The committed
  summary and chain rows are its output.
- No file in the extract's revision hash has changed since `f7db0b2`, so
  the extract above is the final one.
- Full discovery with the pilot set: 454 tests, with no failure, error or
  skip.
- `bench_pilot.py`: 56 modules, all rc 0, none killed, 25 of 25 Acts. The
  largest process was 1,608 MB (ITA Part 0). The generated Lean and the
  census equal the bench after the merge.
- Astra's recount on the extract above equals both of Astra's committed
  runs. With the XML pass, every headline number equals the report's.

These are structural checks, not legal advice.

## Queue 12 item 1: extract version 3, and a recount from the extract alone

The brief is `12-extract-v3.md`. Open question 2 of `docs/PR-DESCRIPTION.md`
said a report from the extract alone needs the target facts in it: Astra's
streaming recount of the version 2 extract (queue 10 item 3, above) came
out short (dangling 296 against 342, expired 91 against 109, repealed 7,708
against 8,582) unless it read every XML file again.

Version 3 (`docs/EXTRACT-FORMAT.md`, "Target facts and the recount") adds
four fields and changes nothing else: the instrument's `status` on `file`
records, each id's `status` and `scope` (`host`, `non-operative`,
`non-host`), and an extref's `citation_titles`. Only the extract's own files
changed (`tools/extract.py`, `tools/nzlaw/extract_format.py`); the parser's
did not. `tools/extract.py --format-version 2` writes the version 2
projection for tools written to version 2, Astra's reader among them.

`tools/extract_recount.py` (rules in `tools/nzlaw/extract_recount.py`)
reads a version 3 extract once, one file at a time, and counts the
report's reference findings with no XML and no normalized JSON. It is a
second implementation of the report's rules and imports none of its code.

Checks, in `work2/q12`, one heavy process at a time:

- Fresh ingest at the queue 11 head: 8,890 JSON, 0 refused. The report at
  that head (`docs/review/report_memory.py`): rc 0, 89 s, 2.53 GiB, its
  `report.json` byte-identical to the d8a75be report behind the committed
  summary.
- The version 3 extract: 3,998,343 lines, 853 shards, 39 s, 0.78 GiB. The
  validator with the version 3 checks: 0 problems (38 s, 0.28 GiB).
- Projected to version 2, it equals the committed queue 11 extract
  (932a1357…) in 788 of 788 shards, and with Astra's header Astra's
  committed extract in 788 of 788. The `--format-version 2` extract differs
  from the queue 11 manifest only in `parser_revision` (shard 0).
- The recount equals the report byte for byte: the full `report.json`
  (4,252 bytes of counts, the non-operative section included) and the
  committed `results/corpus/report-summary.json` (3,962 bytes). 8.5 s, peak
  0.39 GiB. Dangling 342, expired 109, repealed 8,582, repealed instruments
  0, type mismatches 294, unverified 13,608, defined-term faults 63.
- Tests: `tests/test_extract_recount.py` (invented instruments through
  ingest, the report with a corpus index, and the extract; one reference for
  each case the recount resolves; the committed recount against the
  committed summary) and six new tests in `tests/test_extract.py`. Full
  discovery: 620 tests, OK.

Committed: `results/extract/manifest.json` (version 3),
`results/extract/manifest-v2.json`, `results/extract/totals.json` and
`results/extract/recount.json`. No headline count changed.

These are structural checks, not legal advice.

## Queue 12 item 2: the Arbortext links, triaged

Open question 4: `docs/ARBOR-LINKS.md` is the memo. `docs/review/arbor_links.py`
reads the version 3 extract (and each link's markupType from the normalized
JSON) and writes `results/review/arbor-links.json`. Its placement tables
equal `results/review/atidlm-targets.json` entry for entry, and its baseline
recount equals `results/extract/recount.json`. Of the 39,028 host links in
the 1,912 instruments with no other host cross-reference, 77.2% point at a
live element, 9.9% at a repealed or expired one and 12.8% at an id nowhere
in the corpus. Read as the references they stand for, they would add 3,818
references to repealed targets, 64 to expired ones, 26 dangling, 1 type
mismatch and 5,007 unverified. No headline count changed: the links stay
counted, not checked. 30 s, peak 0.89 GiB.

These are structural checks, not legal advice.

## Queue 12 item 3: checks at 7d5e55c

- `python3 -m unittest discover -s tests`: `Ran 620 tests`, `OK` (28 s,
  peak 0.44 GiB). `tests/test_wording.py` is among them.
- `lake clean && lake build`: `Build completed successfully (12 jobs).`
  (1.2 s, peak 0.33 GiB). Queue 12 changed no Lean file and no generator.
- No `sorry`, `native_decide`, `admit` or `decide +native` in any `.lean`
  file.
- Queue 12 touched no path in Astra's `OWNED.txt`. It committed no XML file
  and no archive; the only XML in its diff is the invented test instruments
  in `tests/test_extract.py` and `tests/test_extract_recount.py`. A scan of
  its diff for keys, tokens and local paths found none.

These are structural checks, not legal advice.

## Queue 13 item 1: Astra 12 merged (47288b9)

`git fetch` moved `origin/codex/astra-tooling` from 50df51b to 9b125ee:
Astra 12's commits a3d6ebe, fbaa39c, ef56695 and 9b125ee. 47288b9 merges
9b125ee with a normal merge commit, with no conflicts. The merge changes 20
paths from Claude's side, all Astra-owned and each byte for byte as at
9b125ee:

- three documents in `docs/astra/` (B12-CROSSCHECK, REQUESTS, SECOND-READER);
- three results in `results/astra/`;
- six `tests/test_astra_*` files;
- `tools/mutation/review.py`;
- seven files in `tools/verify/`.

**Checks.**

- Full discovery on the merged tree: 634 tests, OK, none skipped (31.8 s,
  peak 0.45 GiB).
- `docs/review/merge_check.py OWNED.txt 47288b9` says the 20 paths are all
  Astra-owned. It still exits 1, because the merge differs from Astra's
  side in two Astra-owned files that are not shared:
  `docs/astra/WORDING.md` and `tests/test_astra_wording.py`. Backlog B8
  (43bd6cd) changed both on this branch before the merge, and Astra has not
  changed them since. The merge carried B8's version forward and did not
  make the difference. Both were left as they are, since the brief allows
  Astra's files no edit beyond resolving a conflict. The script has no way
  to accept a known difference, so it reports the same on any later merge
  until Astra takes or replaces B8's change.

These are structural checks, not legal advice.

## Queue 13 item 2: Astra 12's corrections and requests

Astra 12's cross-check (`docs/astra/B12-CROSSCHECK.md`), second reading
(`docs/astra/SECOND-READER.md`) and requests (`docs/astra/REQUESTS.md`)
asked for these, all in Claude's files:

- **The runner's guard (d4f10c1).** In Astra's sandbox `ps` is denied. The
  guard thread then died on the first `PermissionError`, which stopped
  both limits. Now a reading that cannot be had is an error, not a zero.
  If the runner cannot read its own process either, the guard stops
  polling memory but keeps the timeout. Each record says
  `"memory_guard": "unavailable"`, `prove()` counts such runs, and
  `corpus_run.py` warns. The four new tests patch `subprocess.run` to deny
  `ps`. Run against the old guard, they fail: one failure and three
  errors, and the timeout test got `(None, 0)`, not `('timeout', -9)`. A
  census of the b9d run's `proofs.jsonl` backs the change. Of 17,796
  records, 233 polled 0, all short (at most 0.32 s, peak at most 380 MiB).
  The largest polled figure is 2,042 MiB against a peak of 2,043. Full
  suite: 638 OK.
- **The findings samples (cc0dd46).** Sample 2 row 35 (Whakatōhea Claims
  Settlement Act 2024, s 9) keeps its verdict, but its reason is
  corrected. Read again in the XML, the English run has a (5), with
  paragraphs (a) and (b), in English words tagged `xml:lang` mi-NZ. The
  runs first differ in (7): Māori (a) to (d), English (a)(i) to (iii) and
  (b). They differ again in (11): Māori (a) to (c), English (a) and (b).
  The other subsections carry the same labels. Sample 1 row 9 (Land
  Transport Act 1998, s 175A(1)) keeps "true". The second reader's
  "deliberate" is recorded with its reason: s 175A, inserted on 23
  February 2022, set a 30 June 2024 deadline, and s 175 was repealed on 1
  January 2026. `docs/FINDINGS-SAMPLE.md` has a new section 12 with both
  readers' counts. Full suite: 640 OK.
- **The figures (92baeb4).** The pilot.patch column of the PR description
  and the backlog now reads 1,432, which is what its rows sum to. The
  description now notes the two `admit` strings in `Gen/Data/Dlm142994.lean`,
  with zero tactic uses. It says the id index matches as decompressed data:
  the gzip files differ only at bytes 4 and 5, and both decompress to
  sha256 `03730ad5…`. Open items 4 and 5 are restated:
  - 40,745 host Arbortext entries, 39,028 of them in the 1,912 instruments
    with no other host cross-reference;
  - 13,410 occurrences of 5,578 distinct target ids, plus 198 web
    addresses.

  The corpus is 8,890 files of the manifest's 35,913 works. Of the 27,023
  without XML, 18,765 are not in force, 8,257 are agency-drafted, and 1
  returned HTTP 404. `work2/q13/verify_figures.py` recomputed each figure
  from the run's files.
- **Duplicate member positions (6a19b6e)**, Astra's older ASTRA8 request.
  `docs/review/dup_corpus.py` gives each member of a group its XML
  element's position, in Astra's convention: one-based, with the root as
  1. A rerun over the corpus gave 1,052 rows and 2,571 positions. Each of
  the 1,031 members with an id is the `prov` with that id. The 1,540
  members without an id are 645 `subprov` and 895 `label-para`, each
  carrying its label. 171 s, peak 0.59 GiB. Full suite: 643 OK.

These are structural checks, not legal advice.

## Queue 13 item 3: the private explorer, hardened

**What the site says (c6e2917).** The methodology page now states, from
their committed files, three more checks:

- Astra 12's cross-check of the run at d8a75be: 3,998,342 of 3,998,342
  rows, 0 differences, 0 headline discrepancies. Its audit of the Lean
  build records found 17,796 of 17,796 modules built and none killed,
  every proof key matched, and no forbidden tactic. `admit` appears only
  in the two English strings.
- The recount from the version 3 extract alone, equal to the report byte
  for byte, with its table.
- The second reading: 100 of 100 on finding against false positive, 99 of
  100 on the verdict. The page says it was not blind, since the first
  reader's verdicts were in view, and that it does not estimate the
  report's precision.

The build refuses inputs that do not bear these out (`verification_problems`,
`example_sample_problems`):

- a recount that differs from the report;
- a second reading whose rows do not add up, or whose copy of the first
  reading is not the committed one;
- a cross-check of this run whose counts are not `results/corpus/`;
- an example whose sample row is in another instrument or was not judged
  true by both readers;
- an address that is not its work id's page.

**Two things the site had wrong.**

- The Whakatōhea example on the overview and te reo pages still said the
  English text has no (5). It now gives the second reading's account.
- The Māori Purposes (Wi Pere Trust) Act 1991 is in the corpus
  (`DLM229597`). The extract also listed it as named outside the corpus,
  because two unverified references in the Māori Purposes Act 2017
  (report rows 7343 and 7344) name it by history link while their target,
  DLM229808, is absent. The build's work lookup let that entry win, with
  three effects:
  - those two rows said "that work is not in the corpus";
  - `instruments.csv` listed the Act twice;
  - the explorer had no root id for it, so a search for `DLM229597` found
    only the row whose particulars name its theorem.

  `works()` keeps a work's corpus entry.

**The data (2b90db3).** Astra 13 (209136a, not merged here) found the same
two faults and asked for the extract to be fixed, the data regenerated and
a regression test. `named_works()` now leaves out works in the corpus. The
extract was re-run from queue 11's inputs:

- the d8a75be report, sha256 `f77d7453…`, in `work2/q11/corpus-rep/`;
- the b9d id index (`d0658757…`) and normalized files;
- the corpus manifest (`de9a4742…`).

It took 11.9 s at a peak of 1.24 GiB. `rows.jsonl.gz` and
`nonoperative.jsonl.gz` came out byte-identical. `instruments.jsonl.gz`
drops the second entry, and `meta.json` records 24 works outside the
corpus. The site now has Astra 13's expected figures: 8,914 works,
findings summing to 16,690, and a search for `DLM229597` finding rows 1730
and 535.

**Static checks (no `node`).** `tests/test_build_site.py` has 26 new tests,
50 in all. In outline:

- the element ids, options and address keys the script uses are on its
  pages;
- the data parses as strict JSON, has the shape and fields the script
  reads, and its counts equal `results/corpus/`;
- each download's links are the links the script makes, and each address
  is its work id's page;
- the CSV and JSON Lines downloads agree, and the data page lists their
  bytes and sha256;
- the notices are on every page word for word, and no XML, markup or
  secret is in any page (with its entities decoded) or in any data string.

Run through `work2/q13/mutate_site.py`, the three tests that pin this
queue's corrections fail on the site built before it. 15 copies of the
current site, each broken in one way, were each caught by the check
written for that break. `docs/EXPLORER.md` lists the checks and says what
they cannot show: the script has still not run in any engine.

**Left for the next queue.** Astra 13 also asks for three more changes:

- a target link without a fragment for rows 7343 and 7344, whose target is
  missing from a loaded work. This changes the script, which these runs
  cannot execute.
- the numbering context in a later extract version, so duplicate groups
  can be recounted without XML.
- two qualifications in `docs/ARBOR-LINKS.md`.

The brief names 9b125ee, so 209136a is not merged.

These are structural checks, not legal advice.

## Queue 13 item 4: final checks

On the tree of the commit that adds this section:

- `python3 -m unittest discover -s tests`: `Ran 669 tests`, `OK`, none
  skipped (32.9 s, peak 0.52 GiB). `tests/test_wording.py` also passes on
  its own (5 tests).
- `lake clean && lake build`: `Build completed successfully (12 jobs).`
  (1.2 s, peak 0.33 GiB). Queue 13 changed no Lean file and no generator.
- No `sorry`, `native_decide`, `admit` or `decide +native` in the
  repository's 10 Lean files.
- Since the merge, queue 13 changed 19 paths, none in Astra's `OWNED.txt`.
  It committed no XML file. Its one compressed file is the re-extracted
  `results/corpus/explorer/instruments.jsonl.gz`, whose every string the
  site tests scan for markup and secrets. A scan of its added lines for
  keys, tokens, email addresses and local paths found none.
- The site stays private: `site/` is git-ignored, every page is
  `noindex, nofollow`, nothing was deployed and GitHub Pages is not
  enabled. No request went to legislation.govt.nz.
- `gh pr edit` is not available to these runs, so the pull request's body
  on GitHub was not updated. `docs/PR-DESCRIPTION.md` holds its text.

These are structural checks, not legal advice.

## Queue 14 item 1: Astra 13 merged (508d94d)

`git fetch` moved `origin/codex/astra-tooling` from 9b125ee to 209136a:
Astra 13's commits d9ad879, d1569ca, 02b74e9 and 209136a. 508d94d merges
209136a with a normal merge commit, with no conflicts. The merge changes 14
paths from Claude's side, all Astra-owned and each byte for byte as at
209136a:

- two documents in `docs/astra/` (the new EXTRACT-V3-AND-SITE-CHECK, and
  REQUESTS);
- four results in `results/astra/brief13/`;
- three `tests/test_astra_*` files;
- five files in `tools/verify/`, among them `explorer_check.cjs`, Astra's
  Node harness for the explorer.

**Checks.**

- Full discovery on the merged tree, before the merge was committed: 682
  tests, OK, none skipped (36.7 s). No test runs `node`. Astra runs its
  Node harness on its own branch, and `tests/test_astra_site.py` reads the
  results it committed.
- `docs/review/merge_check.py OWNED.txt 508d94d` says the 14 paths are all
  Astra-owned. It exits 1 for the same two files as at 47288b9
  (`docs/astra/WORDING.md` and `tests/test_astra_wording.py`, changed by
  B8). Astra 13 did not touch them.

These are structural checks, not legal advice.

## Queue 14 item 2: the explorer's duplicate work, finished; Astra 13's other requests

**What Astra 13 found.** Astra checked the explorer built at 1cdeb57 and
ran its script in Node over all 30,298 rows
(`docs/astra/EXTRACT-V3-AND-SITE-CHECK.md`). Queue 11's data listed the
Māori Purposes (Wi Pere Trust) Act 1991 twice, and the build let the
second entry win:

- `instruments.csv` had 8,915 rows for 8,914 works and summed to 16,692
  findings, not the site's 16,690;
- the Act's root id was overwritten, so a search for `DLM229597` found row
  1730 (through its Lean theorem's name) and missed row 535;
- report rows 7343 and 7344 called the Act absent and linked to
  `#DLM229808`, an element the Act does not have.

Queue 13 fixed the lookup (c6e2917) and the data (2b90db3) before Astra 13
was merged here. What remained was the link.

**The fix (9071a95).**

- `target_absent()` states the rule. An unverified row whose history note
  names a work the corpus holds, while no corpus file has the target id,
  links that work's page with no fragment. Its particulars say "that work
  is in the corpus but has no element with this id". Rows 7343 and 7344
  are the only rows it applies to, and they stay unverified. The 103 rows
  naming works outside the corpus keep the fragment their history link
  gives, since the corpus cannot check those works either way. A scan of
  the 13,608 unverified rows (`work2/q14/unverified_targets.py`) found
  none whose target a corpus file holds.
- The explorer data gives each row a fifteenth value, 1 for those two rows.
  The script's new `targetLink()` reads it, for the table and for the CSV
  of a view. The change was reviewed line by line and checked by the tests.
  It has not run in any engine, because `node` needs approval these runs
  cannot give.
- Before writing anything, the build now checks what it would write
  (`output_problems()`). `instruments.csv` must list each work once, and
  its two columns must sum to the site's findings and other rows. Every
  row's instrument must have the root id the search reads. At 1cdeb57 the
  build counted every category but never added up `instruments.csv`, so
  the extra 2 went unnoticed.

**The regression test.** `DuplicateWorkRegressionTests` put queue 11's
second entry back into a copy of the committed data. The copy equals
48cf27e's `instruments.jsonl.gz` byte for byte. The test builds the site
from the copy and checks four things:

- `instruments.csv` and the outside count;
- the script's search, done again in Python (another test checks its
  fields, separator, folding and word split against the script's text);
- the two rows' links;
- that the site equals the one built from the committed data, byte for
  byte.

`docs/review/site_dup_regression.py` ran the six tests against three
versions of `tools/build_site.py`, each in a temporary copy of the tree
(`results/review/site-dup-regression.json`):

| `tools/build_site.py` | Passed | `instruments.csv` | Outside | Search `DLM229597` | Rows 7343, 7344 |
|---|---:|---|---:|---|---|
| 1cdeb57 (Astra 13 checked it) | 1 of 6 | 8,915 rows, 16,692 | 25 | 1730 | `#DLM229808`, "not in the corpus" |
| 3a1f449 (end of queue 13) | 4 of 6 | 8,914 rows, 16,690 | 24 | 1730, 535 | `#DLM229808` |
| 9071a95 (queue 14) | 6 of 6 | 8,914 rows, 16,690 | 24 | 1730, 535 | the page alone |

The test that passes at 1cdeb57 checks the copy itself. At 3a1f449 the
links fail, and the test of `output_problems()` errors because the
function is new. Two more tests read the committed site. One checks that
fragments are dropped exactly where the target's work is in the corpus and
the id is in no corpus file. The other checks the search.

**The rebuild.** The site built at the merge commit and the site built
with the fix were compared file by file (`work2/q14/compare_sites.py`).
Six of the 19 files differ:

- the script;
- the explorer data: each row gains its fifteenth value, and rows 7343
  and 7344 change their particulars;
- the two unverified downloads: those rows' `target_link` and `detail`;
- the data page: those downloads' sizes and sha256, and two sentences on
  links;
- the methodology page: one sentence on links.

`instruments.csv` is unchanged: 8,914 works, 16,690 findings and 13,608
other rows. Every category count equals `results/corpus/`, as the build
requires. The committed explorer data is unchanged. There is no count
drift.

**Astra 13's other requests.**

- **Arbortext memo (b70418e).** `docs/ARBOR-LINKS.md` and the note in
  `results/review/arbor-links.json` no longer say the links were read
  "from the extract alone": the link kinds come from the normalized JSON.
  `docs/review/arbor_links.py` now counts the unverified links by distinct
  id. The 5,007 occurrences in the 1,912 instruments refer to 2,126
  distinct ids, and the 5,445 in all 1,922 to 2,276. Both counts equal
  Astra 13's from the raw XML, and each occurrence count equals the
  recount's. On queue 12's extract and normalized files
  (`work2/q12/`, parser revision `6cbdf866…`), the unchanged script
  first reproduced the committed JSON byte for byte (36.4 s, 0.90 GiB).
  After the change only the note differs, plus the new section.
- **Duplicate scope.** Version 3 cannot recount duplicate labels: two
  sections labelled 1 give identical rows whether they share a table cell
  (1 group) or not (0 groups). `docs/EXTRACT-FORMAT.md` records Astra's
  request as open. The check needs each provision's `ctx`, `scope`,
  `parallel_run` and `alternative`, which version 3 leaves out. A version
  4 is a format decision for David (PR open item 2) and was not started.
- **The Whakatōhea example** on the overview and te reo pages: corrected
  in queue 13 (c6e2917), and pinned by
  `test_the_whakatohea_example_has_the_second_readings_correction`.

These are structural checks, not legal advice.

## Queue 14 item 3: final checks

On the tree of the commit that adds this section:

- `python3 -m unittest discover -s tests`: `Ran 690 tests`, `OK`, none
  skipped (37.2 s, peak 0.65 GiB). That is 669, plus Astra 13's 13, plus
  this queue's 8. `tests/test_wording.py` also passes on its own (5 tests).
- `lake clean && lake build`: `Build completed successfully (12 jobs).`
  (1.2 s, peak 0.33 GiB). Queue 14 changed no Lean file and no generator.
- No `sorry`, `native_decide`, `admit` or `decide +native` in the
  repository's 10 Lean files.
- Since the merge, queue 14 changed 12 paths, none in Astra's `OWNED.txt`.
  It added two files: `docs/review/site_dup_regression.py` and its result
  `results/review/site-dup-regression.json`. It added no XML file and no
  archive. A scan of the 906 lines it added (this section included) found
  no key, token, email address, phone number or local path.
- The private preview was rebuilt in `site/` at b70418e, the last commit
  that changes the site's inputs: 7 pages, 30,298 rows (16,690 findings
  and 13,608 not findings), 3,173 non-operative rows, 1.1 s, 0.31 GiB.
  The build checked every count against `results/corpus/` and its own
  downloads against the site's totals. It equals the build compared in
  item 2, apart from the commit it names.
- The site stays private: `site/` is git-ignored, every page is
  `noindex, nofollow`, nothing was deployed and GitHub Pages is not
  enabled. No request went to legislation.govt.nz.
- `docs/PR-DESCRIPTION.md` describes the merged state: four Astra merges,
  690 tests, Astra 13's check, and this queue's fix and its tests. It also
  covers the qualified Arbortext memo and the open duplicate-scope
  question (open item 2). `gh pr edit` is not available to these runs, so
  the pull request's body on GitHub was not updated.

These are structural checks, not legal advice.

## Queue 15: the public launch, prepared and stopped

The brief asked for five steps. Steps 1 to 4 are done. Step 5, publishing,
was not done.

- **Step 1, the explorer made ready to publish (2c1fc79).**
  - Metadata and files:
    - the `noindex` tag is gone;
    - every page has a title, description, canonical address, and Open
      Graph and Twitter tags;
    - `.nojekyll` is written;
    - links stay relative.
  - A banner and a footer carry the notices, the scope and the snapshot
    date.
  - A new guide page (`guide.html`, making 8 pages) is written for lawyers,
    drafters and legislators. It covers the two kinds of evidence, how to
    read a row, the samples, each category with its code and documents,
    and the scope.
  - Every row and category links to its guide entry and to its code on
    GitHub.
  - The overview shows nine curated examples before the category cards.
  - `docs/EXPLORER.md` describes it all.
- **Step 2, the README (86bf61a).** It now opens with the explorer's
  address. Then come:
  - the scope and the headline numbers;
  - the two kinds of evidence, and how the findings were checked;
  - the notices, a document index and how to check the work yourself.

  A new test checks that the README and `docs/PR-DESCRIPTION.md` state the
  site's numbers.
- **Step 3, the checks.** These are listed below.
- **Step 4, the pre-public audit (d2ef7f6, 7ea651c;
  `docs/PRE-PUBLIC-AUDIT.md`).** `docs/review/public_audit.py` read the
  tracked files, all 2,369 blobs on the four branches, every commit message
  and the built site. It prints counts and file names only.
  - It found no credential, no phone number and no email address other
    than the noreply attribution, in any file or any version.
  - No downloaded corpus file was ever committed. The 12 XML files are
    fixtures and one pruned 46 kB excerpt.
  - This branch's files now write local paths as placeholders.
  - Every commit made on this Mac stores a machine-local author and
    committer address. Only rewriting the history removes it, which is the
    brief's stop case.
- **Step 5, publishing: not done.** There was no merge, no `gh-pages`
  push, no change of visibility, no Pages setting and no request to
  github.io. There are three reasons:
  - the standing rules of these runs keep the repository private and the
    work on the `claude/` branch, with no merges;
  - the audit's finding is the case the brief said to stop on;
  - a change of visibility cannot be taken back.

  The owner's commands are in `docs/EXPLORER.md`, "Publishing (not done
  here)". The choices about the address are in the audit note.

Queue 15's final checks, on the tree of 4848e66:

- `python3 -m unittest discover -s tests`: `Ran 693 tests`, `OK`, none
  skipped (38.8 s, peak 0.73 GiB). That is 690 plus this queue's 3.
  `tests/test_wording.py` also passes on its own (5 tests).
- `lake clean && lake build`: `Build completed successfully (12 jobs).`
  (1.2 s, peak 0.33 GiB). Queue 15 changed no Lean file and no generator.
- No `sorry`, `native_decide`, `admit` or `decide +native` in the
  repository's 10 Lean files.
- Queue 15 changed 31 paths. The only one on Astra's `OWNED.txt` is
  `README.md`, which the brief asked this run to edit. It added two files,
  `docs/PRE-PUBLIC-AUDIT.md` and `docs/review/public_audit.py`, and no XML
  file or archive.
- `site/` was rebuilt at 7ea651c; the site's inputs last changed in
  2c1fc79. The build has 8 pages, 30,298 rows (16,690 findings and 13,608
  that are not findings) and 3,173 non-operative rows. Its own checks of
  what it writes found nothing.
- A separate static check of `site/` found:
  - 21 files, including `.nojekyll`;
  - no `noindex` or robots tag;
  - no broken relative link or anchor;
  - valid CSV, JSON Lines and JSON;
  - an explorer payload of 30,298 rows, each with 15 values.

  The explorer script was not run. `node --check` needs approval too, so
  no JavaScript engine parsed it either.
- A rerun of the audit at 7ea651c matched the note, apart from the two
  new commits and their blobs.
- No request went to legislation.govt.nz. `gh pr edit` is not available,
  so the pull request's body on GitHub was not updated.
  `docs/PR-DESCRIPTION.md` has the text.

These are structural checks, not legal advice.
