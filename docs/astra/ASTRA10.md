# ASTRA10 · Offline verification

Structural checks only, never legal advice. The input is the 14 December 2026 corpus with 8,890 XML files, plus the 25-file pilot. The current comparison pins Claude at `6094348da8aa8c273e9d74d14a9bcfc054eff7ed`. The 21a335e WIP and later queue changes are outside this review. Astra started at `4de6617`.

* [Canonical extract v2](EXTRACT-V2.md) covers the v1 control, the direct comparison and injected differences. All 3,998,342 body rows agree, including 3,173 non-operative rows.
* [Streaming report](EXTRACT-REPORT.md) compares extract-only counts with a separate XML supplement. The supplement reproduces every supplied headline. As a further check, running the pinned duplicate classifier one normalized file at a time agreed in every category, including the five non-operative groups.
* [Amendment binding](BINDING-6094348.md) identifies the eight common no-holder mismatches and accounts for the remaining notes in both directions.
* [Decision table](NON-OPERATIVE.md) lists all 50 instruments with non-operative provisions, history notes and incoming host references.

## Run without repository history

The [runner](../../tools/verify/run_all.py) enumerates the 18 Astra commands that accept `--check`. The [pin registry](../../tools/verify/archives.py) pairs each of the 29 full revision IDs with its expected Git tree hash. Generate the folder once in a checkout containing the objects. Choose a new directory outside the checkout. No download or Git history transfer is involved.

```sh
python3 -B tools/verify/run_all.py --list
python3 -B tools/verify/archives.py --export "$T/trees"
```

Copy the trees with file modes and symlinks intact. Each directory name is the full commit hash. Each directory contains the files at that revision, starting at the root of its tree. The hash covers names, structure, blob contents, executable bits and symlink targets. A sidecar declaration is unnecessary. Older seven-character exports with matching .tree declarations still work. The checks run on freshly verified temporary copies and leave the supplied trees untouched.

From an export of Astra with no .git, set C to the corpus directory containing manifest.jsonl and xml, and P to the pilot directory containing xml. The archive option selects only that folder, even in a checkout. Without the option, local Git objects are used if present. The runner defaults to one group at a time. Use `--jobs` for concurrent groups where CPU, memory and temporary space allow. The historical Lean checks use the locally installed toolchain specified by the pinned trees. The builds need no downloaded packages.

```sh
python3 -B tools/verify/run_all.py "$C" --pilot-xml "$P/xml" --archives "$T/trees"
python3 -B tools/verify/run_all.py "$C" --pilot-xml "$P/xml"
python3 -B tools/verify/run_all.py "$C" --pilot-xml "$P/xml" --archives "$T/trees" --strict
```

Every command has a PASS, FAIL or SKIPPED line. A missing pin produces a named skip. A supplied tree with changed contents fails its dependent checks. Each of the nine earlier revision-based tools also accepts `--archives` directly.

Use `--strict` (added in ASTRA11) when a complete replay is required. The flag changes only the exit code. Both modes run all available checks and print the same summary.

| Result | Default exit | Exit with `--strict` |
|---|---:|---:|
| All 18 pass | 0 | 0 |
| One or more skips, no failures | 0 | 1 |
| Any failure | 1 | 1 |

| Tool group | Pins or inputs |
|---|---|
| scale, evidence, repealed, reuse | Corpus and pilot. Scale includes the parity and amendment scans. |
| extract, extract_control | Corpus, committed v2 manifest and generated temporary JSONL |
| extract_compare | 6094348 ingest, writer and validator |
| extract_adapter | 82bed04 ingest and the current adapter. One historical refusal is expected. |
| extract_review | 82bed04 ingest, 41a4de9 draft writer, adapter and comparator, 1b280c2 refusal list |
| amendments, timeline, alignment | 3a6ed75, 79fb26a and fcf050a respectively |
| review, round5, queue, round6 | Their original series, enumerated per command by `--list` |
| failclosed | 79fb26a and 1edf99b |
| memory | 79fb26a split build, 1edf99b unsplit control and c88297e coverage control |

The historical draft predates file.lang. Its source review needs the original draft adapter as well as the comparator. The runner rebuilds the diff and verifies its pages and 29 hand checks. Standalone `extract_review.py` needs `--diff-stream` pointing to that regenerated JSONL, or `--diff` pointing to the complete draft diff directory. The manifests remain in the checkout. Regenerable shards, XML inputs and normalized files stay outside it.

## Other reproductions

The streaming report uses `--expect`. The binding review and scope table write comparison files to scratch. Use the linked instructions above and the v2 SOURCE for the report and table. To reproduce the table and its per-kind evidence, run

```sh
python3 -B tools/verify/nonoperative.py "$SOURCE" "$C" --table "$T/scope.md" --json "$T/scope.json"
cmp "$T/scope.md" docs/astra/NON-OPERATIVE.md
cmp "$T/scope.json" results/astra/brief10/nonoperative.json
```

## Tests on 15 December 2026

All **196 Astra tests** passed with the pilot on Python 3.9.6 and 3.14.3. Full discovery on the Astra checkout gave 226 passes out of 228. The same two `test_pipeline` fixture comparisons failed in an untouched export of 4de6617. The [earlier integrator request](REQUESTS.md#audit-6--synthetic-expectations-at-astras-launch-revision) covers the generated output and golden faults. No shared fixture was changed.

A separate temporary export of 6094348 with the Astra verifier, tests, documentation and results overlaid passed **421 of 421** tests with the pilot on Python 3.14.3. The archived `docs/review/make_extract_golden.py` uses backslash syntax inside an f-string expression that Python 3.9 cannot import. Neither checkout was merged during verification.

```sh
NZW_PILOT_DIR="$P" python3 -B -m unittest discover -s tests -p 'test_astra_*.py'
NZW_PILOT_DIR="$P" python3 -B -m unittest discover -s tests
```

Both suite runs used fresh file exports without .git, the same runner and the same 18 tool versions. With the verified trees, **18 of 18 passed** with no skips and exit 0. This includes the 25 split pilot builds under the 4 GiB target. Without trees, **6 passed, 12 skipped, 0 failed**, also exit 0. Each skipped line named every missing pin. The first two rows of the tool table list the six checks independent of history. The exporter separately regenerated and verified all 29 trees. The tests rejected a changed file and verified that a wrong tree makes the suite exit nonzero.
