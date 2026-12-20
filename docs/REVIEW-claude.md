# Review of the NZ skeleton: false positives, false negatives, and scale

**Structural checks of published text. Not legal advice.** Nothing in this
review is a finding about New Zealand law. Every input used here is synthetic
(see section 1).

| | |
|---|---|
| Branch | `claude/pilot-real-data`, from `cursor/lean-nz-law-skeleton-7708` at `72d3321` |
| Date | 14 December 2026 |
| Toolchain | Lean 4.23.0, Lake 5.0.0, Python 3 standard library |
| Inputs | The repository's synthetic fixtures, plus minimal synthetic XML written for this review. No PCO XML. No API call. |
| Canadian reference | Shallow clone of `richardsondx/lean-canadian-law` (head `74b2b10`). Its correction commit is `9f59543` (CHARTER.md:555). |

File and line numbers are for this branch's head. Canadian citations are
`ca:path:line` in that clone.

## Contents

1. Disclaimer
2. Executive summary
3. Method and terms
4. Findings table
5. Findings in detail (topics 1 to 13)
6. Checked and refuted
7. PCO API documentation notes
8. Answers to the DESIGN.md open questions
9. Prioritised fix plan
10. Fixes made on this branch
11. Verification
12. Not done, and not verifiable here

## 1. Disclaimer

This review covers structural checks of published text: whether a reference
resolves to an element of a parsed document, whether a label repeats, and
similar. It is not legal advice. It does not say what any provision means,
whether any reference is legally effective, or whether any Act contains an
error.

Every XML input in this review was written for this review or is one of the
repository's synthetic fixtures. None is an extract of the New Zealand statute
book. Act titles in examples (for example "Crimes Act 1961") label synthetic
test documents only. A "dangling reference" here means the pipeline failed to
find the target in its own parsed data. It is not a statement that the
legislation is defective.

## 2. Executive summary

The skeleton starts from good positions. It keeps amending text, quotations,
history notes and amendment schedules out of the host's references from day
one. It keeps repealed, absent and not-in-force targets apart. It says plainly
that its fixtures are synthetic. The pipeline is deterministic, and its Lean
proofs use plain `decide`.

The main risk is the one Canada found late. Its proved dangling count fell
from 2,854 to 132 once the reference model was corrected (ca:CORRECTIONS.md:92-94).
Before that, an independent verifier had matched the wrong numbers exactly
(ca:VERIFICATION.md:10-14, ca:VERIFICATION.md:30-36). This skeleton has
several mechanisms of the same kind. Each was reproduced here on minimal
synthetic input:

- **Only labelled provisions can be targets (N09, High).** An internal
  reference to a Part, subpart, schedule, crosshead, definition, the Act
  itself, or an unlabelled subsection is always "dangling".
- **External references depend on markup nobody has seen yet (N11, N12,
  High).** A reference to a whole Act in the corpus is reported as a missing
  provision. If real `extref` elements lack a `document` attribute, no
  external reference is checked at all.
- **Amending provisions can cite another Act with `intref` (N23, High).**
  This is Canada's cross-instrument pattern: 189 re-attributed references.
- **Unknown markup gives a vacuous green or a flood (N01, High).** A
  reference element the parser does not know is dropped silently.
- **The generated Lean does not scale (N27, High).** It fails at 500
  provisions and 200 references in one instrument. A two-level position
  encoding checked 20,000 provisions and 10,000 references with no axioms
  (measurements in N27).
- **The kernel can only re-check the Python's own model (N30, High).** A
  green build therefore proves self-consistency, not correctness.

Nine confirmed bugs were fixed on this branch, each in its own commit with a
regression test. The new tests fail on the base commit and pass here
(section 11). Two of the fixes matter most for a 23-Act pilot:

- **N10:** references to Acts outside the corpus were counted as dangling.
  In a small pilot, most external references point outside it.
- **N25:** paragraph labels inside different definitions were reported as
  duplicates.

The remaining seven tighten classification (N07, N34), ingest (N08, N49),
resolution (N13), and key handling (N35, N36).

There are 49 findings in total.

| Type | High | Med | Low | Total | Fixed here |
|---|---|---|---|---|---|
| CONFIRMED BUG | 4 | 10 | 6 | 20 | 9 |
| RISK | 4 | 9 | 10 | 23 | 0 |
| QUESTION | 1 | 1 | 4 | 6 | 0 |
| **Total** | **9** | **20** | **20** | **49** | **9** |

Before any number from real data is quoted, the plan in section 9 recommends
five steps:

1. A census of the real markup.
2. A target index of every id-bearing element.
3. Site context on every reference.
4. Fault injection on real files.
5. The scaled Lean encoding.

## 3. Method and terms

- I read every tool, Lean file, test, fixture, result, document and the CI
  workflow. I also read the Canadian equivalents side by side.
- I built minimal synthetic counter-examples and ran them through the
  pipeline:
  - `docs/review/repro_parse.py`: cases r01 to r24
  - `docs/review/repro_fetch.py`: cases f01 to f10, with an injected
    transport and a dummy key
  - `docs/review/scale_*.py`: Lean size probes
- Before and after outputs for fixed cases were taken by running the same
  scripts against the base commit `72d3321`, checked out in a temporary
  worktree (since removed).
- **CONFIRMED BUG**: reproduced on this code with a concrete input, with
  output shown. Where the trigger depends on real PCO markup, the finding
  says so.
- **RISK**: a mechanism that will give false positives or false negatives
  if real data has a property I could not check.
- **QUESTION**: a decision that needs real data or a choice by the project.
- **FP** means a false positive: a reported fault that is not a fault.
  **FN** means a false negative: a missed fault, including a vacuous green.
- **UNVERIFIED** marks anything I could not check here. The PCO XML
  vocabulary (DTD guide) and the API terms of use pages were not reachable
  (section 7).

## 4. Findings table

| ID | Type | Sev | Status | Where | Finding |
|---|---|---|---|---|---|
| N01 | RISK | High | open | tools/nzlaw/parse_xml.py:318 | Reference markup the parser does not know is dropped, or read as an empty target |
| N02 | CONFIRMED BUG | Med | open | tools/nzlaw/parse_xml.py:300 | References outside labelled provisions (Part headings, schedule text) are silently dropped |
| N03 | RISK | Med | open | tools/nzlaw/parse_xml.py:273 | DTD named entities abort parsing |
| N04 | RISK | Low | open | tools/nzlaw/parse_xml.py:94 | No Unicode NFC normalisation of text, terms and labels |
| N05 | RISK | Low | open | tools/nzlaw/parse_xml.py:371 | A space or NBSP inside a label makes one label look like two |
| N06 | CONFIRMED BUG | Low | open | tools/nzlaw/parse_xml.py:240 | A history note keeps only the first "(YYYY No N)" |
| N07 | CONFIRMED BUG | Med | fixed `ed27b06` | tools/nzlaw/parse_xml.py:108 | Real legislation could be classified synthetic by a word in its title |
| N08 | CONFIRMED BUG | Med | fixed `0456366` | tools/nzlaw/ingest.py:76 | Colliding instrument ids silently overwrote instruments |
| N09 | CONFIRMED BUG | High | open | tools/nzlaw/faults.py:92 | Only labelled provisions are targets: references to Parts, schedules, crossheads, definitions, the Act, or unlabelled subsections always dangle |
| N10 | CONFIRMED BUG | High | fixed `94a6e84` | tools/nzlaw/faults.py:240 | References to instruments outside the corpus were counted as dangling |
| N11 | RISK | High | open | tools/nzlaw/faults.py:117 | A reference to a whole Act in the corpus is reported as a missing provision |
| N12 | QUESTION | High | open | tools/nzlaw/faults.py:104 | The meaning of `extref` `document` decides whether external checks run at all |
| N13 | CONFIRMED BUG | Med | fixed `c6c422a` | tools/nzlaw/faults.py:96 | An empty `href` resolved as live against an id-less provision |
| N14 | CONFIRMED BUG | Med | open | tools/nzlaw/parse_xml.py:298 | References inside repealed or not-in-force provisions are charged to the host |
| N15 | QUESTION | Med | open | tools/nzlaw/faults.py:236 | Transitional and savings references to repealed provisions are listed as faults |
| N16 | QUESTION | Low | open | tools/nzlaw/parse_xml.py:155 | Every `deletion-status` value except `not-in-force` means repealed; `REPEALED_DELETION` is unused |
| N17 | QUESTION | Low | open | tools/nzlaw/parse_xml.py:172 | Any non-empty `terminated` value makes the instrument "repealed" |
| N18 | RISK | Med | open | tools/nzlaw/ingest.py:113 | API status is neither stored nor compared with the XML status |
| N19 | RISK | Med | open | tools/nzlaw/parse_xml.py:330 | Parts inside a schedule restart numbering and give false duplicates |
| N20 | CONFIRMED BUG | Low | open | tools/nzlaw/parse_xml.py:332 | Unlabelled schedules share the context `sch` and give false duplicates |
| N21 | RISK | Low | open | tools/nzlaw/parse_xml.py:61 | Forms restart paragraph labels and give false duplicates |
| N22 | RISK | Med | open | tools/nzlaw/parse_xml.py:41 | A reprint inside `schedule.provisions` is charged to the host |
| N23 | RISK | High | open | tools/nzlaw/parse_xml.py:137 | An amending provision's `intref` into the amended Act is charged to the host |
| N24 | RISK | Med | open | tools/nzlaw/parse_xml.py:144 | Any non-empty `quote` attribute, even `"0"`, removes a subtree from the host |
| N25 | CONFIRMED BUG | High | fixed `80b0683` | tools/nzlaw/faults.py:189 | Paragraph labels of different definitions were reported as duplicates |
| N26 | CONFIRMED BUG | Med | open | tools/nzlaw/parse_xml.py:182 | Inline Māori words would trigger the te reo parity stub |
| N27 | CONFIRMED BUG | High | open | tools/nzlaw/generate.py:95 | Generated Lean fails to elaborate at 500 provisions and 200 references |
| N28 | RISK | Med | open | tools/nzlaw/generate.py:149 | Full corpus index in every shard, linear lookups, and one build for all shards |
| N29 | RISK | Low | open | tools/nzlaw/generate.py:287 | Shard weight counts references only |
| N30 | RISK | High | open | NzLaw/Basic.lean:136 | The kernel re-checks the Python's claims; it cannot catch a wrong model |
| N31 | CONFIRMED BUG | Low | open | .github/workflows/ci.yml:40 | The CI tactic grep misses `admit` and `decide +native` |
| N32 | RISK | Med | open | tools/nzlaw/report.py:73 | No denominators or excluded-reference counts, so a vacuous green looks clean |
| N33 | CONFIRMED BUG | Low | open | tools/nzlaw/faults.py:151 | The Lean "dangling" lists count an out-of-corpus reference twice |
| N34 | CONFIRMED BUG | Med | fixed `82b0a21` | tools/nzlaw/report.py:47 | A mixed synthetic and PCO corpus was reported under the PCO notice |
| N35 | CONFIRMED BUG | Med | fixed `9338567` | tools/nzlaw/fetch.py:254 | The key was sent over http, to other ports, and on an http redirect hop |
| N36 | CONFIRMED BUG | Med | fixed `2972d0a` | tools/nzlaw/fetch.py:265 | An echoing server put the key into printed error messages |
| N37 | CONFIRMED BUG | Med | open | tools/nzlaw/fetch.py:288 | The version listing is cached forever, so "latest" goes stale |
| N38 | RISK | Med | open | tools/nzlaw/fetch.py:334 | No explicit sort, and no check of `total`, on the version listing |
| N39 | RISK | Med | open | tools/nzlaw/fetch.py:363 | Future-dated versions are chosen; dedup suffixes are compared as strings |
| N40 | RISK | Low | open | tools/nzlaw/fetch.py:280 | The 403 burst limit and 429 `Retry-After` are not handled |
| N41 | CONFIRMED BUG | Low | open | tools/nzlaw/fetch.py:193 | Network errors escape the CLI as tracebacks |
| N42 | RISK | Low | open | tools/nzlaw/fetch.py:342 | Three requests per work where two would do |
| N43 | RISK | Low | open | tools/nzlaw/fetch.py:100 | Rate-limit state is per cache directory and unlocked |
| N44 | RISK | Low | open | tools/nzlaw/fetch.py:183 | A redirect URL carrying the key would be stored in cache metadata |
| N45 | RISK | Low | open | tools/nzlaw/ingest.py:65 | Stale or partial JSON in the output directory is loaded by later steps |
| N46 | QUESTION | Low | open | tools/nzlaw/ingest.py:89 | No fetch manifest, so results from PCO data cannot be reproduced |
| N47 | QUESTION | Low | open | README.md:9 | No LICENSE file; API terms of use are unverified |
| N48 | RISK | Low | open | tools/nzlaw/parse_xml.py:346 | Defined terms are collected only from host `def-para` elements |
| N49 | CONFIRMED BUG | Low | fixed `e7236a6` | tools/nzlaw/ingest.py:52 | `source_path` depended on the working directory |

