# Prior art: djcopp/nz-law-lean, compared with ours

**Structural checks of published text. Not legal advice. Not an official
version.** This note compares two projects' checks of the published XML.
It is a structural check of published text, not a statement about the law,
and it does not adopt the other project's conclusions about what the words
mean.

Brief 2, item 11 (backlog B1). In short:

- Their corpus has no Health and Safety at Work Act. The pilot overlap is
  the Employment Relations Act 2000 alone (32 of their 85 faults). All 17
  of their instruments are in our 8,890-file corpus, mostly at the same
  as-at dates, so all 85 faults were compared.
- Every one of their 85 quotations is in the published XML at the place
  they cite (76 verbatim, 9 after the normalisations in section 4).
- Of their 19 proved or mechanical faults, the structural fact holds in
  the XML for all 19:
  - we list 2 as findings and record 3 as readings;
  - we list 4 links as unverified and count 1 designation as "not read";
  - 8 are our false negatives, because we read only link text and do not
    compare title words;
  - 1 is outside our scope (punctuation).
- Their 66 reading-based faults are about meaning. We do not assess them.
- In the other direction, we list references they do not. For example,
  ERA s 137(1)(a)(viii) and (x) link to five clauses of the Broadcasting
  Act 1989 and the Accident Compensation Act 2001 that the XML records as
  repealed on 25 January 2005. We also list 17 ERA links that point at the
  ids of sections repealed in a 2025 renumbering.
- We copy several of their design ideas (section 8). We keep our copyright
  wording, not theirs.

## 1. What was read, and how

- **Their side.** A local clone at
  `~/lean-nz-law-context/djcopp-nz-law-lean`, commit `2b7a123` (`main`).
  - It was read only. Nothing was written into it, and none of its tools
    were run: they write `build/` and fetch from legislation.govt.nz.
  - It is not committed here. No one was contacted.
  - Their repository states no licence for its own text, so their
    explanations are not copied here. Look them up by fault id in their
    `results/faults.csv`.
- **Our side.** The corpus report at `23e8bb4`: `report.json` and
  `counts.json` of the corpus run recorded in
  [BACKLOG-claude.md](BACKLOG-claude.md), item 9. We used the corpus XML in
  `~/lean-nz-law-context/corpus/xml` and its normalized JSON.
- **The comparison.**
  [`docs/review/djcopp_overlap.py`](review/djcopp_overlap.py) writes
  [`results/review/djcopp-overlap.json`](../results/review/djcopp-overlap.json).
  For each of their 85 faults it records:
  - our file of the same instrument;
  - the element their official URL anchors to;
  - whether their quoted words are in that element's XML text;
  - our references inside that element, and our report rows at those
    references' sites.

  For each of their 17 instruments it also records our findings and the
  rows behind them. Section 9 has the commands. The XML excerpts below were
  printed from the corpus files with small scratch readers kept in
  `~/lean-nz-law-context/work2/backlog-20261215` (`xml_evidence.py`,
  `find_text.py`, `label_ids.py`).

## 2. What their project does

**Scope.** Eight employment Acts and the nine instruments made under them
(17 in all), in Lean 4. They say the method follows lexifina/lean-us-law.

**Three generated layers** (from their README):

1. **Structure.** Every unit and subdivision, with its official status.
2. **References.** Each cross-reference is read *from the words*, not only
   from links. Each citing unit's list carries a theorem, checked by the
   kernel with `decide`, that every reference names a provision that
   exists and is in force. Savings and transitional references to
   provisions "as they were" go in separate lists, whose theorem proves
   only that the provision exists.
3. **Faults.** Each fault carries how it is known. Where the official
   structure certifies the fault, a theorem is checked by the kernel. The
   certified cases are a cited subdivision that does not exist, one that
   is repealed, a designation at the wrong level, and parentheses that do
   not balance.

**How each fault is known** (their labels):

