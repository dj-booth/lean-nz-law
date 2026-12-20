# lean-nz-law

Structural checks of New Zealand legislation, in Lean 4.

**Structural checks of published text. Not legal advice. Not an official version.**

**The explorer: <https://dj-booth.github.io/lean-nz-law/>.** Every finding, a guide to reading them, a link from each row to its provision on legislation.govt.nz, and CSV and JSON Lines downloads. The same site builds from this repository with `python3 tools/build_site.py`; open `site/index.html`.

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.

This project reads the Parliamentary Counsel Office's published XML of New Zealand's in-force public Acts and PCO-drafted secondary legislation, and checks the cross-references, history notes and provision labels in it for structural consistency. It is for lawyers, parliamentary drafters and legislators who want to see where the published text and its markup do not line up, and for anyone who wants to check how that was found. A finding is a fact about the published text and its markup. Many findings are deliberate drafting, and none is a statement of what the law means or how it applies.

## About this project

### What this is

This project treats New Zealand's whole in-force statute book, 8,890 public Acts and PCO-drafted secondary legislation instruments from legislation.govt.nz, like a software codebase. It compiles 400,586 cross-references into Lean 4, so that a formal proof checker, together with deterministic XML checks and te reo Māori parity checks, can find broken links, citations of repealed or expired provisions, copy-paste slips in the markup, wrong Act numbers in history notes, and structural mismatches between the Māori and English texts of bilingual legislation. These are structural checks of published text, not legal advice, and not an official version.

### What we found so far

Each example below is a row that two readers read by hand in the published XML and judged a true structural finding ([docs/FINDINGS-SAMPLE.md](docs/FINDINGS-SAMPLE.md)). Each link opens the provision on legislation.govt.nz.

