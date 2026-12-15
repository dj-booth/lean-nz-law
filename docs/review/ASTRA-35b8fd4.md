# Cross-review of Astra at 35b8fd4

Structural checks only, never legal advice. Where something cannot be decided from the XML, this review says *undetermined*.

- **Reviewed:** `origin/codex/astra-tooling` at `35b8fd4ef41eca8f839de6b63adf9ae0e80ef67d`, the tip of Astra brief 5 ("Review ten verified Claude archives and reproduce probe changes through 79fb26a"). Astra's later brief-8 commits are not reviewed.
- **Compared with:** `claude/pilot-real-data` at `a9f789c` (queue 05, items 0 to 7). The comparisons use item 6's amendment-chain rows and item 7's te reo label claims.
- **Read-only:** Astra's tree came from `git archive 35b8fd4`, unpacked in scratch outside this repository, and ran unchanged. No Astra-owned path in this checkout was read, edited, staged or committed. No XML is committed. The hand checks quote the text of single history notes, plus element ids, tags, labels and statuses.
- **Machine data:**
  - `results/review/astra-35b8fd4-checks.json`: Astra's runs.
  - `results/review/astra-35b8fd4-e3.json`: E3 against item 6, with examples and the raw-XML evidence for the hand checks.
  - `results/review/astra-35b8fd4-e4.json`: E4 against item 7.
  - `results/review/astra-35b8fd4-groups.json`: the 12 repeated-label groups that disagree, and the pilot against E5 (section 12, queue 06 item 6).

## Summary

- **Astra's brief-5 results reproduce.** Seven `--check` runs regenerate Astra's committed JSON and exit 0: E1 at two revisions, E3 twice, E4, E5 and E6. Astra's 132 unit tests pass. E2 (Lean builds at three revisions) and the archive replays were not re-run (section 3).
- **E1 agrees with Claude.** The strict gate admits 1,281 files and refuses 7,609 at both 1edf99b and 79fb26a. With the gate off it predicts 8,889 accepted and 1 refused: SR 2016/225, for the unread href on a `quote.in`. Claude's own runs give the same numbers and the same file.
- **E3 against item 6: different coverage, agreement where both read.**
  - Astra reads all 186,767 history notes in the corpus. Claude's item 6 reads 166,164 (89%), because Claude's parser keeps only the notes of provision records (`prov`, `subprov`, `label-para`).
  - Outside Claude's reading:
    - 19,752 notes in files Claude parses: 12,317 in schedules (paragraphs, forms, and the notes of schedules and their Parts), 6,395 on Parts, subparts and the body element of the body, 666 in end-matter copies of other instruments, and 374 in the front matter;
    - 851 more in SR 2016/225, which Claude's parser refuses.
  - Where both tools read a note, they mostly agree:
    - 242 of Claude's 255 before-assent rows are also Astra's;
    - every one of Claude's 436 unrecorded deletions with an id is in Astra's reverse screen;
    - 50 of Claude's 61 deletion-live rows are among Astra's 71 unmarked deletions.
  - Every row on one side only has a cause (section 4).
- **Astra's 934 mixed chains mostly follow PCO's listing order.** Within Claude's scope, Astra's mixed notes fall in 605 Claude chains. 587 of them are falling once the notes that make or delete the text are left out. PCO lists the note that made the text first, then the amendments, newest first. Of Claude's 9 not-monotone chains:
  - 6 lie entirely inside Astra's mixed chains;
  - 1 lies mostly inside;
  - 2 Astra splits by the form of the marked-up address.
- **E4 against item 7.**
  - All 115 pairs join, and 110 verdicts agree.
  - The other 5 differ only by Claude's three label rules: "Āpitihanga 1" against "1" (2 pairs), the language Part labels (2), and "b" against "(b)" with denominator markup (1).
  - 16 more pairs have the same labels but different element counts (unlabelled paragraphs and subsections). Claude's label claims do not cover counts.
- **Claude bugs found (not fixed in this commit):**
  1. **Binding by identifier alone.** The assent check takes the amending instrument from the note's identifier without checking the name. In 12 rows the two disagree. For example, "Charities Amendment Act 2023 (2024 No 34)" is bound to act_public_2024_34, the Firearms Prohibition Orders Legislation Amendment Act 2024. These rows compare with the wrong Act's assent. Astra cross-checks name and link and binds none of them.
  2. **First `amendment-date` only.** `note_date` reads only the first `amendment-date` element. In 4 notes that element holds "amended" or a provision name, and the date sits in the next element, so Claude reports these notes as undated.
  3. **Words read as a provision.** "In subsection (1) the words … were omitted" is read as the deletion of subsection (1), giving 1 false deletion-live row.
  4. **Reader limit.** Income Tax Act section MB 14 is marked repealed on its only, unlabelled subsection, not on the section itself. Claude reads the section as in force, giving 1 deletion-live row.
  5. **Undocumented scope.** Item 6 says Claude keeps the notes of provisions, not of Parts and schedules. It does not give the size (19,752 notes), or say that paragraphs and forms in schedules, end-matter copies and front matter are also outside.
- **Queue 06 item 6 (section 12).**
  - Of the 12 parallel-text groups whose members Astra finds different, 11 are a repealed section beside a later live section with the same label (Fisheries Act 1996 ss 186JA–186JI; Local Government (Auckland Council) Act 2009 ss 79, 80). Astra is right, and Claude's kind is wrong (bug 6). The 12th, Maniapoto Claims Settlement Act 2022 s 10(g), is a Māori text and its English text, and Claude is right.
  - The pilot's 276 repealed and 7 expired references equal E5's pilot rows wherever both read: 261 and 6. The rest is scope: Claude also lists 16 references from deleted provisions, and E5 also has 158 extrefs into works outside the 25.