| Basis | What it means (paraphrased) |
|---|---|
| proved | A kernel-checked theorem about the structural fact. It does not prove that the parser read the words right, so every fault quotes its words. |
| mechanical | Found by a check of the structure or of the official record (status on legislation.govt.nz), then judged by reading the words. Not proved. |
| reading | Found by a first reading of the words (run by model instances, per their README), and kept only if an independent second reading and a final review agreed. |

**Their judgements, kept as inputs in `data/`:**

- `triage.jsonl` holds 64 mechanical candidates: 9 fault, 45 intended,
  6 duplicate and 4 markup.
- `titles_triage.jsonl` holds 10 named enactments, all judged fault.
- `reading_faults.jsonl` holds the 66 confirmed reading faults.

**Their results** (`results/summary.json`):

- 85 faults: reading 66, proved 8, mechanical 11.
- By family: logic 13, reference 12, wording 41, outdated 19.
- By severity: medium 21, low 64.
- Markup rows: 4.
- References: ok 4,214; external 374; unresolved 46; level 4; inactive 39;
  missing-sub 4; missing-container 1.

**Ours, for the same 17 instruments.** 3,361 host cross-references, which
are `intref`, `extref` and `leg-title` links in operative text. We read
links; we do not read unlinked citations. So the two reference counts
measure different things.

## 3. Where the corpora overlap

The brief expected the Employment Relations Act 2000 (ERA) and the Health
and Safety at Work Act 2015 in both corpora. Their corpus has no Health and
Safety at Work Act. In our 25-Act pilot, the overlap is the ERA alone: 32 of
their 85 faults (23 reading, 4 proved, 5 mechanical). The pilot ERA file is
the same file as in the corpus (as at 2026-07-10).

All 17 of their instruments are in our corpus:

- 15 are at the same as-at date.
- For ERIN, ours is the second version dated 2016-03-21 (`_en_2016-03-21B`).
- For SIWR, theirs is dated `nulldate` and ours 2022-11-14.

So all 85 faults were compared against the corpus run.

| Key | Instrument | Our id | As at (theirs / ours) | Their faults (reading, proved, mechanical) | Our host cross-references | Our findings |
|---|---|---|---|---|---|---|
| era | Employment Relations Act 2000 | DLM58316 | 2026-07-10 | 32 (23, 4, 5) | 1,374 | repealed 39, subdivision 3, dangling 1, unverified 10, duplicate labels 26 |
| ha | Holidays Act 2003 | DLM236386 | 2023-12-20 | 2 (2, 0, 0) | 259 | repealed 3 |
| mwa | Minimum Wage Act 1983 | DLM74092 | 2023-12-20 | 2 (1, 0, 1) | 41 | unverified 1 |
| wpa | Wages Protection Act 1983 | DLM74807 | 2025-11-27 | 3 (3, 0, 0) | 32 | duplicate labels 1 |
| plepa | Parental Leave and Employment Protection Act 1987 | DLM120103 | 2026-07-01 | 7 (4, 2, 1) | 317 | repealed 2, subdivision 1, type mismatch 1, chain 1 |
| epa | Equal Pay Act 1972 | DLM407769 | 2025-05-14 | 8 (7, 1, 0) | 342 | unverified 2 |
| vepa | Volunteers Employment Protection Act 1973 | DLM409765 | 2026-09-04 | 4 (3, 1, 0) | 191 | subdivision 1 |
| siwa | Screen Industry Workers Act 2022 | LMS230341 | 2022-09-30 | 3 (2, 0, 1) | 249 | subdivision 1, unverified 1 |
| ecr | Employment Court Regulations 2000 | DLM2034700 | 2026-07-01 | 11 (8, 0, 3) | 278 | type mismatch 1, duplicate labels 2 |
| erar | Employment Relations Authority Regulations 2000 | DLM7976 | 2023-12-20 | 3 (3, 0, 0) | 124 | — |
| erpm | Employment Relations (Prescribed Matters) Regulations 2000 | DLM7952 | 2026-04-05 | 2 (2, 0, 0) | 34 | unverified 1, duplicate labels 9 |
| erin | Employment Relations (Infringement and Reminder Notices) Regulations 2016 | DLM6782372 | 2016-03-21 / 2016-03-21B | 2 (2, 0, 0) | 15 | — |
| ercg | Employment Relations (Code of Good Faith for Public Health Sector) Order 2006 | DLM423933 | 2006-12-22 | 0 | 0 | — |
| er6a | Employment Relations (Extending Part 6A Protections to Security Officers) Order 2021 | LMS465046 | 2021-03-29 | 0 | 13 | — |
| mwo | Minimum Wage Order 2026 | LMS1570108 | 2026-02-16 | 0 | 12 | unverified 1 |
| pler | Parental Leave and Employment Protection Regulations 2016 | DLM6781001 | 2021-03-01 | 5 (5, 0, 0) | 70 | unverified 1 |
| siwr | Screen Industry Workers (Registrar Functions and Other Prescribed Matters) Regulations 2022 | LMS777872 | nulldate / 2022-11-14 | 1 (1, 0, 0) | 10 | — |

