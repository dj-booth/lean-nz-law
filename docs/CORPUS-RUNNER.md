# The incremental corpus runner (backlog B9)

**Structural checks of published text. Not legal advice. Not an official
version of New Zealand legislation.**

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.

`tools/corpus_run.py` (code in `tools/nzlaw/runner.py`) runs the pipeline
over a folder of PCO XML: ingest, the global id index, the Lean modules and
their proofs. It holds one XML file and one `lean` process at a time, and it
skips work whose inputs and code have not changed. Part 1 (bf3e3b0) added
it. Part 2, this document, runs it on the whole corpus in batches, measures
it, and checks its output against the separate tools.

No XML is committed. `results/corpus/corpus-run.json` holds only counts,
sizes, timings, ids and titles. Every figure below comes from a command
listed in [Commands as run](#commands-as-run) or from the results file
named beside it, on this Mac (macOS arm64, Python 3.14.3, Lean 4.23.0), one
process at a time. The comparison of the first 2,141 modules across three
builds was read from the three proof journals.

## What B9 asks, and what the runner does

| B9 asks | The runner | Evidence |
|---|---|---|
| Ingest one file at a time; normalized JSON per version_id | Reads, hashes and parses each XML file in turn and writes `norm/<version_id>.json` whole or not at all, byte for byte what `tools/ingest.py` writes | Corpus: 8,890 of 8,890 files byte-identical to `tools/ingest.py` ([Equivalence](#its-output-is-the-separate-tools-output)) |
| One global id index on disk; global id uniqueness checked | `ids.json.gz` from `nzlaw.corpus.CorpusIds` over every file; a second file with a root id already seen is refused (`collision`); ids held by more than one file are listed in `shared-ids.json`, with the ids two instruments both hold as host targets | Corpus: 1,471,522 ids; 8,890 root ids, none in two files; 146 ids in more than one file; 1 id held as a host target by two instruments (DLM2765116, in the Waikato-Tainui Raupatu Claims (Waikato River) Settlement Act 2010 and the Ngati Tuwharetoa, Raukawa, and Te Arawa River Iwi Waikato River Act 2010; the report counts it in `host_id_clashes`); 0 ids with a `~` |
| Shard the Lean checks by size with a memory budget; one shard at a time | A shard is a module: each instrument's data module and check module, and the generator splits a check module of more than 12 reference chunks of 250 into Part modules. Each module runs in its own `lean` process, killed past `--limit-mb` (6,144) resident or `--timeout` (1,800 s); never two at once; smallest first | Corpus: 17,796 modules, all rc 0, none killed; the largest process 2,043 MB, a third of the limit ([The corpus](#the-corpus-8890-files)) |
| Incremental: a content hash per file, with the toolchain and code version in the cache key | Ingest key: the file's sha256, the ingest code's hash, the classification. Index key: every file's path and sha256, the index code and the corpus manifest. Generate key: every JSON file's sha256, the index content, the generator code and its chunk sizes. Proof key: the module's text, its imports' proof keys and the toolchain (`lean-toolchain`, `lake-manifest.json`, `lakefile.toml`, `NzLaw/Basic.lean`, `lean --version`). A stage's code hash covers its nzlaw modules' import closure, read with `ast` | Pilot scenarios: each run proves exactly the modules whose key changed ([Change scenarios](#change-scenarios-on-the-pilot)); corpus warm run: 7.7 s, nothing parsed, written or proved; after a change to the runner's own code, 0 of 17,796 modules written and every proof kept ([The corpus](#the-corpus-8890-files)) |
| A manifest: version_id, sha256, code commit, counts | `manifest.jsonl`, one line per XML file: version_id, file, bytes, sha256, code commit, ingest key, status, root id and element, title, classification, JSON name, size and sha256, counts (provisions, targets, references, host references, history notes), and whether the sha256 matches the corpus manifest's; `run.json` and `runs.jsonl` record each run | Corpus: 8,890 lines, every sha256 matching the corpus manifest's |
| Unusual roots; ephemeral `~` ids | Root elements are counted. Only `act` and `regulation` are in the checked vocabulary, so any other root is refused, not read as one of them (test: a `<bill>` root). Version ids are file names, so a `~` is kept as it is | Corpus roots: `act` 2,992, `regulation` 5,898. The corpus manifest's 9,862 version ids with a `~` are all agency-drafted secondary legislation (8,275 in force, 1,338 revoked, 246 expired, 3 with no status), none with XML; the XML has no id with a `~` |
| Census element names; fail loudly on unknown reference-like markup (N01) | The parser's vocabulary gate refuses a file with any element or attribute name outside its checked vocabulary, an unseen value of an attribute it reads, a link on an element it does not read, or link metadata it cannot classify. The runner records the refusal with every reason, goes on without the file, and exits 2, on every run until the file or the vocabulary changes (90a3174) | Corpus: 0 refused. 184 element names occur, all in the vocabulary of 185 (`docs/review/corpus_element_names.py`, queue 07 item 4) |
| Agency-drafted secondary legislation out of scope, logged as metadata | With `--manifest`, the works listed with no XML file are counted by group and status in `run.json` (`out_of_scope`), and any in-force work with no XML outside the agency-drafted group is named | Corpus manifest: 35,913 works, 8,890 with XML here. Without XML: agency-drafted 8,275 in force, 1,338 revoked, 246 expired, 3 unknown; public Acts 11,617 repealed, 5 not yet in force; PCO-drafted 5,513 revoked, 25 not yet in force, and 1 in force: the Electoral Amendment Regulations 2001, whose XML the PCO did not serve (HTTP 404 on 2026-12-14, `corpus/CORPUS_README.md`). That is why the corpus has 8,890 files, not the planned 8,891 |
| Run on the corpus in batches; commit summaries, not XML | `--max-hours` and `--batch` stop the run cleanly (exit 3); the next run goes on from the journals | Corpus: three batches (ingest and index; generate, stopped by `--batch 0` with exit 3; every proof, in 1.03 h under `--max-hours 1.6`) and a warm run, summarized in `results/corpus/corpus-run.json`; a stopped batch resumed from its journal ([The corpus](#the-corpus-8890-files)) |

## How to run it

    python3 tools/corpus_run.py XML_DIR WORK_DIR [--manifest MANIFEST] [--lean]
        [--max-hours H] [--batch N] [--limit-mb 6144] [--timeout 1800]
    python3 tools/report.py WORK_DIR/norm --corpus-index WORK_DIR/ids.json.gz -o REPORT_DIR

Keep `WORK_DIR` outside the repository: everything in it is derived from
corpus XML. Running the same command again does only what changed, and goes
on where a stopped run stopped.

| Exit code | When |
|---|---|
| 0 | every file ingested and, with `--lean`, every module proved |
| 2 | a file was refused (said on every run until the file or the vocabulary changes), a root id is in two files, or a module was not proved |
| 3 | `--batch` or `--max-hours` stopped the run: run it again to go on |

What `WORK_DIR` holds:

| Path | What |
|---|---|
| `norm/<version_id>.json`, `norm.refusals.json` | normalized JSON; refusals with every reason |
| `ids.json.gz`, `shared-ids.json` | the global id index; ids held by more than one file |
| `proj/Gen/`, `proj/.lake/build/lib/lean/Gen/` | the Lean modules, and their `.olean` and `.ilean` files |
| `modules.json` | per instrument: module, target rows, references, imports, bytes, parts |
| `ingest.jsonl`, `proofs.jsonl` | the journals, a line per file or module as it finishes |
| `manifest.jsonl` | one line per XML file |
| `run.json`, `runs.jsonl` | this run; every run, one line each |
| `logs/` | the `lean` output of a module that failed (removed once it is proved) |

## The pilot: 25 files

The 25 pilot Acts (54.0 MB of XML), in four invocations, with the pilot's
own id index (no `--manifest`). Peak memory is the largest of the runner
and every `lean` process it ran (`docs/review/run_logged.py`).

Units (Astra 12, [B12-CROSSCHECK.md](astra/B12-CROSSCHECK.md)): the runner
and `run_logged.py` give resident memory as bytes divided by 1,048,576. So
each "MB" of memory they give here, the 2,043 MB largest `lean` process and
the 3,112 MB runner among them, is a MiB, and the 6,144 MB guard is 6 GiB.
Sizes on disk are decimal: the corpus work folder's 7.22 GB is
7,220,708,609 bytes.

| Invocation | Options | What it did | Exit | Wall | Peak memory |
|---|---|---|---:|---:|---:|
| A | (none) | ingest 25 files, 10.9 s; index of 183,669 ids, 11.2 s | 0 | 22.8 s | 1,516 MB |
| B | `--lean --batch 0` | generate 56 modules (4.0 MB of Lean), 2.6 s; stop before the first proof | 3 | 4.9 s | 1,251 MB |
| C | `--lean` | prove 56 modules, 116.8 s | 0 | 117.2 s | 1,628 MB |
| D | `--lean` | nothing changed, nothing done | 0 | 1.1 s | 72 MB |

Each module is a shard, built in its own `lean` process:

| Kind | Modules | Wall time, sum | Wall: median / p90 / max | Peak RSS: median / p90 / max |
|---|---:|---:|---:|---:|
| data | 25 | 14.9 s | 0.44 / 1.10 / 3.38 s | 332 / 422 / 703 MB |
| check part | 6 | 44.7 s | 7.97 / 8.50 / 9.06 s | 1,477 / 1,593 / 1,628 MB |
| check | 25 | 56.8 s | 1.31 / 5.59 / 7.39 s | 642 / 1,247 / 1,530 MB |
| all | 56 | 116.4 s (CPU 127.2 s) | 1.05 / 6.15 / 9.06 s | 522 / 1,369 / 1,628 MB |

The largest are the Income Tax Act 2007's check parts (Part3 1,628 MB in
8.50 s, Part0 1,593 MB in 9.06 s) and the Education and Training Act
2020's check module (1,530 MB, 7.39 s). None is above half the 6,144 MB
limit.

| On disk | Files | Bytes |
|---|---:|---:|
| XML (the input) | 25 | 54,044,920 |
| normalized JSON | 25 | 253,010,934 |
| id index | 1 | 671,200 |
| Lean sources | 56 | 4,042,133 |
| `.olean` | 57 | 237,499,320 |
| `.ilean` | 57 | 7,355,808 |
| journals, manifests, run records | 8 | 81,862 |
| the work folder in all | | 502,661,257 |

(57 `.olean` files: the 56 modules and `NzLaw/Basic`.)

## The corpus: 8,890 files

All 8,890 files (734.0 MB of XML) with the corpus manifest, in three
batches and a warm run, at `ce465dd` (the runner code of `fa84df0`).
`results/corpus/corpus-run.json` (`docs/review/corpus_run_summary.py`)
summarizes the runner's journals: counts, sizes and timings only.

| Invocation | Options | What it did | Exit | Wall | Peak memory |
|---|---|---|---:|---:|---:|
| A | `--manifest` | ingest 8,890 files, 0 refused, 133.3 s; index of 1,471,522 ids, 134.5 s | 0 | 268.6 s | 1,494 MB |
| B | `--manifest --lean --batch 0` | generate 17,796 modules (78.1 MB of Lean), 32.2 s; stop before the first proof | 3 | 36.9 s | 3,112 MB |
| C1 | `--manifest --lean --max-hours 1.6` | prove 17,796 modules, 3,724.7 s | 0 | 3,730.2 s | 2,043 MB |
| D | `--manifest --lean` | nothing changed, nothing done | 0 | 7.7 s | 313 MB |

The runner itself peaked at 1,494 MB while indexing, 3,112 MB while
generating (it holds every instrument's target rows) and 280 MB while
proving; C1's 2,043 MB is its largest `lean` process.

Every proof fitted in the one batch C1 (1.03 h). Stopping and going on
were exercised on the corpus too. The first proof batch, at `90a3174`, was
stopped by hand at 2,141 modules (the timing fault below). Run again at
this code with `--max-hours 0.01`, it parsed and indexed every file again
and regenerated, because the runner's source is in those stages' code keys;
it wrote 0 of the 17,796 modules, because their text was the same; it kept
the 2,141 proofs from its journal; it proved 258 more in 36.0 s; and it
stopped before job 2,399 with exit 3 (339.0 s, 3,106 MB).

| Kind | Modules | rc 0 | Wall time, sum | Wall: median / p90 / max | Peak RSS: median / p90 / p99 / max |
|---|---:|---:|---:|---:|---:|
| data | 8,890 | 8,890 | 1,315.1 s | 0.13 / 0.17 / 3.47 s | 282 / 288 / 321 / 703 MB |
| check part | 16 | 16 | 88.7 s | 6.89 / 8.41 / 8.79 s | 1,440 / 1,536 / 1,616 / 1,616 MB |
| check | 8,890 | 8,890 | 2,308.0 s | 0.16 / 0.35 / 9.46 s | 301 / 378 / 836 / 2,043 MB |
| all | 17,796 | 17,796 | 3,711.9 s (CPU 3,956.4 s) | 0.14 / 0.24 / 9.46 s | 291 / 325 / 716 / 2,043 MB |

None was killed and none passed half the 6,144 MB limit. All 8,890
instruments are fully checked (data module, check module and every part
rc 0), with 208,621 `IntRef` and 191,965 `ExtRef` claims, the same as the
`7a5ab05` build. Six instruments are split into 16 check parts; 6,535 check
modules import another instrument's data module.

| Largest by peak RSS | Instrument | Peak RSS | Wall |
|---|---|---:|---:|
| `Gen/Check/Dlm147087` | Oranga Tamariki Act 1989 | 2,043 MB | 8.66 s |
| `Gen/Check/Dlm6292900` | Financial Markets Conduct Regulations 2014 | 1,869 MB | 9.46 s |
| `Gen/Check/Dlm2136500` | Search and Surveillance Act 2012 | 1,776 MB | 7.44 s |
| `Gen/Check/Lms170674` | Education and Training Act 2020 | 1,755 MB | 8.94 s |
| `Gen/Check/Dlm1400100` | Taxation (International Taxation, Life Insurance, and Remedial Matters) Act 2009 | 1,715 MB | 9.13 s |
| `Gen/Check/Lms1035805` | Planning Act 2026 | 1,659 MB | 7.42 s |
| `Gen/Check/Dlm142994` | Family Court Rules 2002 | 1,652 MB | 7.34 s |
| `Gen/Check/Dlm1512300/Part3` | Income Tax Act 2007 | 1,616 MB | 8.79 s |
| `Gen/Check/Dlm1512300/Part0` | Income Tax Act 2007 | 1,536 MB | 8.41 s |
| `Gen/Check/Dlm170872` | Local Government Act 2002 | 1,518 MB | 5.73 s |

The same 17,796 sources were built before, at `7a5ab05`
(`docs/review/bench_corpus.py`). Module by module:

- peak RSS: median difference 1 MB; 51 modules differ by more than 50 MB,
  from -137 MB (Family Court Rules 2002, check) to +281 MB (Natural
  Environment Act 2026, check, 1,385 against 1,104 MB). So one module's
  peak can move by about a quarter between two builds of the same text.
  The largest went from 2,073 to 2,043 MB.
- wall time: 5,546.1 s then, 3,711.9 s now. 1,719 s of the difference is
  in the 17,475 modules that now take under a second (4,674.5 s then,
  2,955.2 s now): mostly the old guard's delay, below. The 321 modules of a
  second or more took 871.6 s then and 756.7 s now (median ratio 0.85).

| On disk | Files | Bytes |
|---|---:|---:|
| XML (the input) | 8,890 | 734,019,789 |
| normalized JSON | 8,890 | 2,582,269,584 |
| id index | 1 | 5,844,119 |
| Lean sources | 17,796 | 78,118,005 |
| `.olean` | 17,797 | 4,341,271,056 |
| `.ilean` | 17,797 | 188,390,340 |
| journals, manifests, run records | 8 | 24,815,505 |
| the work folder in all | | 7,220,708,609 |

## Extrapolation from the pilot, against the corpus

B9 asks for the pilot's figures extrapolated to the corpus, with the
assumptions. The plan expected 8,891 files; 8,890 arrived (the missing one
is a short regulation, so one more file would change nothing below). Each
pilot figure scaled by XML bytes (x13.58) and by file count (x355.6):

| Figure | Pilot | x XML bytes | x files | Corpus, measured | Measured / bytes prediction |
|---|---:|---:|---:|---:|---:|
| ingest | 10.9 s | 148 s | 3,876 s | 133.3 s | 0.90 |
| index | 11.2 s | 152 s | 3,983 s | 134.5 s | 0.88 |
| generate | 2.6 s | 35 s | 925 s | 32.2 s | 0.91 |
| Lean wall time, sum | 116.4 s | 1,581 s | 41,392 s | 3,711.9 s | 2.35 |
| Lean modules | 56 | 761 | 19,914 | 17,796 | 23.4 |
| normalized JSON | 253.0 MB | 3.44 GB | 90.0 GB | 2.58 GB | 0.75 |
| id index | 0.67 MB | 9.1 MB | 238.7 MB | 5.8 MB | 0.64 |
| Lean sources | 4.0 MB | 54.9 MB | 1.44 GB | 78.1 MB | 1.42 |
| `.olean` | 237.5 MB | 3.23 GB | 84.5 GB | 4.34 GB | 1.35 |
| work folder | 502.7 MB | 6.83 GB | 178.7 GB | 7.22 GB | 1.06 |

- **By file count, everything is far too high.** The pilot Acts are big:
  their median file is 1.08 MB of XML, the corpus's 20.8 KB.
- **By bytes, the streaming stages and the disk are close**: ingest, index
  and generate within 12%, the work folder within 6%. The JSON and the
  index are smaller than predicted (0.75, 0.64): the pilot Acts carry more
  structure per byte than the many short regulations.
- **By bytes, the Lean time is 2.35 times too low**, and the `.olean` bytes
  1.35 times, because every module has a fixed cost. A small module's
  0.13 s is mostly importing `NzLaw.Basic` (0.085 s of it in
  `lean --profile`), and an `.olean` is at least 36 KB. The corpus has
  17,796 modules where bytes predict 761. A two-term rule, from the pilot
  alone, fits: two modules a file, each at the pilot's smallest (0.14 s,
  60,024 bytes of `.olean`), plus the rest of the pilot's figure scaled by
  bytes. It predicts 3,964 s of Lean (measured 3,712 s, 0.94) and 4.25 GB of
  `.olean` (measured 4.34 GB, 1.02); `extrapolation_from_pilot` in
  `results/corpus/corpus-run.json` has both rules.

Assumptions: one process at a time on this Mac, as measured; time and size
linear in XML bytes beyond a fixed cost a module; no corpus file larger
than the pilot's largest (true: the Income Tax Act 2007, 20.9 MB, is the
largest in both); the Lean encoding of fdaadd5 (a check module split into
parts past 12 reference chunks).

## Budget

On this Mac (macOS arm64), one `lean` process at a time, with the fixed
guard:

| | Time | Peak memory | Disk |
|---|---|---|---|
| The corpus, cold | 4,035.7 s, 67 minutes: ingest and index 268.6 s, generate 36.9 s, proofs 3,730.2 s | 3,112 MB, the runner while generating; 2,043 MB, the largest `lean` process (a third of the 6,144 MB guard) | 7.22 GB of work folder beside 0.73 GB of XML: `.olean` 4.34 GB, JSON 2.58 GB, `.ilean` 0.19 GB, Lean 78 MB, journals 25 MB, index 5.8 MB |
| The corpus, nothing changed | 7.7 s | 313 MB | no more |
| One file changed | that file parsed; the index rebuilt (134.5 s); if the index's content or a JSON file changed, generate (32.2 s), writing only the modules whose bytes change; then those modules proved, with every check module that imports a changed data module | 3,112 MB | no more |
| The pilot, cold | 144.9 s: 22.8 + 4.9 + 117.2 s | 1,628 MB | 502.7 MB beside 54.0 MB of XML |

A file's data module is imported by the check module of every instrument
that cites it, so a change to a much-cited instrument's target rows proves
many modules again. The most imported is the Legislation Act 2019's data
module: 694 check modules import it, 760 s of proofs (`most_imported` in
`results/corpus/corpus-run.json`). The pilot scenarios below show the
pattern on a smaller scale.

Memory on Linux is higher for the same module: AUDIT-5 measured the
unsplit Income Tax Act check module there at 1.45 to 1.53 times this Mac's
figure. At 1.53 times, the corpus's largest process would be about
3.1 GB, still about half the guard (an estimate; the corpus has not been
run on Linux). The `7a5ab05` build's proofs took 5,546 s with the old
guard's delay.

## Its output is the separate tools' output

`docs/review/runner_equiv.py` runs the separate tools on the same XML into
another folder and compares the two file by file, by sha256. Each run's
JSON is in `results/review/`.

| | Pilot, 25 files (`fa84df0`) | Corpus, 8,890 files (`ce465dd`, the runner code of `fa84df0`) |
|---|---|---|
| normalized JSON against `tools/ingest.py` | 25 of 25 byte-identical | 8,890 of 8,890 byte-identical |
| id index against `tools/corpus_index.py` | the same content (sha256 of the decompressed index) | the same content (sha256 `03730ad5…` of the decompressed index) |
| Lean modules | 56 of 56 against `tools/generate.py` | 17,796 of 17,796 against `docs/review/bench_corpus.py --generate-only` (`tools/generate.py` holds every instrument in memory at once, so it is not run on the corpus) |
| time, peak memory | 24.3 s, 1,350 MB | 293.3 s, 3,293 MB |

The runner's corpus modules are also byte-identical to the sources of the
full build at `7a5ab05` (17,796 of 17,796, compared at `90a3174`), and its
pilot modules to B0's build (56 of 56). So the B1(f) result, every false
claim fed through the generator rejected by `lean`, still applies to them.

## Change scenarios on the pilot

`docs/review/runner_scenarios.py` copies the 25 pilot XML files and runs
`tools/corpus_run.py --lean` after each change below
(`results/review/runner-scenarios.json`, at `fa84df0`). For each run it
lists the modules whose text changed and those whose proof key changed (the
same text, but an import changed), and checks that exactly those were
proved again.

| Run | Change | Parsed | Index | Modules written | Proved | Import-only | Wall |
|---|---|---:|---|---:|---:|---:|---:|
| 0 | none (cold) | 25 | built | 56 | 56 | 0 | 141.8 s |
| 1 | nothing changed | 0 | unchanged | 0 | 0 | 0 | 0.7 s |
| 2 | an XML comment added to the Crimes Act 1961 | 1 | rebuilt, same content | 0 | 0 | 0 | 11.9 s |
| 3 | the most-cited live section, Local Government Act 2002 DLM170881 (cited from 7 other pilot Acts), marked repealed | 1 | rebuilt | 11 | 17 | 6 | 62.2 s |
| 4 | the most-cited Act, the Public Finance Act 1989 (cited by 11), removed | 0 (its JSON removed) | rebuilt | 15 (2 removed) | 17 | 2 | 72.8 s |
| 5 | every original restored | 3 | rebuilt | 23 | 24 | 1 | 81.6 s |

In every run the modules proved are exactly those whose key changed, and
every module whose text changed was proved. After run 5 the normalized JSON
and the Lean modules equal run 0's byte for byte. Run 2 shows why the
generate stage reads the index's content hash, not the file's: the comment
changes the XML's sha256 and so the index is rebuilt, but nothing in it
changes, so no module is written or proved.

## A timing fault the corpus run found, and its fix

The first corpus proof batch, at `90a3174`, recorded 696.8 s for its first
2,141 modules (all data modules of small instruments), against 428.7 s for
the same modules in the `7a5ab05` build. One of those modules takes 0.12 to
0.13 s of `lean` when run by hand. The cause was the guard thread that
watches each `lean` process:

- it slept 0.2 s between memory polls with `time.sleep`, and on this Mac
  such a sleep often took 0.3 s or more;
- the module's wall time was taken after that thread was joined, so it
  included the rest of the guard's last sleep, and the next module could
  not start until then.

So each short module was recorded at 0.2 to 0.5 s and held up the next.
The batch was stopped, and `fa84df0` fixed the guard (`guarded_run`): it
waits on an event that is set as soon as the process is reaped, the wall
time is taken at `os.wait4`, a kill is sent only while the process is still
running, and a process counts as killed only if that kill ended it.
`GuardTests` in `tests/test_runner.py` checks that a short process comes
back well inside a 1 s poll, that its exit code passes through, and that
the memory guard and the timeout still kill. The old code, rebuilt from its
source, fails the first test (1.1 s against 0.05 s).

The same 2,141 modules, three times:

| Run | Lean wall time, sum | CPU time, sum | Median module | Wall time not on CPU, per module |
|---|---:|---:|---:|---:|
| first batch at `90a3174` (stopped) | 696.8 s | 319.2 s | 0.30 s | 0.18 s |
| this run at `fa84df0` | 281.4 s | 275.9 s | 0.13 s | 0.003 s |
| `7a5ab05` build (`docs/review/bench_pilot.py`'s guard) | 428.7 s | 220.1 s, each rounded to 0.1 s | 0.2 s | not comparable |

The first batch's CPU time was 16% higher as well. This run does not
explain that; timing probes were running on the Mac during that batch,
looking for the cause. The fix's commit message gives 694.5 s, which was the
figure at 2,134 modules; 696.8 s is the one for all 2,141.

`docs/review/bench_pilot.py`, which measured B0's pilot build and (through
`docs/review/bench_corpus.py`) the `7a5ab05` corpus build, had the same
pattern, and rounded wall and CPU times to 0.1 s. It now calls
`guarded_run` too. Its earlier figures are long by up to about 0.35 s a
module, which matters only where most modules take well under a second:
in the `7a5ab05` build, 1,719 s of its 5,546 s
([The corpus](#the-corpus-8890-files)). B0's pilot figure (124.6 s of Lean
for 56 modules) is hardly affected; this run's pilot took 116.4 s.

## When memory cannot be read (queue 13)

Astra's independent check of `d8a75be` ([docs/astra/B12-CROSSCHECK.md](astra/B12-CROSSCHECK.md))
ran the tests in a sandbox that denies `ps`. There `rss_kb` raised
`PermissionError` inside the guard thread. That ended the thread, and the
timeout check with it, so the memory and timeout tests in `GuardTests`
failed: a child was killed by neither limit.

On this Mac `ps` works, so no recorded run was affected. In the corpus
run's journal (`b9d/proofs.jsonl`, 17,796 records), 17,563 records have a
polled memory figure. The largest is 2,042 MiB, against `os.wait4`'s
2,043 MiB peak. The other 233 read 0, and all are short processes (at most
0.32 s and 380 MiB) that ended before a later poll saw them.

Since queue 13:

- `rss_kb` raises `MonitorUnavailable` when `ps` cannot be run, or gives no
  figure even for the runner's own process, which is always running. A
  child that has ended still reads 0.
- The guard then stops reading memory and keeps checking the time, so the
  timeout still kills.
- Each result says `"memory_guard": "on"` or `"unavailable"`. When it is
  unavailable, the result gives the reason in `memory_guard_error`, and
  `peak_polled_mb` is null. `peak_rss_mb` comes from `os.wait4` and needs
  no `ps`, so a process that went over the limit unguarded still shows it.
  A kill the system refuses is recorded in `kill_error`.
- The prove stage counts these processes (`memory_guard_unavailable` in
  run.json) and logs the first one. `tools/corpus_run.py` reports them on
  stderr. The exit code is unchanged: the modules were proved, but the
  memory limit could not be applied.

`GuardTests` has four new tests:

- with `ps` denied, the timeout still kills, and the result says the memory
  guard was off;
- with `ps` denied, a process over the memory limit runs on, and the result
  says so;
- a memory reading that cannot be had is an error, not 0;
- a process that has ended reads 0.

Where no memory can be read, the memory-limit test is skipped and says why.
Against the previous guard (`runner.py` at `47288b9`), the timeout test
fails as Astra saw. The guard thread ends with
`PermissionError: [Errno 1] Operation not permitted: 'ps'`, and the 30 s
child is not killed (`(None, 0)` where `('timeout', -9)` is expected).

`runner.py` is part of every stage's code key (`stage_modules`). So the next
run on an existing work folder ingests, indexes and generates again (about
5 minutes for the corpus). Proofs stay cached, because a proof key is the
module's text, its imports' keys and the toolchain, not the code.

## Limits

- **A cached JSON file is checked by its size.** An ingest cache entry is
  reused when its key matches and the JSON file is there at the size
  recorded. A JSON file edited by hand to the same size would not be
  noticed, and the generate key reads the recorded sha256, not the file.
  Delete the file (or `norm/`) to have it parsed again.
- **Editing `tools/nzlaw/runner.py` re-runs ingest, index and generate**
  (its source is in each stage's code key), but not the proofs: a proof key
  is the module's text, its imports' keys and the toolchain. The generator's
  code is not in it either, only the text it wrote, so a generator change
  that writes the same text proves nothing again.
- **`--max-hours` is checked between modules**, so a batch can run past it
  by one module (9.46 s at most on the corpus).
- **The index is rebuilt whole** when any file, the corpus manifest or the
  index code changes (134.5 s on the corpus). Generate then reads every
  JSON file again (32.2 s) and writes only the modules whose bytes change.
- **Memory is macOS `ru_maxrss`.** The guard polls each process's resident
  set every 0.2 s, so a process that grows past the limit between polls is
  killed up to a poll late; the recorded peak is the kernel's figure. Linux
  reports more for the same module: AUDIT-5 measured the unsplit ITA check
  module at 1.45 to 1.53 times this Mac's figure. The corpus has not been
  run on Linux.
- **One machine, one `lean` process at a time.** Wall times on a shared Mac
  vary between runs; the comparison with the `7a5ab05` build above shows by
  how much.
- **In-force works only.** The corpus is the latest XML of the 2,992
  public Acts and 5,898 PCO-drafted secondary instruments in force on
  2026-12-14 (`corpus/CORPUS_README.md`). Repealed and revoked works' XML is
  not in it, so references to them are listed as unverified, not checked.

## Commands as run

From the repository root, at `ce465dd` (tools as at `fa84df0`), one
command at a time. `C` is `<corpus>`, `S` is
`<scratch>/backlog-20261215` (scratch, outside the
repository), `P` is `<pilot>/xml`, and `L` is
`python3 docs/review/run_logged.py`, which writes each command's output,
exit code, wall time and peak memory to a log. `<corpus>`, `<pilot>` and
`<scratch>` are local folders outside the repository: the PCO's corpus XML
and manifest, the 25-Act pilot, and scratch output.

The corpus, then the first batch (stopped by hand at 2,141 modules at
`90a3174`) resumed at this code, then the pilot:

    L S/b9d-A-ingest-index.log -- python3 tools/corpus_run.py C/xml S/b9d --manifest C/manifest.jsonl
    L S/b9d-B-generate.log -- python3 tools/corpus_run.py C/xml S/b9d --manifest C/manifest.jsonl --lean --batch 0
    L S/b9d-C1-prove.log --timeout 7000 -- python3 tools/corpus_run.py C/xml S/b9d --manifest C/manifest.jsonl --lean --max-hours 1.6
    L S/b9d-D-warm.log -- python3 tools/corpus_run.py C/xml S/b9d --manifest C/manifest.jsonl --lean
    L S/b9c-C2-resume.log -- python3 tools/corpus_run.py C/xml S/b9c --manifest C/manifest.jsonl --lean --max-hours 0.01
    L S/b9q-A-ingest-index.log -- python3 tools/corpus_run.py P S/b9q
    L S/b9q-B-generate.log -- python3 tools/corpus_run.py P S/b9q --lean --batch 0
    L S/b9q-C-prove.log -- python3 tools/corpus_run.py P S/b9q --lean
    L S/b9q-D-warm.log -- python3 tools/corpus_run.py P S/b9q --lean

The summary, the equivalence check and the element census:

    python3 docs/review/corpus_run_summary.py S/b9d results/corpus/corpus-run.json --pilot S/b9q \
        --before results/corpus/lean-build-summary.json --ledger <the 7a5ab05 build>/build.jsonl \
        --logged A=S/b9d-A-ingest-index.log --logged B=S/b9d-B-generate.log \
        --logged C1=S/b9d-C1-prove.log --logged D=S/b9d-D-warm.log \
        --pilot-logged A=S/b9q-A-ingest-index.log --pilot-logged B=S/b9q-B-generate.log \
        --pilot-logged C=S/b9q-C-prove.log --pilot-logged D=S/b9q-D-warm.log
    L S/b9d-equiv.log -- python3 docs/review/runner_equiv.py C/xml S/b9d S/b9d-equiv \
        --manifest C/manifest.jsonl --stream --json results/review/runner-equiv-corpus.json
    L S/b9d-elements.log -- python3 docs/review/corpus_element_names.py C/xml

Their output:

    A        ingest: 8890 parsed, 0 cached, 0 refused, 0 removed, 133.3 s
             index: rebuilt, 1471522 ids, 146 shared, 134.5 s
             [run_logged] rc=0 wall_s=268.6 peak_rss_mb=1494
    B        stopped before Gen/Data/Dlm6766 (job 0 of 17796): run again to go on
             ingest: 0 parsed, 8890 cached, 0 refused, 0 removed, 1.4 s
             index: unchanged (1471522 ids)
             generate: 17796 written, 0 unchanged, 0 removed, 32.2 s
             prove: 0 proved, 0 cached, 0 not proved, 1.8 s
             [run_logged] rc=3 wall_s=36.9 peak_rss_mb=3112
    C1       ingest: 0 parsed, 8890 cached, 0 refused, 0 removed, 4.0 s
             index: unchanged (1471522 ids)
             generate: unchanged
             prove: 17796 proved, 0 cached, 0 not proved, 3724.7 s
             [run_logged] rc=0 wall_s=3730.2 peak_rss_mb=2043
    D        ingest: 0 parsed, 8890 cached, 0 refused, 0 removed, 2.7 s
             index: unchanged (1471522 ids)
             generate: unchanged
             prove: 0 proved, 17796 cached, 0 not proved, 1.7 s
             [run_logged] rc=0 wall_s=7.7 peak_rss_mb=313
    resume   stopped before Gen/Data/Lms1570990 (job 2399 of 17796): run again to go on
             ingest: 8890 parsed, 0 cached, 0 refused, 0 removed, 133.0 s
             index: rebuilt, 1471522 ids, 146 shared, 134.7 s
             generate: 0 written, 17796 unchanged, 0 removed, 33.1 s
             prove: 258 proved, 2141 cached, 0 not proved, 36.0 s
             [run_logged] rc=3 wall_s=339.0 peak_rss_mb=3106
    pilot A  ingest: 25 parsed, 0 cached, 0 refused, 0 removed, 10.9 s
             index: rebuilt, 183669 ids, 0 shared, 11.2 s
             [run_logged] rc=0 wall_s=22.8 peak_rss_mb=1516
    pilot B  generate: 56 written, 0 unchanged, 0 removed, 2.6 s
             [run_logged] rc=3 wall_s=4.9 peak_rss_mb=1251
    pilot C  prove: 56 proved, 0 cached, 0 not proved, 116.8 s
             [run_logged] rc=0 wall_s=117.2 peak_rss_mb=1628
    pilot D  prove: 0 proved, 56 cached, 0 not proved, 0.5 s
             [run_logged] rc=0 wall_s=1.1 peak_rss_mb=72
    summary  files 8890, normalized 8890, refused 0; modules 17796, rc 0 17796, killed 0;
             max peak 2043 MB; Lean wall 3711.9 s; fully checked 8890 of 8890;
             cold seconds {'ingest': 133.3, 'index': 134.5, 'generate': 32.2, 'prove': 3724.7}
    equiv    normalized JSON: runner 8890, tools/ingest.py 8890, byte-identical 8890, runner sha256 as recorded 8890
             id index content equal: True | payload keys differing: []
             Lean modules: runner 17796, docs/review/bench_corpus.py --generate-only 17796, differing or missing 0 []
             [run_logged] rc=0 wall_s=293.3 peak_rss_mb=3293
    census   "files": 8890, "distinct_element_names": 184,
             "in_corpus_not_in_vocabulary": [], "in_vocabulary_not_in_corpus": ["deletewords"]
             [run_logged] rc=0 wall_s=12.8 peak_rss_mb=146

The `7a5ab05` build's ledger (`build.jsonl`) is in the scratch folder of
that run, outside the repository; its summary is
`results/corpus/lean-build-summary.json`.
