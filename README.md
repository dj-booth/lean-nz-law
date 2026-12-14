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
| `NzLaw/Corpus.lean` | Generated instrument and provision indexes |
| `NzLaw/Checked.lean` | Imports the fixture proof shard |
| `Gen/` | One generated module per instrument, plus `Shard0.lean` |
| `tools/ingest.py` | PCO XML to normalized JSON |
| `tools/generate.py` | JSON to Lean |
| `tools/report.py` | Defect report (JSON and Markdown) |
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

`lake build` builds the library and the fixture shard, including the `decide` proofs. `sh tools/check-shard.sh Gen/Shard0.lean` checks one shard on its own. That is the path a later, larger shard would use if importing it from the root used too much memory.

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
- duplicate label paths, in the report

A reference to an instrument that is not in the corpus is not a dangling reference. The report lists it separately as unverified. The Lean list `extDanglingInstr` still states those references exactly, under its own theorem.

Stubbed, with an explicit TODO in the report:

- amendment-chain checks (the history note is parsed; it is not matched to another instrument)
- te reo parity (Māori spans are captured; structure is not compared)

There is no plain-text citation finder, and definitions are collected but not kernel-checked. `docs/DESIGN.md` lists the open questions, including the implicit subsection `(1)`, the `extref` document id, and how a full statute book should shard the corpus index.

## Licence of the legislation

Section 27 of the Copyright Act 1994: no copyright in Bills, Acts, regulations, bylaws, or other official instruments. Crown copyright is not asserted in the compilation of legislation data. Other material on the legislation website is Crown copyright. Do not present this repository as an official version.