In this table:

- "repealed" means `repealed_provision_refs`;
- "unverified" means `external_unverified_refs`, which are listed but are
  not findings;
- "chain" means `amendment_chain_findings`.

Across the 17 instruments, 47 references are on a reference-finding list,
each counted once (`references_with_findings` in `counts.json`): dangling,
repealed provision or type mismatch. Subdivision and chain findings are
counted apart.

## 4. Their quotations against the XML

Each fault quotes words. For each quote we checked whether it is in the
XML text of the element their URL anchors to:

- **76 are verbatim**, after folding curly quotes and white space.
- **5 are verbatim once U+FEFF is removed:** ERA ss 108(1), 108(2), 109 and
  137(1)(a)(vii), and PLEPA s 27(3). The published XML has a zero-width
  no-break space inside designations such as `103(1)﻿(d)` and
  `11(3)﻿(c)`; their quotes drop it. Our subdivision reader already
  strips it (`tools/nzlaw/subdiv.py`).
- **4 have their words in order across elements.** The quote joins text
  nodes and leaves out a label, a heading or a number:
  - ERA s 113B(3): the formula variable "c" is its own element.
  - ECR sch 1 form 12: the quote leaves out the form heading "Defendant's
    management memorandum" and the item number "1".
  - ERAR sch 1 form 5: it leaves out "Address for service" and "5".
  - ERPM sch form 1: it leaves out the paragraph labels (a) and (b).

So all 85 quotations are in the published XML at the place cited.

## 5. Their 19 proved and mechanical faults

Each row gives the XML evidence from our corpus file, what our report
shows, and a verdict on the structural question. Ids are their fault ids.

