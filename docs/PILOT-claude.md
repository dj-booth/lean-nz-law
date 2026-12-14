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
