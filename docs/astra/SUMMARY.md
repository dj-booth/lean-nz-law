# Astra · Offline verification

Paths in angle brackets (`<pilot>`, `<corpus>`, `<local>`) are local folders outside the repository: the 25-document pilot, the downloaded corpus, and other local files.

## ASTRA9 · Canonical extract

[Published v1 replay](ASTRA9.md) · [Astra manifest](../../results/astra/extract/manifest.json) · [Extract summary](../../results/astra/extract/extract-summary.json)

Claude at `11eefe3` and Astra each passed the validator on 3,998,343 lines. All 8,890 files agree on core fields and 8,825 agree on every compared field. The [3,172 direct differences](../../results/astra/extract-direct/diff-summary.json) are all host scope choices. The [delta table](ASTRA9.md#direct-comparison-and-controls) separates changes to Astra’s reading from the change in comparison input.

## ASTRA7 · Historical adapter control

Structural checks only, never legal advice. [Full results, class counts and replay](ASTRA7.md) · [29 XML hand checks](ASTRA7-CHECKS.md) · [Comparison](../../results/astra/extract-diff/diff-summary.json)

Astra read all 8,890 files. Claude at `82bed04` accepted 8,889 and refused SR 2016/225 for an unread quote.in href. Coverage exceeded 8,800, so the DTD fallback stayed inactive. The earlier offline ref at `406377f` lacked the canonical extract and specification. The draft v1 adapter control shows **100% core agreement** and **13.7% agreement across all compared fields** (1,214 files).

| Shared population | Findings |
|---|---|
| 1,465,805 ID rows | Every ID, kind and target class agrees. |
| 1,497,686 host and non-host provision rows | Printed labels, status and language agree. Host differs on 2,726 rows and label path on 640. |
| 819,447 references | Kinds and hrefs agree, including 51,609 metadata links. Host differs on 447 rows and site ID on 155,831. |
| 166,164 matched history notes | 20,106 identifier lists differ. A further 19,752 XML notes lack projected provision histories. |
| 3,425 explicit mi-NZ tags | The adapter lacks direct tag positions. Claude's 4,649 host spans occur on 3,001 provisions across 37 files. |

The [ASTRA8 cause split](ASTRA7.md#differences-by-cause) gives 199,981 adapter gaps, 4,711 scope choices and zero true disagreements across 7,608 newly admitted and 1,281 previously admitted files. The refusal adds 17,173 adapter gaps. All 27 injected changes registered as true disagreements. The manifest replay checked all 29 source positions from temporary JSONL. All 162 Astra tests passed with the pilot. Full discovery passed 192 of 194 with the [two known integration failures](REQUESTS.md#audit-6--synthetic-expectations-at-astras-launch-revision).

## AUDIT-6

Structural checks only, never legal advice. The corpus covers 8,890 documents. The archived pilot covers 25 Acts. All **144 Astra tests passed** with the local pilot. At launch, 35b8fd4 passed 132 Astra tests. Broader discovery passes 174 of 176 tests. [Two synthetic pipeline failures](REQUESTS.md#audit-6--synthetic-expectations-at-astras-launch-revision) reproduce on an unchanged launch archive.

| Check | Result |
|---|---|
| [F0 · History identifiers](../../results/astra/amend.json) | At 3a6ed75 all 43,324 pairs agree. Zero unique to either index. Of 11,210 SL link occurrences, 11,182 agree with the holder, seven disagree and 21 have no holder. |
| [F1 · Work conflicts](CHAINS.md#audit-6--work-conflicts) | Eight format variants, three private Act collisions and 112 other mismatches. Only 58 mismatches have a holder. Five of the 59 rows without holders have corroborating secondary titles and numbers. |
| [F2 · Dates](CHAINS.md#audit-6--reading-early-dates-and-direction-changes) | The timeline separates the two retrospective phrases by heading, section and schedule. Of 331 bindings before assent, 299 lack “with effect” and warrant review. The 117 before commencement and 1,254 changes of direction are descriptive. [Twenty further checks](TIMELINE-CHECKS.md) show examples of other date qualifications. |
| [F3 · Inactive targets](REPEALED.md) | The outermost inactive status wins. DLM323899 inherits spent from DLM323877. Tests cover both orders. |
| [F4 · Memory](#audit-6--linux-and-macos-series) | Linux ITA fell from 5,833 to 1,781 MiB. Both fresh macOS builds passed the structural check against the supplied Linux series. |
| [F5 · Language and repetition](ALIGNMENT-CHECKS.md) | The Treaty pair is identified by sibling heading titles. Eleven unequal groups pair a populated provision with a repealed copy. Maniapoto 10(g) has two Māori and three English paragraphs. |
| [F6 · Numbering](REVIEW-CLAUDE-15e0550.md) | The apparent 42-row gap is a net change. The source join flags 45 live groups with no counterpart, two splits adding two rows and one all-repealed row moving into unlabelled. |

### Claude archives

The existing [6a4e16a](REVIEW-CLAUDE-6a4e16a.md) and [280cdca](REVIEW-CLAUDE-280cdca.md) reviews passed the queue replay again. Four further reviews record full commit and tree hashes. Each archive's files were hashed before execution. The last three have identical tools trees and share a pilot run. Every archive ran its own tests.

| Revision | Tests | Evidence |
|---|---:|---|
| [35e8ac5](REVIEW-CLAUDE-35e8ac5.md) | 73 | Eight pilot title matches. Both ambiguity probes stay unnamed. The full-manifest screen finds 49 matching holders, four absent and zero mismatches. |
| [15e0550](REVIEW-CLAUDE-15e0550.md) | 74 | The earlier 412 live rows split into 148 / 74 / 44 / 95 / 44 / 7. At 3a6ed75 there are 1,091 groups, 185 live. |
| [42db77e](REVIEW-CLAUDE-42db77e.md) | 75 | Dropping numbering scope breaks M35, M37, M39, M41, M43 and M45 in both suites. |
| [3a6ed75](REVIEW-CLAUDE-3a6ed75.md) | 75 | All 50 Astra probes pass across 72 injections. The pilot has seven amendment faults and one undetermined link. |

The following checks use local Git archives and temporary directories. For a checkout without Git data, use the extracted trees and matching `.tree` files described [below](#claude-archive-reviews) with `--archives DIRECTORY`. Round 6 needs c88297e and the four revisions above. The optional `--index FILE` must match the 3a6ed75 digest. Queue and timeline retain their separate 79fb26a control.

```sh
C=<corpus>
P=<pilot>/xml
python3 -B -m unittest discover -s tests -p 'test_astra_*.py'
python3 -B tools/verify/round6.py "$C" "$P" --check
python3 -B tools/verify/amendments.py "$C" --check
python3 -B tools/verify/timeline.py "$C" --pilot-xml "$P" --check
python3 -B tools/verify/repealed.py "$C" --check
python3 -B tools/verify/alignment.py "$C" --check
python3 -B tools/verify/scale.py "$C" --pilot-xml "$P" --check
```

### Later offline snapshots

I verified the following additional archive trees, ran their Python suites and dependency-free Lake builds, and regenerated the pilot. All three builds passed. Normalized pilot JSON and generated Lean matched 3a6ed75 by SHA-256. The 82bed04 archive reports 8,889 normalized files and one unread href refusal. This later corpus count comes from its saved refusal report. The index and whole-corpus comparison above remain pinned to 3a6ed75.

| Revision | Verified tree | Python tests passed |
|---|---|---:|
| 5ea1779 | `e60ac3fe6f65a92ee4322ece358cf7e358876566` | 75 |
| 1b280c2 | `b159620198730e38ba0cab249e982a10231e7508` | 75 |
| 82bed04 | `a922dc38eaf57056a0bd47efd0403f71d5e7e0d0` | 163 |

# Astra Brief 5 · Offline verification

Structural checks only. This is not legal advice.

## E0 · Reused labels and starred forms

SR 1999/238 #137 and SR 1989/295 #105 both treat the form marker `*1` as a number. Both are tool errors. Two of the 34 host external label matches are ambiguous. The [evidence table](EVIDENCE.md) now flags a repeated container even when only one child matches. One nonhost reference to the same schedule also receives the annotation. Reference counts are unchanged.

Use the corpus and pilot paths below. For archive replay see D2.

```sh
C=<corpus>
P=<pilot>/xml
python3 -B tools/verify/baseline.py "$C"
python3 -B tools/verify/evidence.py "$C" --check
python3 -B tools/verify/review.py "$C" "$P" --revision fcf050a --check
python3 -B -m unittest discover -s tests -p 'test_astra_*.py'
```

## E1 · Fail-closed vocabulary

The independent Expat scan predicts **8,889 accepted and 1 refused** for c88297e and fcf050a. SR 2016/225 has an unread href on `quote.in` DLM6955623. At 53123f5 the new vocabulary gate runs first. All **7,609 refusals** and 1,281 remaining files agree with the archived run. The SR is among the vocabulary refusals. Counting it twice would overstate the total.

The verifier imports only parser tables from a checked archive. It compares every filename, nearest ID, reason and sorted list of names, including multiplicity. The JSON gives a digest of that comparison. The pilot delta matches all 54 elements, 51 attributes and 280 pairs in markup.json. The read inventory includes generic ID registration and label containers. Explicit exclusions include legacy Arbortext metadata and layout. An excluded element with href, id, label or a direct label child refuses. An unknown element with an href also refuses. Coverage concerns names and structural fields only. An ignored metadata link may still carry information outside this model.

```sh
for rev in c88297e fcf050a 53123f5
do
    python3 -B tools/verify/failclosed.py "$rev" "$C" --pilot-xml "$P" --check
done
```

Append `--archives "$T"` to use the D2 layout with each required revision.

### Addendum · Strict and legacy lists

The [1edf99b](../../results/astra/failclosed-1edf99b.json) and [79fb26a](../../results/astra/failclosed-79fb26a.json) archives agree on all 8,890 files. The strict name gate admits 1,281 and refuses 7,609 for unseen markup in 384 signatures covering 52 element and 44 attribute names. Scanning the same inputs with the name gate off gives 8,889 predicted acceptances. The only masked refusal is the unread `quote.in` href on DLM6955623 in SR 2016/225. The test compares the complete strict list to the archive and the complete legacy list to the pinned exception, without running Claude’s corpus ingest.

Below the root, unseen markup covers 242,892 IDs and **115,112** nonempty citation hrefs (41,338 intref, 60,809 extref, 12,965 leg-title). Three further intrefs lack a nonempty href. The JSON also counts history, term and page references. The union counts a site once. The 96 per-name rows include root names and overlap when ancestors share a site. Attribute keys start with `@`.

All 51,609 Arbortext links in 2,025 files have a resource pair. The target digest binds filename, source link ID, kind and target ID in occurrence order. Neither revision extends the vocabulary. When a pinned extension admits files, supply the existing Claude output with `--normalized DIRECTORY`. The check requires their full ID and reference multisets and a separate reference for each Arbortext kind and target, including repeated targets. Files still refused are counted separately. No production admission has yet exercised that comparison.

```sh
python3 -B tools/verify/failclosed.py 1edf99b "$C" --pilot-xml "$P" --check
python3 -B tools/verify/failclosed.py 79fb26a "$C" --pilot-xml "$P" --check
```

## Claude archive reviews

The [fcf050a review](REVIEW-CLAUDE-fcf050a.md) now includes E0. Five further reviews cover [1177a5c](REVIEW-CLAUDE-1177a5c.md), [82b56a1](REVIEW-CLAUDE-82b56a1.md), [53123f5](REVIEW-CLAUDE-53123f5.md), [faede67](REVIEW-CLAUDE-faede67.md) and [1edf99b](REVIEW-CLAUDE-1edf99b.md). Each records the original commit and verified tree. All five emitted identical pilot Lean. Public Bodies Leases Act Schedule 1 clause 17 changes from a live duplicate to alternatives at faede67.

```sh
T=$(mktemp -d /tmp/astra-five.XXXXXXXX)
for rev in bb6f038 c88297e fcf050a 1177a5c 82b56a1 53123f5 faede67 1edf99b 3a6ed75
do
    mkdir "$T/$rev"
    git archive "$rev" | tar -xf - -C "$T/$rev"
    git show -s --format=%T "$rev" > "$T/$rev.tree"
done
python3 -B tools/verify/round5.py "$C" "$P" --archives "$T" --check
```

### Queue archive replay

The addendum covers the ten pinned trees from 1edf99b through 79fb26a. The earlier unindexed review of 1edf99b remains reproducible separately. The new comparison uses the indexed pilot and the same plain Lean generation as the memory verifier.

| Commit | What was checked | Tests passed | Main probes | Numbering |
|---|---|---:|---:|---:|
| [1edf99b](REVIEW-CLAUDE-1edf99b.md) | Indexed pilot and mutation replay | 63 | 30/34 | 16/16 |
| [4e3f1b3](REVIEW-CLAUDE-4e3f1b3.md) | Note marks and empty labels | 65 | 30/34 | 16/16 |
| [9e566ed](REVIEW-CLAUDE-9e566ed.md) | Consolidated insertions | 66 | 30/34 | 16/16 |
| [fdaadd5](REVIEW-CLAUDE-fdaadd5.md) | Split Lean check modules | 67 | 30/34 | 16/16 |
| [3a17c73](REVIEW-CLAUDE-3a17c73.md) | Pilot benchmark evidence | 67 | 30/34 | 16/16 |
| [6a4e16a](REVIEW-CLAUDE-6a4e16a.md) | Clashes and unverified site counts | 70 | 33/34 | 16/16 |
| [280cdca](REVIEW-CLAUDE-280cdca.md) | Shared-ID correction | 70 | 33/34 | 16/16 |
| [6ad420b](REVIEW-CLAUDE-6ad420b.md) | Counts by citing site | 70 | 33/34 | 16/16 |
| [9f4b9ff](REVIEW-CLAUDE-9f4b9ff.md) | Seven unloaded citation sites | 70 | 33/34 | 16/16 |
| [79fb26a](REVIEW-CLAUDE-79fb26a.md) | Lower-level duplicate controls | 71 | 33/34 | 16/16 |

The verifier hashes every extracted Git tree before running its tests. It shares the pilot normalization and index after checking reader sources. Identical tools trees share reports and generated output. The generator-only change reuses the previous mutation results after checking report sources. The four mutation runs are 1edf99b, 4e3f1b3, 6a4e16a and 6ad420b. A probe counts once even when it injects several changes. The 412-group comparison follows the previous live groups into the new classifications, using source positions. It does not search for new groups elsewhere.

M20, M21 and M33 changed from misses to detections at 6a4e16a. M13 remains a miss on a note with no annual identifier. Membership in all eight indexed pilot lists is stable. The 74 unparsed external citations include seven inactive occurrences pointing at five distinct targets.

```sh
python3 -B tools/verify/queue.py "$C" "$P" --check
python3 -B -m unittest discover -s tests -p 'test_astra_queue.py'
```

The default uses local Git archives only. For pre-extracted archives supply `--archives DIRECTORY` in the layout above with the ten listed revisions. The optional `--index FILE` uses the same verified index as the timeline check.

## E2 · Per-Act Lean memory

| Revision | ITA MiB | RMA MiB | Successful | ITA declarations | Internal / external |
|---|---:|---:|---:|---:|---:|
| [bb6f038](../../results/astra/memory-bb6f038.json) | 3,040 | 1,804 | 25/25 | 136 | 10,786 / 125 |
| [c88297e](../../results/astra/memory-c88297e.json) | 3,169 | 1,892 | 25/25 | 136 | 10,786 / 125 |
| [1edf99b](../../results/astra/memory-1edf99b.json) | 3,723 | 2,169 | 25/25 | 136 | 10,786 / 168 |

These are macOS arm64 measurements. Linux figures belong to a separate series. All modules run serially with Lean 4.23.0, including data dependencies. On this machine `/usr/bin/time -l` cannot query kern.clockrate. A child inside the timed command measures the Lean process directly with wait4. The JSON stores its exit status and peak bytes. Linux uses `time -v` and converts KiB to bytes. Measurements vary between runs.

The 6 GiB guard uses Lean’s 6,144 MiB allocation option and a measured RSS check. A peak over 4 GiB is reported before the split. Multiple imported ITA check modules activate enforcement automatically. Pass `--split-done` after a declaration to require the split too. No split exists at these revisions. Synthetic tests check that moving declarations among modules preserves the sorted digest and changing a claim breaks it. The measured builds compare every ITA declaration and reference count against unsplit c88297e or, after the Act citation change, 1177a5c. These three builds predate the split.

```sh
for rev in bb6f038 c88297e 1edf99b
do
    python3 -B tools/verify/memory.py "$rev" "$P" --archives "$T" --check
done
```

### Addendum · Split enforced at 79fb26a

[All 25 Acts](../../results/astra/memory-79fb26a.json) passed under the 4 GiB limit on macOS arm64. The ITA peak fell from 3,723 to **1,381 MiB** and the RMA peak from 2,169 to **1,207 MiB** on this machine. ITA has four parts and one importing module. RMA has two parts and one importer. The highest pilot peak was 1,499 MiB. The measurements use the same macOS wait4 fallback described above.

The new verifier follows imports and rejects unreachable parts. All 597 pilot check declarations, including proof bodies, match the unsplit 1edf99b control. The 25 data modules match byte for byte back to c88297e. There are 29,645 IntRef rows, 2,085 ExtRef rows, 386 theorems and 336 uses of `decide +kernel`. Every one of the 384 earlier theorem statements remains. The two additions are `lms1520773_e1_agrees` and `lms170674_e1_agrees`. ITA alone retains all 136 data and check declarations and 10,786 internal and 168 external rows.

### AUDIT-6 · Linux and macOS series

| ITA build | macOS MiB | Linux MiB | Linux bytes | Linux outcome |
|---|---:|---:|---:|---|
| [Unsplit 1edf99b](../../results/astra/memory-1edf99b-linux.json) | 3,723 | 5,833 | 6,116,368,384 | Above 4 GiB, below the 6 GiB guard |
| [Split 79fb26a](../../results/astra/memory-79fb26a-linux.json) | 1,381 | 1,781 | 1,867,550,720 | Five ITA check modules, all 25 Acts under 4 GiB |

Linux measurements come from AUDIT-6 using `/usr/bin/time -v`. The unsplit Linux peak varies by about 6% across runs. The extracts record only the supplied measurements. They use the same pinned module lists and declaration digests as structural controls from the corresponding macOS builds. No per-module Linux byte values were inferred.

The original filenames hold macOS runs. Linux writes to the separate `-linux.json` files. Use `--check` for read-only verification and optionally `--reference FILE` to choose a series. Across platforms it compares module membership, ITA equivalence, declarations and SHA-256 digests. A fresh build always has to pass its own guard. On the same platform it also checks the 4 GiB outcome.

```sh
python3 -B tools/verify/memory.py 1edf99b "$P" --check --reference results/astra/memory-1edf99b-linux.json
python3 -B tools/verify/memory.py 79fb26a "$P" --unsplit 1edf99b --split-done --check --reference results/astra/memory-79fb26a-linux.json
python3 -B -m unittest discover -s tests -p 'test_astra_memory.py'
```

## E3 · Amendment chains

[ASTRA9 date filter and results](CHAINS.md#astra9--dates-with-additional-text) · 46 tagged dates with text beyond the 458 close-of-day forms. All 46 now retain a day and the text. Recovering 41 days cuts undated notes from 254 to 213.

The [history census](../../results/astra/amend.json) covers 186,767 notes, 185,598 names and 176,618 amending-provision links including 228 outside history. The [method and 20 source checks](CHAINS.md) explain the distinct denominators. The 3,375 previously unmatched notes contain 3,386 names. The earlier rule recovers 1,577 by number and 19 by href, leaving 1,243 misses, 303 local or private, 241 title-only and three conflicts.

All **43,324** href and annual-identifier pairs agree at 3a6ed75, with zero unique to Claude and zero unique to Astra. Of these, 31 lack a unanimous work in the separate owner comparison. SL support arrived at 35e8ac5. Among 11,210 SL link occurrences, 11,182 match the holder, seven disagree and 21 have no holder. The [review table](../../results/astra/amend-defects-001.json) continues on [page 2](../../results/astra/amend-defects-002.json). It includes 1,243 missing annual works, 1,265 missing subdivisions, 123 work conflicts, 22 label conflicts, 12 ambiguous provisions and 1,254 changes of date direction in 934 chains. There were no remaining outright top-level provision misses after separating scheduled rules and external documents. The direction changes describe source order. A generic address such as “Heading” can still group distinct amendments. For an example checked in full, section 66A of 1908/105 lists April 1986, September 2017, then March 2017 (DLM170345, DLM7436001, DLM7436019).

```sh
python3 -B tools/verify/amendments.py "$C" --archives "$T" --check
```

The comparison rebuilds the 3a6ed75 index in temporary storage. A cached gzip index can be passed with `--index` and must match the pinned history digest. Add `--ledger /tmp/astra-history.jsonl` for all work decisions.

### Addendum · History dates and deletion consistency

[Timeline and keyed tables](../../results/astra/timeline.json) · [Method, lookup and twenty source checks](CHAINS.md#addendum--dates-and-deletion-evidence)

All 30,371 indexed pilot links rejoin to Astra rows. The seven faults and one undetermined link overlap the independent provision audit in six faults plus the undetermined ITA link. The additional fault belongs to a subpart. Across the corpus, 331 bindings predate assent, 12 predate signature and 117 predate an extracted commencement date. These sets overlap. There are 71 unmarked deletion subjects and six differing direct statuses. The reverse screen leaves 2,882 marked elements without an exact note match, including 1,663 with a deletion note at another or unresolved address. The 934 mixed chains and 1,254 turns agree with E3.

```sh
python3 -B tools/verify/timeline.py "$C" --pilot-xml "$P" --check
python3 -B -m unittest discover -s tests -p 'test_astra_timeline.py'
```

An optional `--index FILE` reuses a verified 79fb26a gzip index. Without it, the tool builds the index from the archive in temporary storage.

## E4 · Te reo Māori and English structure

ASTRA9 found **two fewer pairs with different labels**, from nine to seven among 115 tagged comparisons. [The two schedules and the separate 12-group review](ALIGNMENT-CHECKS.md) explain the distinction.

The [ordered comparisons](../../results/astra/alignment.json) cover 3,425 explicit tags across 38 instruments, with 115 paired passages. The [tagged replay](../../results/astra/parity.json) retains six numbering differences in three instruments, five paragraph differences in five, 35 heading differences in 17, and eight empty-element differences in five. The Public Audit Act and Te Awa Tupua remain undetermined.

The separate untagged screen found **17 candidate pairs**. Seven Mokomoko provisions and Rua Kēnana section 8 reproduce the eight C4 pairs. The latter has a tagged descendant. All eight match Claude groups by exact positions. Seven additional preambles and two convention passages have paired headings or a prose signal. In the Waikato Raupatu preamble (1995/58), both sides run A–X. The Māori side has three extra dash items under the last group, 33 paragraphs to 30 and nine crossheads to seven. The other six preambles share counts and label order.

In **Treaty of Waitangi Act 1975 Schedule 1**, English begins at DLM4356009 and Māori at DLM4356013. The heading titles establish the pair, with no language attribute on either heading. The three articles align in order, First to Third and Tuatahi to Tuatoru, with a paragraph each. The opening has three paragraphs in Māori and one in English. The Ngāi Tahu Act 1998 Schedule 1 also pairs those headings. Closing matter and signatures are outside the article comparison.

For each passage the JSON lists counts and ordered triples of depth, element and normalized label. This raw ordering retains definition order and marker labels. C3 separately compares definition shapes without alphabetical order. Claude’s 213 repeated-label groups at fcf050a are checked member by member. In 201 the members agree on both counts and ordering. [Three differ on count alone and nine differ on both](ALIGNMENT-CHECKS.md). For 13 groups neither a Māori tag nor the prose screen supplies language evidence. Matching structure alone cannot identify the languages. No translation assessment is made.

```sh
python3 -B tools/verify/alignment.py "$C" --archives "$T" --check
```

## E5 · Inactive targets

[All counts and occurrence pages](../../results/astra/repealed.json) · [Method and 20 source checks](REPEALED.md)

| Host kind | Repealed | Revoked | Expired | Spent | Outside repealed | Outside revoked |
|---|---:|---:|---:|---:|---:|---:|
| intref | 1,501 | 207 | 69 | 2 | 0 | 0 |
| extref | 5,156 | 1,189 | 31 | 3 | 1,717 | 233 |

On the original 1,706 citations to repealed works, the wider heading check reduces **1,166 undetermined to 832**. Savings or transitional context rises from 540 to 777. An additional 47 have an applicability cue and 50 a repeal or historical cue. The 11 references restored under insertwords account for the entire difference from 1,717. All 11 remain undetermined, giving 843 overall. Headings are context evidence only.

```sh
python3 -B tools/verify/repealed.py "$C" --check
```

## E6 · Ambiguous Schedule and Part labels

The [container inventory](../../results/astra/reuse-containers-001.json) has **31 reused labels in 26 works**, comprising 18 Schedules and 13 Parts. Of 64 candidates, 29 are live, 23 repealed and 12 revoked. The [reference rows](../../results/astra/reuse-references-001.json) join to that inventory by group. Each candidate includes its ID, position, heading, own and inherited status and direct history. An empty history list means no direct note was found. [Counts](../../results/astra/reuse.json) cover 8,890 works.

The test groups nonempty labels by kind and actual enclosing Schedule or Part instance. It includes labelled headings and amendment groups, excludes embedded copies and requires at least one inactive member. A citation can mention more than one group. The screen reads explicit labels, list and range endpoints, adjacent unit words and schedule qualifiers. It cannot infer unstated numbers or an unidentified external owner.

There are 170 comparisons at 169 reference sites. Of these, 167 comparisons retain ID evidence. Only their label interpretation is ambiguous. **Three external sites rely on labels alone**, all with absent href DLM314307. One is a nonhost note in 2006/55, extref 535. The other two are 2010/121 extrefs 7 and 14. No internal site relies on labels alone in these groups.

| Summary Proceedings Act 1957 Schedule 1 | Status and history |
|---|---|
| LMS135258 | Indictable offences. Note LMS136063 records repeal on 1 July 2013 under 2011/94 s 7(2). |
| LMS136062 | Transitional, savings, and related provisions. Note LMS136075 records insertion on 14 November 2018 under 2018/50 s 89. |

Only the second Schedule contains the visible Part 1, LMS136061. The 2010 source predates that Schedule. The repealed original is a plausible target. The current snapshot cannot identify its former Part with certainty. No href is changed.

```sh
python3 -B tools/verify/reuse.py "$C" --check
python3 -B -m unittest discover -s tests -p 'test_astra_*.py'
```

The older scale command below checks the Brief 4 report family. Brief 5 verifiers have separate replay commands above.

# Astra Brief 4 · Independent checks of the in-force XML snapshot

Structural checks only, never legal advice.

**73 host intrefs and 34 host extrefs have absent IDs in identifiable loaded works.** All 34 external citations have one label match each. A shared number cannot establish intended identity or continuity of substance.

[Claude c88297e and fcf050a](REVIEW-CLAUDE-fcf050a.md) · [107 defect rows and bilingual excerpts](EVIDENCE.md) · [Cross-review of Claude bb6f038](REVIEW-CLAUDE-bb6f038.md) · [Methods](FULL.md) · [Pipeline requests](REQUESTS.md) · [Results](../../results/astra/)

## Reproduce the checks

Run offline in the Astra checkout. The scale check rebuilds in temporary storage, validates against source and compares the complete set of corpus reports byte for byte, including scale.json. Run without `--check` to refresh and print elapsed seconds and peak RSS in bytes. The driver enforces the 4 GB limit on each run. Volatile measurements stay out of the saved JSON. Revision-specific reviews run separately.

```sh
C=<corpus>
P=<pilot>/xml
R=results/astra
python3 -B tools/verify/scale.py "$C" --pilot-xml "$P" --check
python3 -B tools/verify/evidence.py "$C" --check
python3 -B tools/verify/review.py "$C" "$P" --check
python3 -B tools/verify/review.py "$C" "$P" --revision fcf050a --check
python3 -B -m unittest discover -s tests -p 'test_astra_*.py'
```

All 71 Astra tests passed with the local pilot. All 8,890 downloaded versions matched the manifest digests and parsed, comprising 2,992 public Acts and 5,898 PCO instruments. The manifest lists 35,913 works. Electoral Amendment Regulations 2001 had XML unavailable after HTTP 404. The lexical recount found zero mismatches.

## D1 · Consolidated insertions

Astra used to discard every `insertwords` subtree. The marker can wrap current consolidated text. References, targets and labels now inherit the surrounding context, including any enclosing amend, amend.in, quote, quote.in or schedule.amendments. The separate deletion and end-matter filters still apply. All four requested AUDIT-4 counts reproduce.

| Corpus measure | Before at 9a9b678 | After | Change |
|---|---:|---:|---:|
| Host intref | 199,557 | 207,710 | +8,153 |
| Host intref truly_absent | 71 | 73 | +2 |
| Host intref found only in another work | 108 | 110 | +2 |
| Host extref | 155,776 | 162,444 | +6,668 |
| Host extref absent_from_corpus | 9,631 | 9,694 | +63 |
| Of those, identifiable loaded owner | 34 | 34 | 0 |
| Deleted citing site, intref / extref | 737 / 63 | 780 / 74 | +43 / +11 |
| C3 comparison pairs / numbered candidates | 115 / 3 | 115 / 3 | 0 / 0 |
| C4 live within-language groups | 3 | 3 | 0 |

The two additions are SR 1980/215, intrefs 1 and 2, `DLM71432` and `DLM71610`. Both cite schedules. The missing external IDs still total 50,213 occurrences across all scopes. The 63 newly included host occurrences comprise 39 with no established owner, 13 URLs and 11 outside repealed works. Of the 34 loaded-owner occurrences, one has a linked root and 33 rely on the title. See the [complete rows](../../results/astra/absent-001.json).

The local pilot has **9,204** insertwords, 13 inside the five containers and 9,191 outside. A literal start-tag count and an XML traversal agree. The brief gives 9,217 total and 9,204 outside. The discrepancy concerns marker counts, separate from the reference counts. The corpus has 76,257 such markers including 408 inside those containers. All 943 pilot struckoutwords are empty. Of 7,725 across the corpus, two contain another empty marker (1947/63) and one contains text (SR 1999/238, an extref to `DLM294857`). Struck text stays excluded. C4 uses the corrected walk. C3 has a separate traversal whose ignore set already admits insertions. Both reports regenerate unchanged.

```sh
jq '.word_markers,.pilot_word_markers,.checks.recount.mismatches' "$R/scale.json"
jq '.totals,.results,.absent_from_corpus,.direction_mismatches' "$R/dangling-baseline.json"
jq '.rows[]|select(.file|contains("_1980_215_"))' "$R/absent-001.json"
git show 9a9b678:results/astra/dangling-baseline.json | jq '.totals,.results,.absent_from_corpus'
```

## D2 · Replay from extracted trees

The `trees` map in each `review-claude-*.json` associates original full commit IDs with their Git tree SHA-1 values. With a replayed history, supply an archive directory containing one pristine subdirectory per seven-character **original** ID and a neighbouring `<id>.tree` file containing its full tree SHA. For example, use `bb6f038/` and `bb6f038.tree`. Keep the original names even if the replayed commit has a different ID. The verifier checks the declaration and hashes the copied files, directories, executable bits and symbolic links against its pinned values before any build. It runs only in temporary copies. No Git objects are needed in this mode.

The following creates the layout when the original objects are available. An auditor with supplied trees can skip preparation and run just the last two commands with `T` pointing to that directory.

```sh
T=$(mktemp -d /tmp/astra-review.XXXXXXXX)
for rev in 58412a1 5f12e50 cce47e2 286bae0 bb6f038 c88297e fcf050a
do
    mkdir "$T/$rev"
    git archive "$rev" | tar -xf - -C "$T/$rev"
    git show -s --format=%T "$rev" > "$T/$rev.tree"
done
python3 -B tools/verify/review.py "$C" "$P" --archives "$T" --check
python3 -B tools/verify/review.py "$C" "$P" --revision fcf050a --archives "$T" --check
```

Both replay modes require the local Lean 4.23.0 toolchain and Python. The JSON and generated tables are checked byte for byte. The introductory prose records manual assessments.

## D3 · Claude’s duplicate numbering changes

The [new review](REVIEW-CLAUDE-fcf050a.md) and [JSON](../../results/astra/review-claude-fcf050a.json) cover c88297e and fcf050a. Only the pilot write-up changed between the two. Both met 28 of the original 34 expectations and passed all 16 additional probes and controls. M6, M12, M13, M20, M21 and M33 remain open. The revision command above includes both complete mutation runs. Both snapshots passed 52 Python tests and their default Lake builds. The two full commit and tree IDs are in [Pinned input trees](REVIEW-CLAUDE-fcf050a.md#pinned-input-trees).

| Duplicate groups | All | Live | Reused | All repealed | Parallel text |
|---|---:|---:|---:|---:|---:|
| Pilot | 72 | 0 | 61 | 11 | 0 |
| Corpus | 1,134 | 412 | 459 | 50 | 213 |

Of the 412 live rows, 373 involve smaller units and 34 lack direct provision labels. The rest are the Building Code’s generic Clause label, one bracketed alternative and the three exact C4 groups. The [six categories](REVIEW-CLAUDE-fcf050a.md#classification-of-live-rows) use XML ancestry and an explicit marker rule. This gives 148 marker rows against Claude’s rough count of 155. Of [20 hand checks](REVIEW-CLAUDE-fcf050a.md#twenty-xml-checks), six are true structural duplicates, twelve are tool errors and two are undetermined. The sample was chosen for coverage. Neither the item 7 run nor an ITA split was present at the pinned tip.

## D4 · Pilot reference definitions

The [25-Act replay](REVIEW-CLAUDE-fcf050a.md#per-act-counts) now gives all host sites and live citing sites separately. Front matter is a subset of Claude’s host count. Astra excludes it. The last two columns show how much the old difference fell, first for all sites and then for live citing sites. These are source definitions, independent of target status.

| Metric | Claude all / live | Front all / live | Astra all / live | Insertions restored, all | Restored, live |
|---|---:|---:|---:|---:|---:|
| intref | 29,645 / 29,598 | 0 / 0 | 29,645 / 29,598 | 1,679 | 1,679 |
| extref | 6,642 / 6,595 | 2 / 2 | 6,640 / 6,593 | 553 | 543 |
| leg-title | 2,914 / 2,912 | 0 / 0 | 2,914 / 2,912 | 392 | 391 |
| Repealed target | 276 / 261 | 0 / 0 | 276 / 261 | 7 | 7 |
| Unverified | 5,190 / 5,148 | 0 / 0 | 5,190 / 5,148 | 402 | 395 |

The insertion and deletion filters overlap at ten external references and one leg-title under repealed DLM7298609 in the Legislation Act 2019. Seven of the ten are unverified. The live-only totals retain those exclusions.

## D5 · Defect rows and bilingual evidence

[All 107 occurrences](EVIDENCE.md) give the source file, one-based ordinal, href, cited label, all label-matched IDs and inherited deletion. The [parallel passages](EVIDENCE.md#numbered-parallel-passages) cover both Hineuru offsets, Whakatōhea (7) and (11), and the alternating list in the Taranaki Maunga legislation. Each window gives three lines per language, with element positions.

### Label evidence

The [complete absence rows](../../results/astra/absent-001.json) now include the cited text, label, candidate IDs, numbering scope and inherited deletion status. All 34 host extrefs had exactly one candidate, giving 11 distinct IDs. None carries a deletion marker. In the Maori Purposes Act 1981, section 10 cites section 14(2) of the 1926 Act. The missing href is `DLM202952`. The current section 14 is `DLM5389702`. Two references to Part 1 of Schedule 1 of the Summary Proceedings Act have a single matching Part, but the owner contains two schedules numbered 1, one repealed. Both matches are ambiguous.

| Loaded owner and cited label | Occurrences | Matched ID | Deleted |
|---|---:|---|---|
| Maori Land Amendment and Maori Land Claims Adjustment Act 1926 s 14 | 1 | DLM5389702 | No |
| Reserves and Other Lands Disposal Act 1979 s 3 | 1 | DLM2965958 | No |
| Mutual Assistance in Criminal Matters Act 1992 s 59 | 2 | LMS1524247 | No |
| Same Act s 60 | 1 | LMS1524249 | No |
| Same Act s 61 | 1 | LMS1524251 | No |
| Same Act s 62 | 1 | LMS1524253 | No |
| Building (Forms) Regulations 2004 form 13 | 1 | DLM1904117 | No |
| Summary Proceedings Act 1957 Sch 1 Part 1 | 2 | LMS136061 · **label-reuse match** | Live Part, possible repealed Schedule LMS135258 |
| Fisheries Act 1996 Sch 1 Part 1 | 20 | DLM3209636 | No |
| Fisheries Act 1996 Sch 1 Part 3 | 3 | DLM3209655 | No |
| Local Government Act 2002 Sch 3 cl 7 | 1 | DLM4926398 | No |

| Host intref hint | Before | After |
|---|---:|---:|
| One matching ID | 55 | 57 |
| Multiple candidates | 7 | 7 |
| Probable, different numbering scope | 2 | 2 |
| Matching label without ID | 3 | 3 |
| No matching structural label | 4 | 4 |

The two probable cases in the Reserves and other Lands Disposal Act 1932–33 cite agreement clauses 2 and 4. The matching body sections are `DLM213820` and `DLM213824`. No automatic substitution follows. All nonhost absences also carry a hint, including undetermined cases.

```sh
jq '[.rows[]|select(.scope=="host" and .kind=="intref")|.renumbering_hint.status]|group_by(.)|map([.[0],length])' "$R/absent-001.json"
jq '[.rows[]|select(.scope=="host" and .kind=="extref")]|length,all(.[];(.label_hint.matches|length)==1),(group_by(.label_hint.matches[0].id)|length,(.[]|[length,.[0].owner,.[0].label_hint]))' "$R/absent-001.json"
jq '.rows[]|select(.renumbering_hint.status=="probable")' "$R/absent-001.json"
```

### Hand-check sample

The [30-row sample](../../results/astra/extref-sample.json) has ten loaded-owner occurrences, ten without an established owner and ten outside the corpus. Each row includes the relative file, one-based extref ordinal, href and three lines of source context. These are bounded windows around the exact start tag in often minified XML. The sample cycles through loaded owners, source files or outside statuses within its respective strata. The URL category is excluded. For example, the no-owner stratum includes a citation to section 116 with “of the Land Transfer Act 1952” outside the citation element. This illustrates the limit of the title rule. The earlier [50-row dangling sample](../../results/astra/absent-sample.json) remains available.

```sh
jq '.rows| (group_by(.stratum)|map([.[0].stratum,length])),all(.[];(.excerpt|length)==3)' "$R/extref-sample.json"
jq -r '.rows[]|.file,"extref #\(.ordinal)  \(.href)",.excerpt[],""' "$R/extref-sample.json"
jq '.rows|length' "$R/absent-sample.json"
```

<details>
<summary>All 30 source windows and hand checks</summary>

I checked the enclosing citations as well as the windows below. The first ten point to loaded works, the next ten have no owner under the citation rule, and the last ten are outside the downloaded set. “Absent” here means no matching manifest title. A legal conclusion or a replacement href remains undetermined.

**Loaded owner**

| Row | File | Ordinal | Href | Three source lines | Hand check |
|---:|---|---:|---|---|---|
| 1 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2005_349_en_2005-12-23.xml` | 3 | `DLM401197` | <code>management areas described by reference to the same number in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM401197" id="DLM705778"&gt;<br>Part 1&lt;/extref&gt; of Schedule 1 of the Fisheries Act 1996&lt;/citation&gt;.&lt;/text&gt;&lt;/para&gt;&lt;/subprov</code> | Fisheries Act 1996, Sch 1 Part 1. Candidate DLM3209636. |
| 2 | `xml/act-public/act_public_2004_59_en_2023-06-15.xml` | 7 | `DLM274481` | <code>ttorney-General to obtain the issue of a search warrant under &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM274481" id="DLM678596"&gt;<br>section 59(1)&lt;/extref&gt; of the Mutual Assistance in Criminal Matters Act 1992&lt;/citation&gt;, a</code> | Mutual Assistance in Criminal Matters Act 1992, s 59(1). Candidate LMS1524247. |
| 3 | `xml/act-public/act_public_1981_112_en_1996-06-24.xml` | 5 | `DLM202952` | <code>r="no" denominator="no"/&gt;&lt;para xml:lang="en-NZ"&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;Section <br>&lt;extref href="DLM202952"&gt;<br>14(2)&lt;/extref&gt; of the &lt;leg-title href="DLM202921"&gt;Maori Land Amendment and Maori Land Clai</code> | The cited root DLM202921 names the 1926 Act. Section 14 is DLM5389702. |
| 4 | `xml/act-public/act_public_2005_31_en_2007-09-03.xml` | 1 | `DLM297345` | <code> denominator="yes"&gt;2&lt;/label&gt;&lt;para xml:lang="en-NZ"&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;Form <br>&lt;extref href="DLM297345"&gt;<br>13&lt;/extref&gt; in the Schedule of the &lt;atidlm:link atidlm:key="293064" atidlm:branchLabel="_N</code> | The title follows the link in the citation. Form 13 is DLM1904117. |
| 5 | `xml/act-public/act_public_2010_121_en_2010-11-01.xml` | 7 | `DLM314307` | <code>241(c), or 247(c) (as the case may be) was not referred to in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM314307"&gt;<br>Part 1 of Schedule 1&lt;/extref&gt; of the Summary Proceedings Act 1957&lt;/citation&gt;.&lt;/text&gt;&lt;/para</code> | **Label-reuse match** · Part LMS136061 in live transitional Schedule LMS136062. Possibly repealed original LMS135258. |
| 6 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2003_275_en_2003-10-03.xml` | 4 | `DLM174281` | <code>the Tauranga District Council meets the criteria specified in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM174281"&gt;<br>clause 7&lt;/extref&gt; of Schedule 3 of the Local Government Act 2002&lt;/citation&gt;.&lt;/text&gt;&lt;/para</code> | Local Government Act 2002, Sch 3 cl 7. Candidate DLM4926398. |
| 7 | `xml/act-public/act_public_1982_133_en_1999-04-29.xml` | 3 | `DLM35015` | <code>ubprov&gt;&lt;subprov&gt;&lt;label denominator="yes"&gt;2&lt;/label&gt;&lt;para&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM35015"&gt;<br>Section 3&lt;/extref&gt; of the Reserves and Other Lands Disposal Act 1979&lt;/citation&gt; shall appl</code> | Reserves and Other Lands Disposal Act 1979, s 3. Candidate DLM2965958. |
| 8 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2005_15_en_2026-07-10.xml` | 4 | `DLM401197` | <code>management areas described by reference to the same number in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM401197" id="DLM635148"&gt;<br>Part 1&lt;/extref&gt; of Schedule 1 of the Fisheries Act 1996&lt;/citation&gt;, except as provided in </code> | Another reference to Fisheries Act Sch 1 Part 1. Candidate DLM3209636. |
| 9 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_1993_92_en_2025-10-01.xml` | 15 | `DLM274481` | <code>uest from [&lt;emphasis style="italic"&gt;country&lt;/emphasis&gt;] under &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM274481" id="DLM2342252"&gt;<br>section 59(1)&lt;/extref&gt; of the Mutual Assistance in Criminal Matters Act 1992&lt;/citation&gt;, t</code> | Same s 59(1) as row 2 in a different file. Candidate LMS1524247. |
| 10 | `xml/act-public/act_public_2010_121_en_2010-11-01.xml` | 14 | `DLM314307` | <code>ion&gt; on the ground that that provision was not referred to in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM314307"&gt;<br>Part 1 of Schedule 1&lt;/extref&gt; of the Summary Proceedings Act 1957&lt;/citation&gt; at the date o</code> | **Label-reuse match** · LMS136061, possibly the original Schedule LMS135258 (repealed). |

**No owner established**

| Row | File | Ordinal | Href | Three source lines | Hand check |
|---:|---|---:|---|---|---|
| 11 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2010_456_en_2010-12-13.xml` | 3 | `DLM269031` | <code>es"&gt;a&lt;/label&gt;&lt;para&gt;&lt;text&gt;to register the agreements under the &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM269031"&gt;<br>Land Transfer Act 1952&lt;/extref&gt;&lt;/citation&gt;:&lt;/text&gt;&lt;/para&gt;&lt;/label-para&gt;&lt;label-para skeleton</code> | Land Transfer Act 1952 appears inside the extref. |
| 12 | `xml/act-public/act_public_2009_63_en_2009-12-07.xml` | 249 | `DLM250845` | <code>on="no"&gt;&lt;label auto.number="no" denominator="no"/&gt;&lt;para&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM250845"&gt;<br>Section DB 32(3)&lt;/extref&gt;&lt;/citation&gt;, other than the heading, is replaced by the followin</code> | Only a section number appears in the citation. |
| 13 | `xml/act-public/act_public_1997_2_en_2007-09-03.xml` | 1 | `DLM92133` | <code>&gt;&lt;/label&gt;&lt;para xml:lang="en-NZ"&gt;&lt;text&gt;This section inserted &lt;citation jurisdiction="nz"&gt;s <br>&lt;extref href="DLM92133"&gt;<br>51A(8)&lt;/extref&gt; of the principal Act&lt;/citation&gt;.&lt;/text&gt;&lt;/para&gt;&lt;/subprov&gt;&lt;/prov.body&gt;&lt;/prov</code> | “The principal Act” leaves the title undetermined. |
| 14 | `xml/act-public/act_public_2023_7_en_2023-04-04.xml` | 4 | `LMS440344` | <code>&gt;&lt;prov.body&gt;&lt;subprov&gt;&lt;label denominator="yes"/&gt;&lt;para&gt;&lt;text&gt;In &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="LMS440344" id="LMS828354"&gt;<br>section 22H(a)﻿(iii)&lt;/extref&gt;&lt;/citation&gt;, replace &lt;amend.in&gt;or 306&lt;/amend.in&gt; with &lt;amen</code> | Only the paragraph address appears inside the citation. |
| 15 | `xml/act-public/act_public_1949_35_en_2003-07-01.xml` | 8 | `DLM51481` | <code>emphasis style="bold"&gt;Board&lt;/emphasis&gt;) constituted under the &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM51481"&gt;<br>Hawke's Bay Crematorium Act 1944&lt;/extref&gt;&lt;/citation&gt;:&lt;/text&gt;&lt;/para&gt;&lt;para&gt;&lt;text&gt;And whereas</code> | The title of the 1944 Act appears inside the extref. |
| 16 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2016_272_en_2016-11-21.xml` | 28 | `DLM24206` | <code>&lt;prov.body&gt;&lt;subprov&gt;&lt;label denominator="yes"/&gt;&lt;para&gt;&lt;text&gt;The &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM24206"&gt;<br>Health (Infectious and Notifiable Diseases) Regulations 1966&lt;/extref&gt;&lt;/citation&gt; (SR 1966/</code> | The title of the 1966 regulations appears inside the extref. |
| 17 | `xml/act-public/act_public_1971_152_en_2014-07-28.xml` | 3 | `DLM271030` | <code>lied in the lease shall be effected in the manner provided by &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM271030"&gt;<br>section 116&lt;/extref&gt;&lt;/citation&gt; of the Land Transfer Act 1952 and in any such case all the</code> | Land Transfer Act 1952 follows the closing citation tag. |
| 18 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2014_398_en_2014-12-12.xml` | 2 | `DLM197793` | <code>o"&gt;&lt;label auto.number="no" denominator="yes"/&gt;&lt;para&gt;&lt;text&gt;The &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM197793"&gt;<br>Penal Institutions (Fenton Street (Rotorua) Police Jail) Notice 2003&lt;/extref&gt;&lt;/citation&gt; (</code> | The 2003 notice title appears inside the extref. |
| 19 | `xml/act-public/act_public_1988_4_en_2026-04-01.xml` | 25 | `DLM11588` | <code>abel denominator="yes"&gt;ii&lt;/label&gt;&lt;para xml:lang="en-NZ"&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM11588" id="DLM1085308"&gt;<br>sections 9&lt;/extref&gt; and &lt;extref href="DLM11589" id="DLM1085309"&gt;10&lt;/extref&gt; of the Wills A</code> | The Wills Act 1837 follows two links. No unique owner under this rule. |
| 20 | `xml/act-public/act_public_1958_37_en_2007-11-01.xml` | 5 | `DLM267369` | <code>&lt;text&gt;&lt;emphasis style="italic"&gt;Amendments incorporated in the &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM267369"&gt;<br>Act(s)&lt;/extref&gt;&lt;/citation&gt;&lt;/emphasis&gt;.&lt;/text&gt;&lt;/para&gt;&lt;/subprov&gt;&lt;/prov.body&gt;&lt;/prov&gt;&lt;/body&gt;&lt;e</code> | “Act(s)” supplies no title. |

**Outside the corpus**

| Row | File | Ordinal | Href | Three source lines | Hand check |
|---:|---|---:|---|---|---|
| 21 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2001_282_en_2005-08-25.xml` | 92 | `DLM64892` | <code> powers in &lt;citation jurisdiction="nz"&gt;&lt;extref href="DLM64891"&gt;regulations 8&lt;/extref&gt; and <br>&lt;extref href="DLM64892"&gt;<br>9&lt;/extref&gt; of the Fisheries (Transitional Provisions) Regulations (No 2) 2001&lt;/citation&gt;.</code> | Revoked. Fisheries (Transitional Provisions) Regulations (No 2) 2001, r 9. |
| 22 | `xml/act-public/act_public_1992_42_en_2010-11-01.xml` | 85 | `DLM62412` | <code>2"&gt;36&lt;/extref&gt;, &lt;extref href="DLM62404"&gt;37&lt;/extref&gt;, &lt;extref href="DLM62409"&gt;38&lt;/extref&gt;, <br>&lt;extref href="DLM62412"&gt;<br>39&lt;/extref&gt;, &lt;extref href="DLM62434"&gt;44&lt;/extref&gt;, &lt;extref href="DLM62453"&gt;46 to 48&lt;/extref</code> | Absent. The enclosing citation identifies a local Act, Auckland Regional Authority Act 1963. |
| 23 | `xml/act-public/act_public_2009_51_en_2026-11-27.xml` | 286 | `DLM297914` | <code>ra&gt;&lt;text&gt;an information matching agreement entered into under &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM297914" id="LMS431725"&gt;<br>Part 10&lt;/extref&gt; of the Privacy Act 1993&lt;/citation&gt; and continued by &lt;citation jurisdictio</code> | Repealed. Privacy Act 1993, Part 10. |
| 24 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2025_196_en_2026-10-08.xml` | 5 | `LMS1510335` | <code>58657"&gt;acceptable input&lt;/def-term&gt; has the same meaning as in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="LMS1510335" id="LMS1510794"&gt;<br>regulation 3&lt;/extref&gt; of the Organic Standards Regulations 2025&lt;/citation&gt;&lt;/text&gt;&lt;/para&gt;&lt;/</code> | Not yet in force in this snapshot. Organic Standards Regulations 2025, r 3. |
| 25 | `xml/act-public/act_public_2013_69_en_2026-11-02B.xml` | 856 | `DLM2285689` | <code>33"&gt;regulations 41&lt;/extref&gt; and &lt;extref href="DLM2291121" id="DLM5630834"&gt;42&lt;/extref&gt; and <br>&lt;extref href="DLM2285689" id="DLM5630835"&gt;<br>Schedules 16&lt;/extref&gt; and &lt;extref href="DLM2285692" id="DLM5630836"&gt;17&lt;/extref&gt; of the Sec</code> | Revoked. Securities Regulations 2009, Sch 16. |
| 26 | `xml/act-public/act_public_1920_75_en_2026-06-06.xml` | 3 | `DLM38783` | <code>bel denominator="no"/&gt;&lt;para xml:lang="en-NZ"&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;Subsection <br>&lt;extref href="DLM38783" id="DLM675189"&gt;<br>two&lt;/extref&gt; of section three of the &lt;leg-title href="DLM38776" id="DLM675190"&gt;Hamilton Hi</code> | Absent. No manifest match for Hamilton High School Reserve Act 1913. |
| 27 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2020_264_en_2026-01-01.xml` | 15 | `DLM31803` | <code>nominator="yes"&gt;a&lt;/label&gt;&lt;para&gt;&lt;text&gt;has the meaning given in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM31803" id="LMS409179"&gt;<br>section 29&lt;/extref&gt; of the Interpretation Act 1999&lt;/citation&gt;; but&lt;/text&gt;&lt;/para&gt;&lt;/label-pa</code> | Repealed. Interpretation Act 1999, s 29. |
| 28 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2025_196_en_2026-10-08.xml` | 15 | `LMS1510343` | <code>58711"&gt;split production&lt;/def-term&gt; has the same meaning as in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="LMS1510343" id="LMS1510801"&gt;<br>regulation 5&lt;/extref&gt; of the Organic Standards Regulations 2025&lt;/citation&gt;&lt;/text&gt;&lt;/para&gt;&lt;/</code> | Not yet in force in this snapshot. Organic Standards Regulations 2025, r 5. |
| 29 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2006_177_en_2010-12-16.xml` | 74 | `DLM61866` | <code>d="DLM743120"&gt;15(1) and (2)&lt;/extref&gt;, &lt;extref href="DLM61862" id="DLM743122"&gt;16&lt;/extref&gt;, <br>&lt;extref href="DLM61866" id="DLM743123"&gt;<br>18(2)﻿(b)&lt;/extref&gt;, &lt;extref href="DLM61867" id="DLM743124"&gt;19(1) and (2)&lt;/extref&gt;, &lt;extr</code> | Revoked. Fisheries (Reporting) Regulations 2001, r 18(2)(b). |
| 30 | `xml/act-public/act_public_1992_42_en_2010-11-01.xml` | 81 | `DLM62141` | <code>67"&gt;3&lt;/extref&gt;, &lt;extref href="DLM62077"&gt;4&lt;/extref&gt;, &lt;extref href="DLM62120"&gt;17B&lt;/extref&gt;, <br>&lt;extref href="DLM62141"&gt;<br>25 to 27&lt;/extref&gt;, &lt;extref href="DLM62402"&gt;36&lt;/extref&gt;, &lt;extref href="DLM62404"&gt;37&lt;/extref</code> | Absent. Same local Act as row 22, ss 25 to 27. |

</details>

## C3 · Te reo Māori parity

The C3 and C4 tables retain the historical comparison with Brief 2 at `408f3ec`. Their Brief 3 results are unchanged in Brief 4.

```sh
astra_compare_reports() {
    git show "408f3ec:results/astra/$1.json" | jq "$2"
    jq "$2" "$R/$1.json"
}
```

The 3,425 direct mi-NZ tags occur in 38 instruments. Both runs paired 115 groups. The earlier report mixed numbered structure, headings and prose layout. It recorded differences in 25 instruments and matches in 11. The revised screen records differences of any kind in 24 and matches in 12. Two remain undetermined, the Public Audit Act and Te Awa Tupua. There are 54 difference records across all classes, down from 319 mixed records. One instrument can appear in several classes.

| Class | Instruments before | Instruments after | Records after |
|---|---:|---:|---:|
| Numbered structure, including offsets | — | 3 | 6 |
| Paragraph breaks | — | 5 | 5 |
| Headings and heading-only subprovisions | — | 17 | 35 |
| Empty elements | — | 5 | 8 |

| Instrument | Mixed records before | Records after | What remains |
|---|---:|---:|---|
| Te Ture mō Te Reo Māori 2016 | 28 | 2 | One paragraph break and one empty element in schedules |
| Whakahau Mātauranga 2023/210 | 32 | 0 | Definition order accounted for |
| Ngāti Maru (Taranaki) 2022/9 | 4 | 2 | Heading-only subprovisions |
| Te Korowai o Wainuiārua 2025/5 | 2 | 1 | Heading-only subprovision |
| Hineuru 2016/33 | 108 | 2 | One numbering offset per sequence, starting at 1 versus 10 and 1 versus 16 |
| Whakatōhea 2024/15 | 9 | 3 | Two nested list differences at (7) and one at (11) |

The numbered candidates are Hineuru, Whakatōhea and Te Ture Whakatupua mō Te Kāhui Tupua 2025. Whakatōhea's XML places the cited (11) under provision 9, ID `LMS379259`. It has (a)(b)(c) in Māori and (a)(b) in English. The 2025 Act has alternating numbered and unnumbered list entries at `para#68`. These are review candidates. Layout alone cannot establish an omitted translation.

```sh
astra_compare_reports parity '{explicit,instruments,pairs,outcomes,classes,records:([.per_instrument[].pairs[].differences|length]|add)},(.per_instrument|to_entries[]|[.key,([.value.pairs[].differences|length]|add//0),.value.classes])'
jq '.per_instrument[]|.title as $t|.pairs[]|.site as $s|.differences[]|select(.category=="numbered_structure")|[$t,$s,.]' "$R/parity.json"
```

## C4 · Duplicate numbering

**Three within-language groups remain.** The host screen previously reported 26, with 10 in bodies and 16 elsewhere. It now has two in bodies and one elsewhere. The XML contains zero duplicate ID groups within works. The earlier recount still finds 146 ID strings shared across works.

| All remaining within-language groups | Label | Both XML IDs |
|---|---|---|
| Medicines Act 1981 | s 5A | DLM55005, DLM55007 |
| Local Electoral Amendment Act 2006 | s 1 | DLM373902, DLM373903 |
| Electricity (Safety) Regulations 2010, Sch 8 Part 4 Subpart 2 | 30 | DLM5879562, DLM5879563 |

| Other group or former collision | Before | After |
|---|---:|---:|
| Explicit English and mi-NZ pairs | 169 | 169 |
| Possible untagged pairs counted separately | 0 | 8 |
| Bracketed alternatives counted separately | 0 | 1 |
| Civil Aviation Act 2023 Sch 8 Art XI, Alternative A/B collisions | 5 | 0 |
| Czech Republic double tax agreement 2008/227, article collisions | 8 | 0 |
| Building Code, generic Clause key | 1 | 0 |

Seven possible untagged pairs are in Mokomoko and one in Rua Kēnana. Public Bodies Leases Act 1969 Sch 1 cl 17 has bracketed conditions separated by “or”. The Building Code writes the distinct codes in headings following a generic Clause label. End-matter exclusions also changed the host, deleted and nonhost counts of labelled provisions from 200,893 / 17,818 / 34,415 to 200,753 / 17,816 / 34,557.

```sh
astra_compare_reports duplicates '.totals,.possible_untagged_parallel,(.per_instrument|to_entries[]|.key as $k|.value[]|select(.[1]=="within_language" or .[1]=="alternatives")|[$k,.[2],.[3],.[4]])'
jq '.checks.recount.totals.shared_ids' "$R/scale.json"
```

## Other effects of source scope

Host citations to repealed works by extref rose from 1,706 to 1,717. Of those, 540 have explicit transitional or savings context and 1,177 remain undetermined. The corresponding leg-title total rose from 2,000 to 2,055. Both kinds can describe the same citation. Neither establishes staleness.

| Host bucket | Before at 9a9b678 | After |
|---|---:|---:|
| leg-title, all | 28,419 | 32,152 |
| leg-title, repealed with transitional or savings heading | 355 | 362 |
| leg-title, repealed and undetermined context | 1,645 | 1,693 |
| amending-provision | 104 | 105 |
| Legacy extref | 26,890 | 26,908 |
| Legacy intref | 6,719 | 6,731 |
| Legacy leg-title | 4,300 | 4,576 |

History-note matching is unchanged. The screen saw 186,767 notes and 185,598 amending-leg elements. In 3,375 notes, 3,386 nonempty names had no normalized manifest title match. Of these, 1,577 matched by annual number and 19 by loaded href. Another 1,243 missed title and number, and 303 cited local or private series. The remaining 241 title-only cases and three conflicts are undetermined.

```sh
jq '.totals,.status,.inactive_context,.history,.unmatched_title' "$R/chains.json"
```

## C5 · Coverage, size and measurements

The 25-Act pilot comparison still finds 54 new element names, 51 new attribute names and 280 new element/attribute combinations. The corpus has 1,471,668 id attributes, 214,244 intrefs, 294,893 extrefs and 59,211 leg-title elements. The 20 large value pages previously took 17,136,586 bytes. [markup.json](../../results/astra/markup.json) retains complete small sets and counts, top ten examples and digests for 27 large sets. [Full export instructions](FULL.md#census-and-vocabulary) are available for exhaustive local UnknownMarkup checks.

```sh
jq '.totals' "$R/census.json" "$R/target-ids.json"
jq '[.pilot_files,(.new_elements|length),(.new_attributes|length),(.new_element_attributes|length),(.large_values|length)]' "$R/markup.json"
git ls-tree -rl 408f3ec -- results/astra | awk '{all+=$4} /values-/{n++; pages+=$4} END{print all,n,pages}'
find "$R" -name '*.json' ! -name 'review-claude-*.json' -exec wc -c {} + | tail -1
```

Earlier pilot documentation covers [fetching](FETCH.md), [wording](WORDING.md), [mutations](MUTATION.md), [parity](PARITY.md), [recounting](RECOUNT.md) and [amendment history](AMEND.md).