| Their fault | XML evidence (our corpus file) | Ours | Verdict |
|---|---|---|---|
| `0f4bac060249` ERA s 108(1), `003ba5519070` s 108(2), `4865e2e1dd58` s 109: proved, "wrongReference", "123(d)" | `intref` DLM60364 with link text "123(d)" (s 108(1), (2); s 109). Section 123 (DLM60364) has subsections (1), (2) and (3); paragraph (d) is under (1), and there is no (d) at the first level. | 3 `subdivision_readings` rows: designation (d), outcome "under (N)", under "1", live. Recorded as a reading, not a finding. | The same structural fact. We record a designation found one level down, in the only place it exists, as a reading by design. Whether the citation should read "123(1)(d)" is a drafting judgement we do not make. |
| `4d9e16b2e690` ERA s 159A(2): proved, "refToInactive", "section 159(1) or (1A)" | Text "... having regard to section 159(1) or (1A)." The only link is `intref` DLM60936 with text "section 159(1)"; "or (1A)" is plain text after the link. Section 159 has (1), (1A) `deletion-status="repealed"`, (2) and (3). | The link reads (1), live. Nothing listed. | **Our false negative.** We read designations inside link text only. |
| `bcd001335846` PLEPA s 42(1): proved, "refToInactive", "subsections (2) and (3)" | "Subject to subsections (2) and (3), ..." has no link. Section 42 has (1), (2) and (3) `repealed`. | Nothing. | **Our false negative**, by design: we have no reader for unlinked citations. |
| `dffe3565a5f9` PLEPA s 70G(1)(b): proved, "wrongWord", "section 71M(lA)" | `intref` DLM121714 with text "section 71M(lA)", where a letter l stands before A. Section 71M has (1), (1A), (1B) and (2) `repealed`. | `designations("section 71M(lA)", "71M")` returns `not read`. The reference is counted under "not read" in `subdivision_counts` and is not listed. | **Our false negative as a listing.** It is counted but not shown. |
| `0347bb6ca7f5` VEPA s 14ZE(1): proved, "wrongWord", "section 14Y(l)" | `intref` DLM410414 with text "section 14Y(l)". Section 14Y has (1)(a) to (e) and (2)(a) and (b). | A `subdivision_refs` row: designation (l), outcome absent, "no (l) at the provision's first level". | **Both find it.** |
| `af696f3bf6eb` EPA s 13ZZ(2)(b)(ii): proved, "punctuation" | The text of (ii) ends "... relating to pay equity); and". | No punctuation check. | **Out of our scope.** A design idea (section 8). |
| `t-ecr-r27-ttpa` ECR r 27(4A): mechanical, "wrongWord", "Trans-Tasman Procedings Act 2010" | Three `extref` links: DLM2576339 "section 18", DLM2576234 "section 4(1)" and DLM2576333 "section 13". They resolve into the Trans-Tasman Proceedings Act 2010 (DLM2576200, live). The corpus manifest has the title "Trans-Tasman Proceedings Act 2010" and no "Procedings". | Links live; nothing listed. | **Our false negative, by scope.** We resolve by id and do not compare the title words. |
| `t-ecr-r69-ca` ECR r 69(2): mechanical, "staleName", "Court of Appeal (Civil) Rules 1997" | "rule 11 of the Court of Appeal (Civil) Rules 1997 applies" has no link. The manifest has no instrument with that title; it has the Court of Appeal (Civil) Rules 2005. | Nothing. | **Our false negative, by scope** (an unlinked title). |
| `t-ecr-r32-dcr` ECR r 32: mechanical, "staleName", "District Courts Rules 2014" | `extref` DLM4891461 with text "rules 1.16 to 1.19" resolves to r 1.16 of the District Court Rules 2014 (DLM6129566, live). The manifest has "District Court Rules 2014" and no "District Courts Rules 2014". | Link live; nothing listed. | **Our false negative, by scope** (the title words). |
| `t-era-s137-fire` ERA s 137(1)(a)(ix): mechanical, "staleName", "Fire Service Act 1975" | "sections 83, 83A, and 83B of the Fire Service Act 1975" has `extref` links DLM434002, DLM434007 and DLM434013. The manifest marks that Act repealed; our corpus holds in-force instruments only. | 3 `external_unverified_refs` rows: "target id nowhere in the corpus". | **Seen and listed, but not as a finding.** B4 (classes via the manifest) would classify these. |
| `t-era-s137-hdsa` ERA s 137(1)(a)(vii): mechanical, "staleName", "Health and Disability Services Act 1993" | "section 11(3)(c) of the Health and Disability Services Act 1993" (with U+FEFF in "11(3)(c)") has no link. The manifest marks the Act repealed. | Nothing. | **Our false negative, by scope** (unlinked). |
| `t-era-sch1A-hospitals` ERA sch 1A: mechanical, "staleName", "Hospitals Act 1957" | "... any hospital, as defined by the Hospitals Act 1957 and any hospital within the meaning of the Mental Health (Compulsory Assessment and Treatment) Act 1992". "Hospitals Act 1957" is not a link. The manifest marks it repealed. | Nothing. | **Our false negative, by scope** (unlinked). |
| `t-era-s13-is1908` ERA s 13(2)(a): mechanical, "staleName", "Incorporated Societies Act 1908" | "under the Incorporated Societies Act 2022 or the Incorporated Societies Act 1908" has `leg-title` LMS100807 (2022) and DLM175774 (1908). The manifest marks the 1908 Act repealed (last version 2026-04-05). | `external_unverified_refs` for DLM175774 at s 13(2)(a), s 13(3) and s 14(1)(b). | **Seen and listed, but not as a finding.** The structural fact holds: the 1908 Act is repealed. The text names it beside its replacement, and whether that alternative still applies is a reading we do not make. |
| `t-era-s150A-legal` ERA s 150A(3)(a): mechanical, "staleName", "Legal Services Act 2000" | "legal aid under the Legal Services Act 2000" has `leg-title` DLM71806. The manifest marks that Act repealed. | `external_unverified_refs` (DLM71806). | **Seen and listed, but not as a finding.** As above. |
| `t-mwa-s9-apprent` MWA s 9(b): mechanical, "staleName", Defence Act 1971, Post Office Act 1959, State Services Act 1962 | Only "Maori Housing Amendment Act 1938" (DLM224191) and "New Zealand Railways Corporation Act 1981" (DLM57005) are links, and both resolve. The three Acts they name are plain text, and the manifest marks each repealed. | Nothing. | **Our false negative, by scope** (unlinked). |
| `adcb3605d72e` PLEPA s 76(2): mechanical, "expired", "section 18" | "nothing in section 8 or section 18 or section 24 shall entitle ..." has `intref` DLM120461 (s 8), DLM120494 (s 18, `repealed`) and DLM120642 (s 24, `repealed`). | 2 `repealed_provision_refs` rows (s 18 and s 24). | **Both find it.** They list s 18 as the fault and s 24 as a triage duplicate. |
| `t-siwa-s82-is1908` SIWA s 82(2)(a): mechanical, "staleName", "Incorporated Societies Act 1908" | "under the Incorporated Societies Act 1908 or the Incorporated Societies Act 2022" has `leg-title` DLM175774 and LMS100807. | `external_unverified_refs` (DLM175774). | **Seen and listed, but not as a finding.** As ERA s 13(2)(a). |

