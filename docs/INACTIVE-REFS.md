# References to repealed, expired and revoked targets (backlog B4)

**Structural checks of published text. Not legal advice. Not an official
version of New Zealand legislation.** A row below says a citation's target
is marked repealed, expired or revoked in the published XML, and how the
words around the citation read. Whether a citation is wrong in law is not
something these checks decide.

B4 asks for the list of references to inactive targets, rebuilt after B1
(b) to (e), with repealed, expired and not-in-force reported separately,
internal apart from external. Each reference gets a class:

| Class | Meaning |
|---|---|
| (a) | stale operative text: live text cites the target, and no word or heading marks the citation as transitional, saved or historical |
| (b) | deliberate: a transitional, savings or commencement provision, a spent amending provision, enacting words, a recital or a historical table; the old law named beside the new; or a target the citing instrument repealed itself |
| (c) | the words acknowledge the repeal, expiry or revocation, or cite the earlier text ("as it read before", "despite the repeal of", "is repealed") |
| (d) | the citing site is itself repealed, expired or not in force |
| (e) | unclear: a live provision of the same container now holds the cited label, so the words may mean that provision and only the link be stale |

The brief then asks for a rule-based classifier, a stratified sample of at
least 40 rows checked by hand across classes and Acts, precision per class
and overall with short evidence excerpts, and an explanation of any
difference from the pilot's 247.

In short:

- **Corpus:** 14,428 rows. (a) 2,874, (b) 9,165, (c) 1,928, (d) 388,
  (e) 73.
- **Pilot:** 751 rows. (a) 149, (b) 378, (c) 179, (d) 16, (e) 29.
- **First hand-checked sample (rules as first written):** 31 of 50 correct.
  The (a) class was 4 of 16, so the rules were changed.
- **Second sample (final rules, 50 fresh rows from 50 other instruments):**
  43 of 50 correct (86%, Wilson 95% 74% to 93%). Weighting each class by
  its share of the corpus rows gives about 94%.
- **By class, on the second sample:** (a) 13/18, (b) 14/14, (c) 6/6,
  (d) 4/4, (e) 6/8.
- **Pilot's 247:** all 247 rows match ours one to one. Our 36 extra rows
  are at schedule-level sites that pilot.patch did not read.

The classes are mechanical (evidence label `mechanical`, docs/EVIDENCE-LABELS.md).
The hand verdicts are reading-based.

## 1. What is listed

The rows come from the B3 report (`tools/report.py`) and the corpus
manifest:

| List | Source | Target status |
|---|---|---|
| repealed provision | the report's `repealed_provision_refs`: the target id is a provision, Part, schedule or form marked repealed or revoked, in the citing instrument (internal) or another loaded one (external); 4 corpus rows are `leg-title` links whose target id is such an element (act-citation) | repealed |
| expired provision | `expired_provision_refs` | expired |
| repealed instrument (loaded) | `repealed_instrument_refs`: the target is a loaded instrument marked repealed | repealed (0 rows in pilot and corpus) |
| inactive instrument (manifest) | `external_unverified_refs` whose target id is nowhere in the corpus, when the instrument can be named and the manifest lists it as repealed, revoked or expired | the manifest status |

**Not in force.** counts.json has 0 references whose target is not in force,
in both the pilot and the corpus. The report's not-in-force list is empty
for both, so there is nothing to classify.

**Naming the instrument of a manifest row.** These references point at an
id that no corpus XML holds. To find their status, the instrument is
named in one of three ways:

- by the report's history link (`named_instrument`);
- by the text of a `leg-title` link;
- by the Act named in the words after the link (`cited_act`).

The name is matched exactly against the manifest's titles, folded for case,
spacing and diacritics. A title that two works share names nothing.

`cited_act` stops a name at "(No 2)" when the year follows it ("Finance
Act (No 2) 1941" gives "Finance Act (No 2)"). The tool takes the year from
the words that follow. A name with no year names nothing. The parser in
`tools/nzlaw/cite.py` is unchanged.

Rows that cannot be named are not classified. Their target instrument's
status is unknown:

| How named (external refs whose target id is nowhere in the corpus) | Pilot | Corpus |
|---|---:|---:|
| leg-title text | 248 | 2,997 |
| citation words | 213 | 2,710 |
| history link | 7 | 105 |
| **named** | **468** | **5,812** |
| no title (no citation words) | 456 | 5,438 |
| no title (words other than an Act name) | 13 | 870 |
| no title ("that Act" and other anaphors) | 17 | 293 |
| citation words: no manifest work | 29 | 587 |
| leg-title text: no manifest work | 16 | 324 |
| citation words: no year | 4 | 81 |
| leg-title text: several manifest works | 0 | 5 |
| **target instrument status unknown** | **535** | **7,598** |

The named works' manifest status:

| Status | Pilot | Corpus |
|---|---:|---:|
| repealed | 422 | 4,715 |
| revoked | 46 | 1,022 |
| in force | 0 | 61 |
| not yet in force | 0 | 14 |

The repealed and revoked rows are classified; the other 75 are not
inactive targets.

## 2. The rules

`tools/nzlaw/inactive.py` holds the rules. The first rule that fires
decides.

The rules read four things:

- the sentence the link is in, without the link's own words (150
  characters before it and 200 after);
