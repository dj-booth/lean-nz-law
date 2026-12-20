# A hand-checked sample of 50 findings, drawn twice (backlog B7)

Structural checks of published text, not legal advice. Not an official
version of New Zealand legislation. A "finding" below is a row of the
report: a structural fact about the published XML, such as a link whose id
is in no file. It is a structural check of published text, not a statement
about the law.

The brief (CLAUDE_BACKLOG.md, B7): "Draw a stratified sample of 50 findings
across finding types (dangling, repealed/expired targets, duplicates,
amendment-chain, parity, defined-term links, element type mismatch) and
Acts, with a fixed random seed recorded. For each: instrument, site,
target, the XML excerpt location, your verdict (true structural finding /
false positive / deliberate) and a one-line reason. Report precision per
type with a confidence interval or at least the counts. If precision for any
type is below 90%, find the cause and fix it, then resample."

## 1. Summary

- **Sample 1** (seed 20261218, the corpus report before this item): 47 of
  50 correct, 94.0% (Wilson 95% interval 83.8–97.9%). 20 true findings, 27
  deliberate, 3 false positives. Two types were below 90%: amendment links
  (2 of 4) and amendment chains (5 of 6).
- **Three causes, three fixes** (section 4). The corpus report changes by
  exactly the rows of those three patterns: amendment-link faults 91 → 62,
  amendment-chain findings 1,511 → 1,510. No other list changes.
- **Sample 2** (seed 20261219, the corpus report after the fixes, no row of
  sample 1): 50 of 50, 100% (92.9–100%). 21 true, 29 deliberate, no false
  positive. Every type is at 100%.
- **Both samples pooled after the fixes**: 97 of 97 (96.2–100%). Sample 1's
  three false positives are exactly the three rows the fixes removed from
  the report; its other 47 rows are still listed.
- **What this cannot show.** Each sample has 3 to 6 rows per type. With 6 of
  6 correct, the Wilson lower bound is 61.0%; with 3 of 3, 43.8%. Pooled,
  the per-type lower bounds are 61.0% to 75.7%. So the per-type counts are
  the evidence. They are not proof that any one type is above 90%. Over all
  types the pooled lower bound is 96.2%.
- **A second reader** (Astra 12, section 12) read all 100 rows in the XML.
  It made the same finding-or-false-positive decision in 100 of 100 rows and
  gave the same verdict in 99 of 100. Sample 1 row 9 is "deliberate" for the
  second reader and "true" for the first; both count as correct. One reason
  was wrong and is corrected (sample 2 row 35). Its verdict stands.

## 2. Method

**Report.** The corpus report of all 8,890 instruments
(`<scratch>/run15/norm`), with the corpus id index (8,890
files, 1,471,522 ids) and the te reo parity results
(`results/corpus/tereo-parity.json`). The same command made both reports
(section 10).

**Types.** The brief's groups map onto 11 report lists. "Duplicates" covers
duplicate labels and ids shared between instruments. "Amendment-chain"
covers the chain checks' findings and the history-note link faults. The
designations below section level (backlog B1 item 3) are an 11th type.

| Type | Report list | Rows before the fixes | Rows after | Quota |
|---|---|---:|---:|---:|
| dangling | `dangling_refs` | 342 | 342 | 6 |
| repealed-target | `repealed_provision_refs` | 8,582 | 8,582 | 5 |
| expired-target | `expired_provision_refs` | 109 | 109 | 3 |
| duplicate-label | `duplicate_labels` | 1,052 | 1,052 | 4 |
| shared-id | `shared_ids` | 146 | 146 | 3 |
| amendment-chain | `amendment_chain_findings` | 1,511 | 1,510 | 6 |
| amendment-link | `amendment_faults` | 91 | 62 | 4 |
| parity | `te_reo_parity.findings` | 58 | 58 | 4 |
| defined-term | `defined_term_faults` | 63 | 63 | 5 |
| type-mismatch | `type_mismatch_refs` | 294 | 294 | 5 |
| subdivision | `subdivision_refs` | 4,618 | 4,618 | 5 |
| all | | 16,866 | 16,836 | 50 |

**Draw** (`docs/review/findings_sample.py draw`). Each type's rows are sorted
by a key and shuffled with the seed. Rows are taken in that order, skipping
any instrument already in the sample (in any type), until the quota is met.
So each instrument is sampled once where the rows allow it. If a type runs
out of new instruments, it takes its other rows in the same order (all 63
defined-term rows are in the Income Tax Act 2007). Sample 2 also leaves out
every instrument and every row of sample 1. A type that still falls short
may then take rows of sample 1's instruments that sample 1 did not take.
Only the defined-term type needed this. Sample 1 was drawn again with the
final script and gave the same 50 rows in the same order.

**Verdicts.** Each row was read in the corpus XML: the reference or note,
its context and its target, with small viewers in the scratch folder.
- **true**: the structural fact holds and nothing in the text makes it so on
  purpose (for example a link to an id in no file).
- **deliberate**: the fact holds and the text makes it so on purpose (for
  example "Repeal section 4(1)(d)" links to the subsection it repealed).
- **false positive**: the fact does not hold.

**XML location.** The tables give the XML file and what to look up in it.
For a reference, "ref N" is its index in the instrument's normalized JSON
(`refs[N]`). That record's `order` is the element's position in the file,
in document order. Other rows give ids: a note and its holder, a shared id,
or a provision.

Precision counts true and deliberate rows as correct, because the checks
report structure. The true share is given as well. The intervals are Wilson
95% intervals. One person read every row for the verdicts below. A second
reader, Astra, read all 100 rows later, at `d8a75be` (section 12).

## 3. Sample 1: before the fixes

Seed 20261218; 50 rows from 45 instruments.

| Type | Sampled | True | Deliberate | False positive | Precision | Wilson 95% | True share |
|---|---:|---:|---:|---:|---:|---:|---:|
| dangling | 6 | 4 | 2 | 0 | 100.0% | 61.0–100.0% | 66.7% |
| repealed-target | 5 | 3 | 2 | 0 | 100.0% | 56.6–100.0% | 60.0% |
| expired-target | 3 | 0 | 3 | 0 | 100.0% | 43.8–100.0% | 0.0% |
| duplicate-label | 4 | 1 | 3 | 0 | 100.0% | 51.0–100.0% | 25.0% |
| shared-id | 3 | 0 | 3 | 0 | 100.0% | 43.8–100.0% | 0.0% |
| amendment-chain | 6 | 2 | 3 | 1 | 83.3% | 43.6–97.0% | 33.3% |
| amendment-link | 4 | 2 | 0 | 2 | 50.0% | 15.0–85.0% | 50.0% |
| parity | 4 | 1 | 3 | 0 | 100.0% | 51.0–100.0% | 25.0% |
| defined-term | 5 | 5 | 0 | 0 | 100.0% | 56.6–100.0% | 100.0% |
| type-mismatch | 5 | 2 | 3 | 0 | 100.0% | 56.6–100.0% | 40.0% |
| subdivision | 5 | 0 | 5 | 0 | 100.0% | 56.6–100.0% | 0.0% |
| all | 50 | 20 | 27 | 3 | 94.0% | 83.8–97.9% | 40.0% |

Weighted by each type's list size, precision is 98.2%.

The three false positives:

1. **Accident Compensation Act 2001 s 329(1)(m)** (row 25, amendment-chain,
   deleted-unrecorded). The paragraph is marked repealed. Its only note
   records an "editorial change made by the PCO, on 29 April 2026, under
   sections 86(1) and 87(o) of the Legislation Act 2019". Section 87(o)
   (read in the corpus copy of that Act) allows "changes ... to show the
   effect of any amendment or repeal". So the deletion is recorded, as an
   editorial change. Pattern: 1 row in the corpus.
2. **Dairy Industry Restructuring Act 2001 s 79** (row 29, amendment-link,
   mismatch). The note says the section "does not apply on and from 30
   November 2012 because of section 109A and the Dairy Industry
   Restructuring (Trading Among Farmers) Order 2012 (SR 2012/345)". The link
   is to this Act's own s 109A. The identifier belongs to the Order, which
   the note cites separately. Pattern: all 24 "SR 2012/345" mismatch rows,
   each on a note with no `amending-leg`.
