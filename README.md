# lean-nz-law

Structural checks of New Zealand legislation, in Lean 4.

**Structural checks of published text. Not legal advice. Not an official version.**

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.

The corpus is published by the Parliamentary Counsel Office (PCO) on legislation.govt.nz and is not committed here: the only legislation XML in this repository is a few short excerpts used as test fixtures (`tests/golden/pco/`, `fixtures/astra/parity/`), and the results quote only titles and short excerpts, such as history notes. Where the copyright statement comes from: section 27 of the Copyright Act 1994, and the PCO's API terms of use (clauses 10 and 11) and copyright page (www.legislation.govt.nz/copyright), as the project's pilot notes record them; this repository fetched neither page. Section 27 does not cover works incorporated by reference.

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
| `docs/PILOT-claude.md`, `docs/review/` | Claude's runs on the pilot and the corpus, and the scripts behind them |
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
