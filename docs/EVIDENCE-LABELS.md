# Evidence labels

**Structural checks of published text, not legal advice. Not an official
version of any legislation.**

Backlog B3. Every row the defect report lists carries an evidence label: it
says how that row's claim is established. The labels are defined in
`tools/nzlaw/evidence.py` and checked by `tests/test_evidence.py`.

## 1. The three labels

| Label | Meaning | In the report |
|---|---|---|
| `proved` | The row is an entry of a fault list that a theorem of its instrument's generated Lean check module states. The row names that theorem (`lean_theorem`) and gives the target in the form the theorem uses (`lean_target`). The kernel checks the theorem with `decide +kernel` when the module is built. | Dangling references; references to repealed or expired provisions; references to repealed instruments. |
| `mechanical` | Computed by deterministic Python code from the extracted XML. It is not stated as a Lean theorem. | Everything else. |
| `reading-based` | Depends on someone reading the words around a reference or provision. An example is deciding whether a reference to a repealed provision is a savings clause or stale text. | No report rows. Hand-check verdicts (`results/review/*handcheck*`, and the B4 and B7 samples) are reading-based. |

A label describes how a row is established. It is not a verdict on the
law: every label, proved included, is about the structure of published
text.

## 2. Which theorem a `proved` row names

`tools/nzlaw/generate.py` writes one check module per instrument,
`Gen/Check/<Module>.lean`. Its definitions and theorems start with the
instrument's Lean name, for example `dlmSynHost` for `DLM-SYN-HOST`
(`evidence.module_name` and `evidence.def_name`).

The module states seven fault lists, each as a theorem `<name>_<list>`:

| Report list | Reference | Theorem | Statement |
|---|---|---|---|
| `dangling_refs` | internal (`intref`) | `<name>_int_dangling` | `intWith <name>.provs .absent <name>_ints = [(site, target), …]` |
| `repealed_provision_refs` | internal | `<name>_int_repealed` | `intWith … .repealed … = […]` |
| `expired_provision_refs` | internal | `<name>_int_expired` | `intWith … .expired … = […]` |
| `dangling_refs` | external (`extref`, `leg-title`) into a loaded instrument | `<name>_ext_dangling` | `extProvWith .absent <name>_exts = [(site, "instrument#target"), …]` |
| `repealed_provision_refs` | external, into a loaded instrument | `<name>_ext_repealed` | `extProvWith .repealed … = […]` |
| `expired_provision_refs` | external, into a loaded instrument | `<name>_ext_expired` | `extProvWith .expired … = […]` |
| `repealed_instrument_refs` | external, into a loaded instrument | `<name>_ext_repealed_instr` | `extInstrWith .repealed … = [(site, instrument), …]` |

Each statement is proved by rewriting with `intWith_eq_claimed` (or
`extProvWith_eq_claimed`, `extInstrWith_eq_claimed`) and the module's
agreement theorems, followed by `decide +kernel`.

The agreement theorems are `<name>_int_agrees` and `<name>_ext_agrees`,
built from one `decide +kernel` theorem per chunk of 250 references
(`<chunk>_agrees`). Each one checks every reference's claimed status
against the lookup the kernel runs in the target instrument's own rows
(`NzLaw/Basic.lean`). An external claim is checked against the data module
of the instrument it points into.

**What a `proved` row establishes.** For one of the fault lists, the
`(site, target)` pairs are exactly the references the extraction gave the
kernel whose looked-up status is that list's status.

- An `absent` claim means that no row of the supplied index carries the
  id. When a reference's position hint misses, the lookup searches the
  whole index (B1(a), c26fea7, `resolveProv_absent`). A false "absent"
  claim is rejected; see the `auditProbe_*` theorems, and B1(f), where 22
  of 22 false claims fed through the generator were rejected.
- `repealed` and `expired` are the status of the target row the lookup
  finds.

**What it does not establish:**

- that Python extracted every reference, read the XML correctly or took
  statuses from `deletion-status` correctly;
- that an external reference was attributed to the right instrument (by
  id, `document` attribute or cited root id);
- that the corpus is complete;
- anything about meaning, for example that a citation is wrong in law.

These limits are also in the README, under "What the kernel proves and
what it does not".