3. **Health Entitlement Cards Amendment Regulations 2016 r 4(5)** (row 31,
   amendment-link, dangling). In a regulation's note, "(2017 No 29)" after
   the amending-leg "Health Entitlement Cards Amendment Regulations 2017" is
   SR 2017/29. That instrument is revoked and not in the corpus XML. The
   link was read as naming Act 2017 No 29, the Outer Space and High-altitude
   Activities Act 2017, which is loaded, so it looked dangling. Pattern: 5
   rows.

Every row of sample 1:

| # | Type | Instrument | Site | Target | XML location | Verdict | Reason |
|---:|---|---|---|---|---|---|---|
| 1 | dangling | Construction Contracts Amendment Regulations 2015 | body:8 | DLM6635921 '2' | `secondary-legislation_pco-drafted_2015_256_en_2015-11-02.xml` (ref 12 at body:8) | deliberate | '2' in 'replace forms 1 and 2 with the forms 1, 2, and 2A set out in the Schedule' links to the new form 2 inside the amend block of this instrument's own Schedule, the text it inserts |
| 2 | dangling | Infrastructure Funding and Financing (Te Awa Lakes Project Levy) Order 2026 | body:4 | LMS842384 'Schedule 1' | `secondary-legislation_pco-drafted_2026_52_en_2026-03-23.xml` (ref 17 at body:4) | true | 'Schedule 1' in cl 4 links to Schedule 1 of another instrument, the Infrastructure Funding and Financing (Wellington Sludge Minimisation Facility Levy) Order 2023 |
| 3 | dangling | Public Finance (Crown Regional Holdings Limited) Order 2021 | sch#LMS511931#empowering-prov | LMS433776 'cl 3(2)' | `secondary-legislation_pco-drafted_2021_177_en_2021-07-08.xml` (ref 6 at sch#LMS511931#empowering-prov) | true | 'cl 3(2)' in the schedule's empowering-provision note links to cl 3 of another instrument, the Public Finance (Ngāpuhi Investment Fund Limited) Order 2020 |
| 4 | dangling | Taxation (Annual Rates, Trans-Tasman Savings Portability, KiwiSaver, and Remedial Matters) Act 2010 | body:122 | DLM2955246 'schedule 2' | `act_public_2010_109_en_2011-05-01.xml` (ref 400 at body:122) | true | 'schedule 2' links to the table inside schedule 2 (DLM2955246), not to schedule 2 itself (DLM2955245); a table is not a reference target |
| 5 | dangling | Civil Aviation Charges Regulations (No 2) 1991 Amendment Regulations 2012 | body:22/1 | DLM4771261 'Schedule' | `secondary-legislation_pco-drafted_2012_305_en_2012-10-01.xml` (ref 38 at body:22/1) | deliberate | 'the Schedule' in r 22(1) links to the replacement Schedule set out in the amend block of this instrument's schedule, the text it inserts into the principal regulations |
| 6 | dangling | Climate Change (Unique Emissions Factors) Regulations 2009 | body:6/1/a/i | DLM1635632 'regulation 4(1)' | `secondary-legislation_pco-drafted_2009_286_en_2026-01-01B.xml` (ref 59 at body:6/1/a/i) | true | an intref to regulation 4(1) of the Climate Change (Liquid Fossil Fuels) Regulations 2008, which the words name: the target is right but the link is marked internal |
| 7 | repealed-target | Crown Minerals Act 1991 | body:89/3/c | DLM246768 'section 88(2) or (3)' | `act_public_1991_70_en_2026-11-02.xml` (ref 984 at body:89/3/c) | true | s 89(3)(c), inserted in 2025, cites 'a notice of expiry of a permit given under section 88(2) or (3)' but links to the old s 88 (Recorded documents), repealed in 2018; the live s 88 (Notification of expiry of permit, LMS1466154) is the one meant |
| 8 | repealed-target | Taxation (International Taxation, Life Insurance, and Remedial Matters) Act 2009 | body:619/1 | DLM351039 'section 33A(1)(b)(ixa)' | `act_public_2009_34_en_2009-12-08.xml` (ref 2191 at body:619/1) | deliberate | amending instruction 'After section 33A(1)(b)(ixa), the following is inserted' (2009); Tax Administration Act s 33A was repealed in 2016 |
| 9 | repealed-target | Land Transport Act 1998 | body:175A/1 | LMS649420 'section 175' | `act_public_1998_110_en_2026-11-18.xml` (ref 4171 at body:175A/1) | true | live s 175A(1) requires a review of 'the targets ... set out in section 175'; s 175 was repealed on 1 January 2026 |
| 10 | repealed-target | Charities Amendment Act (No 2) 2012 | body:13/4 | DLM59147 '63(3)' | `act_public_2012_43_en_2021-10-28.xml` (ref 14 at body:13/4) | true | live s 13(4) cites sections 56(1), 57, 62(3), 63(3) and 243 of the Employment Relations Act 2000; s 63 was repealed on 6 March 2015 |
| 11 | repealed-target | Land Transport (Motor Vehicle Registration and Licensing) Amendment Regulations 2012 | body:11 | DLM2938416 'regulation 67(3)' | `secondary-legislation_pco-drafted_2012_227_en_2013-12-18.xml` (ref 16 at body:11) | deliberate | amending instruction 'Replace regulation 67(3) with:' (2012); regulation 67 was revoked in 2023 |
| 12 | expired-target | Health and Safety at Work (Hazardous Substances) Regulations 2017 | sch1:1 | DLM385402 'section 160A' | `secondary-legislation_pco-drafted_2017_131_en_2026-09-23.xml` (ref 2052 at sch1:1) | deliberate | 'issued ... under section 160A of the HSNO Act as in force on 28 June 2006': a dated reference to the expired s 160A |
| 13 | expired-target | Bail Amendment Act 2011 | body:14 | DLM4057411 'Sections 7 to 9' | `act_public_2011_82_en_2013-07-01.xml` (ref 39 at body:14) | deliberate | s 14 'Sections 7 to 9 expire on the date that section 15 comes into force': the expiry provision names what it ends |
| 14 | expired-target | Aquaculture Reform (Repeals and Transitional Provisions) Act 2004 | body:58 | DLM325332 'Section 57' | `act_public_2004_109_en_2023-12-23.xml` (ref 645 at body:58) | deliberate | s 58 'Section 57 expires on the close of ...': the expiry provision names what it ends |
| 15 | duplicate-label | Double Tax Agreements (Turks and Caicos Islands) Order 2010 | sch#DLM3001209:1./m | 2 copies of 1./m (live) | `secondary-legislation_pco-drafted_2010_156_en_2010-06-08.xml` (copies have no id) | true | Article 4(1) of the reproduced agreement has two paragraphs labelled (m), 'Requested Party' and 'Requesting Party' |
| 16 | duplicate-label | Commerce Act 1986 | body:57ZA | 2 copies of 57ZA (reused-after-repeal) | `act_public_1986_5_en_2026-11-02B.xml` (ids LMS1506101, DLM88798) | deliberate | label reused after repeal: the live s 57ZA (water services) and the old s 57ZA (Part 4A, repealed 2004) |
| 17 | duplicate-label | Land Transport Management Act 2003 | body:65L | 3 copies of 65L (reused-after-repeal) | `act_public_2003_118_en_2026-11-18.xml` (ids LMS1702459, LMS56357, DLM1472479) | deliberate | label reused after repeal: the live s 65L and two repealed ones (2013, 2024) |
| 18 | duplicate-label | Maungaharuru-Tangitū Hapū Claims Settlement Act 2014 | body:8/15 | 2 copies of 8/15 (parallel-text) | `act_public_2014_12_en_2022-04-12.xml` (copies have no id) | deliberate | s 8(15) in Māori and then in English, untagged: parallel texts carry the same labels |
| 19 | shared-id | Resource Management (Forms, Fees, and Procedure) Regulations 2003 | - | DLM3134143 | `secondary-legislation_pco-drafted_2003_153_en_2026-10-23.xml` (id in DLM195259, DLM3134100) | deliberate | form 8's table carries one id in the Resource Management (Forms, Fees, and Procedure) Regulations 2003 and in the amend block of the 2010 amendment regulations that inserted it |
| 20 | shared-id | Takeovers Regulations 2000 | - | DLM10132 | `secondary-legislation_pco-drafted_2000_210_en_2025-03-30.xml` (id in DLM10100, DLM4094903) | deliberate | the def-term 'director' in the Takeovers Code (Takeovers Regulations 2000) and in the amend block of the Companies Amendment Act 2014 that inserted it share an id |
| 21 | shared-id | Smokefree Environments and Regulated Products Act 1990 | - | DLM3640014 | `act_public_1990_108_en_2026-07-10.xml` (id in DLM223190, DLM3418502) | deliberate | s 25A of the Smokefree Environments and Regulated Products Act 1990 (repealed) and the amend block of the 2011 amendment Act that inserted it share an id |
| 22 | amendment-chain | Income Tax Act 2007 | body:YA 1 (assent) | note LMS199589 | `act_public_2007_97_en_2026-09-04.xml` (holder DLM1520575, note LMS199589) | deliberate | a YA 1 definition 'inserted, on 1 April 2019' by an Act assented on 7 May 2019: the note's date is before assent, a retrospective start at the tax year |
| 23 | amendment-chain | Statutes Amendment Act 1936 | body:76 (deleted-unrecorded) | no note | `act_public_1936_58_en_2007-09-03.xml` (holder DLM221726) | true | s 76 is marked repealed; the Act's 7 history notes do not record it, and none names it |
| 24 | amendment-chain | Statutes Amendment Act 1946 | body:39 (deleted-unrecorded) | no note | `act_public_1946_40_en_2007-09-03.xml` (holder DLM242198) | true | s 39 is marked repealed; the Act's 7 history notes do not record it, and none names it |
| 25 | amendment-chain | Accident Compensation Act 2001 | body:329/1/m (deleted-unrecorded) | no note | `act_public_2001_49_en_2026-07-10.xml` (the holder has no id: body:329/1/m) | false-positive | s 329(1)(m) is marked repealed and its own note records an 'editorial change made by the PCO' under ss 86(1) and 87(o) of the Legislation Act 2019 (changes to show the effect of an amendment or repeal): the change is recorded, as an editorial change |
| 26 | amendment-chain | Taxation (Annual Rates for 2020–21, Feasibility Expenditure, and Remedial Matters) Act 2021 | body:2 (after-version) | note LMS622276 | `act_public_2021_8_en_2021-03-30B.xml` (holder LMS352581, note LMS622276) | deliberate | after-version: the note records sections brought into force on 8 December 2021, after the version's 30 March 2021 as-at date (staged commencement, expected) |
| 27 | amendment-chain | Tax Administration Act 1994 | body:141EC (assent) | note LMS200896 | `act_public_1994_166_en_2026-10-01.xml` (holder DLM356481, note LMS200896) | deliberate | 'amended, on 1 April 2019' by the Taxation (Research and Development Tax Credits) Act 2019, assented on 7 May 2019: retrospective |
| 28 | amendment-link | Child Support Act 1991 | body:165 | DLM1523176 'section ZA 2(1)' | `act_public_1991_142_en_2026-03-31.xml` (ref 1679 at body:165) | true | the note gives '(2007 No 35)' for the Income Tax Act 2007, which is 2007 No 97; the link is in the Income Tax Act 2007 |
| 29 | amendment-link | Dairy Industry Restructuring Act 2001 | body:79 | DLM4639265 'section 109A' | `act_public_2001_51_en_2026-10-20B.xml` (ref 578 at body:79) | false-positive | the note says s 79 'does not apply ... because of section 109A and the Dairy Industry Restructuring (Trading Among Farmers) Order 2012 (SR 2012/345)': the link is to this Act's own s 109A, and the identifier is the Order's, which the note names separately |
| 30 | amendment-link | Student Loan Scheme Act 2011 | body:207 | DLM7030642 'section 379(2)' | `act_public_2011_62_en_2026-04-01.xml` (ref 1084 at body:207) | true | the note gives '(2007 No 14)' for the Taxation (Annual Rates for 2016–17, Closely Held Companies, and Remedial Matters) Act 2017, which is 2017 No 14 |
| 31 | amendment-link | Health Entitlement Cards Amendment Regulations 2016 | body:4 | DLM7117609 'regulation 5(b)' | `secondary-legislation_pco-drafted_2016_44_en_2017-04-01.xml` (ref 9 at body:4) | false-positive | in a regulation's note '(2017 No 29)' names the Health Entitlement Cards Amendment Regulations 2017 (SR 2017/29, revoked, not in the corpus XML), as the note's title says, not Act 2017 No 29 (Outer Space and High-altitude Activities Act 2017) |
| 32 | parity | Ngāti Tūwharetoa Claims Settlement Act 2018 | DLM7381741 (pair 1) | headings (number restart) | `act_public_2018_55_en_2022-04-12B.xml` (prov DLM7381741) | deliberate | the Māori run of s 8 carries its Māori heading as a crosshead; the English heading is the provision's own |
| 33 | parity | Ngāti Maru (Taranaki) Claims Settlement Act 2022 | LMS493520 (pair 2) | headings (number restart) | `act_public_2022_9_en_2022-03-30.xml` (prov LMS493520) | deliberate | the Māori run of s 9 opens with a heading-only subsection 'He Whakaaetanga'; the English heading is the provision's own |
| 34 | parity | Te Aupouri Claims Settlement Act 2015 | DLM6576313 (pair 1) | paragraph_breaks (number restart) | `act_public_2015_77_en_2022-04-12B.xml` (prov DLM6576313) | true | the English run of s 7 opens with an unlabelled introductory sentence; the Māori run has no counterpart (it opens with a pepeha crosshead) |
| 35 | parity | Te Ture Whakatupua mō Te Kāhui Tupua 2025/Taranaki Maunga Collective Redress Act 2025 | LMS899483 (pair 2) | empty_elements (number restart) | `act_public_2025_1_en_2025-02-01B.xml` (prov LMS899483) | deliberate | an empty unlabelled subsection separates the Māori and English runs of s 5 (a spacer) |
| 36 | defined-term | Income Tax Act 2007 | body:MZ 3 | DLM1520630 'adverse event deposit' | `act_public_2007_97_en_2026-09-04.xml` (ref 38469 at body:MZ 3) | true | MZ 3's 'Defined in this Act' list links 'adverse event deposit' to its definition, marked repealed in YA 1 |
| 37 | defined-term | Income Tax Act 2007 | body:OA 2 | DLM4593331 'CTR account' | `act_public_2007_97_en_2026-09-04.xml` (ref 38494 at body:OA 2) | true | OA 2's 'Defined in this Act' list links 'CTR account' to its definition, marked repealed in YA 1 |
| 38 | defined-term | Income Tax Act 2007 | body:EY 48 | DLM4593552 'policyholder income formula' | `act_public_2007_97_en_2026-09-04.xml` (ref 20482 at body:EY 48) | true | EY 48's 'Defined in this Act' list links 'policyholder income formula' to its definition, marked repealed in YA 1 |
| 39 | defined-term | Income Tax Act 2007 | body:EE 35 | DLM3654041 'special excluded depreciable property' | `act_public_2007_97_en_2026-09-04.xml` (ref 12873 at body:EE 35) | true | EE 35's 'Defined in this Act' list links 'special excluded depreciable property' to its definition, marked repealed in YA 1 |
| 40 | defined-term | Income Tax Act 2007 | body:OA 18 | DLM4593321 'combined imputation and CTR ratio' | `act_public_2007_97_en_2026-09-04.xml` (ref 38820 at body:OA 18) | true | OA 18's 'Defined in this Act' list links 'combined imputation and CTR ratio' to its definition, marked repealed in YA 1 |
| 41 | type-mismatch | Overseas Investment Act 2005 | sch1AA:37/2 | LMS111984 'Part 1' | `act_public_2005_82_en_2026-10-20.xml` (ref 1387 at sch1AA:37/2) | true | 'Part 1 of this schedule' is marked as an extref to its own instrument |
| 42 | type-mismatch | International War Crimes Tribunals Act 1995 | body:62 | DLM388055 'Act(s)' | `act_public_1995_27_en_2021-10-28.xml` (ref 194 at body:62) | deliberate | 'Amendment(s) incorporated in the Act(s)': by convention the leg-title links to the provision that received the amendment (s 10B of the Diplomatic Privileges and Immunities Act 1968) |
| 43 | type-mismatch | Education (School Attendance) Amendment Regulations 2025 | body:6 | LMS1554094 'regulation 5' | `secondary-legislation_pco-drafted_2025_303_en_2025-12-08.xml` (ref 6 at body:6) | true | 'After regulation 5, insert:' links to this amending instrument's own regulation 5, not to regulation 5 of the regulations it amends |
| 44 | type-mismatch | Financial Markets Conduct Regulations 2014 | sch25:1 | DLM6293697 'Part 9' | `secondary-legislation_pco-drafted_2014_326_en_2026-07-01.xml` (ref 3550 at sch25:1) | deliberate | the prescribed statement names 'Part 9 of the Financial Markets Conduct Regulations 2014' by title inside those Regulations |
| 45 | type-mismatch | International Crimes and International Criminal Court Act 2000 | body:183 | DLM388058 'Act(s)' | `act_public_2000_26_en_2021-10-28.xml` (ref 625 at body:183) | deliberate | 'Amendment(s) incorporated in the Act(s)': the leg-title links to s 10C of the Diplomatic Privileges and Immunities Act 1968, which received the amendment |
| 46 | subdivision | Misuse of Drugs Amendment Regulations 2022 | body:9/4 | DLM55901 'regulation 29(4)(a) and (b)' | `secondary-legislation_pco-drafted_2022_303_en_2022-11-21.xml` (ref 22 at body:9/4) | deliberate | 'Revoke regulation 29(4)(a) and (b)': the instruction names what it revoked |
| 47 | subdivision | Electoral Amendment Regulations 2020 | body:11/2 | DLM210529 'regulation 48(7)' | `secondary-legislation_pco-drafted_2020_122_en_2020-06-22.xml` (ref 11 at body:11/2) | deliberate | 'Replace regulation 48(7) with:' (2020); regulation 48 was replaced on 20 April 2026 and now has subclauses (1) to (5) |
| 48 | subdivision | Sentencing (Electronic Monitoring of Offenders) Amendment Act 2016 | body:6/3 | DLM136039 'section 54I(4)(c)' | `act_public_2016_47_en_2016-09-22.xml` (ref 6 at body:6/3) | deliberate | 'Repeal section 54I(4)(c)': the instruction names what it repealed |
| 49 | subdivision | Taxation (Annual Rates for 2016–17, Closely Held Companies, and Remedial Matters) Act 2017 | body:124/4 | DLM1517160 'section HA 15(5)' | `act_public_2017_14_en_2018-03-29.xml` (ref 606 at body:124/4) | deliberate | 'Repeal section HA 15(5)': the instruction names what it repealed |
| 50 | subdivision | Regulatory Systems (Internal Affairs) Amendment Act 2026 | body:40/2 | DLM1777916 'section 67(2) to (4)' | `act_public_2026_26_en_2026-06-05D.xml` (ref 65 at body:40/2) | deliberate | 'Repeal section 67(2) to (4)': the instruction names what it repealed |