- the paragraphs of the list the link's paragraph belongs to;
- the headings above the site (provision, crosshead, Part, subpart and
  schedule headings, and `head1` to `head4`);
- the citing instrument's own repeal words and the target's history note.

| Rule | Class | What fires it |
|---|---|---|
| `site-inactive` | (d) | the citing site is repealed, expired or not in force |
| `amending-words` | (b) | an amendment instruction ("Repeal section 25A.", "After section 29, insert:", "In regulation 15(2), replace"), the reprint note "Amendment(s) incorporated in the Act(s)", "hereby", or an amending heading ("Section 25A repealed (...)", Part "Amendments to ...", "Consequential amendments", "Minor amendments ...") |
| `acknowledged` | (c) | in the sentence: "repeal(ed)", "as it read", "as in force", "while in force", "former section", "corresponding provision", "previous enactment", "replaced", whakakore and whakakapi forms; "expiry" words for an expired target, "revoked"/"revocation" for a revoked one; case-sensitive, so "Repeal" in a title does not count |
| `repeal-heading` | (c) | a heading above the site is about a repeal, expiry or revocation ("Repeals", "Revocation of ...", "Enactments repealed") |
| `commencement` | (b) | the provision is headed "Commencement", "Title and commencement", "Commencement of <Act or provisions>" (not "Commencement of liquidation"), or the sentence brings a list of provisions into force |
| `enacting-words` | (b) | the enacting words of secondary legislation ("Pursuant to section 44 of ...", "These regulations are made under ...") |
| `recital` | (b) | "Whereas" in the sentence |
| `transitional-heading` | (b) | a heading with "transitional" (not "transitional residents"), "transition", "savings", "terminating provisions", "validation", "application of amendments", comparative, derivation, destination or amendment tables, "identified changes", "disestablish...", "historical", "background", "for transitional purposes" |
| `transition-words` | (b) | the sentence turns on this instrument's commencement or a moment before it ("commencement of this Act", "immediately before the commencement", "immediately before 8 August 1990") |
| `savings-words` | (b) | "continues to apply", "remains in force", "is continued", "as preserved" |
| `alternative-act` | (b) | the sentence, or its list, names the target instrument's title with another year ("(e) under section 554 of the Local Government Act 1974; or (f) under the Local Government Act 2002"); yearly series such as amendment Acts, the Maori Purposes, Local Legislation and Reserves and Other Lands Disposal Acts and Finance Acts do not count |
| `successor-act` | (b) | the citing instrument has the target instrument's title with a later year (the Arms Act 2026 citing the Arms Act 1983) |
| `repealed-here` | (b) | the citing instrument repealed, revoked or ended the target: the target's history note names the citing instrument, or, for its own provision, no other instrument (a built-in sunset); or the citing instrument's words repeal the target instrument as a whole ("The Orakei Act 1991 (1991 No 122) is repealed.", a provision headed "Repeals" listing it) |
| `label-live` | (e) | a live operative provision of the same container holds the cited label (an old Act's outline kept in a `skeleton` block does not count) |
| `no-cue` | (a) | none of the above |

Unit tests: `tests/test_inactive.py`, 29 tests. Each rule fires on small
PCO-style XML, with negatives for the misreadings found while the rules
were written. The tests also cover the label index, the naming of manifest
rows and the command on the synthetic fixtures.

## 3. Results

Pilot (25 instruments) and corpus (8,890 instruments: 2,992 Acts and 5,898
secondary instruments, B0's run15), with the final rules.

### By list and scope

| List / scope | Pilot (a/b/c/d/e) | Pilot total | Corpus (a/b/c/d/e) | Corpus total |
|---|---|---:|---|---:|
| repealed provision / internal | 73 / 88 / 69 / 15 / 27 | 272 | 658 / 660 / 334 / 381 / 57 | 2,090 |
| repealed provision / external | 2 / 1 / 0 / 0 / 1 | 4 | 765 / 5,379 / 326 / 3 / 15 | 6,488 |
| repealed provision / act-citation | — | 0 | 0 / 4 / 0 / 0 / 0 | 4 |
| expired provision / internal | 1 / 2 / 2 / 1 / 1 | 7 | 12 / 33 / 25 / 3 / 1 | 74 |
| expired provision / external | — | 0 | 10 / 19 / 6 / 0 / 0 | 35 |
| inactive instrument (manifest) / external | 29 / 160 / 28 / 0 / 0 | 217 | 664 / 1,674 / 392 / 0 / 0 | 2,730 |
| inactive instrument (manifest) / act-citation | 44 / 127 / 80 / 0 / 0 | 251 | 765 / 1,396 / 845 / 1 / 0 | 3,007 |
| **total** | 149 / 378 / 179 / 16 / 29 | **751** | 2,874 / 9,165 / 1,928 / 388 / 73 | **14,428** |

"act-citation" is a `leg-title` link that names a whole Act.

### By target status

| Target status | Pilot (a/b/c/d/e) | Pilot total | Corpus (a/b/c/d/e) | Corpus total |
|---|---|---:|---|---:|
| repealed | 147 / 344 / 164 / 15 / 28 | 698 | 2,695 / 8,683 / 1,462 / 385 / 72 | 13,297 |
| revoked | 1 / 32 / 13 / 0 / 0 | 46 | 157 / 430 / 435 / 0 / 0 | 1,022 |
| expired | 1 / 2 / 2 / 1 / 1 | 7 | 22 / 52 / 31 / 3 / 1 | 109 |
| not in force | — | 0 | — | 0 |

The provision rows reconcile with counts.json's per-reference results:

| counts.json | Pilot | Corpus | Rows |
|---|---:|---:|---|
| intref: repealed target | 272 | 2,090 | repealed provision / internal |
| intref: expired target | 7 | 74 | expired provision / internal |
| extref: repealed target | 4 | 6,488 | repealed provision / external |
| extref: expired target | 0 | 35 | expired provision / external |
| leg-title: repealed target | 0 | 4 | repealed provision / act-citation |

The corpus run took 38 s at a peak of 1.3 GB; the pilot run 3.9 s at 732
MB (`run_logged.py`).

## 4. Hand-checked samples

### Method

The sampler is `docs/review/inactive_sample.py`:

1. **Draw.** The sample is stratified by class with a fixed seed. Within
   each class the rows are sorted, shuffled with the seed and taken in
   turn, one row per citing instrument, so the sample spreads across
   instruments.
2. **Rows left out:**
   - the 25 pilot instruments;
   - the 74 instruments read while the rules were written (85 rows in
     four development samples);
   - for the second sample, the first sample's 50 instruments.
3. **Reading.** Each row was read in full: the citing provision, the
   target's history note, and the target instrument where the words needed
   it.

What a reading means:

| Reading | What the reader concluded |
|---|---|
| (a) | the citing words still operate and rely on the target as current law (they apply, modify, exclude or define by it), and nothing in the text shows the citation is kept on purpose; a reviser would update it |
| (b) | the citation is kept on purpose: an amendment instruction or spent amending text, enacting words, a commencement, transitional, savings or validation provision, a recital or background, a historical note or table, a one-off provision whose effect happened on a past date (a transfer of staff on commencement), words about things done under the old law in a past period, or old law named beside the new |
| (c) | the words acknowledge the repeal, expiry or revocation, or cite the earlier text |
| (d) | the citing site is repealed, expired or not in force (checked against its history note) |
| (e) | the words mean a live provision and only the link points at the inactive one (a replaced section with the same number, a wrong link), or the question cannot be settled from the published text |

Where (b) and (c) both fit (a transitional provision that also says
"despite the repeal"), the class the rules gave counts as correct. Nine rows
of each sample were scored that way.

Rows a reviewer could read the other way are marked `judgment`: 8 in the
first sample and 3 in the second.

### First sample: rules as first written (seed 20261215)

`results/review/inactive-sample-1.json`

| Class | Sampled | Correct | Precision | Wilson 95% |
|---|---:|---:|---:|---|
| (a) | 16 | 4 | 25% | 10% to 50% |
| (b) | 14 | 13 | 93% | 69% to 99% |
| (c) | 8 | 8 | 100% | 68% to 100% |
| (d) | 4 | 4 | 100% | 51% to 100% |
| (e) | 8 | 2 | 25% | 7% to 59% |
| overall | 50 | 31 | 62% | 48% to 74% |

Weighting each class by its share of that run's rows gives 77%.

Confusion (rules → reading):

| Rules → reading | Rows |
|---|---:|
| a → a | 4 |
| a → b | 10 |
| a → e | 2 |
| b → b | 13 |
| b → a | 1 |
| c → c | 8 |
| d → d | 4 |
| e → e | 2 |
| e → a | 3 |
| e → b | 3 |

The 19 misreads, and what the final rules give each row:

| # | Citing instrument | Rules | Reading | Final rules | Why |
|---:|---|---|---|---|---|
| 1 | Ministries of Agriculture and Forestry (Restructuring) Act 1997 | (a) | (b) | (a) | s 7 transfers staff on commencement in 1997; a one-off with no cue word |
| 3 | Joint Family Homes Act 1964 | (a) | (b) | (b) `alternative-act` | para (e) cites LGA 1974 s 554, para (f) the Local Government Act 2002 |
| 5 | Veterans' Support Act 2014 | (a) | (b) | (b) `repealed-here` | the Act repealed the War Pensions Act 1954 and refers to loans made under it |
| 6 | Tariff (Fees) Regulations 1998 | (a) | (e) | (a) | "Part 2 of the Tariff" still has a meaning (the 2010 Tariff Document); only the link to repealed Schedule 1 is stale |
| 7 | Dairy Industry Restructuring Act 2001 | (a) | (e) | (a) | the words mean Companies Act 1993 s 61; the published `intref` points at the Act's own repealed s 61 |
| 8 | Maori Purposes Act 1956 | (a) | (b) | (b) `amending-words` | the reprint note "Amendment(s) incorporated in the Act(s)" |
| 9 | Local Government Amendment Act 1992 | (a) | (b) | (a) | s 149 applies old provisions to the 1992 reorganisation, a spent one-off |
| 11 | Reserves and Other Lands Disposal Act 2015 | (a) | (b) | (b) `transitional-heading` | a "Background" section |
| 12 | Māori Fisheries Act 2004 | (a) | (b) | (a) | a definition of money transferred under the one-off s 137 (judgment) |
| 14 | Ministry of Maori Development Act 1991 | (a) | (b) | (a) | staff transferred on 1 January 1992 |
| 15 | Patents Regulations 1954 | (a) | (b) | (a) | reg 2A keeps the regulations only for the 2013 Act's transitional subpart |
| 16 | Ngā Mana Whenua o Tāmaki Makaurau Collective Redress Act 2014 | (a) | (b) | (b) `repealed-here` | s 34 was repealed by the Act itself on the specified date (judgment) |
| 27 | Postal Services Act 1998 | (b) | (a) | (b) | under a "Transitional provisions" crosshead, but "Nothing in this section limits the Interpretation Act 1999" is a general reference a reviser would update (judgment) |
| 43 | Airports (Cost Recovery for Processing of International Travellers) Act 2014 | (e) | (a) | (a) | the "live reg 3" was the outline of the old regulations in a `skeleton` block, a rules bug now fixed |
| 45 | Overseas Investment Regulations 2005 | (e) | (b) | (a) | old-Act life funds named beside the 2010 Act's statutory funds (skeleton bug; judgment) |
| 46 | Remuneration Authority Act 1977 | (e) | (a) | (a) | "except sections 2, 4A, 11, and 12" names a repealed section (skeleton bug; judgment) |
| 47 | Legislation Act 2019 Commencement Order 2021 | (e) | (b) | (b) `commencement` | a commencement order whose heading names the Act |
| 48 | Credit Contracts and Consumer Finance Act 2003 | (e) | (a) | (e) | the words describe the repealed s 113; the live s 113 is now "Disposal of things seized" |
| 49 | Reserves and Other Lands Disposal Act 1983 | (e) | (b) | (b) `recital` | a "whereas" recital before a one-off revocation |

The final rules agree with the reading on 39 of these 50 rows. They were
written after this sample was read, so that figure does not measure them.
The second sample does.

### What changed between the samples

The misreads were not fixed one row at a time. Each change is a rule that
was checked on the corpus rows it moves:

- **Bug fix.** The label index counted the outline of an earlier Act kept
  in a `skeleton` block as live provisions. Only the instrument's own
  operative provisions now hold a label. This took 5 of the 8 (e) rows of
  the first sample.
- **New rules:** `recital`, `transition-words` and `repealed-here`.
- **Wider headings:**
  - commencement headings: "Commencement of ...", and any citation in a
    commencement provision;
  - amending containers: "Minor amendments ...";
  - transitional headings: "background", "table of amendments", "for
    transitional purposes".
- **Reprint note.** "Amendment(s) incorporated in the" counts as amending
  words.
- **`alternative-act`** now also reads the link's list, and knows the
  target instrument's title for provision rows.
- **Same title, another year** no longer counts a longer title ("Maritime
  Crimes Act 1999" is not a version of the Crimes Act 1961) or a yearly
  series.

Class moves on the corpus rows, from the first rules to the final rules
(the naming fix of section 1 added 15 rows and removed 1):

| Move | Rows |
|---|---:|
| (a) → (b) `repealed-here` | 227 |
| (a) → (b) `recital` | 126 |
| (a) → (b) `transition-words` | 85 |
| (a) → (b) `amending-words` | 78 |
| (a) → (b) `alternative-act` | 73 |
| (a) → (b) `commencement` | 55 |
| (c) `repeal-heading` → (b) `amending-words` | 36 |
| (e) → (a) | 17 |
| (a) → (b) `transitional-heading` | 14 |
| (a) → (b) `successor-act` | 2 |
| (e) → (b) | 12 |
| (b) → (a) | 8 |
| (c) `acknowledged` → (b) `amending-words` | 4 |
| moves between (b) rules | 47 |

### Second sample: final rules (seed 20261216)

`results/review/inactive-sample-2.json`: 50 rows from 50 instruments, none
of them in the first sample.

- **Lists:** 25 repealed-provision rows and 25 manifest rows.
- **Scope:** 25 external, 15 act-citation and 10 internal.

The sample was drawn from the final rules' rows before the naming fix of
section 1. All 50 rows keep their class under the final run.

| Class | Sampled | Correct | Precision | Wilson 95% |
|---|---:|---:|---:|---|
| (a) | 18 | 13 | 72% | 49% to 88% |
| (b) | 14 | 14 | 100% | 78% to 100% |
| (c) | 6 | 6 | 100% | 61% to 100% |
| (d) | 4 | 4 | 100% | 51% to 100% |
| (e) | 8 | 6 | 75% | 41% to 93% |
| overall | 50 | 43 | 86% | 74% to 93% |

Weighting each class by its share of the rows it was drawn from (a 2,864,
b 9,162, c 1,927, d 388, e 73) gives about 94%. The intervals are wide; (a)
is the class to read with care.

The question that matters most is whether a citation is stale or kept on
purpose. It gives the same table here: no (b) or (c) row was read as stale,
and 5 of the 18 (a) rows were deliberate.

Confusion (rules → reading):

| Rules → reading | Rows |
|---|---:|
| a → a | 13 |
| a → b | 5 |
| b → b | 14 |
| c → c | 6 |
| d → d | 4 |
| e → e | 6 |
| e → a | 1 |
| e → b | 1 |

Every row, with a short excerpt (« » marks the link; for internal use):

| # | Citing instrument | Rules | Reading | Verdict | Excerpt |
|---:|---|---|---|---|---|
| 1 | Property (Relationships) Forms Regulations 2001 | (a) `no-cue` | (a) | correct | …in land subject to the «Land Transfer Act 1952» , must be in the form set out in Schedule 1. |
| 2 | Tariff Act 1988 | (a) `no-cue` | (b) | wrong | …a full and accurate copy of the contents of «Schedule 1» — |
| 3 | Resource Management (Marine Pollution) Regulations 1998 | (a) `no-cue` | (a) | correct | …or import health standards made under «section 20» of that Act… |
| 4 | Ngāi Tahu Claims Settlement Act 1998 | (a) `no-cue` | (a) | correct | …Registrar-General of Land under «section 4» of the Land Transfer Act 1952 |
| 5 | Petroleum Demand Restraint Act 1981 | (a) `no-cue` | (a) | correct | they are a confirmable instrument under «section 47B» of the Legislation Act 2012; and |
| 6 | New Zealand Railways Corporation Restructuring Act 1990 | (a) `no-cue` | (a) | correct | security has the same meaning as in «section 2(1)» of the Securities Act 1978… |
| 7 | Corporations (Investigation and Management) Order 1992 | (a) `no-cue` | (b) | wrong | Trelex Investments Limited (referred to in the «Companies Special Investigations Order 1989» as Trelax Investments Limited) |
| 8 | Soil Conservation and Rivers Control Act 1941 | (a) `no-cue` | (b) | wrong | any notice defining any catchment area under «section 13» (as amended pursuant to … section 19 of the Water and Soil Conservation Act 1967)— |
| 9 | Building (Designation of Building Work Licensing Classes) Order | (a) `no-cue` | (a) | correct | standard has the meaning given to it by «section 2» of the Standards Act 1988. |
| 10 | Court of Appeal (Criminal) Rules 2001 | (a) `no-cue` | (a) | correct | …the court record referred to in section 39(3) of the Bail Act 2000 ( «section 52» ).] |
| 11 | Injury Prevention, Rehabilitation, and Compensation (Indexation) Regulations 2002 | (a) `no-cue` | (b) | wrong | the «Injury Prevention, Rehabilitation, and Compensation (Interim Indexation of Weekly Abatement Amounts) Regulations 2002» : |
| 12 | Te Papa-Kura-o-Taranaki Bylaws 1981 | (a) `no-cue` | (a) | correct | …a permit to light a fire in the open air within the park pursuant to «sections 23» and 24 of the Forest and Rural Fires Act 1977… |
| 13 | Maori Vested Lands Administration Act 1954 | (a) `no-cue` | (a) | correct | …notwithstanding anything contained in the «Land Transfer Act 1952» , the District Land Registrar shall register… |
| 14 | Residential Care and Disability Support Services Regulations 2018 | (a) `no-cue` | (b) | wrong | …accommodation costs (within the meaning of «section 61E» of the Social Security Act 1964) entered— |
| 15 | Taranaki Scholarships Trust Board Act 1957 | (a) `no-cue` | (a) | correct | …and «section 6» of the Finance Act (No 2) 1941. |
| 16 | Taranaki Iwi Claims Settlement Act 2016 | (a) `no-cue` | (a) | correct | Despite the «Land Transfer Act 1952» or any other enactment or rule of law, the trustees… |
| 17 | Raw Milk for Sale to Consumers Regulations 2015 | (a) `no-cue` | (a) | correct | …(as those terms are defined in «regulation 3» of the Animal Products (Dairy) Regulations 2005) |
| 18 | Gambling Act 2003 | (a) `no-cue` | (a) | correct | «Section 199(4) to (6)» of the Summary Proceedings Act 1957 applies with any necessary modifications… |
| 19 | High Court Amendment Rules 2022 | (b) `amending-words` | (b) | correct | In the heading to «rule 8.5» , delete to be made at case management conferences. |
| 20 | Electricity Amendment Act 2006 | (b) `amending-words` | (b) | correct | «Privacy Act 1993» (1993 No 28) |
| 21 | Taxation (Budget Measures) Act 2012 | (b) `amending-words` | (b) | correct | «sections LC 4» and LC 5: |
| 22 | Passports Amendment Act 2015 | (b) `amending-words` | (b) | correct | In «section 46(1)» , replace the Schedule with Schedule 2. |
| 23 | Artificial Limb Service Act 2018 | (b) `amending-words` | (b) | correct | Repeal «Part 3» and Schedule 3 of the Social Welfare (…) Act 1990… |
| 24 | Cheque Duty Repeal Act 2014 | (b) `amending-words` | (b) | correct | Repeal sections 2, «85» and 86 of the Stamp and Cheque Duties Act 1971. |
| 25 | New Zealand Superannuation and Retirement Income Act 2001 | (b) `transitional-heading` | (b) | correct | …entitled to receive New Zealand superannuation entitlements under the «Social Security Act 1964» or… |
| 26 | Fisheries Act 1996 | (b) `transition-words` | (b) | correct | …immediately before the commencement of this section, subject to «Part 2A» of the Fisheries Act 1983… |
| 27 | Maritime Transport Act 1994 | (b) `transitional-heading` | (b) | correct | …issued, recognised, or accepted by the Director under any of Parts 10, 11, and «12» shall be deemed… |
| 28 | Student Loan Scheme Act 2011 | (b) `transitional-heading` | (b) | correct | despite any difference in terminology between this Act and the «Student Loan Scheme Act 1992» . |
| 29 | Education (Early Childhood Services) Regulations 2008 | (b) `enacting-words` | (b) | correct | Pursuant to section 317 of the «Education Act 1989» , His Excellency the Governor-General… |
| 30 | Commerce Amendment Act 2022 | (b) `amending-words` | (b) | correct | After «section 65AD(4)» , insert: |
| 31 | Financial Service Providers (Registration and Dispute Resolution) Act 2008 | (b) `transitional-heading` | (b) | correct | the «Financial Reporting Act 1993» : (s 44AA "Validation of fees …") |
| 32 | Land Transport Management (Regional Fuel Tax) Amendment Act 2018 | (b) `amending-words` | (b) | correct | This section amends the «Legislation Act 2012» . |
| 33 | Insurance (Prudential Supervision) Act 2010 | (c) `repeal-heading` | (c) | correct | «Mutual Insurance Act 1955» . (s 240 "Repeals") |
| 34 | Local Government (Auckland Council) Amendment Act 2010 | (c) `acknowledged` | (c) | correct | «Section 25(5)» is repealed and the following subsection substituted: |
| 35 | Commodity Levies (Paeonies) Order 2024 | (c) `acknowledged` | (c) | correct | The «Commodity Levies (Paeonies) Order 2018» (LI 2018/130) is revoked. |
| 36 | Maritime Transport Amendment Act 1999 | (c) `repeal-heading` | (c) | correct | Section «103» (which relates to who may act in the absence of a Receiver): (s 20 "Repeals") |
| 37 | Financial Markets Conduct (Securities Offered under Sec …) Notice | (c) `acknowledged` | (c) | correct | «Securities Act (Great Britain Collective Investment Schemes) Exemption Notice 2004» and any earlier notice that … was replaced by… |
| 38 | Education (When State Schools Must Be Open and Closed) Regulations | (c) `acknowledged` | (c) | correct | The «Education (When State Schools Must Be Open) Regulations 2022» (SL 2022/302) are revoked. |
| 39 | Building Societies Act 1965 | (d) `site-inactive` | (d) | correct | «ss 27A» , 27B(2) (Schedule 7, repealed 1 April 1981) |
| 40 | Land Transport Management Act 2003 | (d) `site-inactive` | (d) | correct | «s 28(2)» (Schedule 3, repealed 1 December 2004) |
| 41 | Electoral Regulations 1996 | (d) `site-inactive` | (d) | correct | «r 11(1)» (Schedule 1 form 12, revoked 18 March 2002) |
| 42 | Hazardous Substances and New Organisms (New Organisms Forms …) Regulations | (d) `site-inactive` | (d) | correct | «r 7» (form 4, revoked 21 October 2010) |
| 43 | Local Government Official Information and Meetings Act 1987 | (e) `label-live` | (e) | correct | …authority to conduct hearings under «section 33» , 34, 34A, 117, 149J, or 202 … of the Resource Management Act 1991 |
| 44 | Fisheries (Aquaculture Compensation Methodology) Regulations 2012 | (e) `label-live` | (e) | correct | …the negotiator appointed by the Minister in accordance with «section 186ZEA(1)» of the Act |
| 45 | Local Government (Auckland Transitional Provisions) Act 2010 | (e) `label-live` | (e) | correct | …the spatial plan for Auckland prepared and adopted under «section 79» of the Local Government (Auckland Council) Act 2009. |
| 46 | Financial Markets Authority (Levies) Regulations 2012 | (e) `label-live` | (e) | correct | This regulation is subject to «regulations 10» to 12. |
| 47 | Crown Pastoral Land Act 1998 | (e) `label-live` | (e) | correct | …the Commissioner’s consent to undertake a pastoral activity if required by section 7 or «8» . |
| 48 | Crown Minerals Act 1991 | (e) `label-live` | (e) | correct | a notice of expiry of a permit given under «section 88(2) or (3)» . |
| 49 | Local Government (Tamaki Makaurau Reorganisation) Council-controlled Organisations Vesting Order 2010 | (e) `label-live` | (b) | wrong | Auckland Transport means the entity to be established on 1 November 2010 by «section 38» of the Local Government (Auckland Council) Act 2009 |
| 50 | Government Roading Powers Act 1989 | (e) `label-live` | (a) | wrong | regional land transport committee means a regional land transport committee established under «section 178» of the Land Transport Act 1998 |

The scored file gives the reason for every verdict.

The six correct (e) rows break down as follows:

- **Three** are sections replaced by a live section with the same number
  and heading (RMA s 33, Fisheries Act s 186ZEA, LG(AC)A s 79). The words
  mean the live section, and only the link points at the old one.
- **Two** reuse the number for a new section that the words fit (CPLA s 8,
  CMA s 88).
- **One** cannot be settled (a range "regulations 10 to 12" that now starts
  at a new reg 10).

## 5. The pilot's 247

`docs/review/pilot247_join.py` joins our pilot rows, row by row, with the
list in pilot.patch's report (`<pilot>/r23-report.md`,
"References to repealed provisions"). pilot.patch writes the Parts above a
provision (`p:ID/`) and the definition a paragraph is in (`def:ID/`) into
its sites; our sites leave both out, so the join drops those segments and
then matches on (citing instrument, site, target id) as a multiset.

| | Rows |
|---|---:|
| pilot.patch: internal (237 repealed and 6 expired) | 243 |
| pilot.patch: external | 4 |
| **pilot.patch total** | **247** |
| ours: repealed internal, repealed external, expired internal (272 + 4 + 7) | 283 |
| matched one to one | 247 |
| only pilot.patch | 0 |
| only ours | 36 |

All 36 rows only we list are at schedule-level sites with no labelled
provision above them:

- 19 at a schedule's `empowering-prov`: 15 at repealed sites (d), 1 at an
  expired site (d), and 3 live, (a);
- 15 at a schedule `head1` (live, (c));
- 2 at a schedule table `entry` (live, (b)).

Of the 247 matched rows, our lists put 6 under expired provisions and 241
under repealed ones.

By list, 35 are repealed and 1 is expired, and 20 of the 36 cite from live
sites. pilot.patch reads a reference only under a labelled provision
(docs/PILOT-claude.md, section on the 276 and 7). That is the whole
difference.

## 6. Limits

- **(a) is a list of candidates, not of errors.** On the second sample 13
  of 18 (a) rows were stale on reading. The other 5 were kept on purpose
  in ways no cue word shows:
  - a one-off certification in 2009;
  - a historical name note;
  - restrictions that ceased when a section commenced in 1988;
  - a chain of earlier indexation adjustments;
  - a definition of errors in data entered between 2005 and 2018.
- **Words outside the link's own text block are not read**, except the
  paragraphs of its list:
  - the lead-in before a list (sample 2 rows 2 and 11, "References to ...
    under the former Act ... as adjusted by");
  - the words that close it (row 8, "shall cease ... on and after the
    commencement of this section").
  Reading the whole provision would catch these, but would also let one
  transitional paragraph mark a whole interpretation section. It is not
  done.
- **What the reading needs that the rules do not have.** Whether a
  provision's effect is spent (staff transferred on commencement, a
  reorganisation in 1992) is a reading question when no words say so.
  First-sample rows 1, 9, 12 and 14 still go to (a) under the final rules.
- **Wrong links read as stale.** A published link that points at the
  wrong instrument reads as stale under (a). DIRA s 161B(8)(d) cites
  "section 61(1) and (4)" in a list of Companies Act 1993 sections, with an
  `intref` to the Act's own repealed s 61. Tariff (Fees) Regulations
  1998 reg 2(a) links "Part 2 of the Tariff" to the repealed Schedule 1.
  Both are structural facts of the published XML worth a separate look.
- **(e) depends on labels.** A replaced section with the same number is
  (e) only when the old and new versions are both in the XML. When the
  words describe the old provision (CCCFA s 83ZR, "section 113(b) (which
  applies section 90 of the Commerce Act 1986)"), (e) is wrong and the
  row is stale.
- **Expired rows were not sampled.** The samples are stratified by class
  and neither drew an expired-provision row (109 corpus rows). Their
  classes come from the same rules.
- **Naming by title.** Manifest rows depend on exact title matching. 7,598
  corpus references to instruments outside the corpus cannot be named, and
  their target status stays unknown. The manifest statuses are as of the
  corpus copy (B0).

## 7. Reproduce

```sh
python3 -m unittest tests.test_inactive -v
python3 tools/inactive_refs.py S/pilot-rep-ev/report.json --norm S/pilot-norm --xml <pilot>/xml \
    --manifest <corpus>/manifest.jsonl --counts S/pilot-rep-ev/counts.json \
    -o results/pilot/inactive --excerpts --gzip-rows
python3 tools/inactive_refs.py S/corpus-rep-ev/report.json --norm N --xml <corpus>/xml \
    --manifest <corpus>/manifest.jsonl --counts S/corpus-rep-ev/counts.json \
    -o S/inactive-corpus-final --excerpts
python3 docs/review/inactive_sample.py draw S/inactive-corpus-v2/inactive-rows.jsonl --pilot-norm S/pilot-norm \
    --exclude-sample S/inactive-sample1.json --seed 20261216 --quota a=18,b=14,c=6,d=4,e=8 -o S/inactive-sample2.json
python3 docs/review/inactive_sample.py score S/inactive-sample2.json S/verdicts2.json \
    --rows S/inactive-corpus-final/inactive-rows.jsonl -o results/review/inactive-sample-2.json
python3 docs/review/pilot247_join.py <pilot>/r23-report.md \
    results/pilot/inactive/inactive-rows.jsonl.gz -o results/review/pilot247-join.json
```

Paths:

- `<corpus>` and `<pilot>` are local folders outside the repository, holding
  the PCO's corpus XML and manifest and the 25-Act pilot; `<scratch>` is a
  local scratch folder.
- `S` is `<scratch>/backlog-20261215`.
- `N` is `<scratch>/run15/norm`.
- The B3 reports in `S` are the ones in docs/EVIDENCE-LABELS.md section 7.

The first sample was drawn the same way, with the default seed and quota
and no `--exclude-sample`, from the first rules' rows (`S/inactive-corpus`).
Its verdicts are in `S/verdicts1.json`. The verdict files are written by
`S/verdicts1_build.py` and `S/verdicts2_build.py`; the scored samples carry
every verdict and reason.

Files:

- `results/pilot/inactive/`: the pilot's summary, Markdown and rows with
  excerpts (gzipped).
- `results/corpus/inactive.json` and `results/corpus/inactive.md`: the
  corpus summary. The corpus rows (14,428, 18 MB with excerpts) are not
  committed; the command above rebuilds them.
- `results/review/inactive-sample-1.json` and
  `results/review/inactive-sample-2.json`: the scored samples.
- `results/review/pilot247-join.json`: the join with the 247.