**When the kernel has checked it.** The report itself runs no Lean. The
label means that the row is stated by the named theorem of the module that
`tools/generate.py` writes from the same normalized JSON and the same
corpus index (pass `--corpus-index` to both):

- **Fixtures.** `lake build` builds the committed `Gen/Check` modules.
  `tests/test_evidence.py` checks that each fault-list theorem's pairs
  equal the proved rows that name it.
- **Pilot.** At this tree, the generated modules' 175 fault-list theorems
  (25 instruments × 7) hold 284 entries. These equal the pilot report's
  284 proved rows, theorem by theorem. The modules were generated, not
  built, for this check. The last full builds are recorded in B2: the
  pilot 25 of 25 under 6 GB (58412a1), and the corpus 17,796 modules, all
  rc 0 (7a5ab05).
- **Corpus.** The proved rows follow the same code path. Their theorem
  lists were not regenerated at this tree.

## 3. Lists with both labels

`dangling_refs` is the only list with mixed labels:

- Every host `intref` is a Lean claim on its own instrument, so every
  internal row is `proved`. This includes an empty href, which the theorem
  lists with the target `""`.
- An external row is `proved` when its reference is attributed to a loaded
  instrument (`faults.lean_ext_refs`).
- An external link with an empty href, or with a malformed id that no
  corpus file carries, is attributed to no instrument. It is not a Lean
  claim, so it is `mechanical`.

In the corpus there is one such row: an Act citation of the Public Service
Act 2020 with an empty href, at `body:3` of the Public Service (Digital
Executive Board Disestablishment) Order 2026 (LMS1572385).

The other lists have one label each:

- **`mechanical`:**
  - type mismatches;
  - unverified external references;
  - defined-term links;
  - designations below section level, both findings and readings;
  - amendment links;
  - amendment-chain findings;
  - duplicate labels and duplicate ids;
  - shared ids;
  - the format variants and undetermined amendment links;
  - te reo parity findings, and instruments with no pair.
- **`proved`:** references to repealed or expired provisions, and to
  repealed instruments.

A te reo pair whose labels match has its own Lean claim (`labelsMatch`,
`NzLaw/TeReo.lean`), counted in the report's parity table. The parity
findings are the pairs and records that differ, so they are mechanical.

## 4. Where the label appears

- **`report.json`.** Every row of every row list carries `evidence`.
  - The row lists are the 14 top-level lists: `dangling_refs`,
    `external_unverified_refs`, `repealed_provision_refs`,
    `expired_provision_refs`, `repealed_instrument_refs`,
    `type_mismatch_refs`, `defined_term_faults`, `subdivision_refs`,
    `subdivision_readings`, `amendment_faults`,
    `amendment_chain_findings`, `duplicate_labels`, `duplicate_ids` and
    `shared_ids`.
  - There are also four nested lists: `amendment_chains/format_variants`,
    `amendment_chains/undetermined`, `te_reo_parity/findings` and
    `te_reo_parity/undetermined`.
  - `proved` rows also carry `lean_theorem` and `lean_target`.
  - `summary.evidence` gives each list's rows by label.
  - Lists of objects inside a row are parts of that row and take its
    label: the `events` and `notes` of an amendment-chain finding, and the
    `copies` of a shared id.
- **`report.md`.** Every listed row ends with its label, either
  "— proved (`theorem`)" or "— mechanical". The summary table has an
  Evidence column with each list's rows by label; a list with no rows
  shows what its rows would be. Shared ids are counted, not listed.
- **`counts.json`.** It carries `"evidence": "mechanical"`: it holds
  counts, not rows.
- **CSV.** The report writes no CSV. A test requires any CSV under
  `results/` to have an `evidence` column with a valid label on every row.
- **A different key.** `named_instrument.evidence` inside an unverified
  row is not a label. It says how the instrument was named: a `document`
  attribute, a cited root id or a history link.

The report fails closed. `faults.defect_lists` and `report.build_report`
raise an error if any row lacks a valid label, if a `proved` row does not
name its theorem, or if a list of objects is neither a known row list nor
a known part of a row (`evidence.problems`). A new list therefore cannot
reach the report unlabelled.

## 5. Counts at this tree

