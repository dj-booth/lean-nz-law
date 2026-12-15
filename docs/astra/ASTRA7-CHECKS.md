# ASTRA7 XML hand checks

Structural checks only, never legal advice. These are deliberately selected disagreements, including rare structures. They do not estimate error rates.

I inspected each start tag and its enclosing elements in the downloaded XML, plus the relevant labels, metadata or note children. The comparison side is the normalized JSON adapter for Claude `82bed04`. In the table, **N** marks a file newly admitted at that revision, **P** a previously admitted file and **R** the remaining refusal. The ordinal is Astra's one-based position within that record type and file. Byte offsets start at zero in the original file. The [source replay](../../tools/verify/extract_review.py) checks every locator against the [diff](../../results/astra/extract-diff/diff-summary.json) and raw XML.

| # | Set | File | Class | Ordinal | Byte | Observation |
|---:|---|---|---|---:|---:|---|
| 1 | N | act_public_1858_38_en_2007-09-03.xml | note missing | 1 | 4901 | DLM128422 sits under preamble-block DLM128421. Its 1964 No 27 citation has no enclosing prov. The adapter has only provision histories. |
| 2 | N | act_public_1858_38_en_2007-09-03.xml | provision host differs | 3 | 59878 | DLM128433 is in Schedule II under conv.end. Claude counts it as host. Astra excludes the enclosing convention end even when it contains another schedule. |
| 3 | N | act_public_1871_24_en_2007-09-03.xml | ref site differs | 33 | 119278 | Arbortext DLM615637 has an intref pair targeting DLM128973. Both retain that target. The adapter has no site ID and Astra uses schedule DLM128968. |
| 4 | N | act_public_1871_24_en_2007-09-03.xml | note missing | 17 | 123653 | DLM128972 annotates form DLM128970 in Schedule 2. No prov encloses the note. |
| 5 | N | act_public_1874_34_en_2007-09-03.xml | note identifiers differ | 1 | 4256 | DLM129604 prints 1882 No 4(L). Astra preserves the local qualifier. The adapter returns an empty list. |
| 6 | N | act_public_1874_41_en_2007-09-03.xml | note identifiers differ | 2 | 13588 | DLM129670 gives 1882 No 91, 1908 No 91, 1927 No 37 and 1957 No 87. The adapter retains the first of four identifiers, titles and dates. |
| 7 | P | act_public_1876_86_en_2021-10-28.xml | note titles differ | 39 | 24904 | DLM131938 marks both “35 to 52” and “Harbours Act 1878” as amending-leg. The first field alone is a section range. Astra records both as tagged. |
| 8 | P | act_public_1885_33_en_2018-11-12.xml | note identifiers differ | 1 | 4922 | DLM132651 prints 1996 No 2 (P). The adapter has no identifier. The private qualifier survives in Astra. |
| 9 | P | act_public_1885_33_en_2018-11-12.xml | note missing | 24 | 76130 | DLM6969903 is in skeleton.act under prov LMS10302. This note does have a provision parent, outside the operative text. |
| 10 | N | act_public_1886_42_en_2007-09-03.xml | note dates differ | 2 | 8099 | DLM133418 gives 16 September 1889 and 10 July 1967. The structured date in the adapter is the first. |
| 11 | N | act_public_1896_21_en_2007-09-03.xml | ref site differs | 1 | 2453 | DLM624602 is an Arbortext leg-title pair targeting DLM269031 inside insertwords. Claude uses prov DLM134231 and Astra the inner def-para DLM134236. |
| 12 | P | act_public_1908_112_en_2013-07-01.xml | file metadata differs | 1 | 38 | Act DLM170781 has no direct xml:lang. Claude reports the effective default en-NZ and Astra records null at the root. |
| 13 | N | act_public_1924_55_en_2007-09-03.xml | ref host differs | 508 | 1816374 | DLM681485 carries an intref pair to DLM199933 under Schedule C in conv.end. Both recover the target. Only Claude marks this link host. |
| 14 | N | act_public_1931_32_en_2021-10-28.xml | ref site differs | 186 | 184668 | Extref DLM5218604 is nested in schedule.amendments.group2 DLM5040844. Claude chooses schedule DLM5040826, Astra the group. |
| 15 | N | act_public_1955_94_en_2007-09-03.xml | note provision differs | 18 | 164981 | DLM293824 is in a definition in subsection 4 of DLM293817. The subsection has no ID. The adapter has null. Astra names the containing section. |
| 16 | P | act_public_1981_35_en_2026-10-23.xml | ref host differs | 1684 | 1250879 | Extref LMS1700082 is under insertwords within a form signature-block. Astra excludes the block. Claude includes the link. |
| 17 | P | act_public_1998_115_en_2010-10-01.xml | provision label differs | 10 | 5134 | DLM18066 has label 1 in inserted Schedule M under 2(2). Claude restarts the path at 1. Astra preserves 2/2/1. |
| 18 | N | act_public_2004_83_en_2010-11-01.xml | note provision differs | 2 | 153518 | DLM3372764 names 43ZZH(2) and sits in inserted prov DLM315653, 43ZZH. Claude associates it with outer prov DLM315529, section 5. Astra takes the nearest prov. |
| 19 | P | act_public_2004_90_en_2026-02-17.xml | provision host differs | 1324 | 455251 | The label-para under section 139 itself has skeleton=yes. Astra excludes it. Claude marks it host. |
| 20 | N | act_public_2005_84_en_2022-04-12B.xml | language record differs | 1 | 1123 | Preamble-block DLM359214 declares mi-NZ directly. The adapter has no element language list. |
| 21 | N | secondary-legislation_pco-drafted_1901_531_en_1901-06-14.xml | ref site differs | 2 | 9117 | Extref to DLM195097 is in issue-authority under promulgation. Both exclude it. Claude gives end DLM1115 and Astra uses the promulgation site, which has no ID. |
| 22 | N | secondary-legislation_pco-drafted_1949_112_en_2007-09-03.xml | ref host differs | 5 | 6263 | Leg-title DLM450288 to DLM141134 is in the end signature-block. Claude includes it. Astra excludes the block. |
| 23 | N | secondary-legislation_pco-drafted_1958_46_en_1981-10-01.xml | ref site differs | 13 | 16428 | Extref to DLM292355 is under explnote DLM12180 within end DLM12179. Both exclude it. Astra picks the inner ID. |
| 24 | N | secondary-legislation_pco-drafted_1970_84_en_1970-02-05.xml | provision host differs | 1 | 11604 | The label-para is inside a signature-block under end DLM32151. Claude includes the paragraph and Astra excludes it. |
| 25 | N | secondary-legislation_pco-drafted_1999_238_en_2013-07-01.xml | ref host differs | 47 | 30223 | The extref to DLM294857 sits in struckoutwords in form EA 4. Claude counts a host link. Astra retains the link as non-host. |
| 26 | N | secondary-legislation_pco-drafted_2008_180_en_2008-06-25.xml | ref site differs | 13 | 45544 | Inside an explanatory table, DLM1415961 is an Arbortext intref to DLM1403207. Both exclude it. The adapter site is null and Astra names explnote DLM1403217. |
| 27 | N | secondary-legislation_pco-drafted_2009_282_en_2026-01-01.xml | provision host differs | 76 | 43066 | The paragraph is in a signature-block inside Schedule 2 form DLM2375729. Astra excludes that block even outside end. Claude includes it. |
| 28 | R | secondary-legislation_pco-drafted_2016_225_en_2026-09-04.xml | id missing | 4816 | 1892674 | The quote.in DLM6955623 actually carries href DLM6174502 inside insertwords and citation in form DLM6953109. Claude refuses the file. Astra retains the ID and flags the unexpected href separately. |
| 29 | N | secondary-legislation_pco-drafted_2023_210_en_2023-08-28.xml | language record differs | 604 | 246408 | An explnote.subhead2 inside LMS883617 explicitly sets mi-NZ. Astra records it despite the non-host context. The adapter cannot locate this tag. |