- **Astra issues found:**
  1. E3 reads no date from 37 `amendment-date` elements that hold a date with other text, such as "on 1 July 2001", "1 July 1993," or "1 April 1995 (applying …)". These notes drop out of Astra's date comparisons.
  2. E4's label normalization strips "Te Āpitihanga" but not "Āpitihanga". Two pairs are "different labels" only by that container word.

## 1. Astra's results, reproduced

`docs/review/astra_35b8fd4_checks.py` unpacks `git archive 35b8fd4` in scratch, together with the four Claude trees Astra's verifiers pin (fcf050a, 1177a5c, 1edf99b, 79fb26a), in Astra's D2 layout. It then runs the commands SUMMARY.md gives, one at a time, each killed past 6 GiB or an hour.

| Run | Command (Astra's tree, `C` corpus, `P` pilot XML, `T` archives) | rc | Wall | Peak RSS (process tree) |
|---|---|---:|---:|---:|
| E1, 1edf99b | `failclosed.py 1edf99b C --pilot-xml P --archives T --check` | 0 | 21.7 s | 95 MiB |
| E1, 79fb26a | `failclosed.py 79fb26a C --pilot-xml P --archives T --check` | 0 | 21.8 s | 93 MiB |
| E3, links | `amendments.py C --archives T --check` | 0 | 122.2 s | 1,333 MiB |
| E3, dates and deletions | `timeline.py C --pilot-xml P --archives T --check` | 0 | 148.2 s | 2,661 MiB |
| E4 | `alignment.py C --archives T --check` | 0 | 85.0 s | 569 MiB |
| E5 | `repealed.py C --check` | 0 | 24.5 s | 627 MiB |
| E6 | `reuse.py C --check` | 0 | 37.5 s | 685 MiB |
| Unit tests | `-m unittest discover -s tests -p 'test_astra_*.py'` | 0 | 4.6 s | 213 MiB |

`--check` rebuilds the report in temporary storage and compares it with the committed one, so rc 0 means every number in those JSON files reproduces. The unit tests: "Ran 132 tests … OK" (SUMMARY.md, written earlier, says 113).

## 2. E1 · Fail-closed vocabulary

| | Astra (reproduced) | Claude |
|---|---:|---:|
| Strict gate: admitted / refused | 1,281 / 7,609 | 1,281 / 7,609 (item 2; queue 04) |
| Refused for unseen markup | 7,609 (384 signatures, 52 element and 44 attribute names) | the same list (queue 04, row 2) |
| Gate off: accepted / refused | 8,889 / 1 | 8,889 / 1 (`tools/ingest.py`) |
| The one refusal | SR 2016/225, href on `quote.in` DLM6955623 | the same file and id (`unread-href`) |

No difference.

## 3. E2 · Per-Act Lean memory (not re-run)

Astra builds the 25 pilot Acts at three Claude revisions. That was not repeated here. Astra's addendum measures the split 79fb26a tree at ITA 1,381 MiB, RMA 1,207 MiB and a highest pilot peak of 1,499 MiB, on macOS arm64 with Lean 4.23.0.

Claude's own bench on this tree is item 7's gate (`docs/PILOT-claude.md`), from `docs/review/bench_pilot.py` on the same machine type and Lean. It gives 56 modules, all rc 0, and a peak of 1,617 MiB on ITA Part3. The bench prints "MB" for `ru_maxrss / 2^20`, which is MiB.

The numbers come from different revisions and different runners, so they are not a regression measure. Both stay well under the 4 GiB line Astra enforces.

## 4. E3 · Amendment chains against item 6

**Method.** `docs/review/astra_35b8fd4_e3.py` joins the two sides on (work, history-note id), or (work, element id) for marked elements.

- **Astra's side** is its committed tables at 35b8fd4: the 187,952 rows of `timeline-rows-*`, the dates table, the 2,882-row missing table and the examples. For the notes and elements on one side only, it adds Astra's own `scan`, run on the raw XML in a separate interpreter (`docs/review/astra_35b8fd4_subjects.py`).
- **Claude's side** is item 6's 1,475 keyed rows. For rows on one side only, it adds Claude's reading of the same note, read with `nzlaw.chains` from Claude's normalized instrument and the corpus index. Where chain_checks counted a note or provision comes from chain_checks itself:
  - a deletion note's bucket is the change in its counts when the note is left out;
  - a deleted provision's bucket is read from its `_Named` lookups.

### 4.1 Which notes each side reads

| | Notes |
|---|---:|
| History notes in the raw XML (Astra's E3 count) | 186,767 |
| Held by Claude's parse (item 6's count) | 166,164 |
| In SR 2016/225, which Claude's parser refuses | 851 |
| Elsewhere, so not read by item 6 | 19,752 |

The 19,752, by the element whose `notes` hold them:

| Where | Holder | Notes |
|---|---|---:|
| a schedule | `para` (schedules without provision records, such as land descriptions and lists) | 6,474 |
| a schedule | `form` | 2,476 |
| a schedule | the `schedule` itself | 1,578 |
| a schedule | `part` / `subpart` | 1,186 / 137 |
| a schedule | `schedule.provisions`, `head1`, `head2`, `prov`, `schedule.misc`, `schedule.forms`, `conv`, other | 466 |
| the body | `part` | 3,331 |
| the body | `subpart` | 2,574 |
| the body | the `body` element | 394 |
| the body | `para` / `prov` | 92 / 4 |
| the end matter (copies of other instruments) | `prov`, `subprov`, other | 666 |
| the front matter | cover, long title, preamble | 374 |

Claude's parser attaches a note to the nearest provision record above it (`nearest_host` in `tools/nzlaw/parse_xml.py`). Parts, subparts, schedules and their paragraphs and forms make no record, so their notes are dropped. Item 6 says this for Parts and schedules but not the size of the gap: 11% of all notes. Every "Claude's parse holds no such note" cause below comes from this.

### 4.2 Dates

**Before the amending instrument was made.** These are Claude's assent and signature rows against Astra's bindings whose day is before the amending work's `date.assent` or `date.signed`.

| | Claude | Astra | Both | Claude only | Astra only |
|---|---:|---:|---:|---:|---:|
| before assent | 255 | 330 | 242 | 13 | 88 |
| before signature | 3 | 12 | 2 | 1 | 10 |

| Side | Cause | Rows | Diagnosis |
|---|---|---:|---|
| Astra only, assent | Claude's parse holds no such note: on a `para` 40, `part` 10, `schedule` 7, `prov` 6, `subpart` 3, `form` 1 | 67 | Claude scope (4.1) |
| Astra only, assent | the note's only date is "with effect on …" (the income-tax "inserted (with effect on 1 April 2013 and applying …), by … (2014 No 39)"). Claude never uses a retrospective date, so the note has no commencement date | 16 | definitional |
| Astra only, assent | PCO marked the "with effect on" date as `amendment-date`, and the note's commencement date is in the text ("repealed (with effect on 1 April 1960), on 25 October 1960"). Astra reads the first, Claude the second | 5 | definitional |
| Astra only, signature | Claude's parse holds no such note (all on `para`, mostly the preamble of SR 1954/10) | 10 | Claude scope |
| Claude only, assent | the note's identifier names another instrument than its amending-leg. Claude binds by identifier and compares with the wrong Act; Astra finds no single work and does not compare | 12 | **Claude bug 1** |
| Claude only, assent | the note holds two `amendment-date` elements ("amended, on 1 July 2025, on 27 August 2025"). Claude takes the first; Astra has no single date | 1 | definitional; which date is meant is undetermined |
| Claude only, signature | SR 2006/296 is the order the note names ("Retirement Villages Act Commencement Order (No 2) 2006"), but its root `date.signed` is 2008-09-25. Astra finds no single work for the link | 1 | as Claude says against the recorded date; whether that date is right is undetermined |

**Name check of every Claude date row.** Of Claude's 255 assent rows, 242 name Claude's bound work in their amending-leg, and 13 name another instrument. One of the 13 is a dual title, "Te Ture Whenua Maori Amendment Act 2001/Maori Land Amendment Act 2001", for the same Act, so the binding is right. The other 12 are bug 1:

| Note's amending-leg | Identifier in the note | Claude's bound work | Rows |
|---|---|---|---:|
| Charities Amendment Act 2023 | 2024 No 34 | Firearms Prohibition Orders Legislation Amendment Act 2024 | 3 |
| Health Entitlement Cards Amendment Regulations 2017 | 2017 No 29 | Outer Space and High-altitude Activities Act 2017 | 5 |
| Crimes Legislation (Stalking and Harassment) Amendment Act 2025 | 2026 No 72 | Secondary Legislation Confirmation Act 2026 | 2 |
| Taxation (Annual Rates for 2023–24, Multinational Tax, and Remedial Matters) Act 2024 | 2025 No 11 | Regulatory Systems (Economic Development) Amendment Act 2025 | 1 |
| Criminal Procedure Act 2011 | 2013 No 81 | Legal Services Amendment Act (No 2) 2013 | 1 |

The notes themselves are inconsistent: the identifier and the name point at different instruments. Claude should not compare them, or should report the disagreement instead.

**No single date.** Claude's undated notes (the commencement rows) against Astra's notes with no single date (no date, or several):

| | Claude | Astra | Both | Claude only | Astra only |
|---|---:|---:|---:|---:|---:|
| undated | 210 | 516 | 190 | 20 | 326 |

| Side | Cause | Notes | Diagnosis |
|---|---|---:|---|
| Astra only | several dates in the note; Claude takes the first | 260 | definitional (item 6's documented rule) |
| Astra only | the `amendment-date` element holds a date with other text: "on 1 July 2001" (10), "1 July 1993,", "1 July 1989)", "1 April 1995 (applying with respect to …)" (27). Astra's parser rejects the whole element and does not fall back to the text | 37 | **Astra issue 1** |
| Astra only | Claude's parse holds no such note | 29 | Claude scope |
| Claude only | the only date is "with effect on …"; Astra reads it, Claude never uses it | 16 | definitional |
| Claude only | the first `amendment-date` element holds no date ("amended", "Section 9", "Section 7", "Section 120O") and the second holds the date | 4 | **Claude bug 2** |

### 4.3 Deletions

**A deletion note whose provision the text has in force.** Claude's deletion-live rows against Astra's "unmarked" deletions, where a repealed, revoked, expired or spent note's subject is not marked deleted.

| | Claude | Astra | Both | Claude only | Astra only |
|---|---:|---:|---:|---:|---:|
| deletion note, element in force | 61 | 71 | 50 | 11 | 21 |

- **Astra only (21).** 20 notes Claude does not hold: on a Part 11, schedule 5, paragraph 2, provision 1, subpart 1. One more is in SR 2016/225. Examples are "Part 3: repealed, on 1 April 1954" on a Part with no `deletion-status`, and "Schedule 4: repealed, on 18 July 2013". These are real findings of Astra's that Claude cannot see (Claude scope).
- **Claude only (11).** Every row was hand-checked (section 8, lines 11 to 19):
  - 9 are as Claude says. A note records a deletion and the named provision has no deletion status. Astra leaves 8 of them unresolved:
    - 3 legacy subsection notes, such as "Subsection (4) was repealed";
    - 3 rows for the range "Sections 32 to 34";
    - 2 implied repeals, one of them the range "Sections 5–96".

    The 9th is section 59 of 2005/82, marked `not-in-force`, which Astra reports as "different status".
  - 1 is Claude bug 3: words omitted.
  - 1 is Claude bug 4: MB 14.
  - Three of Claude's rows are one inconsistency. Section 32 of 1991/49 is in force, and the same range note sits on sections 32, 33 and 34.

**A deleted element with no note recording it.** Claude's deleted-unrecorded rows against Astra's reverse screen, where a marked element has no exactly matched note.

| | Claude | Astra |
|---|---:|---:|
| rows | 538 | 2,882 |
| with an element id (joined) | 436 | 2,117 |
| without an id (not joined) | 102 | 765 (`label-para` 402, `subprov` 358, `item` 5) |
| both (joined) | 436 | 436 |
| one side only (joined) | 0 | 1,681 |

All 436 of Claude's joined rows are in Astra's screen. Astra's 1,681 others, by Astra's reason and Claude's reading:

| Astra's reason | Claude's reading | Elements |
|---|---|---:|
| other deletion address | a deletion note on the element or above it names it, as a list, range, Part with its sections, or "This section" | 1,497 |
| other history | the same, through a note above the element | 19 |
| other deletion address / no direct history / other history | a schedule, Part or item: no Claude record (not checked) | 128 / 2 / 2 |
| no direct history / other deletion address | inside a deleted Part or schedule (Claude does not check) | 29 / 2 |
| other history | named by a deletion note elsewhere in the instrument | 1 |
| other deletion address | SR 2016/225 | 1 |

Astra's own text says the screen keeps "1,663 with a deletion note at another or unresolved address". The 1,516 are the part of those that Claude resolves, for example "Sections 5 and 6 were repealed" on section 5. They are not missing notes.

### 4.4 Order

Astra keys a chain by the enclosing provision and the marked-up address. Claude keys it by the note's designation within one provision record, and leaves out the notes that make, delete, renumber or edit the text, or commence it.

| Astra's mixed-chain notes (4,858 in 934 chains, 1,254 turns), by Claude's reading | Notes |
|---|---:|
| in a Claude chain that is falling | 1,393 |
| left out by Claude (the note makes, deletes, renumbers or edits the text, or commences it) | 610 |
| in a Claude chain that is not monotone | 22 |
| alone in Claude's chain / in a rising chain | 10 / 2 |
| Claude's parse holds no such note: on a subpart 965, Part 799, paragraph 554, form 200, body 135, other 145 | 2,798 |
| SR 2016/225 | 23 |

The Claude chains that hold these notes are falling 587, single 10, not monotone 7 and rising 1. Most of Astra's direction changes are the creating note listed first, then the amendments newest first. Astra's SUMMARY calls the chains "review candidates", and that fits: they are not defects.

Claude's 9 not-monotone chains:

- 6 lie entirely inside Astra's mixed chains.
- 1 (1908/81 s 9, paragraph (f)) has 3 of its 4 notes there. Astra leaves the other one uncompared.
- 2 (1989/1 s 29A and 1969/38 s 11) mix one newer-format note with legacy notes. "Section 29A: amended, on 1 April 2008" marks up "Section 29A". "Section 29A was amended, as from 1 April 1995" marks up only "29A", with "Section" outside the markup; section 11 is the same with "Section 11" and "11". Astra's addresses therefore differ (one singleton, one ascending chain), while Claude reads both as "Section 29A" (or "Section 11"). The order is the newer note first, then the legacy notes oldest first. Not monotone is right as a description; it is not an error.

### 4.5 Links and the pilot

`amendments.py --check` reproduces E3's link comparison: 39,449 href and annual-identifier pairs agree with Claude, with none unique to either side. Astra pins that comparison to Claude's 1177a5c index, not to this tree. Item 5 of this queue has since changed how Claude names amending instruments (by structure only), so the agreement is a statement about 1177a5c.

`timeline.py --check` reproduces the pilot rejoin: all 30,371 indexed pilot links rejoin to Astra rows.

## 5. E4 against item 7

`docs/review/astra_35b8fd4_e4.py` joins Astra's 115 tagged pairs (`alignment.json`) with item 7's pairs on (work, pair number). Both come from Astra's `parallels.analyse`, and every pair has the same site and starts on both sides.

| Astra's order \ Claude's status | labels match | match, definitions reordered | no labels on either side | labels differ |
|---|---:|---:|---:|---:|
| same | 89 | 0 | 16 | 0 |
| reordered | 0 | 1 | 0 | 0 |
| different labels | 4 | 1 | 0 | 4 |

The 5 disagreements:

| Pair | Astra's first difference (Māori / English) | Claude's rule |
|---|---|---|
| act_public_2018_19 #3 | `label-para` "b" / "(b)" | written brackets: "b" carries `denominator="yes"`, the stylesheet's own brackets; "(b)" carries `denominator="no"` (item 7) |
| act_public_2022_14 #1 | `part` "Whakaritenga ki te reo Māori" / "Provisions in English" | language labels |
| act_public_2022_14 #2 | `schedule` "Āpitihanga 1" / "1" | container words; Astra strips "Te Āpitihanga" but not "Āpitihanga" (**Astra issue 2**) |
| SR 2023/210 #1 | `part` language labels | language labels (definitions also in another order) |
| SR 2023/210 #2 | `schedule` "Āpitihanga 1" / "1" | container words (Astra issue 2) |

The 4 pairs both call different are Astra's numbered-structure records, which item 7 reports as findings.

In 16 more pairs the labels agree but Astra's element counts differ. The differences are unlabelled `subprov` and `para` counts (for example 12 against 13) and `label-para.crosshead` counts. Item 7's claims are about labels. These count differences fall under Astra's paragraph-break and empty-element classes, which item 7 lists as findings and does not claim.

Astra's untagged screen (17 candidates, 8 of them in Claude's 213 parallel-text groups) and its member-by-member check of those groups have no item-7 counterpart. Item 7 claims only the tagged pairs. Section 12.1 hand-checks the 12 groups that the member-by-member check finds different.

## 6. E5 · Inactive targets

The `--check` run reproduces Astra's table: host intrefs to repealed 1,501, revoked 207, expired 69 and spent 2; host extrefs 5,156, 1,189, 31 and 3; plus 1,717 and 233 to repealed and revoked works outside the corpus.

These host counts are the ones item 3 reconciled, row by row, with Claude's report against Astra's 8600dd4 baseline (`docs/PILOT-claude.md`, item 3):

- intref repealed or revoked: 1,708 = 1,501 + 207;
- intref expired or spent: 71 = 69 + 2;
- extref repealed or revoked: 6,345 = 5,156 + 1,189.

Item 3 gives every difference with Claude a cause. Examples are revoked read as repealed, front-matter references and SR 2016/225. Nothing here changes them. Section 12.2 compares the pilot's 276 and 7 with E5's rows from the 25 pilot Acts.

E5's new part has no Claude counterpart. It classifies the 1,706 citations to repealed works by nearby headings: 832 undetermined, 777 savings or transitional, 47 application, and 50 repeal or historical, with 11 restored under insertwords still undetermined. Headings are context, not evidence of legal effect.

## 7. E6 · Reused Schedule and Part labels

The `--check` run reproduces 31 reused labels in 26 works (18 Schedules, 13 Parts). It finds 64 candidates and 170 comparisons at 169 reference sites. 3 external sites rely on labels alone, all with the absent href DLM314307.

Claude has no check of references into reused container labels. Its duplicate-label check reports provisions reused after repeal (459 corpus rows), not Schedules or Parts. No comparison is possible; no conflict found.

## 8. Hand checks against the raw XML

Each row was read from the raw XML by `docs/review/astra_35b8fd4_e3.py` (`hand_checks` in the JSON). The evidence covers:

- the note's text and its marked-up children (tag and text, no attributes);
- its holder's tag, id, label and `deletion-status`, and the holder's subsections;
- for Claude's deletion-live rows, the element Claude reads the note as deleting (`claude_named`);
- the amending work's root dates.

The JSON's 49 entries cover the first example of every cause, every Claude-only deletion-live row, and Claude's three not-monotone chains that are not wholly inside Astra's mixed chains. The table gives the ones this review discusses.

| # | Work, note or element | Side | What the XML says | Verdict |
|---:|---|---|---|---|
| 1 | 1959/92 DLM324053 | Astra only, assent | "Section 23: repealed (with effect on 1 April 1960), on 25 October 1960, by … (1960 No 107)". `amendment-date` holds 1 April 1960; assent 1960-10-25 | both as their rules say (definitional) |
| 2 | 2007/97 DLM6203826 | Astra only, assent; Claude only, undated | "inserted (with effect on 1 April 2013 and applying …), by … (2014 No 39)": no other date | both as their rules say |
| 3 | 1994/165 LMS976287 | Claude only, assent | "replaced, on 5 July 2024, by section 34 of the Charities Amendment Act 2023 (2024 No 34)". act_public_2024_34 is the Firearms Prohibition Orders Legislation Amendment Act 2024 (assent 2024-09-02) | **Claude bug 1** |
| 4 | 2002/84 LMS1456084 | Claude only, assent | "amended, on 1 July 2025, on 27 August 2025": two `amendment-date` elements; assent 2025-08-26 | inconsistent note; undetermined |
| 5 | 2003/112 LMS628217 | Claude only, signature | SR 2006/296, "… Commencement Order (No 2) 2006", root `date.signed` 2008-09-25; note 1 May 2007 | as Claude says against the root date; the date itself undetermined |
| 6 | 1941/12 DLM5167404 | Astra only, undated | `amendment-date` is "on 1 July 2001" | **Astra issue 1** |
| 7 | 1955/93 DLM4720832 | Claude only, undated | two `amendment-date` elements: "amended", then "24 September 1965" | **Claude bug 2** |
| 8 | 1874/41 DLM129670 | Astra only, undated | a chain of substitutions dated 1882, 1908, … in one note | both as their rules say; which date governs is undetermined |
| 9 | 2005/81 DLM5495417 | Astra only, unmarked | "Schedule 4: repealed, on 18 July 2013", in a paragraph of Schedule 4, which has no `deletion-status` | as Astra says (Claude scope) |
| 10 | 1947/59 DLM4878778 | Astra only, unmarked | "Part 3: repealed, on 1 April 1954" on Part 3, no `deletion-status` | as Astra says (Claude scope) |
| 11 | 1922/50 DLM196193 | Claude only, live | "Subsection (4) was repealed, as from 6 November 1924" on s 102; s 102(4) has no `deletion-status` | as Claude says |
| 12 | 1990/64 DLM213009 | Claude only, live | "Subsection (2) was repealed by section 5(8) … with application as from 1 April 1997" on s 9; s 9(2) has no status | as Claude says |
| 13 | 1993/65 DLM303733 | Claude only, live | "Subsection (1) was repealed, as from 2 September 1996" on s 202; s 202(1) has no status | as Claude says |
| 14 | 1931/24 DLM209573 | Claude only, live | "In subsection (1) the words the Corporation or … were omitted": `amended-provision` "(1)", then `quote.in`, then `amending-operation` "omitted" | **Claude bug 3** |
| 15 | 1991/49 DLM230203, DLM230205, DLM230208 | Claude only, live | "Sections 32 to 34 were repealed, as from 6 May 2003" on each of ss 32 to 34; ss 33 and 34 are `repealed`, s 32 has no status, and all three rows name s 32 | as Claude says (one inconsistency, three rows) |
| 16 | 1962/130 DLM340774 | Claude only, live | "Subsection 2(3) was impliedly repealed …"; s 2(3) has no status | as Claude says; whether implied repeals are marked is undetermined |
| 17 | 1980/82 DLM38591 | Claude only, live | "Sections 5–96 were impliedly repealed, as from 1 November 1989" on s 6, which is `repealed`; s 27 has no status, and its own note records the repeal of its subsection (1) on 1 July 1990, after that date | as Claude says; whether s 27 was in fact impliedly repealed is undetermined |
| 18 | 2005/82 DLM4846798 | Claude only, live; Astra "different status" | "Section 59: repealed, on 1 October 2012"; s 59 is `not-in-force` | both report it, under different names |
| 19 | 2007/97 DLM7225562 | Claude only, live; Astra "possible reuse" | MB 14 "inserted (with effect on 1 April 2014 …), on 30 March 2017" and "repealed, on 30 March 2017" by the same Act; the section has no status; its one unlabelled subsection is `repealed` | **Claude bug 4** (reader limit) |
| 20 | 1872/64 DLM129219 | Astra only, reverse screen | s 5 `repealed`; its note: "Sections 5 and 6 were repealed, as from 19 November 1907" | as Claude says: a note records it |
| 21 | 1901/71 DLM135248 | Astra only, reverse screen | Schedule 11 `repealed`; its note: "Sections 14, 15, 48 and Schedule 11 were repealed …" | a note records it; Claude does not check schedules |
| 22 | 1945/40 DLM239123 | Astra only, reverse screen | s 14 `repealed`, no notes, inside an unlabelled Part marked `repealed` | as Astra says; Claude counts it not checked |
| 23 | 1989/1 DLM142099 and 1969/38 DLM392319 | Claude not monotone; Astra singleton + ascending | the newer notes mark up "Section 29A" and "Section 11"; the legacy notes mark up "29A" and "11" | both as their rules say |

Totals: 23 lines, 26 rows. Line 15 is three notes and line 23 is two chains. Line 2 is one note that is one-sided in two checks, so it counts on both sides.

- **Claude-side rows (18).**
  - 4 are Claude bugs 1 to 4 (lines 3, 7, 14, 19).
  - 13 are as Claude says or definitional. Three of them have a source date or practice that is undetermined (lines 5, 16, 17).
  - 1 is undetermined (line 4).
- **Astra-side rows (9, counting line 2 again).**
  - 6 are as Astra says or definitional.
  - 1 is Astra issue 1 (line 6).
  - 2 are elements Astra's screen lists that a note does record (lines 20, 21).
- Every one of the 11 Claude-only deletion-live rows is among these (lines 11 to 19).

## 9. Claude bugs and gaps

| # | What | Rows affected | Where |
|---:|---|---:|---|
| 1 | Assent and signature checks bind the amending instrument by the identifier alone. When the note's amending-leg names another instrument, the comparison is with the wrong one | 12 assent rows (all Claude only) | `_Dates.amending`, `tools/nzlaw/chains.py` |
| 2 | `note_date` reads only the first `amendment-date` element. When that element holds no date, the note is undated even though a later element or the text has one | 4 commencement rows | `parse_history_note` keeps one `amendment-date`; `note_date` does not fall back |
| 3 | An "omitted" note about words ("the words … were omitted") counts as the deletion of the provision it names | 1 deletion-live row | `deleting` / `note_targets` |
| 4 | A provision whose repeal is marked on its only, unlabelled subsection is read as in force | 1 deletion-live row | `deleted_in_text` looks at the provision and those above it, not below |
| 5 | 19,752 notes are outside item 6's reading: the notes of Parts, subparts, schedules, schedule paragraphs and forms, the body element, end-matter copies and front matter. Item 6 mentions Parts and schedules only | 20 of Astra's 71 unmarked deletions, 67 of its 330 before-assent notes, 2,798 of its 4,858 mixed-chain notes | `nearest_host`, `tools/nzlaw/parse_xml.py` |

| 6 | Two containers holding the same run of section labels give their sections a parallel run whatever their status, and parallel-text wins before the status rules. A repealed subpart or Part beside a later live one with the same label is then called parallel text (section 12.1; queue 06 item 6) | 11 duplicate rows that should be reused-after-repeal | the "sections" rule in `tools/nzlaw/parse_xml.py`; `duplicate_kind` in `tools/nzlaw/faults.py` |

None of these affects a Lean claim: item 6's rows and the duplicate rows are report-only.

## 10. Astra findings

| # | What | Rows | Diagnosis |
|---:|---|---:|---|
| 1 | An `amendment-date` element holding a date with other text ("on 1 July 2001", "1 July 1993,", "1 April 1995 (applying …)") yields no date, and E3 does not fall back to the note text | 37 notes | Astra issue; the notes drop out of every date comparison |
| 2 | E4's label normalization strips "Te Āpitihanga " but not "Āpitihanga " | 2 pairs | Astra issue; the two schedules are "different labels" only by the container word |
| 3 | E3's reverse screen lists 1,516 joined elements (and some of the 765 without ids) that a deletion note on or above them does name, through a list, range or Part | 1,516 | documented by Astra ("deletion note at another or unresolved address"); not missing notes |
| 4 | E3 compares the "with effect on" date when PCO marks it as `amendment-date` | 21 before-assent notes | definitional: a retrospective date is before assent by design |

## 10a. Undetermined

- Which date governs a note with several dates (260 notes), or with two `amendment-date` elements ("on 1 July 2025, on 27 August 2025").
- Whether SR 2006/296's root `date.signed` (2008-09-25, for an order titled 2006) is right.
- Whether PCO marks implied repeals in the text (hand check 16). Also whether s 27 of 1980/82 fell within the 1989 implied repeal of "Sections 5–96", given that a 1990 Act repealed its subsection (1) (hand check 17).
- The legal effect of anything here. These are structural checks, not legal advice.

## 11. Reproduce

From the repository root, with `C=~/lean-nz-law-context/corpus`, `P=~/lean-nz-law-context/pilot` and a scratch directory `W` outside the repository:

```sh
python3 docs/review/astra_35b8fd4_checks.py "$C" "$P" "$W" results/review/astra-35b8fd4-checks.json
python3 docs/review/astra_35b8fd4_e3.py "$C" NORM IDS.json.gz "$W" results/review/astra-35b8fd4-e3.json
python3 docs/review/astra_35b8fd4_e4.py "$C" results/review/astra-35b8fd4-e4.json
```

- `NORM` is the directory of normalized instruments that `tools/report.py` writes for the corpus (one `<root id>.json` each, item 3).
- `IDS.json.gz` is the corpus index with root dates (`tools/corpus_index.py`, item 6).
- The E3 script checks its inputs. Claude's parse must hold exactly item 6's 166,164 notes, and the raw XML must hold Astra's 186,767.
- It runs Astra's `scan` through `docs/review/astra_35b8fd4_subjects.py` in an isolated interpreter (`python3 -I`), because Astra's `tools/nzlaw` and Claude's share a package name.
- Wall times on this Mac: checks about 8 minutes; E3 about 6 minutes; E4 under a minute.
- Section 12 (queue 06 item 6) has its own commands.

These are structural checks, not legal advice.

## 12. Queue 06 item 6: the 12 groups, and the pilot's 276 and 7

Queue 06 item 6 asks for two comparisons that sections 1 to 11 (queue 05 item 8) did not make. The four checkers it names, `amendments.py`, `repealed.py`, `alignment.py` and `timeline.py`, already ran with `--check` in section 1, all rc 0. Their results depend only on Astra's tree, the corpus and the pinned Claude archives, so they were not run again.

`docs/review/astra_35b8fd4_groups.py` (new) reads Astra's committed `alignment.json` and `repealed-provisions-001.json` at 35b8fd4, taken with `git show` into scratch. It also reads the corpus XML and Claude's pilot report. Its output is `results/review/astra-35b8fd4-groups.json`, with names, ids, labels, statuses and at most 160 characters of a note or heading. It ran with rc 0 in 6.0 s, peak 0.29 GiB.

### 12.1 The 12 repeated-label groups that disagree

Astra's E4 checks Claude's 213 `parallel-text` duplicate groups member by member (`claude_groups`). The script reproduces Astra's tally: 201 have the same labels in the same order and the same element counts, 3 differ in counts only, and 9 differ in both. Every group has two members.

For each of the 12, the script reads both members in the corpus XML: the element and its ancestors with their `deletion-status` and `xml:lang`, the heading, the member's own history notes, and its container's run of section labels. It gives Claude's row too: kind, statuses and parallel runs.

| Groups | Astra | What the XML holds | Which side is right |
|---|---|---|---|
| Fisheries Act 1996 (act_public_1996_88), ss 186JA, 186JB, 186JC, 186JE, 186JF, 186JG, 186JH (order and counts differ) and 186JD, 186JI (counts only): 9 | the two members differ | Part 9A has two subparts "1A". In LMS1691521 each section is live, with its text and the note "Section 186JA: inserted, on 1 October 2026, by section 343(1) of the Planning Act 2026 (2026 No 70)". In LMS894292 the subpart and each section are marked `repealed`. Each section keeps its heading and the note "Section 186JA: repealed, on 23 December 2023, by section 6 of the Resource Management (Natural and Built Environment and Spatial Planning Repeal and Interim Fast-track Consenting) Act 2023", and its body is empty | **Astra.** These are not two texts of one provision. They are a repealed section and a later live section with the same label. Claude's kind should be reused-after-repeal |
| Local Government (Auckland Council) Act 2009 (act_public_2009_32), ss 79 and 80 (order and counts differ): 2 | the two members differ | Two Parts "6". In LMS933006, s 79 (LMS933004, "Spatial plan for Auckland") and s 80 are live: "Section 79: inserted, on 23 December 2023, by section 6 of the Resource Management (…) Act 2023". In DLM3338659, marked `repealed`, ss 79 and 80 (DLM3338660, DLM3338661) are `repealed`: "Section 79: repealed, on 24 August 2023, by section 75 of the Spatial Planning Act 2023 (2023 No 47)" | **Astra.** The same: repealed, then put back by a later Act. Claude's kind should be reused-after-repeal |
| Maniapoto Claims Settlement Act 2022 (act_public_2022_50), s 10(g) (counts only): 1 | same labels; 2 paragraphs against 3 | Two `label-para` "g", no ids, in one unnumbered subsection of s 10, both live, both inheriting `xml:lang="mi-NZ"`. The first is the Māori text ("Ka takahia e Te Karauna tō whakawhirinaki …") and quotes Wahanui's words in te reo: 2 paragraphs. The second is the English text ("The Crown broke your trust …"), which gives the same te reo words and then their English: 3 paragraphs | **Claude.** A Māori text and its English text, so parallel-text is right. Astra's count difference is real, and it is the added translation, not a different provision |

**Claude bug 6.** In 11 of the 12, Claude's kind is wrong. The parser's "sections" rule (`tools/nzlaw/parse_xml.py`, the parallel-text comment and the marking after the walk) gives a parallel run to two containers that hold the same run of section labels. It does not look at their status. `duplicate_kind` then lets parallel-text win before the status rules. Here the two containers are a live subpart or Part and a repealed one with the same label.

Of Claude's 213 parallel-text rows, 202 have all members live, and 11 pair a live member with a repealed one. Those 11 are exactly these 11 groups: Astra agrees with no mixed-status row. If parallel-text needed equal statuses, `duplicate_kind` would make the 11 reused-after-repeal (the script's `kind_without_the_parallel_run`). Parallel-text would go from 213 to 202, and reused-after-repeal from 459 to 470. That is not changed here, because the brief asks for the verdicts. Duplicate labels are report-only, and item 7's te reo Lean claims use Astra's tagged pairs, not these groups.