How the 19 sort:

| Outcome | Faults |
|---|---|
| Listed as a finding by both | 2 (VEPA s 14ZE(1); PLEPA s 76(2)) |
| Same structural fact; we record it as a reading, not a finding | 3 (ERA ss 108(1), 108(2), 109) |
| We list the link as unverified, not as a finding | 4 (ERA s 137(1)(a)(ix), s 13(2)(a), s 150A(3)(a); SIWA s 82(2)(a)) |
| We count the designation as "not read" but do not list it | 1 (PLEPA s 70G(1)(b)) |
| Our false negative: the words are outside the link text | 1 (ERA s 159A(2)) |
| Our false negative: an unlinked citation | 5 (PLEPA s 42(1); ERA s 137(1)(a)(vii); ERA sch 1A; MWA s 9(b); ECR r 69(2)) |
| Our false negative: title words are not compared | 2 (ECR r 27(4A); ECR r 32) |
| Outside our scope: punctuation | 1 (EPA s 13ZZ(2)(b)(ii)) |
| Their false positive on the structural fact | 0 |

Their mechanical faults are "then judged on a reading", and several
explanations go beyond structure: a provision "is spent", a citation
"should read" something else. Those conclusions are theirs. This note
confirms only the structural part of each claim.

## 6. Their 66 reading-based faults

These concern meaning: a wrong, missing or extra word, a contradiction, a
gap, a figure slip, an impossible rule, or a stale name found by reading.
Our checks do not read meaning, so we neither find these nor assess them.
All 66 quotations are in the XML (section 4).

For 10 of them our report has rows at the same anchor. All 10 are
coincidences of place, not the same matter:

- **ECR sch 1, six faults about form wording.** The anchor is the whole
  Schedule 1. Our row there is a `type_mismatch_refs` row, "Regulation 65"
  at `sch1#entry`: an `extref` whose target is in its own instrument.
- **EPA sch 1 cl 1(1).** Our row is an unverified link to the Government
  Service Equal Pay Act 1960 (DLM325948), which is not in our corpus.
- **ERA s 137(1)(b).** The anchor is the whole of s 137. Our rows there are
  at (1)(a)(viii), (ix) and (x).
- **ERPM sch forms 1 and 4.** Our row is an unverified link to the
  Incorporated Societies Act 1908 at `schSchedule:3/(a)`.

