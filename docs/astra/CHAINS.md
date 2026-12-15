# Amendment links and dates

Structural checks only. This is not legal advice.

## Reading the results

[amend.json](../../results/astra/amend.json) indexes the defect and reconciliation tables. Each page is JSON with a notice and rows. The note ordinal is one-based in its source work. Where a provision link occurs outside history the ordinal counts amending-provision elements. The optional `--ledger` export records every work decision locally. Excerpts are normalized opening text, truncated at 220 characters.

Astra builds a title, series and ID index from the raw corpus. It first classifies each name, then each link. A single title can cover multiple links. Equal lists pair in order. Unequal lists with multiple names stay separate. An empty note contributes to the note count. It cannot supply a link. The unmatched-title breakdown repeats the earlier adjacent-number rule so it can be compared directly to chains.json. The main check also accepts LI references and annual suffixes.

A nonembedded ID owner has priority when consistent with the annual number and exact normalized title. Incompatible signals or multiple remaining owners are conflicts. The number match uses the manifest work series. Local and private suffixes stay separate. Title-only includes titles without an identified owner. A missing annual work is a review row. A manifest entry without downloaded XML is coverage only.

For a loaded work the href must reach a host provision or item. A unique body address, then a scheduled one, can supply separate label evidence if the ID fails. A parsed pinpoint descends through numbered children at each level, including parentheses such as 12(3)(a). An omitted intervening level, consolidation summary or PDF does not verify the full path. A deleted target needs a later dated whole-provision note before the checker calls its deletion later. A bare deletion marker cannot establish that sequence. A mismatch can reflect an editorial summary, an omitted level or a later change. It is not proof of a drafting error.

The chronology check uses the full address up to the operation within its enclosing provision, item, Part, schedule or body. It keeps source order, treats ties as neutral and records each direction change with the chain's dates and note IDs. A consistently descending list is monotone. Multi-date, undated and unaddressed notes are excluded from this comparison. No effective dates are inferred.

Astra freezes independent href votes before opening Claude’s 3a6ed75 comparison index. Both have 43,324 pairs, all in common. Unanimous votes require exactly one distinct annual identifier (Act, SR, LI or SL) in each contributing note. Confirmation means the same href and annual identifier. It does not establish ownership or presence. For example, the four LMS265638 votes agree on LI 2021/247, while their target is in 2019/59. The independent work check retains conflicts. The [1177a5c review](REVIEW-CLAUDE-1177a5c.md) describes both this case and DLM2226641.

## ASTRA9 · Dates with additional text