## 4. The fixes

**F1: a link to the citing instrument's own provision**
(`nzlaw.faults.amendment_links`). The link's one host holder is the citing
instrument itself, and the note has no `amending-leg` tying the link to
another instrument. Then the link is to a provision of this instrument:
PCO writes "section 109A", not "section 109A of this Act". The note's
identifier belongs to another instrument the note cites, so it is not
compared with the link. The link counts as resolved and is listed under
`amendment_chains.own_instrument_links` (24 corpus rows, labelled
`mechanical`). With an amending-leg, the same link is still a mismatch (a
control in the test).

**F2: a regulation's Act-form number** (`nzlaw.faults.amendment_links`).
In secondary legislation, a note's Act-form number whose link resolves
nowhere is read as the secondary legislation of that year and number when
all of these hold:
- the note has at least one amending-leg;
- no leg is an Act's title ("... Act 2017");
- no leg gives the title of the Act of that number;
- that Act is loaded or in the corpus, so its title is known.

This is how the chain checks already bind such a note
(`chains._Dates.amending`, the format variant). If that regulation is
outside the corpus, the link is "nowhere", named outside the corpus. It is
listed under `amendment_chains.format_variants_outside` (5 corpus rows). If
the regulation is loaded and lacks the id, the link is dangling against the
regulation.