## 5. Findings in detail

Outputs below are verbatim from `python3 docs/review/repro_parse.py <case>` or
`python3 docs/review/repro_fetch.py <case>`, run on this branch unless marked
"base". Long JSON rows are shortened only where marked with `...`.

### Topic 1: ingest parsing

#### N01. Unknown reference markup gives a vacuous green or a flood

- **Type and severity:** RISK, High. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:318-320 records only elements named `intref`
    and `extref`.
  - tools/nzlaw/parse_xml.py:304 reads only a plain `href` attribute.
  - The block vocabulary at tools/nzlaw/parse_xml.py:41-78 is fixed. The
    PCO XML vocabulary is UNVERIFIED (section 7).
- **Repro (r21):** `<link target="NOPE">` and
  `<intref xlink:href="NOPE2">` in a section.

  ```
  refs found: [('intref', '')]
  dangling_refs: 1
     {"document": null, "instrument_id": "A", "reason": "absent", "scope": "internal", "site": "body:1", "target_id": ""}
  ```

  The `link` element is dropped without a trace. The namespaced attribute
  gives an empty target, which is reported as dangling.
- **Effect:** both directions.
  - If real files use a reference element or attribute the parser does not
    know, every such reference disappears (FN, a vacuous green).
  - If they use a namespaced or differently named target attribute, every
    reference dangles (FP flood).
- **Canada:** link attributes decided the class of tens of thousands of
  references. 23,964 external references had no link at all, and were
  reported as a tagging gap, not as dangling (ca:README.md:156-160). URL
  links were split out by attribute (ca:tools/generate.py:92-98).
- **Fix:** run an element and attribute census on the first real files:
  - every tag
  - every attribute on reference-like elements
  - every value of `deletion-status`, `quote`, `in.amend` and `terminated`

  Then:
  - fail closed when an unknown element carries an `href`-like attribute
  - report coverage per instrument: references found, references with an
    empty target, references per provision
  - flag an instrument with zero host references

  This removes both the FP flood and the vacuous green.

#### N02. References outside labelled provisions are dropped

- **Type and severity:** CONFIRMED BUG, Med. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:298-312: a reference with no labelled
    ancestor gets `host = False` (line 300) and site `"frontmatter"` (line
    307).
  - Only labelled records are pushed on the stack
    (tools/nzlaw/parse_xml.py:377-403).
  - `host_refs` drops every non-host reference
    (tools/nzlaw/faults.py:60-61).
- **Repro (r15):** an `intref` in a Part heading, and one in a
  `schedule.misc` paragraph.

  ```
  refs: [('NOPE-PART-HEADING', 'frontmatter', False, 'operative'), ('NOPE-TABLE', 'frontmatter', False, 'operative')]
  dangling_refs: 0
  ```

- **Effect:** FN. The following are never checked, and are not counted
  anywhere:
  - references in Part, subpart and crosshead headings
  - references in schedule text outside a labelled provision: tables,
    forms, notes in `schedule.misc`
  - references before the first labelled provision
- **Canada:** a reference in a schedule before its first section keeps the
  schedule site `schN:` and is checked. "frontmatter" is only content before
  the first section outside any schedule (ca:tools/generate.py:209-211).
- **Fix:** give such references a structural site (`part:2`, `sch1:`,
  `sch1:table`) and keep `host = True` unless a non-host block encloses
  them. Report their count by site kind. Tables may need their own class:
  Canada set aside 2,871 table references (ca:CORRECTIONS.md:89-90).

#### N03. DTD named entities abort parsing

- **Type and severity:** RISK, Med. Open.
- **Where:** tools/nzlaw/parse_xml.py:273 (`ET.fromstring`).
- **Repro (r13):**

  ```
  BOM file: ingested
  DOCTYPE + named entities: ParseError undefined entity &mdash;: line 3, column 149
  numeric character references: parsed -> True
  ```

- **Effect:** fail-closed. Ingest stops, so there is no wrong result, but
  the pipeline cannot run on such files. Whether PCO XML uses named
  entities is UNVERIFIED.
- **Fix:** run the census. If named entities appear, replace the DTD's
  entity set before parsing, using the published DTD once available. Never
  fetch external DTDs.

#### N04. No Unicode normalisation

- **Type and severity:** RISK, Low. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:94-102 (`collapse`, `direct_text`)
  - tools/nzlaw/parse_xml.py:205-220 (`defined_terms`)
- **Repro (r17):**

  ```
  title stored == NFC form? False | stored length 30 vs NFC length 29
  defs (one term in NFC and NFD): ["'M\\u0101ori'", "'Ma\\u0304ori'"]
  ```

- **Effect:** the same word with a precomposed macron and with a combining
  macron counts as two terms. A future definitions check (N48) would give
  FPs and FNs.
- **Fix:** NFC-normalise text fields at ingest and keep the raw form only
  if needed.

#### N05. Spaces inside labels

- **Type and severity:** RISK, Low. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:94-95: `collapse` turns an NBSP into a space.
  - tools/nzlaw/parse_xml.py:371-373: the label goes into the path and
    scope as is.
  - The schedule context strips all whitespace
    (tools/nzlaw/parse_xml.py:332). Labels do not.
- **Repro (r22):** labels `12 A`, `12A`, `CB 1`, `CB1`.

  ```
  labels: ['12 A', '12A', 'CB 1', 'CB1', '12AA']
  duplicate_labels: 0
  ```

- **Effect:** FN for duplicate labels when the same label is written with
  and without a space.
- **Fix:** use a canonical label key with all whitespace removed, and keep
  the printed label separately.

#### N06. A history note keeps only the first amending Act

- **Type and severity:** CONFIRMED BUG, Low. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:240 uses `YEAR_NUMBER.search`, which returns
    the first match only.
  - tools/nzlaw/parse_xml.py:251-252
- **Repro (r20):** one note citing `(2010 No 12)` and `(2015 No 33)`.

  ```
  parsed year/number: 2010 12 (the second amending Act is not recorded)
  ```

- **Effect:** FN for the planned amendment-chain check (today a stub).
- **Fix:** use `findall`, and prefer the structured `amending-leg`
  elements when present.

#### N07. Classification by a title word (fixed in `ed27b06`)

- **Type and severity:** CONFIRMED BUG, Med. Fixed.
- **Where now:**
  - tools/nzlaw/parse_xml.py:105-119: a file is synthetic only if it opens
    with a `<!-- SYNTHETIC` comment.
  - tools/nzlaw/ingest.py:104-105: API documents are always `pco`.
- **Before (base, r10 and f10):**

  ```
  real Act whose title says 'Synthetic', no override -> synthetic
  API-fetched document classified as: synthetic
  ```

- **After:** `-> pco` and `classified as: pco`.
- **Effect:** a real Act whose title contained the word would have been
  labelled a fixture. Its rows would then carry the "not findings about
  New Zealand law" notice.
- **Regression tests:**
  - `test_a_title_word_does_not_make_real_legislation_synthetic`
  - `test_api_document_is_pco_even_if_its_title_says_synthetic`

#### N08. Instrument id collisions (fixed in `0456366`)

- **Type and severity:** CONFIRMED BUG, Med. Fixed.
- **Where now:**
  - tools/nzlaw/ingest.py:76-83 refuses two inputs that map to one JSON
    file.
  - tools/nzlaw/generate.py:218-240 refuses duplicate ids and duplicate
    module names, including `ShardN`.
- **Before (base, r12):** four XML files, ids `act:1`, `act/1`, `""`, `""`.

  ```
  inputs: 4 XML files; JSON paths returned: ['instrument.json', 'act_1.json', 'instrument.json', 'act_1.json']
  JSON files on disk: ['act_1.json', 'instrument.json']
  module_name('DLM-1') = Dlm1 ; module_name('DLM1') = Dlm1 ; module_name('dlm_1') = Dlm1
  ```