### 12.2 The pilot's repealed and expired references against E5

The 25 pilot files are byte-identical to their corpus copies, so Astra's E5 rows whose citing work is a pilot Act compare directly with Claude's pilot report. That report is at this tree, with the corpus index. The script counts E5's revoked with repealed and its spent with expired, as Claude's report does. Rows are joined by citing work, reference kind (`intref`, `extref`) and target id, as multisets.

| | Repealed | Expired |
|---|---:|---:|
| Claude's pilot report | 276 (272 internal, 4 external) | 7 (all internal) |
| &nbsp;&nbsp;at a live citing site | 261 | 6 |
| &nbsp;&nbsp;at a repealed or expired citing site | 15 | 1 |
| Astra's E5 rows from the 25 | 418 (417 repealed, 1 revoked) | 7 |
| &nbsp;&nbsp;target in the 25 | 261 | 6 |
| &nbsp;&nbsp;target in a work outside the 25 (all `extref`) | 157 | 1 |
| both | 261 | 6 |

- **Where both look, they are identical.** Claude's rows at live citing sites are, as multisets, exactly Astra's rows whose target is in the 25: 261 and 6.
- **Claude only (15 + 1): the citing site is deleted.** Claude lists references from repealed or expired provisions too, with `site_status`. E5 has none of them. The 16 are in 9 pilot Acts, 6 of them in the Income Tax Act 2007.
- **Astra only (157 + 1): the target is outside the 25.** In the pilot report the target's instrument is not loaded, so Claude does not read its status. All 158 are in Claude's unverified list as "target id in an unloaded corpus instrument". The corpus report checks them (section 6). Astra's one revoked row is one of them: an `extref` of the Legislation Act 2019 to a revoked Part of SR 2021/246.

So the 276 and 7 differ from E5 by scope only, with no disagreement on any reference both read.

To reproduce, with `C`, `P` and `W` as in section 11 and the corpus index `IDS.json.gz`:

```sh
git show 35b8fd4:results/astra/alignment.json > "$W/alignment.json"
git show 35b8fd4:results/astra/repealed-provisions-001.json > "$W/repealed-provisions-001.json"
python3 tools/ingest.py "$P/xml" -o "$W/pilot-norm"
python3 tools/report.py "$W/pilot-norm" --corpus-index IDS.json.gz -o "$W/pilot-rep"
python3 docs/review/astra_35b8fd4_groups.py "$C/xml" "$P/xml" "$W/alignment.json" \
    "$W/repealed-provisions-001.json" "$W/pilot-rep/report.json" results/review/astra-35b8fd4-groups.json
```

These are structural checks, not legal advice.