The earlier **37** came from the [25-file pilot](AMEND.md#pilot-transcript). Its filter counted every `parse_day` mode except `standard`, including 32 close-of-day forms, one application condition and four empty elements. That figure cannot be used as the full-corpus count. Replaying the pilot gave the same 37 and zero review rows.

The full filter visits every `amendment-date` once in document order, joins descendant text, removes U+FEFF and collapses whitespace including no-break spaces. Let `D` be one or two digits, a full English month and a four-digit year separated by spaces, checked as a calendar day. The [parser](../../tools/nzlaw/amend.py) requires a whole-string match. The [form inventory](../../results/astra/amend.json) in `date_forms` preserves the collapsed text, ISO day or null, mode and count for all 55 nonstandard strings. The canonical note stream retains the original sequence of date strings. A tagged date takes precedence over fallback prose.

| Whole element after collapsing spaces | Elements | Newly parsed |
|---|---:|---:|
| D | 186,380 | 0 |
| `close of D` or `the close of D` | 458 | 0 |
| `on D` | 13 | 13 |
| `D (applying in relation to …)` | 5 | 0 |
| `D (applying with respect to …)` | 17 | 17 |
| `D (applying for …)` | 1 | 1 |
| `D (effective for …)` | 3 | 3 |
| `D,` | 4 | 4 |
| `D)` | 1 | 1 |
| `at 11 pm on D` or `at 4 pm on D` | 2 | 2 |
| Empty | 12 | 0 |
| Other unusable strings | 6 | 0 |
| **All** | **186,902** | **41** |

I checked every distinct nonstandard string. Of the 504 date-plus-text elements, **46** fall outside the close-of-day forms. Five already parsed. The 26 parentheticals comprise 23 beginning “applying” and three beginning “effective”. The 29 August 2011 condition repeats that day in prose. It contributes one date. The clock forms are 11 pm on 19 October 1974 and 4 pm on 29 April 2009. The text preserves the time. The comparison uses only the day. The six remaining nonempty strings are `5 October 20212`, `April 1949`, `Section 120O`, `Section 7`, `Section 9` and `amended`. No year correction or day was inferred.

The old E3 filter removed the close-of-day prefix and only the “applying in relation to” suffix before matching D. It left 47 nonempty inputs unparsed, including the six unusable strings. With the expanded filter, undated notes fall from 254 to 213 and adjacent comparisons rise from 21,735 to 21,755. The 934 mixed chains and 1,254 turns are unchanged. One more target has a later deletion recorded (2,339). The separate full-corpus `tools/amend.py` run drops from 59 unusable dates to 18 and increases assent comparisons from 141,757 to 141,773. Its title and link associations differ from the timeline bindings.

The [timeline](../../results/astra/timeline.json) gains 17 comparable bindings, from 172,093 to 172,110. The new pre-assent example is Act 1968/36, section 21(3), note DLM388110. Its “with effect on” wording encloses the tagged `1 July 1989)`. The following untagged text gives 26 July 1989, also the assent date of Act 1989/44, whose section 86 is DLM163175. The tagged day enters the earlier-date count. The wording keeps the note outside the 299-row review subset. This is a markup observation only.

## Twenty source checks

I selected five examples across the initial date screen, five provision misses, three label mismatches, three subdivision misses and four missing works. I reopened each source note by ordinal, compared the ID and words, and then checked the preceding note, actual target and child labels, or annual series and title in the manifest. Several rows in the initial screen prompted a narrower final rule. These checks test the boundaries of the method and cannot estimate a corpus error rate.

| Source note | What the source and target show |
|---|---|
| DLM5410931 | Section 53 goes from 28 October 2021 to 1 July 2013. This step alone fits newest first. |
| LMS150233 | The preceding 2019 note concerns indigenous freshwater fish. The 2018 note concerns infringement fee. They have separate definition addresses. |
| DLM6757938 | Section 7(3) has 2 March 2018 before 1 March 2016. One descent is insufficient for a reversal. |
| LMS253749 | The two section 44(3) repeals refer to the 2023 and 2019 Rugby World Cup amendments, in that order. |
| LMS1661408 | The October 2026 note is about a site of cultural significance. The August note is about a wastewater treatment plant. Different terms. |
| DLM152617 | DLM226854 names the root of SR 1997/2. Rule 3 is in the schedule and has a numbered subdivision. |
| DLM152622 | Same root, different citation. Rule 5 is among the nine scheduled rules. |
| DLM216281 | DLM226836 is an empty body in SR 1997/1. Rule 3 sits under the convention body in a schedule. |
| DLM2685605 | Clause 5(5) points to the root of SR 2009/350. Its XML refers out to a PDF. |
| DLM2685902 | Clause 5(8) has the same external document limitation. No provision tree to inspect. |
| DLM175098 | The note says section 13(10) of 1916/14. DLM188763 bears label 16. |
| LMS1696947 | The note says section 57 of 2026/7. LMS1015591 bears label 55. |
| LMS1430790 | The note says section 30(1) of 2024/28. LMS962313 bears label 4. |
| DLM329763 | Section 41 of 2004/102 has an incorporation summary. The cited (5)(a) is unavailable. |
| DLM2395989 | Section 83 of 1993/65 describes an amendment to section 166. There is no direct numbered (2) in this version. |
| LMS1579994 | The words cite 87(m). DLM7298379 has (m) under (1). This is indirect evidence. |
| DLM8913 | Wildlife amendment SR 1965/70 has neither an annual nor a title entry in this manifest. |
| DLM74935 | No match for the Denmark double-taxation amendment SR 1985/111 by number or title. |
| DLM2965505 | No number or title match for the fisheries amendment SR 1993/280. |
| DLM69582 | No number or title match for Medicines Amendment Regulations SR 2002/134. |

See [reproduction and counts](SUMMARY.md).

## Addendum · Dates and deletion evidence

Structural checks only, never legal advice.

The [timeline](../../results/astra/timeline.json) reads all 8,890 works. Its tables contain **187,952 bindings** across 186,767 notes. Each of the 176,390 amending-provision occurrences inside notes gets a row. A name without a bound reference gets its own row. A note without either gets one null binding. The 228 amending-provision occurrences outside history remain in the original census.

### Looking up a row

The manifest gives each table’s columns and ordered pages. Start with the [first page](../../results/astra/timeline-rows-001.json) or use the lookup below. Join on source work, history-note ID and href. One note has no ID and uses its one-based document ordinal prefixed with `#`. Some triples repeat, so retain the one-based binding number within the note. The target index is zero-based across the concatenated [date rows](../../results/astra/timeline-dates-001.json). Null means there was no unique loaded work to check. The [examples](../../results/astra/timeline-examples-001.json) preserve excerpts for early dates other than first-valid alone and for direct deletion discrepancies. The [reverse check](../../results/astra/timeline-missing-001.json) uses the marked element’s own ID or ordinal because there may be no note.

```sh
jq -c '.rows[] | select(.[0]=="act_public_2007_97" and .[1]=="DLM4985808" and .[2]=="DLM2226641")' results/astra/timeline-rows-*.json
jq '.pilot.exceptions' results/astra/timeline.json
```

### What the dates support

The date table records assent for 2,992 Acts, signature for 5,422 instruments and first-valid metadata for all works. A single explicit cover date, an unqualified whole-work commencement clause or a supported same-day or next-day assent formula supplies a commencement date for 4,810 works. A nested quotation cannot set that date. In SR 2012/100 the operative clause gives 1 January 2013 and a quoted amendment gives 1 January 2009. Conditional dates, staged dates and unsupported wording remain undetermined. Commencement differs from first-valid in 1,087 works. Many first-valid dates concern the available electronic version.

| Evidence for amending work | Comparable bindings | Note earlier | Same day | Later |
|---|---:|---:|---:|---:|
| Assent | 141,513 | 331 | 17,064 | 124,118 |
| Signature | 27,772 | 12 | 57 | 27,703 |
| Commencement | 51,578 | 117 | 51,076 | 385 |
| First-valid metadata | 172,110 | 30,326 | 88,557 | 53,227 |

These counts overlap. A further 15,517 bindings have no unique loaded work and 325 with a work have no single usable note date. Retrospective wording can explain earlier dates. The checks do not decide the legal date of effect. Source-order chains use the earlier E3 address and anchor rule. Equal days are neutral. The 934 mixed chains still have 1,254 direction changes. Each event that changes direction has a turn flag on all its bindings. Count turns once per note.

### AUDIT-6 · Reading early dates and direction changes

These are descriptive observations. Use the timeline's `retrospective` and `address_kind` fields for every binding. “Yes” means the full normalized note says “with effect on” or “applying for”. This is a wording test only. The checker takes the tagged day, which usually marks the operation. See DLM388110 above for an exception. A heading or crosshead named in the amended address takes priority. A Schedule address or a note inside a Schedule comes next. Section covers other body addresses, including regulations.

| Observation | Yes, heading | Yes, section | Yes, schedule | Other, heading | Other, section | Other, schedule | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Before assent | 3 | 32 | 0 | 7 | 238 | 51 | 331 |
| Before signature | 0 | 0 | 0 | 0 | 11 | 1 | 12 |
| Before commencement | 0 | 1 | 0 | 8 | 105 | 3 | 117 |
| Direction changes | 53 | 51 | 2 | 473 | 550 | 125 | 1,254 |
| Assent review subset | 1 | 3 | 0 | 7 | 237 | 51 | 299 |

The only potential date defects flagged for review are the 299 bindings before the amending Act's own assent with no “with effect” phrase. That phrase is broader than “with effect on”. Four review rows say “applying for”. Other retrospective language and staged commencement remain possible. The examples table identifies this subset with `assent_review`. The [20 further source checks](TIMELINE-CHECKS.md) include “as from”, alternate application wording and two unusual year gaps. The inversion entries in E3's historical defect pages describe changes in source ordering. To count them once in the timeline, select `turn = 1` and `binding = 1`.

### Deletion evidence

The checker reads the first operation and looks for an exact enclosing provision, part, subpart, item or schedule, then follows individually numbered children when present. It accepts a simple legacy “Section 6 was repealed” form and leaves ranges, headings, qualified addresses and nonunique paths unresolved. Of 32,784 deletion operations, 22,334 have the same direct status, 10,368 lack a unique address, 71 are unmarked, six have a different direct status, three inherit status and two have possible reuse. A direct-status difference can coexist with a deleted ancestor.

In the reverse direction, 25,154 directly marked host elements in those numbered classes include 2,882 without a matched note. Of these, 1,663 have a direct deletion note at another or unresolved address, 41 have other direct history and 1,178 lack direct history. Group or parent notes can cover several children. This is a coverage screen, including where the direct note is absent.

### Pilot reconciliation

The join matches raw occurrences in source order to archived reference IDs and hrefs, then consumes the corresponding source keys with multiplicity. All 30,371 history-block links at 79fb26a rejoin. The separate provision audit takes the first link in each normalized provision note and requires one identifier occurrence. Its 28,206 rows yield 27,740 matches, seven mismatches, 292 nowhere and 167 without exactly one identifier (including SL in the pattern). The latter include LMS1588717, where the same identifier occurs twice.

Six mismatches are common to both lists. The seventh provision mismatch is ITA s IQ 3, DLM4985808 → DLM2226641. The note names 2009/34 and the raw holder is 2009/63. Claude's strict index leaves that copy unparsed. Conversely, Claude’s seventh fault, LMS599194 → LMS265638 in 2002/84, belongs to a subpart. The eight keys, Claude reference positions, named works and holders are in `pilot.exceptions`.

### Twenty source checks for the addendum

I selected the first three contrasting cases for each date source and deletion outcome below and both reuse candidates. I read each note in the source, compared dates with the target work’s XML or checked the subject’s direct and enclosing deletion attributes. The sample is purposive.

| Notes | Observation |
|---|---|
| DLM6510829, DLM142134 | Both give 1 July 1989. The Public Finance Act records assent on 26 July. |
| DLM188784 | The note gives 7 August 1916 and cites a 1917 Act with assent on 30 October 1917. |
| DLM205675, DLM205678, DLM205697 | Two subsections and Schedule 3 use “as from” 1 January 1971. The cited Act records 9 December 1971 for both assent and commencement. |
| DLM1947600, DLM1697501, DLM4675400 | The note dates are 1 March 1955, 1 January 1983 and 20 June 1960. The instruments record signatures on 4 April 1955, 5 March 1984 and 18 December 1969. |
| DLM338248, DLM4430297, DLM317100 | Section 24 says expired and is marked repealed. Section 312L has a not-in-force marker under a repealed parent. Section 182 expressly describes repeal after expiry. |
| DLM1015073, DLM1015234, DLM4185025 | Sections 416, 563 and 14 each have an unmarked provision under a repealed parent. |
| LMS1624781, DLM216419, DLM216421 | Section 56 and Schedules 1 and 2 have repeal notes and lack their own deletion attribute. |
| LMS1564263, DLM7225562 | Section 2(2) has a 2021 repeal and 2025 insertion. Section MB 14 has insertion and repeal notes dated the same day in 2017. |

## AUDIT-6 · Work conflicts

All 123 [conflict rows](../../results/astra/amend-defects-002.json) retain the original ID holders, annual and normalized title candidates. The `class` column separates three explanations. These observations describe incompatible evidence, with no inferred correction to the source.

| Evidence | Format variant | Private Act | Mismatch | Total |
|---|---:|---:|---:|---:|
| Holder present | 3 | 3 | 58 | 64 |
| No holder | 5 | 0 | 54 | 59 |
| Total | 8 | 3 | 112 | 123 |

- An Act-style annual identifies a format variant only when its year and number resolve to the unique secondary work named by the title and any holder agrees. Radiocommunications (2005 No 171) qualifies three times. The same title with (2005 No 17) fails the number check.
- The three private Act notes DLM4107041–43 cite Te Runanga o Ngai Tahu Act 1996, 1996 No 1 (P). DLM373324 belongs to the public Conservation Amendment Act 1996.
- Among the **59 without holders**, 58 have annuals. Only five qualify as variants. DLM7214916–20 name Health Entitlement Cards Amendment Regulations 2017 and give (2017 No 29). The title resolves to secondary 2017/29. DLM7117609 is absent, so that link remains unverified. The others comprise 47 Act-style annuals with inconsistent Act titles or numbers, six secondary annuals with different medal records and one ambiguous title without an annual (DLM134256). These 54 residual mismatches cannot demonstrate a wrong link. Across all 59, 52 rows lack an href and seven have an absent target.
- Even with a holder, a mismatch may concern the printed annual alone. Gas Governance gives SL 2023/289 while the title and holder agree on 2022/289. [Regression cases](../../fixtures/astra/work-conflicts.json) also cover Tariff SR 2008/221 pointing to Act 2008/62, Gambling SL 2023/83 pointing to 2023/82, and the Animal Welfare Amendment Act 2010 pointing to the 1999 Act.