## 7. Our findings in their 17 instruments

Across the 17 instruments there are 3,361 host cross-references. Of these,
47 are on a reference-finding list (dangling, repealed provision or type
mismatch), each counted once. The totals by list:

- references to a repealed provision: 44
- subdivision findings: 6
- dangling: 1
- type mismatch: 2
- amendment-chain findings: 1
- unverified external links (listed, not findings): 17
- duplicate labels: 38

**References to a repealed provision (44).**

- **ERA ss 82AA and 95A to 95G: 17 links that point at old ids after a 2025
  renumbering.** The ERA XML as at 2026-07-10 holds both sets of sections:
  - the new ss 82AA and 95A to 95G, with LMS ids (for example LMS1455407
    for s 82AA), all live;
  - the old ss 95A to 95H, with DLM ids (for example DLM6408433 for the
    old s 95A), all `deletion-status="repealed"`.

  The headings show the shift. Old s 95A "Meaning of partial strike and
  specified pay deduction" is now s 82AA. Old s 95C "Notice of specified
  pay deduction" is now s 95B.

  Each of the 17 links names a section number that a live section now
  carries, such as "section 95C(1) and (2)", but its `href` is the old,
  repealed id:
  - old s 95A: 5 links;
  - old s 95C: 5;
  - old s 95F: 4;
  - old s 95E: 2;
  - old s 95B: 1.

  Their triage marks three links to the earlier s 95C as "markup". Their
  fault list has none of these links.
- **ERA sch 1AA: 16 rows, and 1 at Schedule 3A.** Schedule 1AA holds
  transitional provisions, so these are savings and transitional
  references. The Schedule 3A row is its empowering-provision citation
  "s 238A", where the site is itself repealed. Their triage marks savings
  and transitional references to provisions "as they were" as "intended".
- **ERA s 137(1)(a)(viii) and (x): 5 rows.** The links are:
  - "clauses 5 and 6 of Schedule 1 of the Broadcasting Act 1989"
    (DLM158958, DLM158960);
  - "clauses 18, 19, and 21 of Schedule 5 of the Accident Compensation Act
    2001" (DLM106182, DLM106184, DLM106188).

  In our corpus each of those five clauses is `deletion-status="repealed"`,
  with the note "repealed, on 25 January 2005, by section 200 of the Crown
  Entities Act 2004 (2004 No 115)". These are not among their faults. Both
  Acts are outside their corpus and still in force, so neither their
  reference layer nor their title list reaches these clauses. A
  corpus-wide id index is what finds them.
- **HA: 3 rows.**
  - s 2(1) "Subpart 2" and "Schedule 1". Their triage calls this a
    commencement provision, "intended".
  - Schedule 1's empowering-provision citation "s 42", where the site is
    repealed.
- **PLEPA s 76(2): 2 rows,** as in section 5.

**Subdivision findings (6).**

- VEPA s 14ZE(1), "(l)" absent: they find it too.
- SIWA s 101(1), "section 6(1)(d) and (1A)": subsection (1A) of ERA s 6
  (DLM58619) is repealed. This is not among their faults.
- ERA sch 1AA cl 7 "53(2A)", and cl 8(2) "Sections 53(4)" and
  "161(1)(cba)": repealed subdivisions cited by transitional clauses.
- PLEPA Schedule 1's empowering-provision citation "s 2(2)": s 2(2) is
  repealed.

**The other findings.**

- **Dangling (1).** At ERA sch 1AA cl 2(4), "sections 22 to 30" is an
  `intref` whose target (DLM5160239) is in another loaded instrument. Their
  triage marks it "markup".
- **Type mismatch (2).** PLEPA sch 1AA cl 3(2)(b) "Part 7A" and ECR sch 1
  "Regulation 65" are `extref` links whose targets are in their own
  instrument.
- **Unverified (17).** These are links to instruments outside our in-force
  corpus, for example:
  - Incorporated Societies Act 1908: 5 rows;
  - Fire Service Act 1975: 3;
  - Government Service Equal Pay Act 1960: 2;
  - Legal Services Act 2000: 1.

  Each row is listed with its reason. B4 will classify them through the
  manifest.