| List | Fixtures | Pilot (25 Acts) | Corpus (8,890 files) |
|---|---|---|---|
| `dangling_refs` | proved 3 | proved 1 | proved 341 (269 internal, 72 external), mechanical 1 |
| `repealed_provision_refs` | proved 2 | proved 276 (272 internal, 4 external) | proved 8,582 (2,090 internal, 6,492 external) |
| `expired_provision_refs` | — | proved 7 | proved 109 (74 internal, 35 external) |
| `repealed_instrument_refs` | proved 1 | — | — |
| `type_mismatch_refs` | — | mechanical 8 | mechanical 294 |
| `external_unverified_refs` | mechanical 1 | mechanical 7,471 | mechanical 13,608 |
| `defined_term_faults` | — | mechanical 63 | mechanical 63 |
| `subdivision_refs` | — | mechanical 78 | mechanical 4,618 |
| `subdivision_readings` | — | mechanical 27 | mechanical 720 |
| `amendment_faults` | — | mechanical 8 | mechanical 91 |
| `amendment_chain_findings` | mechanical 2 | mechanical 108 | mechanical 1,511 |
| `duplicate_labels` | mechanical 1 | mechanical 72 | mechanical 1,052 |
| `shared_ids` | — | mechanical 74 | mechanical 146 |
| `amendment_chains/format_variants` | — | — | mechanical 3 |
| `te_reo_parity/findings` | not run | mechanical 2 | mechanical 58 |
| `te_reo_parity/undetermined` | not run | mechanical 1 | mechanical 2 |

The pilot and corpus reports were run with `--corpus-index` and `--parity`.
Apart from the label keys and `summary.evidence`, each report is identical
to the one before the labels (item 9, 23e8bb4), and `counts.json` is
byte-identical. The corpus report peaked at 2.46 GiB, against a recorded
2.37 GiB and a limit of 2.61 GiB (`docs/review/report_memory.py`).

## 6. Compared with djcopp/nz-law-lean

Their scheme is described in [PRIOR-ART-djcopp.md](PRIOR-ART-djcopp.md),
section 2.

| | Ours | djcopp |
|---|---|---|
| What is labelled | Every row of every list, including rows that are not findings (unverified links, readings, shared ids) | Each fault |
| proved | An entry of a kernel-checked fault-list theorem over the extracted references and target rows; absence is checked by a full-index search | A per-fault theorem about the official structure, for example that ERA s 123 has no "(d)" at its own level |
| What "proved" does not cover | Extraction, attribution, completeness, meaning | Whether the parser read the words right (they say so); every fault quotes its words |
| mechanical | Deterministic code, with no judgement step; listed as computed | A check of the structure or the official record, "then judged on a reading of the words" |
| reading-based | Hand-check verdicts only (samples), never in the report | Faults found by model readings, kept after an independent second reading and a review |
| Below section level | Designations are mechanical (`nzlaw.subdiv`): label trees are not Lean data | Proved: subdivisions are in their Lean structure layer |

**Differences that matter:**

1. Their "mechanical" includes a judgement on reading. Ours does not.
   Where we judge, as in the B4 classes and the B7 sample, the rule-based
   class is mechanical and the hand verdict is reading-based, labelled
   separately.
2. They prove facts below section level (a designation at the wrong level,
   a repealed subsection, unbalanced parentheses). Our subdivision checks
   are mechanical. Emitting each target's label tree as Lean data would
   let the kernel check designation lookups too. That is a possible
   extension, not done here.
3. Like them, we state that "proved" covers the structural fact, not the
   reading of the words.

## 7. Reproduce

```sh
python3 -m unittest tests.test_evidence -v
python3 tools/report.py fixtures/synthetic/normalized -o results/fixtures
python3 tools/report.py S/pilot-norm --corpus-index S/ids.json.gz --parity results/corpus/tereo-parity.json -o S/pilot-rep-ev
python3 docs/review/report_memory.py N S/ids.json.gz results/corpus/tereo-parity.json S/corpus-rep-ev
```

Here `S` is `<scratch>/backlog-20261215` and `N` is
`<scratch>/run15/norm`, where `<scratch>` is a local scratch folder outside
the repository.

The comparisons with the reports before the labels, and the pilot's
theorem lists against its proved rows, used scratch scripts in `S`:
`labels_diff.py` and `lean_vs_rows.py`, the latter after
`python3 tools/generate.py S/pilot-norm --corpus-index S/ids.json.gz -o S/gen-pilot-ev`.