The first version of F2 had no leg guards. The corpus comparison then
showed 4 more rows listed: notes in the Health (Infirm and Neglected
Persons) Regulations 1958 and the Alcohol Advisory Council Regulations 1978
that give the Act's title in plain text. One is "section 111(2) of the New
Zealand Public Health and Disability Act 2000 (2000 No 91)". The normalized
notes keep only the `amending-leg` titles, so a note with no leg keeps the
Act. Those 4 rows were never faults; with the guards they are not listed
either.

**F3: an editorial change to show a repeal** (`nzlaw.chains`). Take a
provision marked deleted with no deletion note. If a note on it or above it
records an editorial change under section 87(o) of the Legislation Act 2019
and names it, the deletion counts as recorded, under the new deletion
counter `recorded_by_an_editorial_change`. Such a note is not a deletion
note for the converse check. An editorial change under another paragraph
of s 87 (for example 87(l)), or under another Act, does not record a
deletion.

**Tests.** Four new tests:
- `tests/test_links.py`, `SampleReadingTests`: F1 with its control, and F2
  with five controls that keep the Act and stay dangling:
  - the leg gives the Act's title;
  - the leg is another Act's title;
  - no leg, with the Act's title in plain text;
  - no leg, with a regulation's title in plain text;
  - an Act's own note.

  Two more cases: the regulation of that number is loaded and lacks the
  id (dangling against the regulation), and an Act outside the corpus
  (not read as anything else);
- `tests/test_chains.py`, `EditorialChangeTests`: F3 and its controls.

Each fix was switched off in a copy of the code (`b7_fix_off.py`). Each
test fails only with its own fix off, and so does each F2 guard:

| Switched off | F1 test | F2 test | F3 test |
|---|---|---|---|
| F1 (`and not own`) | FAILED | OK | OK |
| F2 (the reading) | OK | FAILED | OK |
| F3 (`shows_effect`) | OK | OK | FAILED |
| F2's leg guard | OK | FAILED (2 errors) | OK |
| F2's Act-title guard | OK | FAILED (1 error) | OK |

**The corpus report, before and after** (`b7_compare.py`, by row key):

| List | Before | After | Change |
|---|---:|---:|---|
| amendment_faults | 91 | 62 | −24 Dairy Industry Restructuring Act 2001 (SR 2012/345), −5 Health Entitlement Cards Amendment Regulations 2016 |
| amendment_chain_findings | 1,511 | 1,510 | −1 deleted-unrecorded, Accident Compensation Act 2001 s 329(1)(m) |
| amendment_chains.own_instrument_links | – | 24 | new list: the 24 Dairy rows, all on SR 2012/345 |
| amendment_chains.format_variants_outside | – | 5 | new list: the 5 Health Entitlement Cards rows |
| every other list | | | unchanged, row for row |

Link outcomes: resolved 169,266 → 169,290 (+24). "Nowhere; the note names
an instrument that is not in the corpus": 5,977 → 5,982 (+5). Faults 91 →
62. Deletions: recorded 23,641 → 23,642, unrecorded 544 → 543,
`recorded_by_an_editorial_change` 1.

**Golden files (intended changes).**
- `results/fixtures/report.json` gains the three new keys, each empty or
  zero:
  - `"recorded_by_an_editorial_change": 0` in the deletion counts;
  - `"format_variants_outside": []` and `"own_instrument_links": []` in
    `amendment_chains`;
  - their two entries in the evidence summary.
- `results/fixtures/report.md` adds "recorded by an editorial change 0" to
  the deletions line.
- `results/fixtures/counts.json` is unchanged.
- `results/corpus/report-summary.json` and
  `results/corpus/amendment-chain-findings.jsonl.gz` were regenerated from
  the new corpus report. They were last written at b8bcecf, so the summary
  also gains what B1 and B3 added (the subdivision lists, denominators,
  evidence labels). Row for row, the chain rows differ from b8bcecf's only
  by B3's `evidence` field and the removed s 329(1)(m) row.

## 5. Sample 2: after the fixes

Seed 20261219; 50 rows from 46 instruments.

