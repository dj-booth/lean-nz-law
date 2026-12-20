# Claude numbering review at fcf050a

Paths in angle brackets (`<pilot>`, `<corpus>`, `<local>`) are local folders outside the repository: the 25-document pilot, the downloaded corpus, and other local files.

Structural checks only, never legal advice.

**All 72 pilot groups and 1,134 corpus groups reproduce.** Claude’s 412 live groups and Astra’s three within-language groups use different units. Of the 412, 373 involve at least one paragraph or subprovision and 34 have no direct provision number. Of the remaining five, three match C4 exactly by work and member positions. One groups Building Code provisions by the generic label “Clause”, although the headings supply distinct codes. The last groups two bracketed versions of Public Bodies Leases Act 1969 Schedule 1 clause 17 separated by “or”.

[Machine-readable results](../../results/astra/review-claude-fcf050a.json) · [Twenty XML checks](#twenty-xml-checks) · [Pilot comparisons](#per-act-counts) · [Mutations](#mutations) · [Requests](REQUESTS.md#numbering-review-at-fcf050a)

## What changed

The automatic save c88297e contains the parser, reporting and test changes. Its child fcf050a adds a re-check to `docs/PILOT-claude.md`. The two snapshots have identical executable content. Each passed its 52 Python tests and default Lake build. The same indexed pilot report and the same 50 mutation results came back from both trees. This build tests the checked-in fixtures. It supplies no peak memory measurement for a split pilot check.

Against the [earlier replay](REVIEW-CLAUDE-bb6f038.md), the language key separates 338 bilingual pairs. Of the other 93 earlier groups, 21 live paragraph groups disappear under the definition and lead-in rules. The remaining 72 groups have at most one active member each. The independent review reconstructs numbering from XML, including heading changes, sibling definition boundaries, list restarts and language. It compares the duplicate scopes and member IDs with the pilot report. It also matches every reported pilot row, including kind and cascade, against the whole-corpus duplicate pass.

## Corpus findings

The review runs Claude’s parser and duplicate check in an isolated process, one XML document at a time. A second reader maps the normalized member ordinals back to raw host elements, including those lacking IDs. It verifies group IDs, labels, language and inherited statuses. All 412 live rows in 112 files are under `duplicates.live` in the JSON. Each has its source file, one-based element positions, scope, classification and C4 comparison. The 213 parallel-text groups have a repeated numbering shape. Language equivalence remains undetermined.

The six categories below use XML ancestry and an explicit marker rule. Claude’s rough note-mark count of 155 is not reproducible from the narrative alone. The explicit rule here yields 148, including repeated boxes, bullets and dashes. Quoted numbers and parenthesized numerals remain in their source containers. The separate explanatory-note category catches 44 rows, including the collision between regulation 1 and the Minister’s reasons in SR 2018/154. The totals agree even though the classification boundaries differ.

In the [selected XML checks](#twenty-xml-checks) I found six true structural duplicates, twelve tool errors and two undetermined cases. Three true duplicates are below C4’s provision level. They are consecutive (jn) labels in the Summary Proceedings Act, consecutive (gd) labels in the Family Court Act and consecutive (5) subprovisions in the Charities Act. A live row alone cannot establish a drafting error.

## Coverage and remaining issues

Both revisions met **28 of the original 34** expectations. M27, M29 and M30 now pass. M6, M12 and M13 still lack integrated findings for whole-Act, term and amendment probes. M20 misses an unloaded clash in the aggregate, M21 retains a singular holder for an ambiguous internal target and M33 lacks an unverified site-status subtotal. All eight new pairs pass. They exercise head6, id-less headings, preambles, preamble blocks, sibling definitions, lead-ins and both parallel shapes. The controls require the same-scope duplicate to remain visible.

The last visible offline tip was fcf050a. Neither revision includes the item 7 fail-closed corpus run or an ITA check-module split. The existing parser refuses just SR 2016/225, where `quote.in` DLM6955623 carries an href. That element/attribute pair appears in [markup.json](../../results/astra/markup.json). The index retains the file’s IDs. The duplicate count covers the other 8,889 files. A gate-specific refusal comparison and Linux peak RSS for a split module remain unmeasured.

## Reproduction

Run the [SUMMARY commands](SUMMARY.md#reproduce-the-checks) with the local corpus and pilot. To replay only this review from the original objects, use the following command. For a replayed history, supply `--archives` as described in [the archive instructions](SUMMARY.md#d2--replay-from-extracted-trees). This review requires just the two trees below.

```sh
python3 -B tools/verify/review.py <corpus> <pilot>/xml --revision fcf050a --check
```

The check compares JSON and generated tables byte for byte. The twenty decisions are manual inputs in [duplicate-checks.json](../../fixtures/astra/duplicate-checks.json). Source positions, excerpts, counts and the joins to those decisions regenerate from the snapshot.

<!-- generated tables -->

## Pinned input trees

| Original commit | Verified tree | Python tests | Lake build |
|---|---|---|---|
| `c88297e368cb59fdbe1163e39516fa561d18e1b0` | `778b2abad4de9ec73132a544b6e62b026b595848` | 52 | passed |
| `fcf050ad0a417ea4c2e889796123dcacd57c468c` | `8bf0e36b14303c41b18f62ad3fc0813d21389d68` | 52 | passed |

## Duplicate groups

Counts are groups of repeated numbers. Reference-site filters apply to the pilot reference tables below.

| Scope | All | live | reused-after-repeal | all-repealed | parallel-text |
|---|---|---|---|---|---|
| pilot | 72 | 0 | 61 | 11 | 0 |
| corpus | 1134 | 412 | 459 | 50 | 213 |

### Classification of live rows

Assign one category per row, in table order. A note mark is a label beginning with an asterisk or dagger, or a checkbox, bullet or dash used alone. For forms, explanatory notes and schedules, any member with that ancestor qualifies. Body requires all members there. File counts can overlap. The category locates a pattern and does not decide whether a number is erroneous.

| First matching XML feature | Rows | Files |
|---|---|---|
| note-mark | 148 | 33 |
| form | 74 | 18 |
| explnote | 44 | 5 |
| schedule | 95 | 36 |
| body | 44 | 28 |
| other | 7 | 2 |

### Reconciliation with Astra C4

C4 compares nonempty direct provision numbers within language. This partition uses element positions to match each retained C4 group to a complete Claude row.

| Membership or exclusion | Rows |
|---|---|
| includes subprov or label-para | 373 |
| unlabelled provision | 34 |
| C4 within language | 3 |
| different numbering scope or alternatives | 1 |
| generic Clause heading | 1 |

### Twenty XML checks

The sample deliberately includes all three C4 matches and examples across all six categories. True duplicate means the same number occurs twice in one structural list. Tool error means the grouping conflates separate numbering spaces or treats a marker as a number. Undetermined means the markup leaves both readings open. This selection cannot estimate a corpus error rate.

Positions are one-based XML element numbers. Each pair of fragments shows the opening text of the first two members, with spacing normalized and a limit of 125 characters each. The JSON retains every member position, including larger groups.

| Instrument | Path | Category | Assessment | Reason | Source |
|---|---|---|---|---|---|
| Local Legislation Act 1932–33 | 30/a | body | tool error | Two unnumbered subprovisions introduce separate lists of loans and of powers. Each starts with (a). | #678 a the Drainage and Library Renewal £51,500 Loan, 1932, for the purpose of repaying the outstanding liability in respect of 2 <br>#698 a to raise the repayment loans, or any part or parts thereof, notwithstanding the prior repayment in whole or in part of the  |
| Law Reform Act 1936 | 1 | other | tool error | A numbered item in the long title collides with the Short Title section in the body. | #24 1 the effect of death in relation to causes of action;<br>#53 1 Short Title This Act may be cited as the Law Reform Act 1936. |
| Sharemilking Agreements Act 1937 | 19/(a)/i/• | note-mark | tool error | The same bullet precedes differently numbered options for shares. | #996 • Option 1 : All shares. Where this option is selected, the farm owner will advise the sharemilker of any change to the numbe<br>#1003 • Option 2 : Minimum required shares as stated on the dairy company&#x27;s records (ie, production-backed shares relating to this  |
| Summary Proceedings Act 1957 | 2/1/jn | body | true duplicate | Adjacent (jn) items in one definition list cite different sections. They follow (jm) and precede (k). | #532 jn section 279 of the Arms Act 2026 ; or<br>#538 jn section 38C of the Summary Offences Act 1981 ; or |
| Public Bodies Leases Act 1969 | 17 | schedule | undetermined | Two bracketed lease conditions share 17 and are separated by “or”. The XML gives no numbering rule for alternatives. | #1159 17 [ In the case of a lease under section 7(1)﻿(e) ] If the lease hereby granted is not renewed in accordance with the forego<br>#1171 17 [ In the case of a lease of farm land under section 11(b) ] If the lease hereby granted is not renewed in accordance with  |
| Age of Majority Act 1970 | (empty) | schedule | tool error | The provision wrappers have no direct labels. Text below them begins 2(1) and 8(1). | #632 2(1) The following, namely,— a every instrument (other than a will or other testamentary disposition) executed or made before<br>#707 8(1) Where any trustee is empowered or directed by the provisions of the will or other testamentary disposition executed or m |
| Family Court Act 1980 | 11/1/gd | body | true duplicate | The same paragraph lists the Wills Act and Civil Union Act as consecutive (gd) items. | #985 gd the Wills Act 2007 :<br>#991 gd the Civil Union Act 2004 : |
| Medicines Act 1981 | 5A | body | true duplicate | Two body provisions labelled 5A have distinct IDs and headings on hazardous substances and pharmacy interests. | #1637 5A Relationship with Hazardous Substances and New Organisms Act 1996 In relation to medicines that are or contain hazardous s<br>#1655 5A Meaning of holding an interest in a pharmacy 1 For the purposes of this Act, a person holds an interest in a pharmacy if t |
| Māori Television Service (Te Aratuku Whakaata Irirangi Māori) Act 2003 | 1 | other | tool error | The Māori and English recitals about Wai 11 restart at 1 inside one preamble block. | #25 1 I roto i tana Pūrongo mō Te Reo Maori (WAI 11) ka whakatauhia e te Rūnanga Whakamana i te Tiriti o Waitangi e whai mana ana<br>#45 1 In its Te Reo Maori Report (Wai 11), the Waitangi Tribunal found that the Treaty of Waitangi was directed to ensuring a pla |
| Charities Act 2005 | 31/5 | body | true duplicate | Two consecutive (5) subprovisions under 31 address an order copy and publication respectively. | #2170 5 The Board must give a copy of an order under subsection (4)﻿(b) to the Registrar of Incorporated Societies.<br>#2174 5 If the Board directs a notice under subsection (2) to be registered, it must, as soon as practicable, publish the following |
| Local Electoral Amendment Act 2006 | 1 | body | true duplicate | Title and Commencement are distinct body provisions both numbered 1. | #15 1 Title This Act is the Local Electoral Amendment Act 2006.<br>#23 1 Commencement This Act comes into force on the day after the date on which it receives the Royal assent. |
| Family Proceedings Rules 1981 | 1 | form | undetermined | Separate paragraphs address a maintenance order and a maintenance agreement. Both start at 1 and could be alternative wording. | #6919 1 A maintenance order was made on [ date ] against the respondent (and subsequently varied) in the following terms: [ set out<br>#6929 1 A maintenance agreement between me and the respondent in the following terms (and subsequently varied) was registered on [  |
| Oranga Tamariki Rules 1989 | *1 | note-mark | tool error | Starred form choices describe filing a notice or expiry of the filing time. | #3429 *1 A notice of intention to appear has been filed by each party.<br>#3438 *1 The time for filing a notice of intention to appear has expired. |
| Building Regulations 1992 | Clause | schedule | tool error | Generic Clause labels have distinct codes in their headings, beginning A1, A2 and A3. | #531 Clause A1—Classified Uses<br>#763 Clause A2—Interpretation In this building code unless the context otherwise requires, words shall have the meanings given und |
| Mental Health (Forms) Regulations 1992 | □ | note-mark | tool error | Checkboxes mark different recipients, including patient, welfare guardian and caregiver. | #297 □ the patient<br>#301 □ any welfare guardian of the patient |
| National Provident Fund (Approval of Amendments to Restructuring Proposal) Order 1993 | a | explnote | tool error | The pursuant paragraph and the explanatory note each have an (a) in different lists. | #28 a the amendments to the proposal approved by the Governor-General under section 9 of the National Provident Fund Restructurin<br>#167 a the Minister is satisfied that the amendment is necessary to correct an error in the proposal or is of a purely technical n |
| Extradition Regulations 1999 | *1 | note-mark | tool error | As in #105, *1 is a form marker. The manager and constable entries cannot establish a duplicate number. | #1789 *1 The Manager of [ name of prison or other place ] to release [ full name ] into the custody of a constable ; and<br>#1798 *1 Any constable to take [ full name ] into custody, if *he *she is not already in custody; and |
| Employment Court Regulations 2000 | To | form | tool error | The word To introduces the registrar and the respondent as separate addressees. | #4218 To the Registrar Employment Court at [ place ]<br>#4232 To the respondent |
| Electricity (Safety) Regulations 2010 | 30 | schedule | true duplicate | Distinct provisions numbered 30 under one subpart concern earthing monitors and ignition prevention. | #17057 30 Equipment to monitor earthing connection must be intrinsically safe Mining electrical equipment that monitors the continui<br>#17065 30 Preventing ignition of flammable gas All mining electrical equipment installed or used in the underground parts of the min |
| Overseas Investment Amendment Regulations 2018 | 1 | explnote | tool error | Regulation 1 is the title. Paragraph 1 in the explanatory note introduces reasons for the exemption. | #31 1 Title These regulations are the Overseas Investment Amendment Regulations 2018.<br>#4126 1 This statement sets out the Minister’s reasons for recommending the exemption regulations in the Overseas Investment Amendm |

## Per-Act counts

Every reference pair gives **all host sites / live citing sites**. A repealed or expired source drops out of the second count even when its target is live. Front matter is a subset of the first scope, counted separately below. The independent XML replay agrees with Claude on the first scope. Astra excludes front matter. These are differences in definition. Findings can overlap.

| Metric | Claude and replay, all / live | Front, all / live | Astra, all / live |
|---|---|---|---|
| intref | 29645 / 29598 | 0 / 0 | 29645 / 29598 |
| extref | 6642 / 6595 | 2 / 2 | 6640 / 6593 |
| leg-title | 2914 / 2912 | 0 / 0 | 2914 / 2912 |
| pageref | 101 / 101 | 0 / 0 | 101 / 101 |
| dangling | 1 / 1 | 0 / 0 | 1 / 1 |
| repealed | 276 / 261 | 0 / 0 | 276 / 261 |
| expired | 7 / 6 | 0 / 0 | 7 / 6 |
| mismatch | 8 / 8 | 0 / 0 | 8 / 8 |
| unverified | 5190 / 5148 | 0 / 0 | 5190 / 5148 |
| unloaded | 4425 / 4384 | 0 / 0 | 4425 / 4384 |
| nowhere | 736 / 735 | 0 / 0 | 736 / 735 |
| web | 29 / 29 | 0 / 0 | 29 / 29 |
| clash | 0 / 0 | 0 / 0 | 0 / 0 |
| named | 4 / 4 | 0 / 0 | 4 / 4 |
| unresolved | 732 / 731 | 0 / 0 | 732 / 731 |
| unloaded repealed | 158 / 157 | 0 / 0 | 158 / 157 |
| unloaded expired | 1 / 1 | 0 / 0 | 1 / 1 |

### Host references

Counts include front matter. The last column lists its nonzero contributions by metric.

| Act | intref | extref | leg-title | pageref | Front, all / live |
|---|---|---|---|---|---|
| Crimes Act 1961 | 339 / 338 | 86 / 86 | 55 / 55 | 0 / 0 | 0 / 0 |
| Treaty of Waitangi Act 1975 | 139 / 139 | 150 / 150 | 19 / 19 | 0 / 0 | 0 / 0 |
| Official Information Act 1982 | 162 / 161 | 50 / 50 | 23 / 23 | 0 / 0 | 0 / 0 |
| Constitution Act 1986 | 4 / 4 | 10 / 10 | 1 / 1 | 0 / 0 | 0 / 0 |
| Public Finance Act 1989 | 377 / 374 | 138 / 138 | 34 / 34 | 0 / 0 | 0 / 0 |
| New Zealand Bill of Rights Act 1990 | 2 / 2 | 2 / 2 | 1 / 1 | 0 / 0 | 0 / 0 |
| Resource Management Act 1991 | 4099 / 4094 | 559 / 559 | 279 / 279 | 0 / 0 | 0 / 0 |
| Companies Act 1993 | 1649 / 1647 | 228 / 228 | 137 / 137 | 0 / 0 | 0 / 0 |
| Te Ture Whenua Maori Act 1993 | 569 / 569 | 180 / 180 | 127 / 127 | 0 / 0 | extref 2 / 2 |
| Electoral Act 1993 | 1107 / 1091 | 154 / 154 | 59 / 59 | 0 / 0 | 0 / 0 |
| Employment Relations Act 2000 | 1022 / 1021 | 242 / 242 | 110 / 110 | 0 / 0 | 0 / 0 |
| Local Government Act 2002 | 1360 / 1358 | 355 / 355 | 220 / 220 | 0 / 0 | 0 / 0 |
| Property Law Act 2007 | 722 / 722 | 201 / 201 | 135 / 135 | 0 / 0 | 0 / 0 |
| Income Tax Act 2007 | 10786 / 10779 | 1342 / 1342 | 421 / 421 | 0 / 0 | 0 / 0 |
| Te Urewera Act 2014 | 274 / 274 | 96 / 96 | 61 / 61 | 0 / 0 | 0 / 0 |
| Health and Safety at Work Act 2015 | 302 / 301 | 146 / 146 | 68 / 68 | 0 / 0 | 0 / 0 |
| Te Ture mō Te Reo Māori 2016 | 192 / 192 | 195 / 195 | 50 / 50 | 0 / 0 | 0 / 0 |
| Land Transfer Act 2017 | 280 / 280 | 84 / 84 | 61 / 61 | 0 / 0 | 0 / 0 |
| Contract and Commercial Law Act 2017 | 845 / 845 | 446 / 446 | 63 / 63 | 101 / 101 | 0 / 0 |
| Te Awa Tupua (Whanganui River Claims Settlement) Act 2017 | 199 / 199 | 131 / 131 | 128 / 128 | 0 / 0 | 0 / 0 |
| Legislation Act 2019 | 262 / 262 | 175 / 128 | 17 / 15 | 0 / 0 | 0 / 0 |
| Privacy Act 2020 | 382 / 380 | 217 / 217 | 90 / 90 | 0 / 0 | 0 / 0 |
| Education and Training Act 2020 | 2073 / 2067 | 554 / 554 | 223 / 223 | 0 / 0 | 0 / 0 |
| Planning Act 2026 | 1601 / 1601 | 486 / 486 | 358 / 358 | 0 / 0 | 0 / 0 |
| Natural Environment Act 2026 | 898 / 898 | 415 / 415 | 174 / 174 | 0 / 0 | 0 / 0 |
| **Total** | 29645 / 29598 | 6642 / 6595 | 2914 / 2912 | 101 / 101 | extref 2 / 2 |

### Findings

Counts include front matter. The last column lists its nonzero contributions by metric.

| Act | dangling | repealed | expired | mismatch | unverified | Front, all / live |
|---|---|---|---|---|---|---|
| Crimes Act 1961 | 0 / 0 | 7 / 6 | 0 / 0 | 0 / 0 | 78 / 78 | 0 / 0 |
| Treaty of Waitangi Act 1975 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 130 / 130 | 0 / 0 |
| Official Information Act 1982 | 0 / 0 | 0 / 0 | 6 / 5 | 0 / 0 | 43 / 43 | 0 / 0 |
| Constitution Act 1986 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 3 / 3 | 0 / 0 |
| Public Finance Act 1989 | 0 / 0 | 3 / 2 | 0 / 0 | 0 / 0 | 126 / 126 | 0 / 0 |
| New Zealand Bill of Rights Act 1990 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 2 / 2 | 0 / 0 |
| Resource Management Act 1991 | 0 / 0 | 51 / 50 | 0 / 0 | 4 / 4 | 479 / 479 | 0 / 0 |
| Companies Act 1993 | 0 / 0 | 3 / 1 | 0 / 0 | 0 / 0 | 201 / 201 | 0 / 0 |
| Te Ture Whenua Maori Act 1993 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 122 / 122 | 0 / 0 |
| Electoral Act 1993 | 0 / 0 | 3 / 3 | 1 / 1 | 1 / 1 | 135 / 135 | 0 / 0 |
| Employment Relations Act 2000 | 1 / 1 | 34 / 33 | 0 / 0 | 0 / 0 | 208 / 208 | 0 / 0 |
| Local Government Act 2002 | 0 / 0 | 40 / 40 | 0 / 0 | 0 / 0 | 289 / 289 | 0 / 0 |
| Property Law Act 2007 | 0 / 0 | 7 / 7 | 0 / 0 | 0 / 0 | 122 / 122 | 0 / 0 |
| Income Tax Act 2007 | 0 / 0 | 90 / 84 | 0 / 0 | 2 / 2 | 1217 / 1217 | 0 / 0 |
| Te Urewera Act 2014 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 72 / 72 | 0 / 0 |
| Health and Safety at Work Act 2015 | 0 / 0 | 1 / 0 | 0 / 0 | 0 / 0 | 115 / 115 | 0 / 0 |
| Te Ture mō Te Reo Māori 2016 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 187 / 187 | 0 / 0 |
| Land Transfer Act 2017 | 0 / 0 | 1 / 1 | 0 / 0 | 0 / 0 | 41 / 41 | 0 / 0 |
| Contract and Commercial Law Act 2017 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 436 / 436 | 0 / 0 |
| Te Awa Tupua (Whanganui River Claims Settlement) Act 2017 | 0 / 0 | 2 / 2 | 0 / 0 | 0 / 0 | 68 / 68 | 0 / 0 |
| Legislation Act 2019 | 0 / 0 | 6 / 6 | 0 / 0 | 0 / 0 | 159 / 117 | 0 / 0 |
| Privacy Act 2020 | 0 / 0 | 6 / 4 | 0 / 0 | 0 / 0 | 181 / 181 | 0 / 0 |
| Education and Training Act 2020 | 0 / 0 | 21 / 21 | 0 / 0 | 1 / 1 | 347 / 347 | 0 / 0 |
| Planning Act 2026 | 0 / 0 | 1 / 1 | 0 / 0 | 0 / 0 | 234 / 234 | 0 / 0 |
| Natural Environment Act 2026 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 195 / 195 | 0 / 0 |
| **Total** | 1 / 1 | 276 / 261 | 7 / 6 | 8 / 8 | 5190 / 5148 | 0 / 0 |

### Unverified external references

Counts include front matter. The last column lists its nonzero contributions by metric.

| Act | unloaded | nowhere | web | clash | named | unresolved | unloaded repealed | unloaded expired | Front, all / live |
|---|---|---|---|---|---|---|---|---|---|
| Crimes Act 1961 | 78 / 78 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 | 0 / 0 | 0 / 0 |
| Treaty of Waitangi Act 1975 | 130 / 130 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Official Information Act 1982 | 43 / 43 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Constitution Act 1986 | 3 / 3 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Public Finance Act 1989 | 126 / 126 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 | 0 / 0 | 0 / 0 |
| New Zealand Bill of Rights Act 1990 | 2 / 2 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Resource Management Act 1991 | 472 / 472 | 5 / 5 | 2 / 2 | 0 / 0 | 0 / 0 | 5 / 5 | 69 / 69 | 0 / 0 | 0 / 0 |
| Companies Act 1993 | 192 / 192 | 9 / 9 | 0 / 0 | 0 / 0 | 1 / 1 | 8 / 8 | 2 / 2 | 0 / 0 | 0 / 0 |
| Te Ture Whenua Maori Act 1993 | 121 / 121 | 1 / 1 | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 | 2 / 2 | 0 / 0 | 0 / 0 |
| Electoral Act 1993 | 122 / 122 | 13 / 13 | 0 / 0 | 0 / 0 | 0 / 0 | 13 / 13 | 2 / 2 | 0 / 0 | 0 / 0 |
| Employment Relations Act 2000 | 203 / 203 | 5 / 5 | 0 / 0 | 0 / 0 | 0 / 0 | 5 / 5 | 5 / 5 | 0 / 0 | 0 / 0 |
| Local Government Act 2002 | 289 / 289 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 19 / 19 | 0 / 0 | 0 / 0 |
| Property Law Act 2007 | 61 / 61 | 60 / 60 | 1 / 1 | 0 / 0 | 0 / 0 | 60 / 60 | 0 / 0 | 0 / 0 | 0 / 0 |
| Income Tax Act 2007 | 1144 / 1144 | 72 / 72 | 1 / 1 | 0 / 0 | 0 / 0 | 72 / 72 | 31 / 31 | 0 / 0 | 0 / 0 |
| Te Urewera Act 2014 | 68 / 68 | 4 / 4 | 0 / 0 | 0 / 0 | 0 / 0 | 4 / 4 | 0 / 0 | 0 / 0 | 0 / 0 |
| Health and Safety at Work Act 2015 | 94 / 94 | 21 / 21 | 0 / 0 | 0 / 0 | 0 / 0 | 21 / 21 | 0 / 0 | 1 / 1 | 0 / 0 |
| Te Ture mō Te Reo Māori 2016 | 185 / 185 | 2 / 2 | 0 / 0 | 0 / 0 | 0 / 0 | 2 / 2 | 16 / 16 | 0 / 0 | 0 / 0 |
| Land Transfer Act 2017 | 22 / 22 | 19 / 19 | 0 / 0 | 0 / 0 | 0 / 0 | 19 / 19 | 0 / 0 | 0 / 0 | 0 / 0 |
| Contract and Commercial Law Act 2017 | 28 / 28 | 408 / 408 | 0 / 0 | 0 / 0 | 0 / 0 | 408 / 408 | 0 / 0 | 0 / 0 | 0 / 0 |
| Te Awa Tupua (Whanganui River Claims Settlement) Act 2017 | 64 / 64 | 4 / 4 | 0 / 0 | 0 / 0 | 0 / 0 | 4 / 4 | 1 / 1 | 0 / 0 | 0 / 0 |
| Legislation Act 2019 | 134 / 93 | 25 / 24 | 0 / 0 | 0 / 0 | 2 / 2 | 23 / 22 | 4 / 3 | 0 / 0 | 0 / 0 |
| Privacy Act 2020 | 140 / 140 | 18 / 18 | 23 / 23 | 0 / 0 | 0 / 0 | 18 / 18 | 0 / 0 | 0 / 0 | 0 / 0 |
| Education and Training Act 2020 | 277 / 277 | 68 / 68 | 2 / 2 | 0 / 0 | 1 / 1 | 67 / 67 | 0 / 0 | 0 / 0 | 0 / 0 |
| Planning Act 2026 | 233 / 233 | 1 / 1 | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 | 3 / 3 | 0 / 0 | 0 / 0 |
| Natural Environment Act 2026 | 194 / 194 | 1 / 1 | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 | 2 / 2 | 0 / 0 | 0 / 0 |
| **Total** | 4425 / 4384 | 736 / 735 | 29 / 29 | 0 / 0 | 4 / 4 | 732 / 731 | 158 / 157 | 1 / 1 | 0 / 0 |

### Duplicate groups

Groups count repeated numbers independently of reference sites. All pilot XML IDs are unique within each Act.

| Act | All groups | Live within language |
|---|---|---|
| Crimes Act 1961 | 3 | 0 |
| Public Finance Act 1989 | 3 | 0 |
| Resource Management Act 1991 | 8 | 0 |
| Te Ture Whenua Maori Act 1993 | 1 | 0 |
| Electoral Act 1993 | 8 | 0 |
| Employment Relations Act 2000 | 26 | 0 |
| Local Government Act 2002 | 13 | 0 |
| Income Tax Act 2007 | 5 | 0 |
| Legislation Act 2019 | 1 | 0 |
| Education and Training Act 2020 | 4 | 0 |
| **Total** | 72 | 0 |

## Mutations

Caught means the expected change or control behaviour occurred. M1–M14 measure list deltas against the same Crimes Act control. The remaining probes check specific fields in small synthetic cases. A miss on a negative control is a false positive. The observations preserve the actual values, including absent fields.

| Case | Probe | Result | Caught / tested | Observation |
|---|---|---|---|---|
| M1 | section intref → absent | caught | 5 / 5 | dangling_refs +5 |
| M2 | table/schedule intref → absent | caught | 3 / 3 | dangling_refs +3 |
| M3 | repeal cited section | caught | 10 / 10 | repealed_provision_refs +10 |
| M4 | duplicate section number | caught | 1 / 1 | duplicate_labels +1 (one number) |
| M5 | duplicate paragraph label | caught | 1 / 1 | duplicate_labels +1 |
| M6 | leg-title → absent | missed | 0 / 1 | no whole-Act signal |
| M7 | intref → reference ID | caught | 3 / 3 | dangling_refs +3 |
| M8 | intref → history ID | caught | 3 / 3 | dangling_refs +3 |
| M9 | intref → quoted/amending provision | caught | 3 / 3 | dangling_refs +3 |
| M10 | intref → def-term ID | caught | 2 / 2 | dangling_refs +2 |
| M11 | extref → absent in loaded Act | caught | 1 / 1 | dangling_refs +1 |
| M12 | term → absent | missed | 0 / 1 | no term signal |
| M13 | amending-provision → absent | missed | 0 / 1 | no amendment signal |
| M14 | intref → inherited repeal | caught | 1 / 1 | repealed_provision_refs +1 |
| M15 | Loaded host beats earlier amending copy | caught | 1 / 1 | observed [1, 0] |
| M16 | Unloaded host beats loaded amending copy | caught | 1 / 1 | observed ['DLM9', 'repealed'] |
| M17 | Two loaded hosts produce a clash without a winner | caught | 1 / 1 | observed ['clash', ['DLM3', 'DLM9'], 0] |
| M18 | One loaded and one unloaded host produce a clash without a winner | caught | 1 / 1 | observed ['clash', ['DLM3', 'DLM9'], 0] |
| M19 | Two unloaded hosts produce a clash without a winner | caught | 1 / 1 | observed ['clash', ['DLM3', 'DLM9'], 0] |
| M20 | Referenced unloaded clash appears in shared IDs and summary | missed | 0 / 1 | observed [0, 0], expected [1, 1] |
| M21 | Internal clash avoids naming a sole holder | missed | 0 / 1 | observed DLM3, expected None |
| M22 | Absent ID with one history vote | caught | 1 / 1 | observed Act 2012 No 12 |
| M23 | Conflicting second vote prevents attribution | caught | 1 / 1 | observed True |
| M24 | Unnumbered second vote prevents attribution | caught | 1 / 1 | observed True |
| M25 | Refused file still holds ID | caught | 1 / 1 | observed unparsed |
| M26 | Mixed-case HTTP URL | caught | 1 / 1 | observed web-address |
| M27 | Parallel labels in two languages stay separate | caught | 1 / 1 | observed [] |
| M28 | Same-language collision survives | caught | 1 / 1 | observed [['DLM41', 'DLM42']] |
| M29 | Three copies isolate the two English IDs | caught | 1 / 1 | observed [['DLM41', 'DLM43']] |
| M30 | One parent collision with matching children counts once | caught | 1 / 1 | observed 1 |
| M31 | Expired schedule status reaches the finding | caught | 1 / 1 | observed expired |
| M32 | Intref into unloaded host gets direction mismatch | caught | 1 / 1 | observed [True, 'DLM9'] |
| M33 | Unverified list also has site-status subtotal | missed | 0 / 1 | observed None, expected {'expired': 1} |
| M34 | Explicit unloaded document names nowhere target | caught | 1 / 1 | observed DLM99 |
| M35 | head6 restarts numbering | caught | 1 / 1 | observed [] |
| M36 | head6 control, one heading | caught | 1 / 1 | observed [('live', ['DLM41', 'DLM42'])] |
| M37 | id-less heading restarts numbering | caught | 1 / 1 | observed [] |
| M38 | id-less heading control, one heading | caught | 1 / 1 | observed [('live', ['DLM41', 'DLM42'])] |
| M39 | Preamble separates recitals from sections | caught | 1 / 1 | observed [] |
| M40 | Preamble control, two recitals together | caught | 1 / 1 | observed [('live', ['DLM41', 'DLM42'])] |
| M41 | Preamble blocks restart | caught | 1 / 1 | observed [] |
| M42 | Block control, same block | caught | 1 / 1 | observed [('live', ['DLM41', 'DLM42'])] |
| M43 | Sibling list after each definition | caught | 1 / 1 | observed [] |
| M44 | Definition control, same sibling list | caught | 1 / 1 | observed [('live', ['DLM41', 'DLM42'])] |
| M45 | New lead-in starts a list | caught | 1 / 1 | observed [] |
| M46 | Lead-in control, whitespace continues | caught | 1 / 1 | observed [('live', ['DLM41', 'DLM42'])] |
| M47 | Repeated halves | caught | 1 / 1 | observed [('parallel-text', ['DLM41', 'DLM42']), ('parallel-text', ['DLM43', 'DLM44'])] |
| M48 | Repeated halves control, last label differs | caught | 1 / 1 | observed [('live', ['DLM41', 'DLM42'])] |
| M49 | Matching section runs across Parts | caught | 1 / 1 | observed [('parallel-text', ['DLM41', 'DLM42']), ('parallel-text', ['DLM43', 'DLM44'])] |
| M50 | Matching section runs across Parts control, last label differs | caught | 1 / 1 | observed [('live', ['DLM41', 'DLM42'])] |

## All differences and source evidence

Each table names its Act and pilot XML file. The diagnosis gives the number of rows or groups affected by each rule. For references, a deletion label describes the source. For duplicate groups it describes an excluded member. The XML is often minified. Each excerpt gives the preceding bytes, exact start tag and following bytes on three lines. The number after # is the one-based element position in document order. ID-less tags use their href or nearest ancestor ID, marked explicitly. Each row gives three examples where available. Smaller differences show all available occurrences or group members. A reference can contribute to several metrics.

<details>
<summary>Crimes Act 1961 · 3 differences</summary>

File `act_public_1961_43_en_2026-09-23.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Crimes Act 1961 | intref | 339 / 338 | 0 / 0 | 339 / 338 | definitional difference · 1 repealed | <b>#19910</b> <code>DLM827843</code><br><code>bel denominator="yes"&gt;1&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM328059" id="DLM827843"&gt;<br>s 14(4)&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Carrying out of sentence of deat</code> |
| Crimes Act 1961 | repealed | 7 / 6 | 0 / 0 | 7 / 6 | definitional difference · 1 repealed | <b>#19910</b> <code>DLM827843</code><br><code>bel denominator="yes"&gt;1&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM328059" id="DLM827843"&gt;<br>s 14(4)&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Carrying out of sentence of deat</code> |
| Crimes Act 1961 | duplicate_labels | 3 | — | 0 | definitional difference · 3 repealed | <b>#15536</b> <code>LMS1463229</code> · en-NZ · 253<br><code>t 2011&lt;/amending-leg&gt; (2011 No 29).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov id="LMS1463229" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;253&lt;/label&gt;&lt;heading&gt;Designing, writing, or adapting software </code><br><br><b>#15656</b> <code>DLM330432</code> · en-NZ · 253 · repealed<br><code>t 2025&lt;/amending-leg&gt; (2025 No 39).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov deletion-status="repealed" id="DLM330432" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;253&lt;/label&gt;&lt;heading&gt;Qualified exemption to access without aut</code><br><br><b>#15572</b> <code>LMS1464181</code> · en-NZ · 254<br><code>t 2025&lt;/amending-leg&gt; (2025 No 39).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov id="LMS1464181" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;254&lt;/label&gt;&lt;heading&gt;Dealing in or possessing software or othe</code> |

</details>

<details>
<summary>Official Information Act 1982 · 2 differences</summary>

File `act_public_1982_156_en_2025-04-05.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Official Information Act 1982 | intref | 162 / 161 | 0 / 0 | 162 / 161 | definitional difference · 1 expired | <b>#6018</b> <code>DLM497939</code><br><code>bel denominator="yes"&gt;2&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM65688" id="DLM497939"&gt;<br>s 38(5)&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Provisions relating to Informati</code> |
| Official Information Act 1982 | expired | 6 / 5 | 0 / 0 | 6 / 5 | definitional difference · 1 expired | <b>#6018</b> <code>DLM497939</code><br><code>bel denominator="yes"&gt;2&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM65688" id="DLM497939"&gt;<br>s 38(5)&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Provisions relating to Informati</code> |

</details>

<details>
<summary>Public Finance Act 1989 · 3 differences</summary>

File `act_public_1989_44_en_2026-09-04.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Public Finance Act 1989 | intref | 377 / 374 | 0 / 0 | 377 / 374 | definitional difference · 3 repealed | <b>#16520</b> <code>DLM697491</code><br><code>bel denominator="yes"&gt;2&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM163176" id="DLM697491"&gt;<br>s 87&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Enactments repealed&lt;/heading&gt;&lt;notes</code><br><br><b>#16534</b> <code>DLM697700</code><br><code>bel denominator="yes"&gt;3&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM160819" id="DLM697700"&gt;<br>s 2(1)&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Liabilities, and categories of li</code><br><br><b>#17476</b> <code>DLM698828</code><br><code>bel denominator="yes"&gt;7&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM161621" id="DLM698828"&gt;<br>s 16&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Crown entities subject to section 1</code> |
| Public Finance Act 1989 | repealed | 3 / 2 | 0 / 0 | 3 / 2 | definitional difference · 1 repealed | <b>#16520</b> <code>DLM697491</code><br><code>bel denominator="yes"&gt;2&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM163176" id="DLM697491"&gt;<br>s 87&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Enactments repealed&lt;/heading&gt;&lt;notes</code> |
| Public Finance Act 1989 | duplicate_labels | 3 | — | 0 | definitional difference · 3 repealed | <b>#1079</b> <code>DLM160819 (ancestor)</code> · en-NZ · 2<br><code>the next year.&lt;/text&gt;&lt;/para&gt;&lt;/label-para&gt;&lt;/para&gt;&lt;/def-para&gt;&lt;/para&gt;&lt;/subprov&gt;<br>&lt;subprov&gt;<br>&lt;label denominator="yes"&gt;2&lt;/label&gt;&lt;para&gt;&lt;text&gt;The reference to department in paragraph</code><br><br><b>#9395</b> <code>LMS401998</code> · en-NZ · 44A · repealed<br><code>t 2020&lt;/amending-leg&gt; (2020 No 41).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov deletion-status="repealed" id="LMS401998" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;44A&lt;/label&gt;&lt;heading&gt;Extension of time limits for 2019/20 fina</code><br><br><b>#9412</b> <code>DLM162472</code> · en-NZ · 44A · repealed<br><code>/amendment-date&gt;, by section 44A(2).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov deletion-status="repealed" id="DLM162472" toc="yes" xml:lang="en-NZ"&gt;<br>&lt;label denominator="yes"&gt;44A&lt;/label&gt;&lt;heading xml:lang="en-NZ"&gt;Laying before House of R</code> |

</details>

<details>
<summary>Resource Management Act 1991 · 3 differences</summary>

File `act_public_1991_69_en_2026-11-02.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Resource Management Act 1991 | intref | 4099 / 4094 | 0 / 0 | 4099 / 4094 | definitional difference · 5 repealed | <b>#89888</b> <code>DLM784606</code><br><code>el denominator="yes"&gt;1A&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM233606" id="DLM784606"&gt;<br>s 64&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Preparation and change of regional </code><br><br><b>#89902</b> <code>DLM784632</code><br><code>bel denominator="yes"&gt;2&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM233397" id="DLM784632"&gt;<br>ss 62&lt;/intref&gt;, &lt;intref href="DLM233630" id="DLM784633"&gt;67&lt;/intref&gt;, &lt;intref href="DLM</code><br><br><b>#89903</b> <code>DLM784633</code><br><code>n jurisdiction="nz"&gt;&lt;intref href="DLM233397" id="DLM784632"&gt;ss 62&lt;/intref&gt;, <br>&lt;intref href="DLM233630" id="DLM784633"&gt;<br>67&lt;/intref&gt;, &lt;intref href="DLM233681" id="DLM784634"&gt;75&lt;/intref&gt;&lt;/citation&gt;&lt;/empowerin</code> |
| Resource Management Act 1991 | repealed | 51 / 50 | 0 / 0 | 51 / 50 | definitional difference · 1 repealed | <b>#92516</b> <code>DLM784669</code><br><code>bel denominator="yes"&gt;5&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM239094" id="DLM784669"&gt;<br>s 350&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Provisions applying in respect of </code> |
| Resource Management Act 1991 | duplicate_labels | 8 | — | 0 | definitional difference · 8 repealed | <b>#9079</b> <code>LMS934199</code> · en-NZ · 33<br><code>t 2024&lt;/amending-leg&gt; (2024 No 43).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov id="LMS934199" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;33&lt;/label&gt;&lt;heading&gt;Transfer of powers&lt;/heading&gt;&lt;prov.body&gt;&lt;su</code><br><br><b>#9170</b> <code>DLM232593</code> · en-NZ · 33 · repealed<br><code>t 2023&lt;/amending-leg&gt; (2023 No 68).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov deletion-status="repealed" id="DLM232593" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;33&lt;/label&gt;&lt;heading&gt;Transfer of powers&lt;/heading&gt;&lt;prov.body/&gt;&lt;n</code><br><br><b>#10103</b> <code>DLM233023 (ancestor)</code> · en-NZ · 3A<br><code>ction 36AAA&lt;/intref&gt;&lt;/citation&gt;.&lt;/text&gt;&lt;/para&gt;&lt;/label-para&gt;&lt;/para&gt;&lt;/subprov&gt;<br>&lt;subprov&gt;<br>&lt;label denominator="yes"&gt;3A&lt;/label&gt;&lt;para&gt;&lt;text&gt;However, subsection (3)﻿(a) and (b) d</code> |

</details>

<details>
<summary>Companies Act 1993 · 2 differences</summary>

File `act_public_1993_105_en_2026-11-18.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Companies Act 1993 | intref | 1649 / 1647 | 0 / 0 | 1649 / 1647 | definitional difference · 2 repealed | <b>#42051</b> <code>LMS349720</code><br><code>el denominator="yes"&gt;12&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS348187" id="LMS349720"&gt;<br>s 138B&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Safe harbour provisions relating </code><br><br><b>#42199</b> <code>LMS349976</code><br><code>el denominator="yes"&gt;13&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS349139" id="LMS349976"&gt;<br>s 395A&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;COVID-19 business debt hibernatio</code> |
| Companies Act 1993 | repealed | 3 / 1 | 0 / 0 | 3 / 1 | definitional difference · 2 repealed | <b>#42051</b> <code>LMS349720</code><br><code>el denominator="yes"&gt;12&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS348187" id="LMS349720"&gt;<br>s 138B&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Safe harbour provisions relating </code><br><br><b>#42199</b> <code>LMS349976</code><br><code>el denominator="yes"&gt;13&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS349139" id="LMS349976"&gt;<br>s 395A&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;COVID-19 business debt hibernatio</code> |

</details>

<details>
<summary>Te Ture Whenua Maori Act 1993 · 2 differences</summary>

File `act_public_1993_4_en_2026-10-01.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Te Ture Whenua Maori Act 1993 | extref | 180 / 180 | 2 / 2 | 178 / 178 | definitional difference · 2 front | <b>#30</b> <code>DLM3413007</code><br><code>d="DLM289886"&gt;&lt;para&gt;&lt;text&gt;Nā te mea i riro nā &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM435834" id="DLM3413007"&gt;<br>te Tiriti o Waitangi&lt;/extref&gt;&lt;/citation&gt; i motuhake ai te noho a te iwi me te Karauna:</code><br><br><b>#38</b> <code>LMS3489</code><br><code>le-block id="DLM289887"&gt;&lt;para&gt;&lt;text&gt;Whereas the &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM435834" id="LMS3489"&gt;<br>Treaty of Waitangi&lt;/extref&gt;&lt;/citation&gt; established the special relationship between th</code> |
| Te Ture Whenua Maori Act 1993 | duplicate_labels | 1 | — | 0 | definitional difference · 1 repealed | <b>#4070</b> <code>DLM290762</code> · en-NZ · 30A<br><code>t 2002&lt;/amending-leg&gt; (2002 No 16).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov id="DLM290762" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;30A&lt;/label&gt;&lt;heading&gt;Intent of sections&lt;/heading&gt;&lt;prov.body&gt;&lt;s</code><br><br><b>#4100</b> <code>DLM290759</code> · en-NZ · 30A · repealed<br><code>t 2002&lt;/amending-leg&gt; (2002 No 16).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov deletion-status="repealed" id="DLM290759" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;30A&lt;/label&gt;&lt;heading&gt;Review of representatives&lt;/heading&gt;&lt;prov.</code> |

</details>

<details>
<summary>Electoral Act 1993 · 2 differences</summary>

File `act_public_1993_87_en_2026-01-01.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Electoral Act 1993 | intref | 1107 / 1091 | 0 / 0 | 1107 / 1091 | definitional difference · 16 repealed | <b>#36522</b> <code>DLM852751</code><br><code>bel denominator="yes"&gt;1&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM308179" id="DLM852751"&gt;<br>ss 26&lt;/intref&gt;, &lt;intref href="DLM309699" id="DLM852752"&gt;159(3)&lt;/intref&gt;, &lt;intref href=</code><br><br><b>#36523</b> <code>DLM852752</code><br><code>n jurisdiction="nz"&gt;&lt;intref href="DLM308179" id="DLM852751"&gt;ss 26&lt;/intref&gt;, <br>&lt;intref href="DLM309699" id="DLM852752"&gt;<br>159(3)&lt;/intref&gt;, &lt;intref href="DLM309803" id="DLM852753"&gt;160(4)&lt;/intref&gt;, &lt;intref href</code><br><br><b>#36524</b> <code>DLM852753</code><br><code>1"&gt;ss 26&lt;/intref&gt;, &lt;intref href="DLM309699" id="DLM852752"&gt;159(3)&lt;/intref&gt;, <br>&lt;intref href="DLM309803" id="DLM852753"&gt;<br>160(4)&lt;/intref&gt;, &lt;intref href="DLM309843" id="DLM852754"&gt;172(5)&lt;/intref&gt;, &lt;intref href</code> |
| Electoral Act 1993 | duplicate_labels | 8 | — | 0 | definitional difference · 5 expired, 3 repealed | <b>#5041</b> <code>LMS110142</code> · en-NZ · 55A<br><code>t 2018&lt;/amending-leg&gt; (2018 No 39).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov id="LMS110142" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;55A&lt;/label&gt;&lt;heading&gt;Member of Parliament ceasing to be parlia</code><br><br><b>#5249</b> <code>DLM308538</code> · en-NZ · 55A · expired<br><code>t 2018&lt;/amending-leg&gt; (2018 No 39).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov deletion-status="expired" id="DLM308538" toc="yes" xml:lang="en-NZ"&gt;<br>&lt;label denominator="yes"&gt;55A&lt;/label&gt;&lt;heading&gt;Member ceasing to be parliamentary member</code><br><br><b>#5077</b> <code>LMS110148</code> · en-NZ · 55B<br><code>t 2018&lt;/amending-leg&gt; (2018 No 39).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov id="LMS110148" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;55B&lt;/label&gt;&lt;heading&gt;Notice from member of Parliament&lt;/heading</code> |

</details>

<details>
<summary>Employment Relations Act 2000 · 3 differences</summary>

File `act_public_2000_24_en_2026-07-10.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Employment Relations Act 2000 | intref | 1022 / 1021 | 0 / 0 | 1022 / 1021 | definitional difference · 1 repealed | <b>#31777</b> <code>LMS606903</code><br><code>el denominator="yes"&gt;3A&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS606847" id="LMS606903"&gt;<br>s 238A&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Provisions relating to COVID-19 v</code> |
| Employment Relations Act 2000 | repealed | 34 / 33 | 0 / 0 | 34 / 33 | definitional difference · 1 repealed | <b>#31777</b> <code>LMS606903</code><br><code>el denominator="yes"&gt;3A&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS606847" id="LMS606903"&gt;<br>s 238A&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Provisions relating to COVID-19 v</code> |
| Employment Relations Act 2000 | duplicate_labels | 26 | — | 0 | definitional difference · 26 repealed | <b>#1121</b> <code>DLM58619 (ancestor)</code> · en-NZ · d<br><code>performed as a volunteer; and&lt;/text&gt;&lt;/para&gt;&lt;/label-para&gt;&lt;/para&gt;&lt;/label-para&gt;<br>&lt;label-para&gt;<br>&lt;label denominator="yes"&gt;d&lt;/label&gt;&lt;para&gt;&lt;text&gt;excludes a specified contractor.&lt;/text&gt;&lt;</code><br><br><b>#2130</b> <code>DLM58646 (ancestor)</code> · en-NZ · 5<br><code>urpose or purposes of the entry.&lt;/text&gt;&lt;/para&gt;&lt;/label-para&gt;&lt;/para&gt;&lt;/subprov&gt;<br>&lt;subprov&gt;<br>&lt;label denominator="yes"&gt;5&lt;/label&gt;&lt;para&gt;&lt;text&gt;Nothing in subsections (1) to (4) allows</code><br><br><b>#2469</b> <code>DLM58659 (ancestor)</code> · en-NZ · aa<br><code>d faith in relation to collective bargaining; and&lt;/text&gt;&lt;/para&gt;&lt;/label-para&gt;<br>&lt;label-para&gt;<br>&lt;label denominator="yes" increment="2"&gt;aa&lt;/label&gt;&lt;para&gt;&lt;text&gt;to provide that the duty </code> |

</details>

<details>
<summary>Local Government Act 2002 · 2 differences</summary>

File `act_public_2002_84_en_2026-11-01.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Local Government Act 2002 | intref | 1360 / 1358 | 0 / 0 | 1360 / 1358 | definitional difference · 2 repealed | <b>#45409</b> <code>DLM558812</code><br><code>el denominator="yes"&gt;15&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM174076" id="DLM558812"&gt;<br>ss 254&lt;/intref&gt;, &lt;intref href="DLM4925967" id="DLM4981740"&gt;258&lt;/intref&gt;&lt;/citation&gt;&lt;/em</code><br><br><b>#45410</b> <code>DLM4981740</code><br><code> jurisdiction="nz"&gt;&lt;intref href="DLM174076" id="DLM558812"&gt;ss 254&lt;/intref&gt;, <br>&lt;intref href="DLM4925967" id="DLM4981740"&gt;<br>258&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Powers of Minister&lt;/heading&gt;&lt;notes&gt;&lt;</code> |
| Local Government Act 2002 | duplicate_labels | 13 | — | 0 | definitional difference · 13 repealed | <b>#2191</b> <code>LMS1678108</code> · en-NZ · 11A<br><code>er enactment.&lt;/text&gt;&lt;/para&gt;&lt;/label-para&gt;&lt;/para&gt;&lt;/subprov&gt;&lt;/prov.body&gt;&lt;/prov&gt;<br>&lt;prov id="LMS1678108" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;11A&lt;/label&gt;&lt;heading&gt;Core services to be considered in perform</code><br><br><b>#2255</b> <code>DLM3412613</code> · en-NZ · 11A · repealed<br><code>t 2026&lt;/amending-leg&gt; (2026 No 64).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov deletion-status="repealed" id="DLM3412613" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;11A&lt;/label&gt;&lt;heading&gt;Core services to be considered in perform</code><br><br><b>#8069</b> <code>DLM171897 (ancestor)</code> · en-NZ · 3 · repealed<br><code>a&gt;&lt;text&gt;its statement of intent.&lt;/text&gt;&lt;/para&gt;&lt;/label-para&gt;&lt;/para&gt;&lt;/subprov&gt;<br>&lt;subprov deletion-status="repealed"&gt;<br>&lt;label denominator="yes"&gt;3&lt;/label&gt;&lt;para&gt;&lt;text/&gt;&lt;/para&gt;&lt;/subprov&gt;&lt;subprov&gt;&lt;label denomi</code> |

</details>

<details>
<summary>Income Tax Act 2007 · 3 differences</summary>

File `act_public_2007_97_en_2026-09-04.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Income Tax Act 2007 | intref | 10786 / 10779 | 0 / 0 | 10786 / 10779 | definitional difference · 7 repealed | <b>#324766</b> <code>LMS685952</code><br><code>el denominator="yes"&gt;15&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS675456" id="LMS685952"&gt;<br>s DH 5&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Excepted residential land&lt;/headin</code><br><br><b>#326046</b> <code>DLM1817084</code><br><code>el denominator="yes"&gt;21&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM1172673" id="DLM1817084"&gt;<br>LH 3(1)&lt;/intref&gt;, &lt;intref href="DLM1172679" id="DLM1817085"&gt;LH 5(3), (4)&lt;/intref&gt;, &lt;in</code><br><br><b>#326047</b> <code>DLM1817085</code><br><code>risdiction="nz"&gt;&lt;intref href="DLM1172673" id="DLM1817084"&gt;LH 3(1)&lt;/intref&gt;, <br>&lt;intref href="DLM1172679" id="DLM1817085"&gt;<br>LH 5(3), (4)&lt;/intref&gt;, &lt;intref href="DLM1172685" id="DLM1817086"&gt;LH 7(2)&lt;/intref&gt;, &lt;in</code> |
| Income Tax Act 2007 | repealed | 90 / 84 | 0 / 0 | 90 / 84 | definitional difference · 6 repealed | <b>#324766</b> <code>LMS685952</code><br><code>el denominator="yes"&gt;15&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS675456" id="LMS685952"&gt;<br>s DH 5&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Excepted residential land&lt;/headin</code><br><br><b>#326046</b> <code>DLM1817084</code><br><code>el denominator="yes"&gt;21&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM1172673" id="DLM1817084"&gt;<br>LH 3(1)&lt;/intref&gt;, &lt;intref href="DLM1172679" id="DLM1817085"&gt;LH 5(3), (4)&lt;/intref&gt;, &lt;in</code><br><br><b>#326047</b> <code>DLM1817085</code><br><code>risdiction="nz"&gt;&lt;intref href="DLM1172673" id="DLM1817084"&gt;LH 3(1)&lt;/intref&gt;, <br>&lt;intref href="DLM1172679" id="DLM1817085"&gt;<br>LH 5(3), (4)&lt;/intref&gt;, &lt;intref href="DLM1172685" id="DLM1817086"&gt;LH 7(2)&lt;/intref&gt;, &lt;in</code> |
| Income Tax Act 2007 | duplicate_labels | 5 | — | 0 | definitional difference · 5 repealed | <b>#37480</b> <code>DLM3824856</code> · en-NZ · CZ 23 · repealed<br><code>xtref href="DLM250098" id="DLM1529722"&gt;CZ 20&lt;/extref&gt;&lt;/citation&gt;&lt;/cf&gt;&lt;/prov&gt;<br>&lt;prov deletion-status="repealed" id="DLM3824856" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;CZ 23&lt;/label&gt;&lt;heading&gt;Insurance or compensation for buildings</code><br><br><b>#37492</b> <code>DLM4483203</code> · en-NZ · CZ 23<br><code>t 2012&lt;/amending-leg&gt; (2012 No 88).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov id="DLM4483203" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;CZ 23&lt;/label&gt;&lt;heading&gt;Employee benefits for Canterbury earthq</code><br><br><b>#39628</b> <code>LMS176335</code> · en-NZ · CZ 35 · repealed<br><code>t 2017&lt;/amending-leg&gt; (2017 No 14).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov deletion-status="repealed" id="LMS176335" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;CZ 35&lt;/label&gt;&lt;heading&gt;Treatment of backdated payments for soc</code> |

</details>

<details>
<summary>Health and Safety at Work Act 2015 · 2 differences</summary>

File `act_public_2015_70_en_2025-04-05B.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Health and Safety at Work Act 2015 | intref | 302 / 301 | 0 / 0 | 302 / 301 | definitional difference · 1 repealed | <b>#14267</b> <code>LMS924906</code><br><code>bel denominator="yes"&gt;4&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM6544163" id="LMS924906"&gt;<br>s 162&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Provisions relating to classified </code> |
| Health and Safety at Work Act 2015 | repealed | 1 / 0 | 0 / 0 | 1 / 0 | definitional difference · 1 repealed | <b>#14267</b> <code>LMS924906</code><br><code>bel denominator="yes"&gt;4&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="DLM6544163" id="LMS924906"&gt;<br>s 162&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Provisions relating to classified </code> |

</details>

<details>
<summary>Legislation Act 2019 · 8 differences</summary>

File `act_public_2019_58_en_2026-11-18.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Legislation Act 2019 | extref | 175 / 128 | 0 / 0 | 175 / 128 | definitional difference · 47 repealed | <b>#11564</b> <code>LMS274047</code><br><code>ntal Protection) Act 1994&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM343622" id="LMS274047"&gt;<br>55(2)&lt;/extref&gt;&lt;/citation&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry/&gt;&lt;/row&gt;&lt;row&gt;&lt;entry&gt;&lt;insertwords&gt;Arms A</code><br><br><b>#11574</b> <code>LMS1685366</code><br><code>insertwords&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;insertwords&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="LMS1534136" id="LMS1685366"&gt;<br>375&lt;/extref&gt;&lt;/citation&gt;&lt;/insertwords&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry/&gt;&lt;/row&gt;&lt;row&gt;&lt;entry&gt;&lt;insert</code><br><br><b>#11583</b> <code>LMS274092</code><br><code>n) Act 1989&lt;/insertwords&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM201544" id="LMS274092"&gt;<br>152&lt;/extref&gt; and &lt;extref href="DLM202409" id="LMS274093"&gt;173&lt;/extref&gt;&lt;/citation&gt;&lt;/entr</code> |
| Legislation Act 2019 | leg-title | 17 / 15 | 0 / 0 | 17 / 15 | definitional difference · 2 repealed | <b>#11753</b> <code>LMS476185</code><br><code> land transport revenue for the purposes of the &lt;citation jurisdiction="nz"&gt;<br>&lt;leg-title href="DLM226229" id="LMS476185"&gt;<br>Land Transport Management Act 2003&lt;/leg-title&gt;&lt;/citation&gt;&lt;/insertwords&gt;&lt;/entry&gt;&lt;/row&gt;&lt;</code><br><br><b>#11775</b> <code>LMS274079</code><br><code> land transport revenue for the purposes of the &lt;citation jurisdiction="nz"&gt;<br>&lt;leg-title href="DLM226229" id="LMS274079"&gt;<br>Land Transport Management Act 2003&lt;/leg-title&gt;&lt;/citation&gt;&lt;/entry&gt;&lt;/row&gt;&lt;row&gt;&lt;entry&gt;&lt;in</code> |
| Legislation Act 2019 | unverified | 159 / 117 | 0 / 0 | 159 / 117 | definitional difference · 42 repealed | <b>#11564</b> <code>LMS274047</code><br><code>ntal Protection) Act 1994&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM343622" id="LMS274047"&gt;<br>55(2)&lt;/extref&gt;&lt;/citation&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry/&gt;&lt;/row&gt;&lt;row&gt;&lt;entry&gt;&lt;insertwords&gt;Arms A</code><br><br><b>#11574</b> <code>LMS1685366</code><br><code>insertwords&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;insertwords&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="LMS1534136" id="LMS1685366"&gt;<br>375&lt;/extref&gt;&lt;/citation&gt;&lt;/insertwords&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry/&gt;&lt;/row&gt;&lt;row&gt;&lt;entry&gt;&lt;insert</code><br><br><b>#11583</b> <code>LMS274092</code><br><code>n) Act 1989&lt;/insertwords&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM201544" id="LMS274092"&gt;<br>152&lt;/extref&gt; and &lt;extref href="DLM202409" id="LMS274093"&gt;173&lt;/extref&gt;&lt;/citation&gt;&lt;/entr</code> |
| Legislation Act 2019 | unloaded | 134 / 93 | 0 / 0 | 134 / 93 | definitional difference · 41 repealed | <b>#11564</b> <code>LMS274047</code><br><code>ntal Protection) Act 1994&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM343622" id="LMS274047"&gt;<br>55(2)&lt;/extref&gt;&lt;/citation&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry/&gt;&lt;/row&gt;&lt;row&gt;&lt;entry&gt;&lt;insertwords&gt;Arms A</code><br><br><b>#11574</b> <code>LMS1685366</code><br><code>insertwords&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;insertwords&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="LMS1534136" id="LMS1685366"&gt;<br>375&lt;/extref&gt;&lt;/citation&gt;&lt;/insertwords&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry/&gt;&lt;/row&gt;&lt;row&gt;&lt;entry&gt;&lt;insert</code><br><br><b>#11583</b> <code>LMS274092</code><br><code>n) Act 1989&lt;/insertwords&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM201544" id="LMS274092"&gt;<br>152&lt;/extref&gt; and &lt;extref href="DLM202409" id="LMS274093"&gt;173&lt;/extref&gt;&lt;/citation&gt;&lt;/entr</code> |
| Legislation Act 2019 | nowhere | 25 / 24 | 0 / 0 | 25 / 24 | definitional difference · 1 repealed | <b>#11602</b> <code>LMS274053</code><br><code>y&gt;Civil Aviation Act 1990&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM216393" id="LMS274053"&gt;<br>42A&lt;/extref&gt;&lt;/citation&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry/&gt;&lt;/row&gt;&lt;row&gt;&lt;entry&gt;Climate Change Respon</code> |
| Legislation Act 2019 | unresolved | 23 / 22 | 0 / 0 | 23 / 22 | definitional difference · 1 repealed | <b>#11602</b> <code>LMS274053</code><br><code>y&gt;Civil Aviation Act 1990&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM216393" id="LMS274053"&gt;<br>42A&lt;/extref&gt;&lt;/citation&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry/&gt;&lt;/row&gt;&lt;row&gt;&lt;entry&gt;Climate Change Respon</code> |
| Legislation Act 2019 | unloaded_repealed | 4 / 3 | 0 / 0 | 4 / 3 | definitional difference · 1 repealed | <b>#11618</b> <code>LMS274055</code><br><code> Change Response Act 2002&lt;/entry&gt;&lt;entry/&gt;&lt;entry&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM1662808" id="LMS274055"&gt;<br>202(1)&lt;/extref&gt;&lt;/citation&gt;&lt;/entry&gt;&lt;entry/&gt;&lt;entry/&gt;&lt;/row&gt;&lt;row&gt;&lt;entry&gt;&lt;insertwords&gt;Compa</code> |
| Legislation Act 2019 | duplicate_labels | 1 | — | 0 | definitional difference · 1 repealed | <b>#7137</b> <code>LMS1696943</code> · en-NZ · 148<br><code>ct 2021&lt;/amending-leg&gt; (2021 No 7).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov id="LMS1696943" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;148&lt;/label&gt;&lt;heading&gt;Regulations for fees and costs in connect</code><br><br><b>#7241</b> <code>DLM7298484</code> · en-NZ · 148 · repealed<br><code>dment Act 2026&lt;/amending-leg&gt; (2026 No 7).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;<br>&lt;prov deletion-status="repealed" id="DLM7298484" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;148&lt;/label&gt;&lt;heading&gt;Review of revision programme provisions a</code> |

</details>

<details>
<summary>Privacy Act 2020 · 2 differences</summary>

File `act_public_2020_31_en_2026-10-08.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Privacy Act 2020 | intref | 382 / 380 | 0 / 0 | 382 / 380 | definitional difference · 2 repealed | <b>#16199</b> <code>LMS366348</code><br><code>bel denominator="yes"&gt;7&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS23664" id="LMS366348"&gt;<br>s 190&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Amendments to other enactments rel</code><br><br><b>#16294</b> <code>LMS366351</code><br><code>bel denominator="yes"&gt;9&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS23706" id="LMS366351"&gt;<br>s 217&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Consequential amendments&lt;/heading&gt;</code> |
| Privacy Act 2020 | repealed | 6 / 4 | 0 / 0 | 6 / 4 | definitional difference · 2 repealed | <b>#16199</b> <code>LMS366348</code><br><code>bel denominator="yes"&gt;7&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS23664" id="LMS366348"&gt;<br>s 190&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Amendments to other enactments rel</code><br><br><b>#16294</b> <code>LMS366351</code><br><code>bel denominator="yes"&gt;9&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS23706" id="LMS366351"&gt;<br>s 217&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Consequential amendments&lt;/heading&gt;</code> |

</details>

<details>
<summary>Education and Training Act 2020 · 2 differences</summary>

File `act_public_2020_38_en_2026-10-01.xml`

| Act | Metric | Claude all / live | Front all / live | Astra all / live | Diagnosis | IDs and source windows |
|---|---|---|---|---|---|---|
| Education and Training Act 2020 | intref | 2073 / 2067 | 0 / 0 | 2073 / 2067 | definitional difference · 6 repealed | <b>#73222</b> <code>LMS397210</code><br><code>el denominator="yes"&gt;14&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS267767" id="LMS397210"&gt;<br>s 341&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Provisions applying on dissolution</code><br><br><b>#73436</b> <code>LMS397212</code><br><code>el denominator="yes"&gt;15&lt;/label&gt;&lt;empowering-prov&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;intref href="LMS275737" id="LMS397212"&gt;<br>ss 340(2)&lt;/intref&gt;, &lt;intref href="LMS267767" id="LMS397213"&gt;341&lt;/intref&gt;&lt;/citation&gt;&lt;/e</code><br><br><b>#73437</b> <code>LMS397213</code><br><code>risdiction="nz"&gt;&lt;intref href="LMS275737" id="LMS397212"&gt;ss 340(2)&lt;/intref&gt;, <br>&lt;intref href="LMS267767" id="LMS397213"&gt;<br>341&lt;/intref&gt;&lt;/citation&gt;&lt;/empowering-prov&gt;&lt;heading&gt;Further provisions of Act that apply</code> |
| Education and Training Act 2020 | duplicate_labels | 4 | — | 0 | definitional difference · 4 repealed | <b>#19533</b> <code>LMS202213 (ancestor)</code> · en-NZ · 3<br><code>/para&gt;&lt;/label-para&gt;&lt;/para&gt;&lt;/label-para&gt;&lt;/para&gt;&lt;/label-para&gt;&lt;/para&gt;&lt;/subprov&gt;<br>&lt;subprov&gt;<br>&lt;label denominator="yes"&gt;3&lt;/label&gt;&lt;para&gt;&lt;text&gt;An order under subsection (1) is seconda</code><br><br><b>#26791</b> <code>LMS1537978</code> · en-NZ · 379<br><code>t 2025&lt;/amending-leg&gt; (2025 No 56).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov id="LMS1537978" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;379&lt;/label&gt;&lt;heading&gt;Some natural person acts protected&lt;/headi</code><br><br><b>#26840</b> <code>LMS267779</code> · en-NZ · 379 · repealed<br><code>t 2025&lt;/amending-leg&gt; (2025 No 56).&lt;/history-note&gt;&lt;/history&gt;&lt;/notes&gt;&lt;/prov&gt;<br>&lt;prov deletion-status="repealed" id="LMS267779" toc="yes"&gt;<br>&lt;label denominator="yes"&gt;379&lt;/label&gt;&lt;heading&gt;Availability of apprenticeship training c</code> |

</details>
