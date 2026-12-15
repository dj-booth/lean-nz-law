# lean-nz-law

Structural checks of New Zealand legislation, in Lean 4.

**Structural checks of published text. Not legal advice. Not an official version of New Zealand legislation.**

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. It may be reproduced without permission. The source of legislation for this project is [legislation.govt.nz](https://www.legislation.govt.nz/) (Parliamentary Counsel Office). This repository is not an official version, and it does not claim to be one.

The pipeline follows [lean-canadian-law](https://github.com/richardsondx/lean-canadian-law) (MIT). Each instrument is a list of provisions plus reference lists. Each reference carries the index of its target in the list it must resolve in. Fault lists are proved with `decide`. The kernel uses core Lean only. There is no Mathlib.

The checked text in this repository is **synthetic**. It is not an extract of the statute book. The fault lists in `results/fixtures/` are the hand-checked faults of those fixtures. They are not findings about New Zealand law.

## Layout

| Path | Role |
| --- | --- |
| `NzLaw/Basic.lean` | Types and the lookup the kernel runs |
| `NzLaw/Checked.lean` | Imports every generated check module |
| `Gen/Data/`, `Gen/Check/` | Per instrument: its target rows; its references and theorems |
| `tools/ingest.py` | PCO XML to normalized JSON |
| `tools/generate.py` | JSON to Lean |
| `tools/report.py` | Defect report (JSON and Markdown) |
| `tools/corpus_index.py` | Full-corpus id index, so unverified references can be told apart |
| `fixtures/synthetic/` | Synthetic XML in the shape of the PCO LENZ DTD |
| `docs/DESIGN.md` | Rules and open questions |

A provision's identity is its context (`body` or `sch1`), its label path (`5A`, `12/1/a/ii`), and its PCO id. Labels are alphanumeric. A reference's resolved status is `live`, `repealed`, `absent`, or `not-in-force`, so a dangling reference and a reference to a repealed provision are separate kernel-proved lists.

Text inside amending blocks, quotations, amendment schedules, history notes, examples, and footnotes is not counted as the host instrument's own references.

## Run

Python 3.11 or newer, standard library only. Lean is pinned in `lean-toolchain` (`leanprover/lean4:v4.23.0`).

```sh
python3 -m unittest discover -s tests -v
python3 tools/ingest.py fixtures/synthetic -o fixtures/synthetic/normalized
python3 tools/generate.py fixtures/synthetic/normalized -o .
python3 tools/report.py fixtures/synthetic/normalized -o results/fixtures
lake build
```

`lake build` builds the library and every check module committed under `Gen/` (the synthetic fixtures), including the `decide +kernel` proofs. It does not build the 25-Act pilot, whose modules are generated outside the repository and kernel-checked by `docs/review/bench_pilot.py`. `sh tools/check-shard.sh Gen/Check/<Module>.lean` checks one instrument on its own, which is how a large corpus is checked one process at a time.

To tell apart external references into corpus instruments that are not loaded from references whose target id is nowhere in the corpus, build a corpus id index once and pass it to the report (and to the generator, so the Lean claims match the report):

```sh
python3 tools/corpus_index.py <corpus xml dir> --manifest <manifest.jsonl> -o <outside the repo>/corpus-ids.json.gz
python3 tools/report.py <normalized dir> -o <report dir> --corpus-index <outside the repo>/corpus-ids.json.gz
```

A corpus run is fail-closed. A file with markup the parser has not been checked against (an element or attribute name outside its vocabulary, an unseen value of an attribute it reads, a link on an element it does not read, link metadata it cannot classify) is refused, not guessed at. The run keeps going, writes every refused file with all its reasons (element and attribute names, nearest id) to a refusal list beside the output directory, and exits 2 if any file was refused. On the 8,890-file corpus it reads all 8,890 files and refuses none (`results/corpus/refusals.json`; the vocabulary decisions are in `docs/DESIGN.md`):

```sh
python3 tools/ingest.py <corpus xml dir> --recursive --classification pco -o <outside the repo>/normalized
```

The official API needs a key this repository does not have:

```sh
export NZ_LEGISLATION_API_KEY=...   # not committed; obtained from PCO
python3 tools/ingest.py --source api --work-id act_public_1990_109 -o build/normalized
```

The client sends the key only as the `X-Api-Key` header, and only to `api.legislation.govt.nz`. It caches responses, and it stops at the documented limits: 10,000 requests per key per day (midnight New Zealand time) and 2,000 per IP per 5 minutes. If a format URL answers HTTP 202, the client stops. It does not try to get past that response.

## What is real, and what is a stub

Real, and kernel-checked on the synthetic fixtures:

- ingest of PCO-shaped XML, including alphanumeric label paths, `intref` / `extref`, `deletion-status`, `xml:lang="mi-NZ"`, and history notes
- non-host blocks, so references inside them are not the host's
- dangling references, references to repealed provisions, and references to repealed instruments
- Act citations (`leg-title`), checked like external references: a citation of a loaded instrument is a Lean claim on that instrument's status, and a citation whose href is not an instrument's root id is a type mismatch
- duplicate label paths, keyed by language and numbering scope, one finding per duplicated number, in the report

Real, in the report only (not Lean claims):

- defined-term links (`term`): a link whose href is not a host definition of its own instrument, or whose definition is repealed or expired
- amendment links: each history note's `amending-provision` link, resolved by id and compared with the one instrument identifier the note carries ("(2019 No 4)"). A fault is a link the note contradicts: the named instrument is loaded or in the corpus and lacks the id, or the id belongs to a different instrument. "(2005 No 171)" in a note of secondary legislation whose link is in SR 2005/171 is a format variant, counted apart, not a fault; "(1996 No 1 (P))" is the private Act, never the public Act 1996 No 1
- amendment chains (`nzlaw.chains`): note dates against the amending instrument's assent or signature and the version's as-at date, deleted provisions against the notes that record a deletion, and one provision's amendment dates in order

Te reo parity: for Astra's pairs of a Māori run and its English run (38 instruments, 115 pairs, `results/corpus/tereo-runs.json`), `tools/tereo_parity.py` compares the labels of the two runs, never the text, and writes a `labelsMatch` Lean claim (`NzLaw/TeReo.lean`) for each pair whose labels match. Like the pilot, those modules are generated and kernel-checked outside the repository (`docs/review/tereo_lean.py`).

An external reference or Act citation that no loaded instrument can check is not a dangling reference and not a Lean claim. The report lists it as unverified, with one of four reasons: the target id is in a corpus instrument that is not loaded (named, with what the element is there), the id is nowhere in the corpus (with the instrument named when a history note's structure names it, else "unresolved"), a web address, or an id that several instruments hold as a host target (a clash; no instrument is picked).

There is no plain-text citation finder, and citation words are never used to resolve a reference. `docs/DESIGN.md` lists the open questions, including the implicit subsection `(1)`, the `extref` document id, and how a full statute book should shard the corpus index.

## Licence of the legislation

Section 27 of the Copyright Act 1994: no copyright in Bills, Acts, regulations, bylaws, or other official instruments. Crown copyright is not asserted in the compilation of legislation data. Other material on the legislation website is Crown copyright. Do not present this repository as an official version.