| Type | Sampled | True | Deliberate | False positive | Precision | Wilson 95% | True share |
|---|---:|---:|---:|---:|---:|---:|---:|
| dangling | 6 | 2 | 4 | 0 | 100.0% | 61.0–100.0% | 33.3% |
| repealed-target | 5 | 1 | 4 | 0 | 100.0% | 56.6–100.0% | 20.0% |
| expired-target | 3 | 1 | 2 | 0 | 100.0% | 43.8–100.0% | 33.3% |
| duplicate-label | 4 | 1 | 3 | 0 | 100.0% | 51.0–100.0% | 25.0% |
| shared-id | 3 | 1 | 2 | 0 | 100.0% | 43.8–100.0% | 33.3% |
| amendment-chain | 6 | 2 | 4 | 0 | 100.0% | 61.0–100.0% | 33.3% |
| amendment-link | 4 | 4 | 0 | 0 | 100.0% | 51.0–100.0% | 100.0% |
| parity | 4 | 1 | 3 | 0 | 100.0% | 51.0–100.0% | 25.0% |
| defined-term | 5 | 5 | 0 | 0 | 100.0% | 56.6–100.0% | 100.0% |
| type-mismatch | 5 | 3 | 2 | 0 | 100.0% | 56.6–100.0% | 60.0% |
| subdivision | 5 | 0 | 5 | 0 | 100.0% | 56.6–100.0% | 0.0% |
| all | 50 | 21 | 29 | 0 | 100.0% | 92.9–100.0% | 42.0% |

Weighted by each type's list size, precision is 100.0%.

Every row of sample 2:

