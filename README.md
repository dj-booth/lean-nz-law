# lean-nz-law

Structural checks of New Zealand legislation, in Lean 4.

**Structural checks of published text, not legal advice.**

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version of any legislation.

The pipeline follows [lean-canadian-law](https://github.com/richardsondx/lean-canadian-law) (MIT). Each instrument is a list of provisions plus reference lists. Each reference carries a position hint for looking up its target. Fault lists are proved with `decide`. The kernel uses core Lean only. There is no Mathlib.

The Lean examples in this repository use **synthetic** text. Separate offline Python tests can use excerpts and locally supplied Acts. The fault lists in `results/fixtures/` are the hand-checked faults of those fixtures. They are not findings about New Zealand law.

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

A provision's identity is its context (`body` or `sch1`), its label path (`5A`, `12/1/a/ii`), and its PCO id. Labels are alphanumeric. A reference's resolved status is `live`, `repealed`, `absent`, `expired`, or `not-in-force`, so a dangling reference and a reference to a repealed provision are separate kernel-proved lists.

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

The optional API client reads only `NZ_LEGISLATION_API_KEY` for authentication. It sends the `X-Api-Key` header over HTTPS on port 443 to `api.legislation.govt.nz` and `www.legislation.govt.nz` and refuses changes of host during redirects. It refreshes version listings, caches dated downloads, records XML provenance in the cache's `manifest.jsonl` and stops on HTTP 202, 403 or 429. The local budgets assume one process per cache. [Offline fetch tests](docs/astra/FETCH.md) describe the limits of this verification.

## What the kernel proves and what it does not

For each checked shard, Lean proves that the reference statuses and fault lists are internally consistent with the facts extracted by Python. If a position hint misses, Lean searches the supplied index. A claim that a nonempty target ID is absent therefore establishes that no matching row exists in that index. An empty ID is treated as missing. An external instrument missing from a partial corpus remains unverified in the human report.

The kernel does not prove that Python chose the right instrument, extracted every reference or interpreted the XML correctly. It cannot establish that the corpus is complete or that a citation is legally wrong. Duplicate labels, text classification and the independent XML checks are Python results. None of these checks gives legal advice.

## Report coverage

The fixture report lists dangling references, references to repealed or expired provisions, references to repealed instruments and duplicate labels. The integrated amendment-chain and te reo parity sections are placeholders. See [the design notes](docs/DESIGN.md) for assumptions and open questions.