- **After:**

  ```
  IngestError: <src>/three.xml and <src>/four.xml both normalize to instrument.json (root id ''); refusing to overwrite one instrument with another
  ```

  `generate` raises `GenerateError` for module-name collisions.
- **Effect:** FN. Two of four instruments vanished without a message.
- **Regression test:** `test_colliding_ids_are_refused_not_overwritten`.
- See also N45: files written before the refusal stay on disk.

### Topic 2: reference resolution

#### N09. Only labelled provisions are targets

- **Type and severity:** CONFIRMED BUG (mechanism), High. Open.
- **Where:**
  - tools/nzlaw/faults.py:92-101: `_find_prov` searches the labelled host
    provisions only.
  - tools/nzlaw/faults.py:28-48: only `provisions` are indexed.
  - tools/nzlaw/parse_xml.py:330-345: a schedule never becomes a record.
  - tools/nzlaw/parse_xml.py:377: a record is made only when the label is
    non-empty.
- **Repro (r01):** intrefs to a Part, a subpart, a schedule, the Act root
  ("this Act") and a crosshead. All five elements exist in the document.

  ```
  dangling_refs: 5
     {... "target_id": "PART1"}
     {... "target_id": "SUB1"}
     {... "target_id": "SCH1"}
     {... "target_id": "A"}
     {... "target_id": "XH1"}
  ```

- **Repro (r02):** an intref to a definition (`def-para id="D-EMP"`), and
  one to an unlabelled subsection (`subprov id="S2-1"`, the "implicit (1)"
  of DESIGN.md:53-56).

  ```
  dangling_refs: 2
     {... "site": "body:3", "target_id": "D-EMP"}
     {... "site": "body:3", "target_id": "S2-1"}
  ```

- **Effect:** FP. Every internal reference whose target is an element other
  than a labelled provision is reported as dangling. Citations of Parts,
  schedules and "this Act" are common drafting forms. Whether PCO tags them
  with an `intref` to that element's id is UNVERIFIED. If it does, this is
  likely the largest single FP class.
- **Canada:** identity is (context, label) (ca:CaLaw/Basic.lean:17-25), and
  targets that name no section designation are recorded as written
  (ca:tools/generate.py:141-147).
- **Fix:**
  - Index every id-bearing element with its kind (part, subpart, schedule,
    crosshead, def-para, prov, subprov, label-para, root), context, path and
    status, host or not.
  - Resolve against that index, and report faults by target kind.
  - In Lean, give rows a `kind` field. The kernel check stays one lookup
    and one comparison.

#### N10. Out-of-corpus references counted as dangling (fixed in `94a6e84`)

- **Type and severity:** CONFIRMED BUG, High. Fixed.
- **Where now:** tools/nzlaw/faults.py:238-244. An external reference whose
  instrument is not in the corpus, or that names no document, goes to
  `external_unverified_refs`, not to `dangling_refs`.
- **Before (base, r06):**

  ```
  dangling_refs: 3
     {"document": "DLM-RMA", ... "reason": "instrument-absent", ... "target_id": "DLM-RMA-5"}
     {"document": "B", ... "reason": "provision-absent", ... "target_id": "B"}
     {"document": null, ... "reason": "instrument-absent", ... "target_id": "B-1"}
  ```

- **After:**

  ```
  dangling_refs: 1
     {"document": "B", "instrument_id": "A", "reason": "provision-absent", "scope": "external", "site": "body:1", "target_id": "B"}
  external_unverified_refs: 2
     DLM-RMA-5 DLM-RMA instrument-not-in-corpus
     B-1 None no-target-document
  ```

  The remaining row is N11.
- **Effect:** in a 23-Act pilot, most external references point outside the
  corpus. Each one would have been a "dangling reference".
- **Canada:** of 28,180 unresolved external references, only 31 were proved
  dangling (ca:README.md:156-173).
- **Regression test:**
  `test_reference_outside_the_corpus_is_unverified_not_dangling`.
- The Lean lists were left as they are (see N33).

#### N11. A whole-Act reference is reported as a missing provision

- **Type and severity:** RISK, High. Open.
- **Where:**
  - tools/nzlaw/faults.py:114-123: the provision key is `document#href`,
    and the lookup needs a non-empty `href`.
  - tools/nzlaw/faults.py:243-244
- **Repro (r06, after the N10 fix):** `<extref href="B" document="B">the
  Other Act 2010</extref>`, with B in the corpus, gives the
  `provision-absent` row shown under N10. An extref with `document` and no
  `href` gives the same row.
- **Effect:** FP for every citation of a whole Act in the corpus. That is a
  very common citation form. How PCO encodes it is UNVERIFIED.