| # | Type | Instrument | Site | Target | XML location | Verdict | Reason |
|---:|---|---|---|---|---|---|---|
| 1 | dangling | Shop Trading Hours Amendment Act 2016 | body:4 | DLM212353 'Long Title' | `act_public_2016_39_en_2016-08-29.xml` (ref 2 at body:4) | deliberate | 'Repeal the Long Title.' links to the long title of the Shop Trading Hours Act 1990, the element it repeals (now marked repealed); a long title is not a reference target |
| 2 | dangling | Hazardous Substances and New Organisms (Methodology) Order 1998 | schSchedule#schedule.misc | DLM255812 'clause 26' | `secondary-legislation_pco-drafted_1998_217_en_2011-07-01.xml` (ref 28 at schSchedule#schedule.misc) | true | 'clause 26' in clause 27(1) of the Schedule links to DLM255812, an id in no corpus file; clause 26 is an item with no id |
| 3 | dangling | Immigration (Visa, Entry Permission, and Related Matters) Amendment Regulations (No 3) 2014 Amendment Regulations 2014 | body:4 | DLM6233625 'Schedule 2A' | `secondary-legislation_pco-drafted_2014_390_en_2014-12-08.xml` (ref 4 at body:4) | deliberate | 'In the Schedule, new Schedule 2A, replace ...' links to new Schedule 2A in the amend block of the (No 3) 2014 Amendment Regulations (SR 2014/283), the text these regulations amend |
| 4 | dangling | Ngati Toa Rangatira Claims Settlement Act 2014 | body:152/5 | DLM444971 'section 94' | `act_public_2014_17_en_2026-07-10.xml` (ref 574 at body:152/5) | true | 'subsequent transfer under section 94' means this Act's s 94 (Subsequent transfer of Onehunga Bay or Te Onepoto Bay, DLM5953926); the intref goes to s 94 of the Reserves Act 1977 (Offences on reserves) |
| 5 | dangling | Reserves and Other Lands Disposal Act 1985 | body:4/12 | DLM335473 'Act(s)' | `act_public_1985_70_en_1985-04-02.xml` (ref 14 at body:4/12) | deliberate | 'Amendment(s) incorporated in the Act(s)': by convention the link goes to the amended Act, here the body of the Victoria University of Wellington Act 1961 |
| 6 | dangling | Building (Earthquake-prone Buildings) Amendment Act 2016 | body:42/2/b | DLM3387929 'Schedule 1B' | `act_public_2016_22_en_2017-07-01.xml` (ref 59 at body:42/2/b) | deliberate | 'in new Schedule 1B, clause 1(e), replace ...' links to new Schedule 1B in the amend block of the Building Amendment Act 2012, the text it amends |
| 7 | repealed-target | Health Act 1956 | body:22J | DLM306674 'section 22I' | `act_public_1956_65_en_2026-09-10.xml` (ref 261 at body:22J) | deliberate | s 22J: '... section 22I shall be deemed to have been repealed': the repealing provision names what it repeals |
| 8 | repealed-target | Financial Markets Conduct Act 2013 | sch4:36/1 | DLM4091808 'section 547' | `act_public_2013_69_en_2026-11-02B.xml` (ref 3816 at sch4:36/1) | deliberate | transitional Sch 4 cl 36(1) applies 'regulations made under section 547 until the end of the transition period'; s 547 was repealed by its own terms (s 547(3)) on the close of 14 September 2018 |
| 9 | repealed-target | Takeovers Code (Class Exemptions) Notice (No 2) 2001 Amendment Notice (No 2) 2017 | body:4 | DLM6630008 'clause 25C' | `secondary-legislation_pco-drafted_2017_115_en_2017-05-29.xml` (ref 3 at body:4) | deliberate | amending instruction 'After clause 25C, insert:' (2017); clause 25C was revoked on 29 October 2018 |
| 10 | repealed-target | Healthy Futures (Pae Ora) Amendment Act 2026 | body:29 | LMS575544 'sections 56 to 58' | `act_public_2026_40_en_2026-07-09C.xml` (ref 47 at body:29) | deliberate | 'Repeal sections 56 to 58 and the cross-heading above section 56.': the instruction names what it repealed |
| 11 | repealed-target | Severe Weather Emergency Recovery (Waka Kotahi New Zealand Transport Agency) Order 2023 | body:4/1 | LMS824411 'section 331B(7)' | `secondary-legislation_pco-drafted_2023_279_en_2026-10-23.xml` (ref 9 at body:4/1) | true | the Order's live definition of 'culturally significant land' cites RMA s 331B(7); s 331B was repealed on the close of 1 April 2024 (s 331F(1)) |
| 12 | expired-target | Summary Proceedings Amendment Act (No 2) 2011 | body:2/1 | DLM4059015 'Sections 4 to 6' | `act_public_2011_94_en_2013-07-01.xml` (ref 1 at body:2/1) | deliberate | 'Sections 4 to 6 come into force on a date appointed ...': the commencement provision names what it commences; s 4 expired on 1 July 2013 by s 6 |
| 13 | expired-target | Biosecurity Act 1993 | body:173 | DLM317147 'Schedule 7' | `act_public_1993_95_en_2026-11-02.xml` (ref 2115 at body:173) | deliberate | transitional s 173 continued for at most 2 years the regulations listed in Schedule 7, marked spent on 29 July 1998: it names the list it saved |
| 14 | expired-target | Hazardous Substances and New Organisms Act 1996 | body:96F/a | DLM385162 'Parts 11 to 15' | `act_public_1996_30_en_2026-10-09.xml` (ref 1255 at body:96F/a) | true | live s 96F(a) disapplies 'Parts 11 to 15' for a substance under a group standard; Part 11 (transitional provisions) expired on 2 July 2006 (s 152(1)(b)), and nothing dates the reference |
| 15 | duplicate-label | Electoral Amendment Act 2007 | body:24/2 | 2 copies of 24/2 (live) | `act_public_2007_113_en_2008-01-11.xml` (copies have no id) | true | the new s 224(2) that s 24(3) substitutes is marked up as a second subprov (2) of s 24 itself, outside an amend block (only its paragraphs (a) to (d) are in one) |
| 16 | duplicate-label | Industrial and Provident Societies Act 1908 | body:22/2 | 2 copies of 22/2 (reused-after-repeal) | `act_public_1908_81_en_2025-03-30.xml` (copies have no id) | deliberate | label reused after repeal: the live s 22(2) (inserted 28 October 2021) and the old s 22(2), marked repealed |
| 17 | duplicate-label | Fisheries Act 1996 | body:369L/3 | 2 copies of 369L/3 (reused-after-repeal) | `act_public_1996_88_en_2026-10-01.xml` (copies have no id) | deliberate | label reused after expiry: the live s 369L(3) (inserted 28 October 2021) and the old s 369L(3) (expired 1 February 2007) |
| 18 | duplicate-label | Ngāti Awa Claims Settlement Act 2005 | body:23 | 2 copies of 23 (parallel-text) | `act_public_2005_28_en_2025-04-05.xml` (copies have no id) | deliberate | preamble paragraph 23 in Māori and then in English, both tagged en-NZ: parallel texts carry the same labels |
| 19 | shared-id | Taxation (Limited Partnerships) Act 2008 | - | DLM1185088 | `act_public_2008_2_en_2008-03-13.xml` (id in DLM1185002, DLM1512300) | deliberate | the 'Defined in this Act' aids of Income Tax Act 2007 s HG 9 and of the amend block of the Taxation (Limited Partnerships) Act 2008 s 19 that inserted it share an id |
| 20 | shared-id | Waste Minimisation (Calculation and Payment of Waste Disposal Levy) Regulations 2009 | - | DLM1213404 | `secondary-legislation_pco-drafted_2009_144_en_2024-07-01.xml` (id in DLM2055711, DLM999800) | true | one id on two different formulas in unrelated instruments: Waste Minimisation Act 2008 s 31(2) (territorial authority's share) and the Waste Minimisation (Calculation and Payment of Waste Disposal Levy) Regulations 2009 r 38(3) (quarterly share) |
| 21 | shared-id | High Court Amendment Rules (No 2) 2009 | - | DLM2486551 | `secondary-legislation_pco-drafted_2009_334_en_2009-10-27.xml` (id in DLM2486529, DLM6959800) | deliberate | form G 25's table in the High Court Rules 2016 and in the amend block of the High Court Amendment Rules (No 2) 2009 that inserted it share an id |
| 22 | amendment-chain | Resource Management (Duration of Consents) Amendment Act 2025 | body:2 (after-version) | note LMS1563311 | `act_public_2025_77_en_2025-12-16B.xml` (holder LMS1556938, note LMS1563311) | deliberate | after-version: an editorial change made by PCO on 24 December 2025 (Legislation Act 2019 ss 86(1), 87(m)), shown in the republished version as at 16 December 2025 ('B'); the as-at date stays |
| 23 | amendment-chain | Statutes Amendment Act 1947 | body:45 (deleted-unrecorded) | no note | `act_public_1947_60_en_2007-09-03.xml` (holder DLM246609) | true | s 45 is marked repealed; the Act's history notes name (2), (4), 30, 34 to 38, 35, 44, 52 and 57, none records it |
| 24 | amendment-chain | Education and Training Amendment Act 2024 | body:77 (after-version) | note LMS1008605 | `act_public_2024_40_en_2024-09-30B.xml` (holder LMS965405, note LMS1008605) | deliberate | after-version: an editorial change made by PCO on 21 November 2024, shown in the republished version as at 30 September 2024 ('B') |
| 25 | amendment-chain | Ngāti Pāoa Claims Settlement Act 2025 | body:2 (after-version) | note LMS1563308 | `act_public_2025_61_en_2025-11-12B.xml` (holder LMS797537, note LMS1563308) | deliberate | after-version: an editorial change made by PCO on 24 December 2025, shown in the republished version as at 12 November 2025 ('B') |
| 26 | amendment-chain | Social Security Amendment Act 2025 | body:19 (after-version) | note LMS1551038 | `act_public_2025_25_en_2025-05-21B.xml` (holder LMS1025584, note LMS1551038) | deliberate | after-version: an editorial change made by PCO on 20 November 2025, shown in the republished version as at 21 May 2025 ('B') |
| 27 | amendment-chain | Cook Islands Act 1915 | body:349A (commencement) | note DLM184207 | `act_public_1915_40_en_2021-10-28.xml` (holder DLM183999, note DLM184207) | true | the note 'In subsection (2)(f) the words in double square brackets have been substituted ... pursuant to section 5(2) and (3) of the Criminal Justice Amendment Act 1969' gives no date |
| 28 | amendment-link | Taxation Review Authorities Act 1994 | body:13 | LMS757517 'section 35' | `act_public_1994_165_en_2025-11-27.xml` (ref 35 at body:13) | true | the note gives '(2024 No 34)' for the Charities Amendment Act 2023, which is 2023 No 34; the link is to its s 35 |
| 29 | amendment-link | Gambling (Class 4 Net Proceeds) Regulations 2004 | body:16A | DLM3601228 'regulation 7' | `secondary-legislation_pco-drafted_2004_365_en_2020-07-01.xml` (ref 45 at body:16A) | true | the note's link DLM3601228 is in no corpus file; reg 7 of SR 2011/277 ('New regulation 16A inserted') is DLM3928422 |
| 30 | amendment-link | Gas Governance (Compliance) Regulations 2008 | body:4 | LMS777141 'regulation 5' | `secondary-legislation_pco-drafted_2008_253_en_2023-04-01.xml` (ref 32 at body:4) | true | the note gives '(SL 2023/289)' for the Gas Governance (Compliance) Amendment Regulations 2022, which are SL 2022/289; the link is to their reg 5 |
| 31 | amendment-link | Maori Purposes Act 1979 | body:21 | DLM373324 'section 34(1)' | `act_public_1979_136_en_1998-10-22.xml` (ref 28 at body:21) | true | the note names Te Runanga o Ngai Tahu Act 1996 (1996 No 1 (P)), a private Act; the link is to s 34 of the public Conservation Amendment Act 1996 (1996 No 1) |
| 32 | parity | Te Kawerau ā Maki Claims Settlement Act 2015 | DLM6055226 (pair 2) | headings (number restart) | `act_public_2015_75_en_2022-04-12B.xml` (prov DLM6055226) | deliberate | the Māori run of s 9 carries its Māori heading as a crosshead ('Whakapāhatanga a te Karauna mō Te Kawerau ā Maki'); the English heading is the provision's own |
| 33 | parity | Ngāti Kuri Claims Settlement Act 2015 | DLM6055893 (pair 3) | headings (number restart) | `act_public_2015_76_en_2022-04-12.xml` (prov DLM6055893) | deliberate | the Māori run of s 10 carries its Māori heading as a crosshead ('Te Whakapāha ā Te Karauna'); the English heading is the provision's own |
| 34 | parity | Te Rarawa Claims Settlement Act 2015 | DLM6577214 (pair 1) | headings (number restart) | `act_public_2015_79_en_2022-04-12.xml` (prov DLM6577214) | deliberate | the Māori run of s 8 carries its Māori heading as a crosshead ('Whakarāpototanga ā-hītori'); the English heading is the provision's own |
| 35 | parity | Whakatōhea Claims Settlement Act 2024 | LMS379259 (pair 2) | label sequence (language headings) | `act_public_2024_15_en_2024-06-04B.xml` (prov LMS379259) | true | s 9's two runs first differ in (7), (a)(i)-(iii), (b) in English against (a)-(d) in Māori, and again in (11), (a)-(b) against (a)-(c); the English run does have (5)(a)-(b), in English words tagged xml:lang mi-NZ (reason corrected after the second reading) |
| 36 | defined-term | Income Tax Act 2007 | body:CZ 13 | DLM1522892 'unit trust' | `act_public_2007_97_en_2026-09-04.xml` (ref 6076 at body:CZ 13) | true | CZ 13's 'unit trust' links to DLM1522892, an id in no corpus file; the definition in YA 1 is LMS448031 (also DLM1522918) |
| 37 | defined-term | Income Tax Act 2007 | body:IT 1 | DLM4593554 'policyholder net loss' | `act_public_2007_97_en_2026-09-04.xml` (ref 34155 at body:IT 1) | true | IT 1's 'policyholder net loss' links to its definition, marked repealed in YA 1 |
| 38 | defined-term | Income Tax Act 2007 | body:CW 16E | DLM6442269 'out-of-town secondment' | `act_public_2007_97_en_2026-09-04.xml` (ref 4024 at body:CW 16E) | true | CW 16E's 'out-of-town secondment' links to DLM6442269, an id in no corpus file; the term is defined in CW 16B (DLM6439783) and YA 1 |
| 39 | defined-term | Income Tax Act 2007 | body:IS 2 | DLM1521924 'mining permit area' | `act_public_2007_97_en_2026-09-04.xml` (ref 34096 at body:IS 2) | true | IS 2's 'mining permit area' links to its definition, marked repealed in YA 1 |
| 40 | defined-term | Income Tax Act 2007 | body:YC 12 | DLM1522892 'unit trust' | `act_public_2007_97_en_2026-09-04.xml` (ref 52605 at body:YC 12) | true | YC 12's 'unit trust' links to DLM1522892, an id in no corpus file (as in CZ 13) |
| 41 | type-mismatch | Credit Contracts and Consumer Finance Act 2003 | sch1AA:3/2/f | DLM6501318 'section 9C(2)' | `act_public_2003_52_en_2026-07-01B.xml` (ref 1637 at sch1AA:3/2/f) | deliberate | 'see section 9C(2) of the principal Act, as inserted by section 9 of the 2014 Act': the transitional words, enacted in the 2014 amendment Act, name the principal Act, now this Act; the extref matches them |
| 42 | type-mismatch | Social Workers Registration Legislation Act 2019 | body:61 | LMS89910 'section 39(1)' | `act_public_2019_3_en_2024-02-22.xml` (ref 154 at body:61) | true | 'In section 39(1), after social work, insert' links to this amending Act's own s 39, not to s 39 of the Act it amends |
| 43 | type-mismatch | Court Martial Appeal Court Rules 2008 | body:44/3 | DLM1454704 'rule 43(1)(b)' | `secondary-legislation_pco-drafted_2008_238_en_2022-06-23.xml` (ref 61 at body:44/3) | true | 'rule 43(1)(b)' in r 44(3) is marked as an extref to its own instrument |
| 44 | type-mismatch | Ngāti Mutunga Claims Settlement Act 2006 | body:7/7/d/ii | DLM435834 'Treaty of Waitangi (te Tiriti o Waitangi)' | `act_public_2006_61_en_2022-04-12.xml` (ref 22 at body:7/7/d/ii) | deliberate | 'Treaty of Waitangi (te Tiriti o Waitangi)' links to Schedule 1 of the Treaty of Waitangi Act 1975, which sets out the Treaty's text |
| 45 | type-mismatch | Statutes Amendment Act 2016 | sch1#empowering-prov | DLM6623768 's 19' | `act_public_2016_104_en_2016-12-16.xml` (ref 173 at sch1#empowering-prov) | true | the schedule's empowering provision 's 19' (this Act's own s 19) is marked as an extref |
| 46 | subdivision | Legislation Amendment Act 2026 | body:5/1 | DLM7298132 'section 4(1)(d)' | `act_public_2026_7_en_2026-03-16B.xml` (ref 29 at body:5/1) | deliberate | 'Repeal section 4(1)(d).': the instruction names what it repealed |
| 47 | subdivision | New Zealand Superannuation and Retirement Income Amendment Act 2015 | body:9/1 | DLM115416 'clause 39(b)' | `act_public_2015_93_en_2015-10-22.xml` (ref 7 at body:9/1) | deliberate | 'after clause 39(b), insert' (2015); Schedule 3 clause 39 was replaced on 14 December 2019 and now has subclauses (1) and (2) |
| 48 | subdivision | Immigration (Visa, Entry Permission, and Related Matters) Amendment Regulations 2010 | body:18/2 | DLM3148142 'Regulation 19(2)' | `secondary-legislation_pco-drafted_2010_382_en_2010-10-26.xml` (ref 31 at body:18/2) | deliberate | 'Regulation 19(2) is revoked.': the instruction names what it revoked |
| 49 | subdivision | Taxation (Annual Rates for 2021–22, GST, and Remedial Matters) Act 2022 | body:242/1 | DLM6803479 'section 180D(a) and (b)' | `act_public_2022_10_en_2025-03-31B.xml` (ref 760 at body:242/1) | deliberate | 'Repeal section 180D(a) and (b).': the instruction names what it repealed |
| 50 | subdivision | United Nations Sanctions (Lebanon) Amendment Regulations 2026 | body:4 | DLM1471807 'regulation 14(2)' | `secondary-legislation_pco-drafted_2026_70_en_2026-04-07B.xml` (ref 4 at body:4) | deliberate | 'Revoke regulation 14(2).': the instruction names what it revoked |

## 6. Both samples after the fixes

Sample 1's rows that the report still lists after the fixes, plus sample 2
(`b7_pooled.py`):

| Type | Sample 1, before the fixes | Sample 2, after | Pooled after the fixes |
|---|---:|---:|---:|
| dangling | 6/6 (61.0–100.0%) | 6/6 (61.0–100.0%) | 12/12 (75.7–100.0%) |
| repealed-target | 5/5 (56.6–100.0%) | 5/5 (56.6–100.0%) | 10/10 (72.2–100.0%) |
| expired-target | 3/3 (43.8–100.0%) | 3/3 (43.8–100.0%) | 6/6 (61.0–100.0%) |
| duplicate-label | 4/4 (51.0–100.0%) | 4/4 (51.0–100.0%) | 8/8 (67.6–100.0%) |
| shared-id | 3/3 (43.8–100.0%) | 3/3 (43.8–100.0%) | 6/6 (61.0–100.0%) |
| amendment-chain | 5/6 (43.6–97.0%) | 6/6 (61.0–100.0%) | 11/11 (74.1–100.0%) |
| amendment-link | 2/4 (15.0–85.0%) | 4/4 (51.0–100.0%) | 6/6 (61.0–100.0%) |
| parity | 4/4 (51.0–100.0%) | 4/4 (51.0–100.0%) | 8/8 (67.6–100.0%) |
| defined-term | 5/5 (56.6–100.0%) | 5/5 (56.6–100.0%) | 10/10 (72.2–100.0%) |
| type-mismatch | 5/5 (56.6–100.0%) | 5/5 (56.6–100.0%) | 10/10 (72.2–100.0%) |
| subdivision | 5/5 (56.6–100.0%) | 5/5 (56.6–100.0%) | 10/10 (72.2–100.0%) |
| all | 47/50 (83.8–97.9%) | 50/50 (92.9–100.0%) | 97/97 (96.2–100.0%) |

Sample 1 rows the report no longer lists after the fixes: 3, amendment-chain (false-positive), amendment-link (false-positive), amendment-link (false-positive).

## 7. Reading the lists

- **After-version rows are mostly PCO editorial changes.** 281 of the 375
  after-version rows are notes of editorial changes
  (`after_version_date_editorial` in the report). PCO made each one after
  the version's as-at date and shows it in a republished version, often
  lettered ("2025-12-16B"), whose as-at date stays the same. Four of sample
  2's six chain rows are of this kind, judged deliberate. They are why that
  type's true share is 2 of 6. The fact holds: the note's date is after the
  as-at date. It is not a sign of a missing amendment.
- **Subdivision rows are mostly amending instructions.** All 10 sampled
  subdivision rows are deliberate. Eight are instructions that name what
  they repealed or revoked ("Repeal section 180D(a) and (b)"). Two are
  instructions to a provision that was later replaced.
- **Judgement calls.** "True" or "deliberate" was a judgement for live
  transitional provisions that cite a repealed or expired target:
  - Financial Markets Conduct Act 2013 Sch 4 cl 36(1), sample 2 row 8:
    deliberate, because s 547 was repealed by its own terms;
  - Biosecurity Act 1993 s 173, row 13: deliberate, a 2-year saving;
  - Hazardous Substances and New Organisms Act 1996 s 96F(a), row 14: true,
    a continuing provision citing an expired Part;
  - the Severe Weather Emergency Recovery Order's definition, row 11: true;
  - Land Transport Act 1998 s 175A(1), sample 1 row 9: true. The second
    reader reads it as deliberate, because the review it requires was due
    "not later than 30 June 2024", before s 175's repeal on 1 January 2026
    (section 12).

  Either way these rows count as correct.
- **True findings worth a look** (sample 2):
  - the Ngati Toa Rangatira Claims Settlement Act 2014 s 152(5) "section 94"
    links to the Reserves Act 1977 s 94 instead of the Act's own s 94;
  - the Whakatōhea Claims Settlement Act 2024 s 9 numbers its English and
    Māori texts differently in (7) ((a)(i)–(iii), (b) against (a)–(d)) and
    in (11) ((a)–(b) against (a)–(c)). The first reading said the English
    text has no (5). It has one, in English words but tagged as Māori text
    (section 12);
  - the Electoral Amendment Act 2007 s 24 marks up the new s 224(2) it
    substitutes as its own second subsection (2);
  - the Waste Minimisation Act 2008 s 31(2) and the levy regulations r
    38(3) carry one id on two different formulas;
  - the four amendment-link rows:
    - two identifier typos, "(2024 No 34)" for 2023 No 34 and "(SL
      2023/289)" for SL 2022/289;
    - a note naming a private Act (1996 No 1 (P)) whose link goes to the
      public Act of that number;
    - a link to an id in no file.

