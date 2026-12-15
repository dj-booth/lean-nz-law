# Amendment links and dates

Structural checks only. This is not legal advice.

## Reading the results

[amend.json](../../results/astra/amend.json) indexes the defect and reconciliation tables. Each page is JSON with a notice and rows. The note ordinal is one-based in its source work. Where a provision link occurs outside history the ordinal counts amending-provision elements. The optional `--ledger` export records every work decision locally. Excerpts are normalized opening text, truncated at 220 characters.

Astra builds a title, series and ID index from the raw corpus. It first classifies each name, then each link. A single title can cover multiple links. Equal lists pair in order. Unequal lists with multiple names stay separate. An empty note contributes to the note count. It cannot supply a link. The unmatched-title breakdown repeats the earlier adjacent-number rule so it can be compared directly to chains.json. The main check also accepts LI references and annual suffixes.

A nonembedded ID owner has priority when consistent with the annual number and exact normalized title. Incompatible signals or multiple remaining owners are conflicts. The number match uses the manifest work series. Local and private suffixes stay separate. Title-only includes titles without an identified owner. A missing annual work is a review row. A manifest entry without downloaded XML is coverage only.

For a loaded work the href must reach a host provision or item. A unique body address, then a scheduled one, can supply separate label evidence if the ID fails. A parsed pinpoint descends through numbered children at each level, including parentheses such as 12(3)(a). An omitted intervening level, consolidation summary or PDF does not verify the full path. A deleted target needs a later dated whole-provision note before the checker calls its deletion later. A bare deletion marker cannot establish that sequence. A mismatch can reflect an editorial summary, an omitted level or a later change. It is not proof of a drafting error.

The chronology check uses the full address up to the operation within its enclosing provision, item, Part, schedule or body. It keeps source order, treats ties as neutral and records each direction change with the chain's dates and note IDs. A consistently descending list is monotone. Multi-date, undated and unaddressed notes are excluded from this comparison. No effective dates are inferred.

Astra freezes independent href votes before opening Claude’s 1177a5c comparison index. Unanimous votes require exactly one annual identifier in each contributing note. Confirmation means the same href and annual identifier. It does not establish ownership or presence. For example, the four LMS265638 votes agree on LI 2021/247, while their target is in 2019/59. The independent work check retains conflicts. The [1177a5c review](REVIEW-CLAUDE-1177a5c.md) describes both this case and DLM2226641.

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