- **Fix:** when `href` is empty or equals the instrument id (or the
  instrument's root id), resolve the reference as an instrument reference
  only.

#### N12. What does `extref` `document` hold?

- **Type and severity:** QUESTION, High. Open.
- **Where:**
  - tools/nzlaw/faults.py:104-113 matches `document` against the root `id`.
  - tools/nzlaw/faults.py:240-242
  - tools/nzlaw/parse_xml.py:305 and :423
  - tools/nzlaw/ingest.py:113-118: the API `work_id` is kept only in the
    `api` block.
  - DESIGN.md:70-73
- **Effect:** this choice decides whether the external check does anything.
  - If real extrefs carry only a global id in `href` and no `document`,
    every external reference is now "no-target-document": nothing is
    checked (FN, vacuous green).
  - Before N10's fix, every one was dangling (FP flood).
  - If `document` holds a work id (`act_public_1991_69`) rather than a root
    id, nothing resolves either.
- **Fix:** run the census (N01). Build a global index of every id-bearing
  element across the corpus, and resolve `href` alone first. Use `document`
  only as a cross-check. Map work and version ids to root ids from the API
  metadata. Whether PCO ids are globally unique is UNVERIFIED. The index
  should check that on load.

#### N13. Empty `href` resolved as live (fixed in `c6c422a`)

- **Type and severity:** CONFIRMED BUG, Med. Fixed.
- **Where now:**
  - tools/nzlaw/faults.py:92-97: an empty target is absent.
  - tools/nzlaw/faults.py:117: the external lookups are skipped for an
    empty `document` or `href`.
- **Before (base, r09):** a provision with no id, and `<intref>section
  9</intref>` with no `href`.

  ```
  int_refs: [{'site': 'body:2', 'target': '', 'position': 0, 'status': 'live'}]
  dangling_refs: 0
  ```

- **After:**

  ```
  int_refs: [{'site': 'body:2', 'target': '', 'position': 2, 'status': 'absent'}]
  dangling_refs: 1
  ```

- **Effect:** FN. The kernel proved "live" for a reference that names
  nothing.
- **Regression test:**
  `test_empty_target_never_resolves_to_an_id_less_element`.

### Topic 3: repealed status

#### N14. References inside repealed or not-in-force provisions

- **Type and severity:** CONFIRMED BUG (mechanism), Med. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:298-312: a reference carries no status for
    its site.
  - tools/nzlaw/faults.py:232-237
- **Repro (r07):** section 7 has `deletion-status="repealed"` and cites
  `GONE-SECTION`. Section 8 has `deletion-status="not-in-force"` and cites
  section 7.

  ```
  dangling_refs: 1
     {... "site": "body:7", "target_id": "GONE-SECTION"}
  repealed_provision_refs: 1
     {... "site": "body:8", "target_id": "S7"}
  ```

- **Effect:** FP. Repealed text is not live law. Not-in-force text is
  drafted for a future state of the Act, so a reference to something that
  repeal will remove is expected there. Consolidations often drop the text
  of repealed provisions, but not-in-force text is usually present.
- **Canada:** `RelatedOrNotInForce` blocks were set aside
  (ca:tools/generate.py:34-43, ca:tools/generate.py:350-363). That removed
  15,256 block references (ca:CORRECTIONS.md:84-88).
- **Fix:** record the site status on each reference. Report references from
  repealed and not-in-force sites in their own lists, not as host faults.

#### N15. Transitional references to repealed provisions

- **Type and severity:** QUESTION, Med. Open.
- **Where:** tools/nzlaw/faults.py:236-237 and DESIGN.md:65-68.
- **Repro (r23):** Schedule 1AA, "Transitional, savings, and related
  provisions", cites repealed section 9.

  ```
  repealed_provision_refs: 1
     {... "site": "sch1AA:1", "target_id": "S9"}
  ```

- **Effect:** FP-like. A savings provision is expected to cite repealed
  text.
- **Canada:** references that resolve only to a repealed placeholder (149)
  are counted as their own class, not as faults (ca:CORRECTIONS.md:183,
  ca:README.md:152-155, ca:tools/generate.py:158-164).
- **Fix:** classify by site (answer to Q3 in section 8). Keep a separate
  list and count.

#### N16. `deletion-status` values

- **Type and severity:** QUESTION, Low. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:155-169 treats every value except
    `not-in-force` as repealed.
  - `REPEALED_DELETION` (tools/nzlaw/parse_xml.py:39) lists `repealed`,
    `revoked`, `expired` and `spent`, but nothing uses it.
  - The test `test_unknown_deletion_status_counts_as_repealed` pins this
    behaviour.
- **Repro (r18):**

  ```
  deletion-status=''               -> status repealed
  deletion-status='inserted'       -> status repealed
  deletion-status='Repealed'       -> status repealed
  deletion-status='not-in-force'   -> status not-in-force
  deletion-status='not in force'   -> status repealed
  ```

- **Effect:** a variant spelling of not-in-force, or an unexpected value,
  turns a live or prospective target into "repealed" (FP on the repealed
  list, FN on dangling). The DTD's value list is UNVERIFIED.
- **Fix:** map known values explicitly. Give `expired` and `spent` their
  own status. Report unknown values instead of guessing.

#### N17. `terminated` values

- **Type and severity:** QUESTION, Low. Open.
- **Where:** tools/nzlaw/parse_xml.py:172-179.
- **Repro (r19):**

  ```
  root attrs terminated="spent"    stage=reprint -> instrument status repealed
  root attrs terminated="expired"  stage=reprint -> instrument status repealed
  root attrs terminated=""         stage=reprint -> instrument status in-force
  ```

- **Effect:** a spent or expired Act is listed under "references to
  repealed instruments". The Lean docstring already says "repealed,
  expired, or spent" (NzLaw/Basic.lean:200-202), but the report heading and
  the list name say "repealed".
- **Fix:** keep the raw value in the row, and either name the class
  "terminated" or split it.

#### N18. API status is not compared with the XML

- **Type and severity:** RISK, Med. Open.
- **Where:** tools/nzlaw/ingest.py:113-118. The `api` block stores
  `legislation_status` but not `act_status`, and nothing compares either
  with the XML.
- **Repro (f09):** the API says `act_status=repealed`, and the XML has no
  `terminated` attribute.

  ```
  API act_status=repealed; normalized status=in-force; api block={'legislation_status': 'no_value', ...}
  ```

- **Effect:** if the XML root lacks the attribute the parser expects (the
  vocabulary is UNVERIFIED), a repealed Act is treated as in force. That
  is an FN for "references to repealed instruments".
- **Fix:** store `act_status` and `instrument_status`, and flag any
  disagreement with the XML status in the report.

### Topic 4: schedules

#### N19. Parts inside a schedule restart numbering

- **Type and severity:** RISK, Med. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:330-345: the schedule context is
    `sch` + label.
  - tools/nzlaw/parse_xml.py:354-355: a Part's label is not part of the
    scope.
- **Repro (r04):** Schedule 1 has Part 1 clause 1 and Part 2 clause 1.

  ```
  duplicate_labels: 1
     {"ctx": "sch1", "ids": ["SC1-1", "SC2-1"], "instrument_id": "A", "path": "1", "scope": "1"}
  ```

- **Effect:** FP duplicates. Schedules that collect provisions for several
  amendment Acts in Parts are a plausible shape for this. That shape is
  UNVERIFIED in PCO data.
- **Canada:** the same restart was found by audit and fixed with a Part
  component in the context (ca:tools/generate.py:148-157,
  ca:tools/generate.py:287-306, ca:docs/error-patterns.md:83-90).
- **Fix:** add the Part label to the numbering scope inside schedules only.
  In the body, section numbers run on across Parts, so a body scope must not
  change.

#### N20. Unlabelled schedules share one context

- **Type and severity:** CONFIRMED BUG, Low. Open.
- **Where:** tools/nzlaw/parse_xml.py:332.
- **Repro (r05):** two schedules without labels, each with clause 1.

  ```
  ctxs: [('body', 'S1'), ('sch', 'A1'), ('sch', 'B1')]
  duplicate_labels: 1
     {"ctx": "sch", "ids": ["A1", "B1"], "instrument_id": "A", "path": "1", "scope": "1"}
  ```

- **Effect:** FP duplicates. DESIGN.md:94-96 covers two schedules with the
  same label. This is the unlabelled case.
- **Fix:** when there is no label, build the context from the schedule's id
  or ordinal.

#### N21. Forms restart paragraph labels

- **Type and severity:** RISK, Low. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:61-78: `form` is not a tree tag.
  - tools/nzlaw/parse_xml.py:346-353: only `def-para` adds a scope step.
- **Repro (r24):** Form 1 (a) and Form 2 (a) in one schedule.

  ```
  duplicate_labels: 1
     {"ctx": "sch2", "ids": ["F1-a", "F2-a"], "instrument_id": "A", "path": "a", "scope": "a"}
  ```

- **Effect:** FP duplicates, if forms carry labelled paragraphs. The form
  markup is UNVERIFIED.
- **Fix:** add a scope step per form (by id), as for definitions.

#### N22. Reprints inside `schedule.provisions`

- **Type and severity:** RISK, Med. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:41-57: `schedule.provisions` is host text.
  - DESIGN.md:45-49 and DESIGN.md:86-89
- **Effect:** FP. A schedule that sets out another Act's text has that
  Act's references and labels charged to the host. The markup is
  UNVERIFIED, so there is no repro beyond the design note.
- **Canada:** reprinted blocks were the largest FP class
  (ca:docs/error-patterns.md:20-30). Quoted schedules were handled
  separately (ca:tools/generate.py:70-75), and annexed texts too
  (ca:docs/error-patterns.md:70-75).
- **Fix:** see Q7 in section 8. Detect reprints, and report per-schedule
  reference counts so a reprint stands out as an outlier.

### Topic 5: amendment and quote reprints

#### N23. Amending provisions that cite the amended Act with `intref`

- **Type and severity:** RISK, High. Open.
- **Where:** tools/nzlaw/parse_xml.py:137-152. Only `amend` and `quote`
  blocks, the `quote` attribute and `in.amend` are excluded. The
  instruction text around them is host text.
- **Repro (r14):** host section 20, "Section 5 of Crimes Act amended", has
  `In <intref href="CRIMES-5-1">section 5(1)</intref>, replace ...`.
  `CRIMES-5-1` exists in another instrument in the corpus.

  ```
  dangling_refs: 1
     {"document": null, "instrument_id": "H", "reason": "absent", "scope": "internal", "site": "body:20/2", "target_id": "CRIMES-5-1"}
  ```

- **Effect:** FP for every amending instruction, if PCO tags those
  citations as `intref` to the amended Act's ids. That is UNVERIFIED.
  Justice Canada's XML did this.
- **Canada:**
  - The cross-instrument rule is at ca:tools/generate.py:165-189, with
    `_named_candidates` at ca:tools/generate.py:936-982 and the anaphor
    guard at ca:tools/generate.py:985-989.
  - 189 references were re-attributed (ca:CORRECTIONS.md:81-84).
  - Cases are documented in ca:tools/golden-notes.md:103-113.
- **Fix:** before charging an absent `intref` to the host, look its id up
  in the global id index (N12). If it resolves in another instrument,
  report it as a cross-instrument reference. Otherwise it stays a host
  fault, so the host count is an upper bound, as in Canada.

#### N24. Any non-empty `quote` attribute excludes a subtree

- **Type and severity:** RISK, Med. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:144-146: `quote` counts if it is non-empty.
  - Compare tools/nzlaw/parse_xml.py:147, which accepts only `1`, `true`
    or `yes` for `in.amend`.
- **Repro (r08):** `<prov id="S1" quote="0">`, cited by section 2.

  ```
  host provisions: ['S2']
  non-host provisions: [('S1', 'quote')]
  dangling_refs: 1
     {... "site": "body:2", "target_id": "S1"}
  ```

- **Effect:**
  - FP: references to the provision dangle.
  - FN: the provision's own references go unchecked.
  - The attribute's value domain is UNVERIFIED.
- **Fix:** run the census, then accept only documented true values, as for
  `in.amend`.

### Topic 6: cross-Act references

This topic is covered by N10, N11, N12 and N23. In short:

- references out of the corpus are now unverified rather than dangling
- whole-Act references and the meaning of `document` need real files
- cross-document `intref` needs a global id index

### Topic 7: numbering

#### N25. Definition paragraphs reported as duplicates (fixed in `80b0683`)

- **Type and severity:** CONFIRMED BUG, High. Fixed.
- **Where now:**
  - tools/nzlaw/parse_xml.py:346-353: each `def-para` adds a scope step.
  - tools/nzlaw/faults.py:189: duplicates are keyed by
    `(ctx, scope)`.
- **Before (base, r03):** three definitions in one interpretation
  subsection, each with paragraph (a).

  ```
  duplicate_labels: 3
     {"ctx": "body", "ids": ["D-EE-a", "D-ER-a", "D-WK-a"], "instrument_id": "A", "path": "4/1/a"}
     {"ctx": "body", "ids": ["D-EE-b", "D-ER-b"], "instrument_id": "A", "path": "4/1/b"}
     {"ctx": "body", "ids": ["D-ER-a-i", "D-WK-a-i"], "instrument_id": "A", "path": "4/1/a/i"}
  ```

- **After:** `duplicate_labels: 0`.
- **Effect:** an interpretation section with many definitions would have
  produced many FP duplicates.
- **Canada:** duplicate designations fell from 840 to 6
  (ca:CORRECTIONS.md:112).
- **Regression test:**
  `test_paragraphs_of_different_definitions_are_not_duplicates`.

The implicit subsection (1) is discussed in Q1 (section 8). Label spacing is
N05. Restarts inside schedules are N19 to N21.

### Topic 8: te reo parity

#### N26. Inline Māori words would trigger the parity stub

- **Type and severity:** CONFIRMED BUG (against the stub's stated trigger),
  Med. Open.
- **Where:**
  - tools/nzlaw/parse_xml.py:182-202 collects every text span whose
    effective `xml:lang` is `mi-NZ`.
  - The stub says it will compare "instruments that carry mi-NZ spans"
    (tools/nzlaw/report.py:30-35).
- **Repro (r16):** an English section with two inline Māori words tagged
  `mi-NZ`.

  ```
  provisions (id, lang, maori_spans): [('S5', 'en-NZ', ['taonga', 'whānau'])]
  instrument would match the stub trigger 'carries mi-NZ spans': True
  ```

- **Effect:** FP. Ordinary English-language Acts that tag a Māori word
  would enter a parity check and show "gaps".
- **Fix:** trigger only on block-level Māori text: a provision, heading or
  parallel text whose own `xml:lang` is `mi-NZ`, above a size threshold.
  The parallel-text markup is UNVERIFIED. Compare structure only, as the
  stub says. Normalise to NFC first (N04).

### Topic 9: Lean encoding and scale

#### N27. Generated Lean fails at realistic sizes

- **Type and severity:** CONFIRMED BUG, High. Open.
- **Where:**
  - tools/nzlaw/generate.py:95-146: one list literal per instrument for
    provisions and references.
  - tools/nzlaw/generate.py:149-171: one list literal for the corpus.
  - tools/nzlaw/generate.py:174-211: no `set_option`, and one `decide` per
    whole list.
- **Repro:** `docs/review/scale_lean.py N R` emits one instrument through the
  repository's own `emit_instrument` and `emit_corpus`, then runs
  `lake env lean`. Runs on this machine (macOS, Lean 4.23.0):

  | Encoding | Provisions / refs | Result |
  |---|---|---|
  | current, default options | 50 / 20, odd strings | exit 0, 0.2 s |
  | current, default options | 100 / 1,000 | `decide`: maximum recursion depth |
  | current, default options | 500 / 200 | `decide`: maximum recursion depth, 0.8 s |
  | current, default options | 1,000 / 400 | `decide`: maximum recursion depth |
  | current, default options | 2,000 / 0 | `def`: maximum recursion depth |
  | current, default options | 2,000 / 1,000 | `def` and `decide`: maximum recursion depth, 7.6 s |
  | current + `maxRecDepth 8192`, `maxHeartbeats 0` | 2,000 / 1,000 | `def` still fails, 92.4 s, about 8.2 GB |
  | current + options | 8,000 / 4,000 | `corpusProvIndex` fails, then "Stack overflow detected. Aborting." (exit 134), 151.7 s |
  | chunks of 250 + options | 2,000 / 1,000 / 200 external, `decide` | exit 0, 104.8 s, about 8.1 GB |
  | chunks of 250 + options | same, `decide +kernel` | exit 0, 63.4 s, about 9.2 GB |
  | chunks of 250 + options | same, data only, no theorems | exit 0, 1.6 s, 426 MB |
  | chunks of 250 + options | 2,000 / 1,000 / 0 external, `decide` | exit 0, 74.2 s, about 9.2 GB |
  | two-level positions + options | 2,000 / 1,000, `decide` | exit 0, 9.6 s, 1.9 GB |
  | two-level positions + options | 2,000 / 1,000, `decide +kernel` | exit 0, 6.9 s, 1,777 MB |
  | two-level positions + options | 20,000 / 10,000, `decide +kernel` | exit 0, 214.8 s, about 10.8 GB |

  The verbatim re-run of the 2,000 / 1,000 current-encoding case:

  ```
  file build/scale/Scale_2000_1000.lean: 299533 bytes, provisions=2000, intrefs=1000, dangling=20
  exit=1 wall=7.6s peak_child_rss=443MB
    | .../build/scale/Scale_2000_1000.lean:2020:4: error: maximum recursion depth has been reached
    | .../build/scale/Scale_2000_1000.lean:5033:2: error: maximum recursion depth has been reached
    | .../build/scale/Scale_2000_1000.lean:5035:2: error: maximum recursion depth has been reached
  ```

  Line 2020 is `def scale : Instr where`. Lines 5033 and 5035 are `decide`.
  The two-level probe prints `'tl_status' does not depend on any axioms`.
  `decide +kernel` skips the elaborator's evaluation and asks the kernel
  directly. It is not `native_decide` and adds no axiom.
- **Effect:** a mid-size Act cannot be checked at all. For scale, a
  100-section Act with 3 subsections and 2 paragraphs each already has
  about 1,000 labelled provisions. The pilot Acts' sizes are UNVERIFIED.
  With the current encoding, each reference's lookup walks `position`
  cells, so cost grows with the reference count times the list length.
- **Canada:**
  - chunked lists: ca:tools/generate.py:711-724
  - `ITEM_BUDGET`: ca:tools/generate.py:729
  - options: ca:tools/generate.py:798-799 and :822-823
  - the overflow note: ca:tools/generate.py:855-860
  - 125 shards sized for 6 GB: ca:README.md:132-135
- **Fix (proposal):**
  1. Chunk every list (250) and add the two options.
  2. Use two-level positions (chunk, offset), so a lookup walks at most the
     number of chunks plus the chunk size.
  3. Split each reference list into per-chunk theorems, so no single
     `decide` covers 10,000 references. This step is unmeasured, but it is
     the obvious next step after the 10.8 GB result.
  4. Use per-instrument corpus slices (N28).
  5. Check shards one at a time, under a measured memory budget.

#### N28. Corpus index in every shard; one build

- **Type and severity:** RISK, Med. Open.
- **Where:**
  - tools/nzlaw/generate.py:149-171: one flat `corpusProvIndex` of every
    provision in the corpus.
  - NzLaw/Basic.lean:148-151: a linear `get?` walk per reference.
  - tools/nzlaw/generate.py:313-316: `NzLaw/Checked.lean` imports every
    shard, so `lake build` checks the corpus in one build.
  - DESIGN.md:75-79 (Q5)
- **Effect:** memory and time grow with corpus size times reference count.
  There is no error today, but the full corpus will not check.
- **Canada:** `tools/build-all.sh` builds the library, then checks one
  shard at a time (ca:README.md:132-135).
- **Fix:** each shard gets a slice holding only the rows its references
  name, with re-based positions. Use the existing `tools/check-shard.sh`
  per shard. Keep `NzLaw.Checked` for small corpora only.

#### N29. Shard weight counts references only

- **Type and severity:** RISK, Low. Open.
- **Where:** tools/nzlaw/generate.py:287, and `shard_instruments` at
  tools/nzlaw/generate.py:243-262.
- **Effect:** an instrument with many provisions and few references is
  weighed as light. The provision list dominates elaboration cost.
- **Fix:** weigh provisions plus references, calibrated on the N27 probes.

### Topic 10: fault injection and tests

#### N30. The kernel re-checks the model; it cannot catch a wrong model

- **Type and severity:** RISK, High. Open.
- **Where:**
  - NzLaw/Basic.lean:136-204 recomputes statuses from rows that the Python
    wrote.
  - tools/nzlaw/faults.py:1-8 calls itself the Lean functions' twin.
  - The fixtures and the golden file are written in the parser's own
    vocabulary (fixtures/synthetic/README.md).
- **Effect:** every parser or model error (N01, N02, N09, N11, N14, N23,
  and others) is proved faithfully. A green build says the Python and Lean
  agree on the Python's model. It does not say the model matches the
  legislation's structure.
- **Canada:**
  - An independent verifier with its own parser matched the wrong
    pre-correction numbers exactly (ca:VERIFICATION.md:10-14,
    ca:VERIFICATION.md:30-36).
  - The numbers were later corrected by a factor of about 20
    (ca:CORRECTIONS.md:92-94).
  - Their golden corpus was then built by hand with a standalone reader
    that never saw the generator (ca:tools/golden-notes.md:1-8).
- **Fix:**
  1. Fault injection on real files: take a real Act and make known
     mutations, then assert that the report changes by exactly the expected
     rows. Mutations to use: delete a target id, repeal a target, duplicate
     a label, rename a reference element, wrap a section in `amend`.
  2. A hand-checked golden sample of real Acts, read independently of the
     generator.
  3. Coverage counts (N32).
  4. State in the README, next to every headline number, what the kernel
     proves.

#### N31. The CI tactic grep can be bypassed

- **Type and severity:** CONFIRMED BUG, Low. Open.
- **Where:** .github/workflows/ci.yml:38-43 greps `NzLaw.lean NzLaw Gen`
  for `sorry|native_decide`.
- **Repro:** a scratch file (not committed) with `admit`, `decide +native`
  and `decide +kernel` proofs:

  ```
  build/scratch/axioms_probe.lean:4:8: warning: declaration uses 'sorry'
  'viaAdmit' depends on axioms: [sorryAx]
  'viaNative' depends on axioms: [Lean.ofReduceBool, Lean.trustCompiler]
  'viaKernel' does not depend on any axioms
  exit: 0
  ```

  - `viaAdmit` proves `2 + 2 = 5`, and `lake env lean` exits 0.
  - The proof lines contain no match for the grep (`grep -cE` gives 0).
  - A Lean string literal containing "sorry" would fail CI spuriously.
    Instrument titles are emitted as strings (tools/nzlaw/generate.py:139).
- **Effect:** the guard against unproved or natively evaluated theorems
  has gaps. The generator does not emit these tactics, so the risk is in
  hand edits.
- **Fix:** add a CI step that runs `#print axioms` for every generated
  theorem and fails on any axiom. Plain `decide` and `decide +kernel` use
  none. Keep the grep as a fast first check, extended to `admit` and
  `+native`.

### Topic 11: reporting and counting

#### N32. No denominators and no accounting of excluded references

- **Type and severity:** RISK, Med. Open.
- **Where:**
  - tools/nzlaw/report.py:73-127 renders fault rows only.
  - tools/nzlaw/faults.py:212-256 builds the lists.
  - References to not-in-force targets are in no list
    (tools/nzlaw/faults.py:234-237, DESIGN.md:23-24).
- **Effect:** FN visibility. Zero dangling references from an instrument
  where nothing was parsed (N01) looks the same as zero from a clean one.
  The following are not counted anywhere:
  - excluded references (amend, quote, history, frontmatter)
  - not-in-force targets
- **Canada:** every excluded class has its own file and count
  (ca:CORRECTIONS.md:84-91). There is a `results/counts.json` that the
  verifier recounts (ca:VERIFICATION.md:16).
- **Fix:** add `counts.json` with, for each instrument:
  - provisions by status
  - references parsed, by kind, block and site kind
  - references checked, by result
  - references excluded, by reason

  Print the denominators beside every headline.

#### N33. The Lean "dangling" lists double-count out-of-corpus references

- **Type and severity:** CONFIRMED BUG (counting), Low. Open.
- **Where:**
  - tools/nzlaw/faults.py:151-152
  - NzLaw/Basic.lean:183-191
  - Gen/Shard0.lean:30 and Gen/Shard0.lean:34
  - README.md:63
- **Repro:** the committed fixture shard. The out-of-corpus reference
  appears in both lists:

  ```
  Gen/Shard0.lean:30:    extDanglingInstr corpusInstrIndex dlmSynHost = [("body:10", "DLM-NOT-IN-CORPUS")] := by
  Gen/Shard0.lean:34:    extDanglingProv corpusProvIndex dlmSynHost = [("body:10", "DLM-SYN-OTHER#DLM-C-MISSING"), ("body:10", "DLM-NOT-IN-CORPUS#DLM-GHOST")] := by
  ```

  The report lists it once, under `external_unverified_refs`.
- **Effect:** anyone who sums the Lean lists named "Dangling" gets a
  different and larger number than the report.
- **Fix (Lean API change, so proposal only):**
  - rename `extDanglingInstr` to `extInstrNotInCorpus`
  - make `extDanglingProv` skip references whose instrument is absent
  - regenerate

#### N34. Mixed corpus under the PCO notice (fixed in `82b0a21`)

- **Type and severity:** CONFIRMED BUG, Med. Fixed.
- **Where now:**
  - tools/nzlaw/report.py:47-70: `notice_for`, and the
    `synthetic_instruments` list.
  - tools/nzlaw/generate.py:67-77: Lean headers.
- **Before (base, r11):**

  ```
  classification: mixed
  notice: New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.
  dangling rows: [('R', 'NOPE'), ('S', 'NOPE2')]
  ```

- **After:** the notice begins "This corpus mixes synthetic fixtures with
  PCO data. Rows for synthetic instruments are not findings about New
  Zealand law. Synthetic instruments: S."
- **Effect:** synthetic rows would have read as findings about real
  legislation.
- **Regression test:**
  `test_mixed_corpus_report_names_its_synthetic_instruments`.

### Topic 12: fetch layer, rate limits and secret hygiene

No key was used. Every fetch case injects a transport with the dummy string
`dummy-key-for-tests`.

#### N35. Key sent over http and to other ports (fixed in `9338567`)

- **Type and severity:** CONFIRMED BUG, Med. Fixed.
- **Where now:** tools/nzlaw/fetch.py:209-263. The key is attached only for
  https, on the API's own host and port (443 by default). A port that is
  not a number gets no key.
- **Before (base, f01 and f02):**

  ```
  http://api.legislation.govt.nz/v0/works/                key header attached: True
  https://api.legislation.govt.nz:8443/v0/works/          key header attached: True
  https://api.legislation.govt.nz/v0/works/               key header attached: True
  == f02
  https://api.legislation.govt.nz/v0/works/               key header attached: True
  http://api.legislation.govt.nz/v0/works/                key header attached: True
  ```

- **After:** `False`, `False`, `True`, and for f02 `True`, `False`.
- **Effect:** a redirect or a wrong base URL would have sent the key in
  clear text.
- **Regression test:**
  `test_key_is_sent_only_over_https_to_the_api_host_and_port`.

#### N36. Key echoed into error messages (fixed in `2972d0a`)

- **Type and severity:** CONFIRMED BUG, Med. Fixed.
- **Where now:** tools/nzlaw/fetch.py:265-303. The key is redacted from the
  error detail before truncation, and from every URL in an error message.
- **Before (base, f07):**
  `message printed by tools/ingest.py would contain the key: True`.
- **After:** `False`.
- **Effect:** an upstream error page that echoes request headers would
  have printed the key to stderr (tools/ingest.py:43-44).
- **Regression test:** `test_error_messages_never_contain_the_key`. It
  covers an echoing body where the key straddles the 200-character cut, and
  an echoing redirect.

#### N37. The version listing is cached forever

- **Type and severity:** CONFIRMED BUG, Med. Open.
- **Where:**
  - tools/nzlaw/fetch.py:174-181: `Cache.get` has no expiry.
  - tools/nzlaw/fetch.py:288: every 200 response is cached.
  - tools/nzlaw/fetch.py:334-336: the listing comes through the same path.
- **Repro (f03):**

  ```
  first run picks act_public_1990_109_en_2024-01-01; a later run (server now has 2026-12-01) picks act_public_1990_109_en_2024-01-01; transport calls: 1
  ```

- **Effect:** later runs silently check an old consolidation. That gives
  FPs and FNs against current text, and the report does not say which
  version it used.
- **Fix:**
  - Do not cache listings, or key them by run date.
  - Cache only immutable responses: a version document and its XML, by
    `version_id`.
  - Record the chosen `version_id` in a manifest (N46).

#### N38. No explicit sort, and no check of `total`

- **Type and severity:** RISK, Med. Open.
- **Where:**
  - tools/nzlaw/fetch.py:334-336 sends no `sort`.
  - tools/nzlaw/fetch.py:363-380 picks the maximum of whatever page came
    back.
- **Repro (f05):** a server that returns page 1 of 3 in ascending order.

  ```
  requested: ['https://api.legislation.govt.nz/v0/works/act_public_2007_97/versions/']
  total=60 but only 20 results read; chosen: act_public_2007_97_en_2009-04-01
  ```

- **Effect:** an old version is chosen silently. The spec says the default
  sort is `desc`, so a server that follows it returns the newest versions
  first. The spec documents no `page` parameter for this endpoint, but the
  response requires `total` and `page` (section 7).
- **Fix:** send `sort=desc` explicitly. Fail when `total > len(results)`
  until paging is verified. Cross-check the choice against the works search
  `latest_matching_version.is_latest_version`.

#### N39. Future versions are chosen; suffixes compared as strings

- **Type and severity:** RISK, Med. Open.
- **Where:** tools/nzlaw/fetch.py:363-380.
- **Repro (f06):**

  ```
  among ...31Z and ...31AA the client picks act_public_2020_31_en_2023-12-31Z (the docs do not define suffix order)
  among ...31 and ...31A the client picks act_public_2020_31_en_2023-12-31A
  today is 2026-12-14; with a future-dated version listed the client picks act_public_2020_31_en_2099-01-01
  ```

- **Effect:** text that is not yet in force could be checked as the
  current law. Whether the API lists future-dated versions is UNVERIFIED.
  The docs show dedup suffixes `A`, `B`, `AB`, `BA` without an order.
- **Fix:**
  - Reject dates after today (NZ time) unless a run asks for prospective
    text.
  - Order suffixes by (length, string), and say so.
  - Treat ids containing `~` as unstable.

#### N40. 403 and 429 handling

- **Type and severity:** RISK, Low. Open.
- **Where:**
  - tools/nzlaw/fetch.py:280-281: 429 becomes a fixed message.
  - tools/nzlaw/fetch.py:284-287: 403 becomes a generic `ApiError`.
- **Repro (f04):**

  ```
  HTTP 403: ApiError: HTTP 403 for https://api.legislation.govt.nz/v0/works/: {"error":"limit"}
  HTTP 429: ApiError: HTTP 429 for https://api.legislation.govt.nz/v0/works/: server rate limit
  ```

- **Effect:** the run stops, which is safe, but the reason and the wait
  time are lost. The spec documents 403 for the per-IP burst limit and 429
  with `Retry-After` for the daily limit (section 7).
- **Fix:** map 403 to a burst-limit error that says to wait five minutes.
  Read `Retry-After` and `X-RateLimit-Reset`. Never retry automatically in
  a loop.

#### N41. Network errors escape as tracebacks

- **Type and severity:** CONFIRMED BUG, Low. Open.
- **Where:**
  - tools/nzlaw/fetch.py:193-206: `urllib_transport` catches only
    `HTTPError`.
  - tools/ingest.py:43 catches `BotChallenge`, `FetchError` and
    `IngestError`.
- **Repro (f08):**
  `raised urllib.error.URLError; tools/ingest.py catches only FetchError -> traceback`.
- **Effect:** a crash with a traceback. No key appears in it: the key is
  in a header, not the URL.
- **Fix:** wrap `URLError`, timeouts and `OSError` in `FetchError`.

#### N42. Three requests per work where two would do

- **Type and severity:** RISK, Low. Open.
- **Where:**
  - tools/nzlaw/fetch.py:342-353: `fetch_version_xml` calls `get_version`.
  - tools/nzlaw/ingest.py:106-108
- **Evidence:** in the spec, the items of `/v0/works/{work_id}/versions/`
  include `formats` with `type` and `url`, and also `act_status`
  (section 7).
- **Effect:** one third of the daily budget goes on a redundant call.
- **Fix:** take the XML URL and the status from the listing item.

#### N43. Rate-limit state per cache directory, without a lock

- **Type and severity:** RISK, Low. Open.
- **Where:** tools/nzlaw/fetch.py:100-160. State is read, modified and
  written without a file lock (lines 125-160).
- **Effect:** two processes, or two cache directories, on one machine can
  together exceed the 2,000-per-5-minutes per-IP limit (403) or the per-key
  daily limit.
- **Fix:** keep one state file per key, under an exclusive lock, or
  document "one process per key".

#### N44. A key-bearing redirect URL would be written to cache metadata

- **Type and severity:** RISK, Low. Open.
- **Where:**
  - tools/nzlaw/fetch.py:183-190: `Cache.put` writes the URL to
    `.meta.json`.
  - tools/nzlaw/fetch.py:291-303 follows any `Location`.
- **Effect:** only a misbehaving server that puts the key in a redirect
  URL would trigger this. Error messages are redacted since N36, but the
  cache metadata would still hold the raw URL.
- **Fix:** refuse to follow a `Location` that contains the key, or redact
  before storing.

### Topic 13: other (DESIGN.md, CI, licence, reproducibility)

#### N45. Stale or partial JSON in the output directory

- **Type and severity:** RISK, Low. Open.
- **Where:**
  - tools/nzlaw/ingest.py:65-86 writes as it goes and never clears the
    output directory.
  - tools/nzlaw/generate.py:36-41 loads every `*.json` it finds.
- **Repro (r12, this branch):** after the `IngestError`, two files written
  earlier in the run remain:

  ```
  JSON files on disk: ['act_1.json', 'instrument.json']
  ```

- **Effect:**
  - FP or FN: an instrument from an earlier run, or a partial run, joins
    the corpus.
  - The CLI exits 2 on the error, so this needs a later manual
    `generate`.
- **Fix:** ingest into a fresh temporary directory and swap it in on
  success. Alternatively, write a manifest and load only its entries.

#### N46. No fetch manifest

- **Type and severity:** QUESTION, Low. Open.
- **Where:** tools/nzlaw/ingest.py:89-120.
- **Effect:** a report built from PCO data cannot be tied to the exact
  versions fetched.
- **Fix:** write `manifest.json` with one entry per instrument:
  - `work_id` and `version_id`
  - the XML URL
  - the fetch time
  - the SHA-256 of the XML
  - the API and XML statuses

  Commit it beside the results.

#### N47. Licence and terms of use

- **Type and severity:** QUESTION, Low. Open.
- **Where:** there is no LICENSE file at the repository root. README.md:9
  credits the Canadian project (MIT).
- **Notes:**
  - If any Canadian code is adapted, the MIT notice must travel with it.
  - The API terms of use page was not reachable from here (section 7).
  - The plan's secondary notes say the key is personal and must not be
    shared, and that legislation has no copyright under section 27 of the
    Copyright Act 1994. I could not verify the terms page itself, so this
    is UNVERIFIED.
- **Fix:** choose a licence before anything is shared. Re-read the terms
  page when it is reachable.

#### N48. Defined terms are collected only from host `def-para`

- **Type and severity:** RISK, Low. Open.
- **Where:** tools/nzlaw/parse_xml.py:205-220 and
  tools/nzlaw/parse_xml.py:346-350.
- **Effect:** a future definitions check would miss terms defined in
  running text: FP "undefined term" rows. Whether NZ markup uses
  `def-term` outside `def-para` is UNVERIFIED.
- **Canada:** "Definitions in a section's own text missed"
  (ca:docs/error-patterns.md:53-62). Definition faults went from 10,441 to
  5,631 (ca:CORRECTIONS.md:101-109).
- **Fix:** collect `def-term` wherever it occurs in host text. Normalise
  (N04). Keep definitions out of any headline until a census.

#### N49. `source_path` depended on the working directory (fixed in `e7236a6`)

- **Type and severity:** CONFIRMED BUG, Low. Fixed.
- **Where now:** tools/nzlaw/ingest.py:52-62. The repository root is tried
  before the working directory.
- **Before (this branch before the fix):**

  ```
  cwd = repo root  -> fixtures/synthetic/synth-host-act.xml
  cwd = repo parent -> lean-nz-law/fixtures/synthetic/synth-host-act.xml
  ```

  Found because the base commit's own determinism test fails when run from
  another directory.
- **Effect:** the same input gave different JSON, depending on where ingest
  ran.
- **Regression test:**
  `test_source_path_does_not_depend_on_the_working_directory`.

## 6. Checked and refuted

- **UTF-8 byte order mark.** Ingest handles it (r13: `BOM file: ingested`).
- **Lean string escaping.** These all compile through `lean_string`:
  - quotes and backslash
  - tab, NEL, U+2028 and NBSP
  - NFC and NFD macrons
  - DEL and braces
  - `s!"x"`
  - U+D7FF

  The probe `docs/review/scale_lean.py 50 20 --odd-strings` gives
  `exit=0 wall=0.2s`.
- **Numeric character references** parse (r13).
- **Implicit subsection (1) and id resolution.** Resolution is by PCO id,
  so not inventing a printed `(1)` does not break id lookups. The real
  problem is that the unlabelled element's id is not indexed (N09).

## 7. PCO API documentation notes

**Source.** The OpenAPI 3.0.1 document embedded in the public page
https://api.legislation.govt.nz/docs (Redoc; `info.version` v0, server
`https://api.legislation.govt.nz`). I fetched it read-only, without a key,
and kept a local copy under `build/pco-docs/`, which is gitignored and not
committed. Verified from that document:

- **Model.** FRBR: work, version, format. A `version_id` has six
  underscore-joined segments, and a `work_id` is the first four:
  - date: four digits, may be prefixed `~` when ephemeral
  - number: digits, with an optional dedup letter, and an optional hyphen
    and letter (`96-B`)
  - version date: `YYYY-MM-DD`, may be prefixed `~`, may carry
    deduplication letters such as `A`, `B`, `AB`, `BA` (`2023-12-31B`)

  Ids with `~` "may change in the future". The docs define no order for
  dedup suffixes.
- **Paths:**
  - `GET /v0/works/` (search): `page`, and `per_page` (default 20, maximum
    100). Filters include `legislation_status` (`in_force`,
    `not_in_force`, `no_value`) and `act_status` (`in_force`,
    `not_in_force`, `repealed`), plus `sort_by`. Each result has a
    `latest_matching_version` with `is_latest_version`.
  - `GET /v0/works/{work_id}/versions/`: the only documented parameter is
    `sort` (`asc` or `desc`, default `desc`). The response requires
    `results`, `total` and `page`, and has `per_page`. Items include
    `version_id`, `work_id`, `title`, `legislation_status`, `act_status`
    and `formats` (each with `type` and `url`). There is no `is_latest`
    flag.
  - `GET /v0/versions/{version_id}/`: requires `version_id`, `work_id`,
    `title`, `legislation_status`, `legislation_type`,
    `administering_agencies` and `formats`. Documented responses are 200,
    401, 404 and 429.
  - `/api/rss/search/` and `/api/rss/works/{work_id}/versions/` return XML
    feeds.
- **Key.** Either the `X-Api-Key` header or the `api_key` query parameter.
  The client uses the header only, and refuses `api_key` in a query
  (tools/nzlaw/fetch.py:305-313).
- **Rate limits:**
  - 10,000 requests per key per day, reset at midnight NZ time; HTTP 429
    after that.
  - `X-RateLimit-Limit`, `X-RateLimit-Remaining` and `X-RateLimit-Reset`
    response headers (`Reset` is a Unix timestamp).
  - A burst limit of 2,000 requests per IP address in any five-minute
    period; HTTP 403 after that.
  - The 429 responses list a `Retry-After` header.

  The client's constants match (tools/nzlaw/fetch.py:41-43).
- **Formats.** The docs' example XML URL is on the website host:
  `https://www.legislation.govt.nz/act/public/1990/109/en/2022-08-30.xml/`.
  For PCO-drafted legislation, `html`, `pdf` and `xml` formats are
  available.

**Not reachable, so UNVERIFIED:**

- The legislation.govt.nz "learn more" pages answered HTTP 202 with an empty
  body to `curl`, and HTTP 403 to the fetch tool. Those pages are:
  - XML data and DTD guide
  - API terms of use
  - developer API

  I did not try to get past either response. So these are unverified:
  - the LENZ DTD guide and its element and attribute vocabulary (`intref`,
    `extref`, `document`, `deletion-status` values, `quote`, `in.amend`,
    `terminated`, `stage`, parallel Māori text)
  - the terms of use
  - whether a key lets an automated client fetch the www XML URLs
- The element names this parser uses come from the plan's secondary notes
  on the guide (LENZ 16, September 2015), as the parser's docstring says
  (tools/nzlaw/parse_xml.py:1-6).

**Implications already filed:** N37, N38, N39, N40, N42 and N18.

## 8. Answers to the DESIGN.md open questions

1. **Implicit subsection (1) (DESIGN.md:53-56).**
   - Not inventing `(1)` is right for id-based resolution. The gap is that
     an unlabelled `subprov` is neither indexed nor a stack site
     (tools/nzlaw/parse_xml.py:377). An `intref` to its id therefore
     dangles (N09, r02).
   - Index every id-bearing element.
   - `(1)` matters only for label paths: duplicate checks, and a future
     plain-text citation finder. Such a finder should try both `3(a)` and
     `3(1)(a)`.
   - Whether PCO points such citations at the `prov` id or the `subprov`
     id is UNVERIFIED.
2. **`deletion-status` (DESIGN.md:58-63).** The DTD value table is
   UNVERIFIED. Recommendation:
   - Use an explicit map: `repealed` and `revoked` mean repealed; `expired`
     and `spent` get their own status; `not-in-force` is not in force.
   - Treat anything else as "unknown", reported rather than guessed (N16).
   - Not-in-force targets should stay non-faults but be counted (N32).
3. **Legitimate references to repealed provisions (DESIGN.md:65-68).**
   Classify by site and report each class separately (N15):
   - a site inside a schedule or Part whose heading reads "Transitional,
     savings, and related provisions" (Schedule 1AA in the repro). The
     heading convention is UNVERIFIED as markup.
   - a site that is itself repealed or not in force (N14)
   - text cues such as "as in force immediately before"

   This follows Canada's split of tombstone references
   (ca:CORRECTIONS.md:183).
4. **`extref` `document` (DESIGN.md:70-73).** UNVERIFIED.
   - Build a global index of every id-bearing element.
   - Resolve `href` alone first, and use `document` as a cross-check.
   - Map work and version ids from the API metadata.
   - Have the census fail loudly if the attributes differ from what the
     code expects (N12, N11, N23).
5. **Corpus index in every shard (DESIGN.md:75-79).** Measured in N27.
   - With chunked lists and the options, 2,000 provisions check, but at
     about 8 to 9 GB.
   - Two-level positions cut that to under 2 GB, and reach 20,000
     provisions at about 10.8 GB.
   - Proposal: per-instrument corpus slices, two-level positions, chunked
     lists, per-chunk theorems, and one shard per check (N27, N28).
6. **Latest version (DESIGN.md:81-84).** From the spec:
   - The versions endpoint sorts `desc` by default and has no `is_latest`
     flag. The works search has `latest_matching_version.is_latest_version`.
   - Version ids can carry `~` and dedup suffixes.

   Recommendation:
   - request `sort=desc` explicitly, and check `total`
   - reject future dates
   - order suffixes deterministically
   - cross-check with the works search
   - do not cache listings
   - record the choice in a manifest (N37 to N39, N46)
7. **Reprints inside `schedule.provisions` (DESIGN.md:86-89).** The markup
   is UNVERIFIED. Proposal:
   - detect reprints by headings and by references whose ids resolve in
     another instrument (global index)
   - report per-schedule reference counts, so a reprint stands out
   - treat this as the top FP risk, as in Canada (N22)
8. **Definitions (DESIGN.md:91-92).**
   - Terms are collected only inside host `def-para`
     (tools/nzlaw/parse_xml.py:346-350).
   - Terms defined in running text would be missed (N48), and NFD and NFC
     forms differ (N04).
   - Canada's definition faults fell from 10,441 to 5,631 once these were
     handled (ca:CORRECTIONS.md:101-109).
   - Keep definitions out of headlines until a census.
9. **Schedule numbering (DESIGN.md:94-96).**
   - Confirmed for unlabelled schedules (N20).
   - Parts inside schedules (N19) and forms (N21) are risks.
   - Proposal: context from the id when there is no label; a scope step
     for schedule Parts and for forms.
10. **Amendment chains and te reo (DESIGN.md:98-102).**
    - History notes keep only the first `(YYYY No N)` (N06).
    - The te reo trigger fires on inline words (N26). Trigger on
      block-level `mi-NZ` text, and compare structure only.
11. **XML bytes from the website (DESIGN.md:104-108).**
    - The API docs place the XML format URLs on `www.legislation.govt.nz`.
    - From here, the website's documentation pages answered 202 to `curl`
      and 403 to the fetch tool.
    - Whether a key helps is UNVERIFIED: no key, not tried.
    - The client is right to send no key to `www`, to stop on 202, and
      not to change its user agent (tools/nzlaw/fetch.py:254-263,
      tools/nzlaw/fetch.py:276-277).

## 9. Prioritised fix plan

**Phase 0. Before quoting any number from real data.**

1. **Census and coverage** (N01, N03, N12, N16, N17, N24, N32).
   - Count every element, attribute and value in the first real files.
   - Write `counts.json` with the denominators.
   - Refuse to report when unknown reference-like markup appears.
   - Expected effect: no vacuous green and no attribute-driven flood.
2. **Target index of every id-bearing element, by kind** (N09, N11, Q1).
   - Expected effect: removes the "Part, schedule, definition, this Act"
     FP class and the whole-Act FP class.
3. **Site context on every reference** (N02, N14, N15): site kind, site
   status and block, with separate lists.
   - Expected effect: dropped references become visible (FN), and
     repealed, prospective and transitional sites stop being charged as
     host faults (FP).
4. **Independent evidence** (N30).
   - Fault injection on real files.
   - A hand-checked golden sample, read independently of the generator.
5. **Scaled Lean encoding** (N27, N28, N29).
   - Chunks, options, two-level positions, per-chunk theorems,
     per-instrument slices, one shard per check.
   - Measure on the largest pilot Act first.

**Phase 1. Before the pilot report.**

6. **Cross-instrument re-attribution** through the global id index (N23,
   N22, N12). Report re-attributed references in their own file.
7. **Schedules** (N19, N20, N21): context for unlabelled schedules, Part
   scope, forms.
8. **Fetch** (N37, N38, N39, N40, N41, N42, N43, N18, N46):
   - listings not cached; `sort=desc`; a `total` check
   - no future versions; suffix order
   - 403 and 429 handling; `URLError`
   - API status cross-check
   - two requests per work
   - a manifest
9. **CI** (N31): an axioms check over every generated theorem.
10. **Lean list names** (N33).

**Phase 2. Clean-up.**

11. NFC (N04), label keys (N05), history notes (N06), the te reo trigger
    (N26), definitions (N48), the output directory swap (N45), cache
    metadata (N44), and the licence and terms (N47).

## 10. Fixes made on this branch

Each fix has its own commit and regression test. The tests fail on the base
commit and pass here (section 11).

| Commit | Finding | Regression test |
|---|---|---|
| `94a6e84` | N10 out-of-corpus references are unverified, not dangling | `test_reference_outside_the_corpus_is_unverified_not_dangling` |
| `80b0683` | N25 duplicate labels scoped by definition | `test_paragraphs_of_different_definitions_are_not_duplicates` |
| `c6c422a` | N13 an empty target never resolves | `test_empty_target_never_resolves_to_an_id_less_element` |
| `0456366` | N08 id collisions refused | `test_colliding_ids_are_refused_not_overwritten` |
| `ed27b06` | N07 explicit fixture marker; API data is PCO data | `test_a_title_word_does_not_make_real_legislation_synthetic`, `test_api_document_is_pco_even_if_its_title_says_synthetic` |
| `82b0a21` | N34 mixed-corpus notice | `test_mixed_corpus_report_names_its_synthetic_instruments` |
| `9338567` | N35 key only over https to the API host and port | `test_key_is_sent_only_over_https_to_the_api_host_and_port` |
| `2972d0a` | N36 key redacted from error messages | `test_error_messages_never_contain_the_key` |
| `e7236a6` | N49 `source_path` independent of the working directory | `test_source_path_does_not_depend_on_the_working_directory` |

`d38e8d5` adds the scripts in `docs/review/`. They are review evidence, not
pipeline code. They use the standard library only and add no Lean sources.

The generated Lean (`Gen/`, `NzLaw/Corpus.lean`, `NzLaw/Checked.lean`) is
byte-identical to the base commit. `results/fixtures/report.json` gained
the `external_unverified_refs` and `synthetic_instruments` keys.
`report.md` gained the unverified section. The golden file moved one row to
`external_unverified_refs` and gained a `scope` value.

## 11. Verification

All output below is real output from this machine, on this branch.

**Python tests** (`python3 -m unittest discover -s tests -v`):

```
test_api_document_is_pco_even_if_its_title_says_synthetic (test_fetch.FetchTests...) ... ok
test_api_ingest_parses_xml_from_the_injected_client (test_fetch.FetchTests...) ... ok
test_cache_hit_does_not_call_transport_or_spend_budget (test_fetch.FetchTests...) ... ok
test_choose_latest_uses_the_greatest_iso_date (test_fetch.FetchTests...) ... ok
test_daily_budget_resets_at_nz_midnight_and_window_can_refuse (test_fetch.FetchTests...) ... ok
test_error_messages_never_contain_the_key (test_fetch.FetchTests...) ... ok
test_key_is_not_sent_to_another_host_and_202_is_not_retried (test_fetch.FetchTests...) ... ok
test_key_is_sent_only_over_https_to_the_api_host_and_port (test_fetch.FetchTests...) ... ok
test_limits_match_the_api_rules (test_fetch.FetchTests...) ... ok
test_missing_key_does_not_build_a_client (test_fetch.FetchTests...) ... ok
test_redirect_drops_the_key_when_the_host_changes (test_fetch.FetchTests...) ... ok
test_a_title_word_does_not_make_real_legislation_synthetic (test_parse.ParseTests...) ... ok
test_empty_subprov_label_does_not_add_a_path_step (test_parse.ParseTests...) ... ok
test_empty_target_never_resolves_to_an_id_less_element (test_parse.ParseTests...) ... ok
test_mixed_corpus_report_names_its_synthetic_instruments (test_parse.ParseTests...) ... ok
test_paragraphs_of_different_definitions_are_not_duplicates (test_parse.ParseTests...) ... ok
test_quote_attribute_and_in_amend_are_not_host_refs (test_parse.ParseTests...) ... ok
test_reference_outside_the_corpus_is_unverified_not_dangling (test_parse.ParseTests...) ... ok
test_revoked_target_is_repealed_and_not_in_force_is_not (test_parse.ParseTests...) ... ok
test_terminated_instrument_is_repealed (test_parse.ParseTests...) ... ok
test_unknown_deletion_status_counts_as_repealed (test_parse.ParseTests...) ... ok
test_colliding_ids_are_refused_not_overwritten (test_pipeline.PipelineTests...) ... ok
test_generator_matches_committed_files_and_has_no_forbidden_tactics (test_pipeline.PipelineTests...) ... ok
test_golden_faults_and_excluded_blocks (test_pipeline.PipelineTests...) ... ok
test_hand_counted_shape (test_pipeline.PipelineTests...) ... ok
test_ingest_is_deterministic_and_marks_the_fixtures_synthetic (test_pipeline.PipelineTests...) ... ok
test_shard_budget_splits_whole_instruments (test_pipeline.PipelineTests...) ... ok
test_source_path_does_not_depend_on_the_working_directory (test_pipeline.PipelineTests...) ... ok

----------------------------------------------------------------------
Ran 28 tests in 0.020s

OK
```

(Test ids are shortened with `...`. The base commit had 18 tests.)

**The new regression tests fail on the base commit.** I copied this branch's
`tests/test_parse.py` and `tests/test_fetch.py` into a temporary worktree at
`72d3321` and ran the suite there:

```
ERROR: test_mixed_corpus_report_names_its_synthetic_instruments (test_parse.ParseTests...)
FAIL: test_api_document_is_pco_even_if_its_title_says_synthetic (test_fetch.FetchTests...)
FAIL: test_error_messages_never_contain_the_key (test_fetch.FetchTests...)
FAIL: test_key_is_sent_only_over_https_to_the_api_host_and_port (test_fetch.FetchTests...)
FAIL: test_a_title_word_does_not_make_real_legislation_synthetic (test_parse.ParseTests...)
FAIL: test_empty_target_never_resolves_to_an_id_less_element (test_parse.ParseTests...)
FAIL: test_paragraphs_of_different_definitions_are_not_duplicates (test_parse.ParseTests...)
FAIL: test_reference_outside_the_corpus_is_unverified_not_dangling (test_parse.ParseTests...)
Ran 26 tests in 0.019s
FAILED (failures=7, errors=1)
```

Every pre-existing test passed there. Two tests from this branch were not
run there:

- `test_colliding_ids_are_refused_not_overwritten` needs `IngestError` and
  `GenerateError`, which the base does not have. The base behaviour is
  shown under N08.
- `test_source_path_does_not_depend_on_the_working_directory`: the
  behaviour before the fix is shown under N49.

**Lean build from clean** (`lake clean && lake build`):

```
✔ [2/10] Built NzLaw.Basic (372ms)
✔ [3/10] Built NzLaw.Corpus (171ms)
✔ [4/10] Built Gen.DlmSynHost (181ms)
✔ [5/10] Built Gen.DlmSynOther (168ms)
✔ [6/10] Built Gen.DlmSynRepealed (168ms)
✔ [7/10] Built Gen.Shard0 (205ms)
✔ [8/10] Built NzLaw.Checked (118ms)
✔ [9/10] Built NzLaw (117ms)
Build completed successfully (10 jobs).
lake build exit: 0
```

**Shard and sample re-check:**

```
$ lake env lean Gen/Shard0.lean      -> exit 0, no output
$ lake env lean NzLaw/Basic.lean     -> exit 0, no output
```

**CI forbidden-tactic grep, run locally:**

```
CI grep: no sorry or native_decide in NzLaw.lean NzLaw Gen
```

**Generated Lean unchanged since the base:**
`git diff --stat 72d3321 -- Gen NzLaw NzLaw.lean` prints nothing.

**Repro scripts:** `python3 docs/review/repro_parse.py` and
`python3 docs/review/repro_fetch.py` both exit 0 on this branch. Their
outputs are quoted in section 5.

**Network and secrets:**

- The only network reads were public documentation pages: the API docs page
  and its embedded spec, and the legislation.govt.nz pages that refused
  (section 7).
- No key was used, and no authenticated call was made.
- Nobody was contacted.
- No secret, key or token is in this repository. The fetch scripts use the
  dummy string `dummy-key-for-tests`.

## 12. Not done, and not verifiable here

- **No real PCO XML.** Every effect estimate assumes markup that is
  UNVERIFIED. Specifically:
  - the element and attribute vocabulary
  - what `extref` `document` holds
  - the `deletion-status`, `quote` and `terminated` values
  - how whole-Act citations, schedule Parts, forms, reprints and
    parallel Māori text are marked up
- **Not reachable:** the PCO DTD guide and the API terms of use (section 7).
- **Untested:** whether a key lets an automated client fetch the www XML
  URLs.
- **Unmeasured:** splitting theorems per reference chunk, and per-instrument
  corpus slices (N27, N28). The 20,000-provision run used one theorem per
  list.
- **Proposals only:** all design-level changes (N09, N11, N14, N23, N27,
  N28, N32, N33 and the rest). They are not implemented on this branch.
- The scale timings come from one macOS machine. Memory is the peak RSS of
  the `lake env lean` child process.