## 8. Mutation tables after the fixes

The fixes change checking, so every mutation suite was run again on the
final code:

| Suite | Result | As before? |
|---|---|---|
| Astra runner M1–M14 (`docs/review/astra_mutation.py runner .git 50df51b .`) | 13/14 caught in full; M13 missed by design (the runner gives no corpus index) | yes |
| M13 on real data (`docs/review/m13_real.py`, Crimes Act, corpus index) | amendment faults 0 → 1, dangling, named by identifier | yes |
| Probes M15–M34 | 20/20 | yes |
| Numbering M35–M50 | 16/16 | yes |
| Subdivision S1–S3 (`docs/review/subdiv_mutation.py`) | output identical to `results/review/subdiv-mutation.json` | yes |
| Amendment chains (`docs/review/chain_mutation.py`, seed 20261217, 317 instruments) | C0 317/317 (317 exact); C1 fake link 147/147 (146 exact); C2 repeal note removed 40/40 (40); C3 date before assent 165/165 (164); C3= boundary day 165/165 (164) | yes, the B5 table |

## 9. Tests, build and memory

- `python3 -m unittest discover -s tests`: 538 tests, OK. That is 529 at B5,
  plus the 4 fix tests and 5 tests of the sample script
  (`tests/test_findings_sample.py`: stratified draw, exclusion, Wilson
  intervals, verdict checks, table).