- **Copy-paste links to the wrong Act or Order.** In the [*Infrastructure Funding and Financing (Te Awa Lakes Project Levy) Order 2026*, clause 4](https://www.legislation.govt.nz/secondary-legislation/pco-drafted/2026/52/en/latest/#LMS1572989), "Schedule 1" links to Schedule 1 of the *Infrastructure Funding and Financing (Wellington Sludge Minimisation Facility Levy) Order 2023*. In the [*Ngati Toa Rangatira Claims Settlement Act 2014*, section 152(5)](https://www.legislation.govt.nz/act/public/2014/17/en/latest/#DLM5954058), "section 94" links to section 94 of the *Reserves Act 1977* (*Offences on reserves*), not to this Act's own section 94.
- **A 2025 amendment pointing to a section repealed in 2018.** [*Crown Minerals Act 1991*, section 89(3)(c)](https://www.legislation.govt.nz/act/public/1991/70/en/latest/#DLM246770), inserted in 2025, links to the old section 88 (*Recorded documents*), repealed in 2018, instead of the live section 88 (*Notification of expiry of permit*).
- **Live laws citing recently repealed sections.** [*Land Transport Act 1998*, section 175A(1)](https://www.legislation.govt.nz/act/public/1998/110/en/latest/#LMS649421) requires a review of the targets set out in section 175, which was repealed on 1 January 2026. The [*Severe Weather Emergency Recovery (Waka Kotahi New Zealand Transport Agency) Order 2023*, clause 4(1)](https://www.legislation.govt.nz/secondary-legislation/pco-drafted/2023/279/en/latest/#LMS896238) defines "culturally significant land" by reference to section 331B(7) of the Resource Management Act 1991, which was repealed on 1 April 2024.
- **Self-linking amendment instructions.** In the [*Education (School Attendance) Amendment Regulations 2025*, regulation 6](https://www.legislation.govt.nz/secondary-legislation/pco-drafted/2025/303/en/latest/#LMS1554099), the instruction "After regulation 5, insert:" links to regulation 5 of the amending regulations themselves, not to the principal regulations.
- **Defined-term links in the *Income Tax Act 2007*.** All 63 defined-term link faults in the statute book are in the *Income Tax Act 2007*, where live "Defined in this Act" lists still link to definitions marked as repealed in YA 1 ([for example, MZ 3](https://www.legislation.govt.nz/act/public/2007/97/en/latest/#DLM2582849)).
- **Wrong Act numbers in history notes.** A history note on the [*Child Support Act 1991*, section 165](https://www.legislation.govt.nz/act/public/1991/142/en/latest/#DLM256577) cites the *Income Tax Act 2007* as "(2007 No 35)" instead of "(2007 No 97)". A note on the [*Taxation Review Authorities Act 1994*, section 13](https://www.legislation.govt.nz/act/public/1994/165/en/latest/#DLM347477) cites the *Charities Amendment Act 2023* as "(2024 No 34)"; it is 2023 No 34.
- **Te reo Māori structural parity: 58 findings in 24 instruments.** For example, the English text of [*Te Aupouri Claims Settlement Act 2015*, section 7](https://www.legislation.govt.nz/act/public/2015/77/en/latest/#DLM6576313) opens with an unlabelled sentence that has no counterpart in the Māori text.

### What you can do with it

- **Lawyers and researchers:** search any Act in the [explorer](https://dj-booth.github.io/lean-nz-law/explorer.html), filter by category, and follow each row to legislation.govt.nz, to check a reference before relying on it.
- **PCO drafters and parliamentary clerks:** download the [CSV and JSON Lines exports](https://dj-booth.github.io/lean-nz-law/data.html) and use them as a punch-list for copy-paste links in the XML, wrong Act numbers in history notes and defined-term links.
- **MPs, select committees and policy teams:** look for consequential changes that were missed after a major repeal, and see where the Māori and English texts of bilingual legislation are structured differently.
- **Developers and legal-tech builders:** fork the repository, run the Lean 4 proofs and the checks again on later snapshots of the PCO XML, or build on the structured extract ([docs/EXTRACT-FORMAT.md](docs/EXTRACT-FORMAT.md)).

## Scope

- **The corpus:** 8,890 instruments, the in-force public Acts (2,992) and PCO-drafted secondary legislation (5,898) published on legislation.govt.nz, as downloaded on 14 December 2026 (one planned file, a short regulation, did not download). The parser read all 8,890 files and refused none.
- **What was read:** 1,471,522 element ids indexed across the 8,890 files, 414,195 cross-references in the instruments' own text, and 166,699 history notes on their provisions.
- **What is outside it:** works not in force, instruments drafted by agencies rather than the PCO, text that is not an instrument's own operative text (counted apart), and the Arbortext link-manager links that no check reads yet (`docs/ARBOR-LINKS.md`).

## Headline numbers

These are the explorer's numbers. The site's build checks each of them against `results/corpus/`, and `tests/test_build_site.py` checks that this file states them.

| | |
|---|---|
| Instruments | 8,890: 2,992 Acts and 5,898 pieces of secondary legislation |
| Element ids indexed | 1,471,522 |
| Lean 4.23 modules | 17,796, built with 0 failures |
| Claims checked by the Lean kernel | 400,586: 208,621 `IntRef` (internal references) and 191,965 `ExtRef` (external references and Act citations whose target the corpus holds) |
| `sorry`, `admit` or `native_decide` used as a tactic | none, in the corpus modules or the repository |
| Findings | 16,690, in ten categories |
| External references the corpus cannot check (not findings) | 13,608 |
| Non-operative text, counted apart | 2,726 provisions in 50 instruments, and 447 references |

| Category | Rows | Evidence |
|---|---:|---|
| Dangling references | 342 | proved 341, mechanical 1 |
| References to repealed provisions | 8,582 | proved |
| References to expired provisions | 109 | proved |
| Reference type mismatches | 294 | mechanical |
| Duplicate labels | 1,052 (141 with two or more live copies) | mechanical |
| Amendment-chain findings | 1,510 | mechanical |
| Amendment-link faults | 62 | mechanical |
| Defined-term link faults | 63 | mechanical |
| Te reo Māori parity findings | 58 | mechanical |
| References below section level | 4,618 | mechanical |

Many rows are deliberate drafting: an amending provision names what it repealed, a transitional provision keeps an old reference, a label is reused after a repeal. The explorer's guide (`guide.html`) says, category by category, what is checked and how to tell a row worth a look from deliberate drafting.

## Two kinds of evidence

- **Proved (Lean).** Each instrument becomes Lean 4.23 modules: its reference targets as data, and a check module whose theorems state the status of every internal reference, of every external reference or Act citation whose target the corpus holds, and the instrument's lists of dangling references and of references to repealed or expired provisions. The Lean kernel recomputes every status from the data when the module is built. A proved row is an entry of one of those lists, and it names its theorem. 9,032 of the 16,690 findings are proved.
- **Mechanical.** The other checks are deterministic Python code over the same parsed text: type mismatches, duplicate labels, amendment chains, amendment links, defined-term links, te reo Māori parity and references below section level. They are tested and reproducible, and they are not Lean claims.

What the kernel does not prove is set out below, under "What the kernel proves and what it does not". Every row carries its label (`docs/EVIDENCE-LABELS.md`).

## How the findings were checked

- **Two parsers.** This project's parser and Astra's independent extractor were written independently. Over all 8,890 files their extracts (ids, provisions, references, history notes and language records: 3,998,342 rows) agree with 0 differences, and a positive control of 29 isolated changes was caught every time.
- **The Lean build, audited.** Astra's audit of the build records found 17,796 of 17,796 module records with a build that exited 0, every proof key matching its recomputed value, and no use of `sorry`, `admit` or `native_decide` as a tactic. The kernel rejected 22 of 22 forged claims written into generated modules and accepted 6 of 6 controls.
- **The counts, recounted.** The report's counts were recounted from the canonical extract alone, with no XML read, and equal the report's byte for byte (`docs/EXTRACT-FORMAT.md`).
- **Read by hand.** Two seeded, stratified samples of 50 report rows were read in the XML (`docs/FINDINGS-SAMPLE.md`). The first found 3 false positives, whose causes were fixed, so those rows left the report; the second, drawn after the fixes, found none. After the fixes, 97 of 97 sampled rows are true or deliberate findings. A second reader made the same choice between a finding and a false positive for 100 of 100 rows, and gave the same verdict for 99 of 100 (`docs/astra/SECOND-READER.md`). With a few rows of each category in a sample, a category's own rate is not measured.

## Disclaimer and attribution

These are structural checks of published text, made by deterministic code and the Lean kernel. They are not legal advice, and this project is not an official version of New Zealand legislation: read the instruments themselves on legislation.govt.nz, where the PCO publishes them. The source XML is published by the Parliamentary Counsel Office.

The corpus is not committed here: the only legislation XML in this repository is a few short excerpts used as test fixtures (`tests/golden/pco/`, `fixtures/astra/parity/`), and the results quote only titles and short excerpts, such as history notes. Where the copyright statement comes from: section 27 of the Copyright Act 1994, and the PCO's API terms of use (clauses 10 and 11) and copyright page (www.legislation.govt.nz/copyright), as the project's pilot notes record them; this repository fetched neither page. Section 27 does not cover works incorporated by reference.

## Documents

| Document | What it holds |
|---|---|
| [docs/FINDINGS-SAMPLE.md](docs/FINDINGS-SAMPLE.md) | The two hand-checked samples of 50 rows, row by row, and the fixes the first one led to |
| [docs/ARBOR-LINKS.md](docs/ARBOR-LINKS.md) | The 40,745 Arbortext links no check reads: where they point, and what checking them would take |
| [docs/CORPUS-RUNNER.md](docs/CORPUS-RUNNER.md) | The incremental corpus runner, its measurements on the pilot and the corpus, and a budget |
| [docs/EXTRACT-FORMAT.md](docs/EXTRACT-FORMAT.md) | The canonical extract of the corpus, and the recount from it alone |
| [docs/astra/](docs/astra/) | Astra's independent reports: the cross-check of the corpus run ([B12-CROSSCHECK.md](docs/astra/B12-CROSSCHECK.md)), the second reading ([SECOND-READER.md](docs/astra/SECOND-READER.md)), the check of the extract and the site ([EXTRACT-V3-AND-SITE-CHECK.md](docs/astra/EXTRACT-V3-AND-SITE-CHECK.md)) and others |
| [docs/EVIDENCE-LABELS.md](docs/EVIDENCE-LABELS.md) | What proved and mechanical mean, list by list |
| [docs/INACTIVE-REFS.md](docs/INACTIVE-REFS.md) | The citations of repealed, expired and revoked targets, sorted by the words around them, with hand-checked samples |
| [docs/CHAIN-MUTATIONS.md](docs/CHAIN-MUTATIONS.md) | The amendment-chain checks run on deliberately changed copies of real files |
| [docs/EXPLORER.md](docs/EXPLORER.md) | How the explorer is built and tested, and how it would be published |
| [docs/DESIGN.md](docs/DESIGN.md) | The design rules and the open questions |
| [docs/PR-DESCRIPTION.md](docs/PR-DESCRIPTION.md) | The state of the work, its checks and its open items |

The development journals (`docs/PILOT-claude.md`, `docs/BACKLOG-claude.md`, `docs/review/`, and Astra's `REVIEW-CLAUDE-*` notes) are internal working notes, kept for the record; the documents above are the ones to read.

## Check it yourself

Python 3.11 or newer, standard library only, and the Lean toolchain named in `lean-toolchain` (`leanprover/lean4:v4.23.0`). No step needs an account or a key, and none makes a request to legislation.govt.nz.

```sh
lake build                              # the Lean library and its synthetic check modules, checked by the kernel
python3 -m unittest discover -s tests   # every test of the parser, the checks, the report and the site
python3 tools/build_site.py             # the explorer, from the committed results, into site/
```

The corpus itself is not in the repository. To run the checks on it, download the PCO's XML and manifest and follow `docs/CORPUS-RUNNER.md`; the commands are under "Run", below.

## About the code

The pipeline follows [lean-canadian-law](https://github.com/richardsondx/lean-canadian-law) (MIT). Each instrument is a list of provisions plus reference lists. Each reference carries a position hint for looking up its target. Fault lists are proved with `decide`. The kernel uses core Lean only. There is no Mathlib.

The Lean examples in this repository use **synthetic** text. Separate offline Python tests can use excerpts and locally supplied Acts. The fault lists in `results/fixtures/` are the hand-checked faults of those fixtures. They are not findings about New Zealand law.

## Layout

| Path | Role |
| --- | --- |
| `NzLaw/Basic.lean` | Types and the lookup the kernel runs |
| `NzLaw/Checked.lean` | Imports every generated check module |
| `Gen/Data/`, `Gen/Check/` | Per instrument: its target rows; its references and theorems |
| `tools/ingest.py` | PCO XML to normalized JSON |
| `tools/generate.py` | JSON to Lean |
| `tools/report.py` | Defect report (JSON and Markdown) and its per-instrument denominators (`counts.json`) |
| `tools/corpus_index.py` | Full-corpus id index, so unverified references can be told apart |
| `tools/corpus_run.py` | The incremental corpus runner: ingest, id index, Lean modules and their proofs, one file and one `lean` process at a time, redoing only what changed (`docs/CORPUS-RUNNER.md`) |
| `tools/extract.py`, `tools/extract_check.py` | The canonical extract of the corpus and its validator (`docs/EXTRACT-FORMAT.md`) |
| `fixtures/synthetic/` | Synthetic XML in the shape of the PCO LENZ DTD |
| `docs/DESIGN.md` | Rules and open questions |
| `tools/build_site.py`, `tools/site_assets/` | The static explorer and its data (`docs/EXPLORER.md`) |
| `docs/PILOT-claude.md`, `docs/review/` | Development journals of the pilot and corpus runs (internal working notes), and the scripts behind them |
| `tools/nzlaw/fetch.py` | Astra's optional API client (below) |
| `tools/verify/`, `tools/mutation/`, `tools/parity.py`, `tools/amend.py` | Astra's independent XML reader, extract, comparisons and checks; the mutation runs; parallel-structure and amendment scans |
| `docs/astra/`, `results/astra/`, `fixtures/astra/` | Astra's reports, results and fixtures |

A provision's identity is its context (`body` or `sch1`), its label path (`5A`, `12/1/a/ii`), and its PCO id. Labels are alphanumeric. A reference's resolved status is `live`, `repealed`, `absent`, `expired`, or `not-in-force`, so a dangling reference and a reference to a repealed provision are separate kernel-proved lists.

Text inside amending blocks, quotations, amendment schedules, history notes, examples, and footnotes is not counted as the host instrument's own references. Nor is non-operative matter (a convention's end matter, a signature block, a provision marked `skeleton="yes"`, struck-out words). Every count gives it as a class of its own (`docs/DESIGN.md`).

## Run

Python 3.11 or newer, standard library only. Lean is pinned in `lean-toolchain` (`leanprover/lean4:v4.23.0`).

```sh
python3 -m unittest discover -s tests -v
python3 tools/ingest.py fixtures/synthetic -o fixtures/synthetic/normalized
python3 tools/generate.py fixtures/synthetic/normalized -o .
python3 tools/report.py fixtures/synthetic/normalized -o results/fixtures
lake build
```

`lake build` builds the library and every check module committed under `Gen/` (the synthetic fixtures), including the `decide +kernel` proofs. It does not build the 25-Act pilot or the corpus, whose modules are generated outside the repository and kernel-checked by `tools/corpus_run.py` (or `docs/review/bench_pilot.py`). `sh tools/check-shard.sh Gen/Check/<Module>.lean` checks one instrument on its own, which is how a large corpus is checked one process at a time.

To tell apart external references into corpus instruments that are not loaded from references whose target id is nowhere in the corpus, build a corpus id index once and pass it to the report (and to the generator, so the Lean claims match the report):

```sh
python3 tools/corpus_index.py <corpus xml dir> --manifest <manifest.jsonl> -o <outside the repo>/corpus-ids.json.gz
python3 tools/report.py <normalized dir> -o <report dir> --corpus-index <outside the repo>/corpus-ids.json.gz
```

The report holds the instruments compressed and reads them one at a time (`tools/nzlaw/instruments.py`). Over the 8,890-file corpus it peaked at 2.37 GiB of memory on macOS when `results/corpus/report-memory.json` was recorded, at 2.50 GiB with the per-instrument denominators added, and at 2.52 GiB with the coverage warnings (backlog B8). `docs/review/report_memory.py` reruns the report and fails if the peak is more than 10% above the recorded figure.

Every count in the report's summary is printed with what it is out of, over all host sites and over live sites only (`summary.denominators`). `counts.json`, written beside the report, gives the denominators for each loaded instrument: its references by element (`intref`, `extref`, `leg-title`, `term`, `amending-provision` and the rest), host and non-host; its host references by the kind of site that holds them (a labelled provision, a table cell, a schedule's empowering provision, a heading, the title or preamble, and so on); its non-host references by the block that makes them non-host (history notes, compare notes, amendment schedules, quoted or amending text and the rest, with the elements and attributes that open each); what each checked reference came to (live, not-in-force, repealed or expired target, dangling, unverified; each history link by the amendment check's outcome); its provisions by status; and its rows on each list. These are mechanical counts, not Lean claims. `tools/verify/recount.py`, Astra's independent reader, reads its element counts against the raw XML.

Every row the report lists carries an evidence label ([docs/EVIDENCE-LABELS.md](docs/EVIDENCE-LABELS.md)):
- `proved`: the row is an entry of a fault list that a theorem of its instrument's generated check module states, such as `dlmSynHost_int_dangling`. The row names the theorem, and the kernel checks it when that module is built. This covers dangling references, references to repealed or expired provisions, and references to repealed instruments.
- `mechanical`: deterministic code, not a Lean claim.
- `reading-based`: depends on reading the words. It is used for hand-check verdicts only, never for report rows.

The Markdown report ends each row with its label, and its summary gives each list's rows by label. The report refuses to write a row without one.

The Markdown report opens with "How to read this report" and "Coverage warnings", before the lists. A list can be empty because its check found nothing, or because the check had nothing to read; the warnings count the second kind ([docs/REPORT-POLISH.md](docs/REPORT-POLISH.md)). They list:
- files the ingest refused, from the refusal list beside the normalized folder, or `--refusals`;
- instruments with no host cross-reference, and why: 2,099 of the 8,890 corpus instruments, 1,912 of them because their only host references are Arbortext links, which no check reads;
- host reference elements no check reads;
- reference kinds the report has no description for;
- host references without a result;
- deletion-status values outside the parser's table.

On the corpus, the last three are none.

How often a row is right was measured by hand. Two seeded, stratified samples of 50 corpus report rows were each read in the XML ([docs/FINDINGS-SAMPLE.md](docs/FINDINGS-SAMPLE.md)). The first sample found three false-positive patterns, now fixed. The second, drawn after the fixes, found none: 50 of 50, Wilson 95% interval 92.9–100%. With 3 to 6 rows per type in a sample, each type's interval is wide.

A corpus run is fail-closed. A file with markup the parser has not been checked against (an element or attribute name outside its vocabulary, an unseen value of an attribute it reads, a link on an element it does not read, link metadata it cannot classify) is refused, not guessed at. The run keeps going, writes every refused file with all its reasons (element and attribute names, nearest id) to a refusal list beside the output directory, and exits 2 if any file was refused. On the 8,890-file corpus it reads all 8,890 files and refuses none (`results/corpus/refusals.json`; the vocabulary decisions are in `docs/DESIGN.md`):

```sh
python3 tools/ingest.py <corpus xml dir> --recursive --classification pco -o <outside the repo>/normalized
```

`tools/corpus_run.py` runs the whole pipeline over a folder of XML: ingest, the id index, each instrument's Lean modules and their proofs, one `lean` process at a time under a memory guard. Each stage is keyed by the content hashes of its inputs and the hash of its code (the proofs by the module text, its imports and the Lean toolchain), so a second run redoes only what changed, and a run stopped by `--max-hours` or `--batch` goes on where it stopped. It exits 2 on every run while a file is refused. Its measurements on the pilot and the corpus, and a budget, are in [docs/CORPUS-RUNNER.md](docs/CORPUS-RUNNER.md):

```sh
python3 tools/corpus_run.py <corpus xml dir> <outside the repo>/corpus-run --manifest <manifest.jsonl> --lean --max-hours 2
python3 tools/report.py <outside the repo>/corpus-run/norm --corpus-index <outside the repo>/corpus-run/ids.json.gz -o <report dir>
```

The optional API client reads only `NZ_LEGISLATION_API_KEY` for authentication. It sends the `X-Api-Key` header over HTTPS on port 443 to `api.legislation.govt.nz` and `www.legislation.govt.nz` and refuses changes of host during redirects. It refreshes version listings, caches dated downloads, records XML provenance in the cache's `manifest.jsonl` and stops on HTTP 202, 403 or 429. The local budgets assume one process per cache. [Offline fetch tests](docs/astra/FETCH.md) describe the limits of this verification.

## What the kernel proves and what it does not

For each checked shard, Lean proves that the reference statuses and fault lists are internally consistent with the facts extracted by Python. If a position hint misses, Lean searches the supplied index. A claim that a nonempty target ID is absent therefore establishes that no matching row exists in that index. An empty ID is treated as missing. An external instrument missing from a partial corpus remains unverified in the human report.

The kernel does not prove that Python chose the right instrument, extracted every reference or interpreted the XML correctly. It cannot establish that the corpus is complete or that a citation is legally wrong. Duplicate labels, text classification and the independent XML checks are Python results. None of these checks gives legal advice.

## Report coverage

Real, and kernel-checked on the synthetic fixtures:

- ingest of PCO-shaped XML, including alphanumeric label paths, `intref` / `extref`, `deletion-status`, `xml:lang="mi-NZ"`, and history notes
- non-host blocks, so references inside them are not the host's
- dangling references, references to repealed provisions, and references to repealed instruments
- Act citations (`leg-title`), checked like external references: a citation of a loaded instrument is a Lean claim on that instrument's status, and a citation whose href is not an instrument's root id is a type mismatch
- duplicate label paths, keyed by language and numbering scope, one finding per duplicated number, in the report

Real, in the report only (not Lean claims):

- defined-term links (`term`): a link whose href is not a host definition of its own instrument, or whose definition is repealed or expired
- references below section level (`nzlaw.subdiv`): subsections and paragraphs have no ids, so the designation after the target's own label in a link's words ("section 14(2)(b) and (c)") is read and looked up in the target provision's labels; a finding is a designation the provision does not have, or whose subdivision is repealed or expired. Lists and ranges are counted apart, and a designation that leaves out a subsection the provision now has (`under (N)`) or names an implicit `(1)` is listed apart, not as a finding. The words never resolve the reference itself: the href does
- amendment links: each history note's `amending-provision` link, resolved by id and compared with the instrument the note names: its one instrument identifier ("(2019 No 4)"); with none, the one instrument whose root id its `leg-title` or `citation` links; with neither, the one manifest work whose title is the note's one `amending-leg` (the title route, counted apart and never as an identifier match). A fault is a link the note contradicts: the named instrument is loaded or in the corpus and lacks the id, or the id belongs to a different instrument. "(2005 No 171)" in a note of secondary legislation whose link is in SR 2005/171 is a format variant, counted apart, not a fault; "(1996 No 1 (P))" is the private Act, never the public Act 1996 No 1
- amendment chains (`nzlaw.chains`): note dates against the amending instrument's assent or signature and the version's as-at date, deleted provisions against the notes that record a deletion, and one provision's amendment dates in order

Te reo parity: for Astra's pairs of a Māori run and its English run (38 instruments, 115 pairs, `results/corpus/tereo-runs.json`), `tools/tereo_parity.py` compares the labels of the two runs, never the text, and writes a `labelsMatch` Lean claim (`NzLaw/TeReo.lean`) for each pair whose labels match. Like the pilot, those modules are generated and kernel-checked outside the repository (`docs/review/tereo_lean.py`).

An external reference or Act citation that no loaded instrument can check is not a dangling reference and not a Lean claim. The report lists it as unverified, with one of four reasons: the target id is in a corpus instrument that is not loaded (named, with what the element is there), the id is nowhere in the corpus (with the instrument named when a history note's structure names it, else "unresolved"), a web address, or an id that several instruments hold as a host target (a clash; no instrument is picked).

There is no plain-text citation finder, and citation words are never used to resolve a reference: every reference resolves by id. (A history note's one amending-leg title can name the instrument its link is compared with; that is its own counted category.) [The design notes](docs/DESIGN.md) list the assumptions and open questions, including the implicit subsection `(1)`, the `extref` document id, and how a full statute book should shard the corpus index.