- **Duplicate labels (38).** These are not faults in themselves. ERA has 26
  (23 labels reused after repeal, 3 all repealed) and WPA has 1 (reused
  after repeal). The rest are inside forms:
  - ECR, 2: a repeated "To" line, kind `live`;
  - ERPM, 9: 6 checkbox marks "□" (kind `note-mark`) and 3 repeated item
    numbers (kind `live`).
- **Amendment chain (1).** PLEPA has a history note with no commencement
  date.

## 8. Design ideas worth copying

1. **Evidence labels (B3).** Their proved / mechanical / reading split
   matches what we already do:
   - Lean kernel claims are "proved".
   - Python checks are "mechanical"; `counts.json` and the subdivision rows
     already say so.

   B3 should put a label on every report row and CSV, and keep
   "reading-based" for anything that needs a reading of the words; the
   report has none today. We should also copy their caveat: "proved"
   covers the structural fact, not that the words were read right.
2. **Triage classes for references to repealed provisions (B4).** Their
   classes:
   - savings and transitional references "as it was";
   - commencement provisions;
   - ranges whose last item is repealed;
   - links to a section as it now stands while the words cite it as it
     stood;
   - Part-scoped definitions;
   - markup.

   These map onto B4's classes (a) to (e).
3. **A same-label-live test (B4).** If a link's target is repealed and a
   live provision with the same label exists in the same instrument, mark
   the link "probable markup". This separates the 17 ERA renumbering links
   from savings references, mechanically.
4. **Words right after a link.** Read a designation list that continues
   after the link text ("section 159(1) or (1A)"), so that ERA s 159A(2) is
   checked. This is a narrow extension of the subdivision reader.
5. **List "not read" designations with their text.** Today they are only
   counted. Also flag a letter l where the numeral 1 is expected ("71M(lA)",
   "14Y(l)").
6. **Titles against the manifest.**
   - Compare the title words beside a link with the target instrument's
     title ("Procedings"; "District Courts Rules 2014").
   - Look up unlinked "... Act YYYY" titles in the manifest for their
     status.

   Both are mechanical, not proved.
7. **Parenthesis balance per provision** (EPA s 13ZZ(2)(b)(ii)). Also
   mechanical.

**What we do not copy:**

- **Their licence line.** Their README states a copyright owner and a reuse
  licence for the legislation text. We keep ours: New Zealand legislation is
  not subject to copyright under section 27 of the Copyright Act 1994.
  Source: legislation.govt.nz (Parliamentary Counsel Office). This project
  is not an official version.
- **Legal conclusions** such as "spent", "should read" or "the duties no
  longer exist". Our report states structural facts.
- **Fetching from legislation.govt.nz.** We read only the cached XML.
- **Model-run readings.** Our checks are deterministic, and the report has
  no reading-based findings.

## 9. Reproduce

The output is `results/review/djcopp-overlap.json` (85 faults, 17
instruments). It contains no copy of their explanations. The run prints the
as-at table, the quote counts above and the totals in section 7.

```sh
python3 docs/review/djcopp_overlap.py \
  ~/lean-nz-law-context/djcopp-nz-law-lean \
  ~/lean-nz-law-context/corpus/xml \
  ~/lean-nz-law-context/work2/run15/norm \
  ~/lean-nz-law-context/work2/backlog-20261215/corpus-rep-counts/report.json \
  ~/lean-nz-law-context/work2/backlog-20261215/corpus-rep-counts/counts.json \
  results/review/djcopp-overlap.json
```

The report and counts come from the corpus run of item 9. The command is in
[BACKLOG-claude.md](BACKLOG-claude.md) under "B1, brief 2 item 9".

To print the XML evidence, use the scratch readers (not committed):

```sh
python3 xml_evidence.py <corpus xml> <element id> [label/path] [--outline]
python3 find_text.py <corpus xml> <element id> <phrase> [width]
python3 label_ids.py <corpus xml> <label> ...
```