- `lake build`: "Build completed successfully (12 jobs)".
- The corpus report (`docs/review/report_memory.py`): 89.0 s, peak 2.43 GiB,
  under the 2.61 GiB limit (recorded 2.37 GiB at 75225b5).
- The chain mutation: 276.4 s, peak 778 MB.

## 10. Reproduce

```sh
python3 docs/review/report_memory.py N S/ids.json.gz results/corpus/tereo-parity.json S/corpus-rep-b7
python3 docs/review/findings_sample.py draw S/corpus-rep-ev/report.json --norm N --seed 20261218 -o results/review/findings-sample-1.json
python3 docs/review/findings_sample.py draw S/corpus-rep-b7/report.json --norm N --seed 20261219 --exclude-sample results/review/findings-sample-1.json -o results/review/findings-sample-2.json
python3 docs/review/findings_sample.py score results/review/findings-sample-1.json results/review/findings-sample-1-verdicts.json -o results/review/findings-sample-1-scored.json
python3 docs/review/findings_sample.py score results/review/findings-sample-2.json results/review/findings-sample-2-verdicts.json -o results/review/findings-sample-2-scored.json
python3 docs/review/findings_sample.py table results/review/findings-sample-2.json results/review/findings-sample-2-verdicts.json
python3 docs/review/report_summary.py S/corpus-rep-b7/report.json results/corpus/report-summary.json
python3 docs/review/chain_rows.py S/corpus-rep-b7/report.json results/corpus/amendment-chain-findings.jsonl.gz
```

`S` is `<scratch>/backlog-20261215` and `N` is
`<scratch>/run15/norm`, where `<scratch>` is a local scratch folder outside
the repository. `S/corpus-rep-ev` is the B3
report, made with the same command at 81f409f. Its lists are what the code
at a0a2f5a gives: the report after the fixes differs from it only by the
rows in section 4.

Scratch scripts in `S`:
- `b7_compare.py`: the two reports, list by list and row by row;
- `b7_fix_off.py`: each fix switched off;
- `b7_pooled.py`: the pooled table;
- `b7_fp_groups.py`: the false-positive patterns;
- `b7_verdicts1_build.py` and `b7_verdicts2_build.py`: the verdicts, by row,
  with each row's instrument checked;
- viewers: `findings_view.py`, `prov_structure.py`, `find_prov.py`,
  `run_labels.py`.

## 11. Limits

- 50 rows a sample, 3 to 6 per type. The per-type intervals are wide
  (section 6).
- The first reader is the same person who wrote the checks. The second
  reader (section 12) worked independently of this pipeline's code, but saw
  the first reader's verdicts.
- Sample 1's 47 remaining rows were drawn from the report before the fixes.
  Pooling them treats them as a sample of the rows that remain. They are
  one, since the fixes removed a fixed set of rows, but the strata sizes
  differ slightly.
- A row counted as correct is a correct structural fact about the published
  XML. It is not a statement about the law.

## 12. A second reading (Astra 12)

Astra read both draws again in the XML, at `d8a75be`. The write-up is
[docs/astra/SECOND-READER.md](astra/SECOND-READER.md); the reader is
`tools/verify/second_reader.py`; the 100 rows with both verdicts are in
`results/astra/second-reader-sample.json`. The second reading took its
evidence from the XML and the corpus manifest only, not from this
pipeline's parser or normalized JSON. The first reader's verdicts were in
view while it read.

| Draw | First reader: true / deliberate / false positive | Second reader | Same verdict |
|---|---:|---:|---:|
| Sample 1, seed 20261218, before the fixes | 20 / 27 / 3 | 19 / 28 / 3 | 49 of 50 |
| Sample 2, seed 20261219, after the fixes | 21 / 29 / 0 | 21 / 29 / 0 | 50 of 50 |
| Both | 41 / 56 / 3 | 40 / 57 / 3 | 99 of 100 |

- **Finding or false positive:** the same decision in 100 of 100 rows. The
  three false positives are the same: sample 1 rows 25, 29 and 31.
  Precision does not change: 47 of 50, then 50 of 50.
- **Sample 1 row 9, a different verdict.** In the Land Transport Act 1998,
  s 175A(1) links "section 175" to s 175, which was repealed on 1 January
  2026. The first reading says true: a live provision cites a repealed one.
  The second says deliberate. s 175A, inserted on 23 February 2022, requires
  the Minister to start a review of the s 175 targets "not later than 30
  June 2024", a date before the repeal. So the text itself dates the link.
  This queue read the XML again, and both facts hold. It is a judgement call
  of the kind section 7 lists. The row stays a repealed-target finding and
  counts as correct either way. The verdicts file keeps the first reading's
  "true", so that the score and the table reproduce; this section records
  the second opinion.
- **Sample 2 row 35, the same verdict and a corrected reason.** The first
  reading said that the English text of the Whakatōhea Claims Settlement Act
  2024 s 9 runs from (4) to (6) with no (5). That is wrong. Under the
  English heading the run has a (5), with paragraphs (a) and (b), in
  English words ("The Crown further acknowledges that Whakatōhea suffered
  …"), but the subsection carries `xml:lang="mi-NZ"`. This queue read the
  XML again:
  - the finding stands on (7), where the English run has (a)(i)–(iii) and
    (b), and the Māori run (a)–(d). The report records its first difference
    there: English (i) against Māori (b), at position 13 of the label run;
  - (11) differs too: (a)–(b) in English, (a)–(c) in Māori;
  - every other subsection has the same labels in both runs.

  The verdict, true, is unchanged. The reason is corrected in
  `results/review/findings-sample-2-verdicts.json`, in
  `findings-sample-2-scored.json` (written again by `findings_sample.py
  score`, which changes only that reason) and in the table in section 5.
  The first reading's words were: "the English text of s 9 runs (4) to (6)
  with no (5), while the Māori text has (5)(a)-(b); (7) is (a)(i)-(iii),
  (b) in English and (a)-(d) in Māori".
- **Unchanged:** both draws (`findings-sample-1.json`,
  `findings-sample-2.json`) and every first-reader verdict. Only that one
  reason's wording changed. `tests/test_findings_sample.py` checks that each
  table and score is what the committed verdicts give.
- **What it shows.** These 100 rows were read twice, the second time by a
  reader who saw the first reader's verdicts. That does not narrow the
  per-type intervals: each sample has 3 to 6 rows per type.

An English subsection tagged as Māori text is itself a structural point.
No list reports it: the parity check compares the label runs under each
language's heading, and does not compare a subsection's words with its
language tag.

Reproduce the second reading (`C` holds the corpus `manifest.jsonl` and
`xml/`):

```sh
python3 -B tools/verify/second_reader.py "$C" --expect results/astra/second-reader-sample.json
```
