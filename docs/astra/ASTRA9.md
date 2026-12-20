# ASTRA9 · Canonical extract

Paths in angle brackets (`<pilot>`, `<corpus>`, `<local>`) are local folders outside the repository: the 25-document pilot, the downloaded corpus, and other local files.

Structural checks only, never legal advice. The source is the 14 December 2026 offline corpus. The format and validation pin is `11eefe3646c59213f56bbc3cfa8ca33d67dd3049` on Claude’s branch.

## Conformance

[Reader](../../tools/verify/extract.py) · [Manifest](../../results/astra/extract/manifest.json) · [Counts](../../results/astra/extract/extract-summary.json)

Both extracts cover 8,890 files and contain **3,998,343 lines in 736 shards**, including the header. The pinned validator exited **0** on Astra's manifest with zero problems and no allowances. All 7,992 explicitly English roots and 898 unmarked roots have effective `lang` of `en-NZ`. The latter retain null `root_lang`. A malformed input has null for both fields.

**Correction to the site explanation in AUDIT-7.** The 57,557 non-target site problems from `3cecb4f` are gone in the new extract. The published `docs/EXTRACT-FORMAT.md` at `11eefe3` requires the nearest enclosing target with an ID, including the root. The pinned validator still rejected an identified `explnote` as a site in a minimal probe. Astra therefore changed its draft rule. It skips both non-target IDs and anonymous targets. The [regression control](../../tests/test_astra_extract.py) distinguishes a reference site from a language anchor, which may use any nearest ID. A schedule restarts provision label paths. A linked `quote.in` contributes one non-host reference in SR 2016/225. Absent and empty labels remain distinct.

The writer cuts whole lines at 1,000,000 uncompressed bytes, with no break at the Act / regulation boundary. Both manifest inputs and the header and rows on each side require the exact v1 keys, including nested shard metadata and the type counts. The reader checks counts, file ranges, header identity and both hashes for stored shards. Regeneration checks the plain JSONL bytes so a different gzip encoder can reproduce the release. Only manifests and small reports are kept here.

## Adapter provenance

The [normalized adapter](../../tools/verify/extract_adapter.py) is a control only. `35e8ac5` introduced `note_amending_legs`, retained at the control pin `82bed04`. `406377f` replaced it with `note_cited_hrefs`. The values also changed. The former contains titles and supports matching a unique pair of amending-provision href and title. The latter contains citation targets. With that input the adapter requires an unambiguous shared amending-provision href in both directions before using link identifiers. Otherwise it falls back to structured year and number or an empty list. An explicit `--revision` identifies another export. Only the original pin receives the reviewed adapter exceptions.

## Direct comparison and controls

[Direct diff](../../results/astra/extract-direct/diff-summary.json) · [Manifest](../../results/astra/extract-direct/diff-manifest.json) · [Injected changes](../../results/astra/extract-direct/control.json) · [Adapter against v1](../../results/astra/extract-adapter/diff-summary.json) · [Original control](../../results/astra/extract-diff/diff-summary.json)

**All 8,890 files agree on core fields. In 8,825 files (99.27%) every compared field agrees.** The sole difference in the other 65 files is host scope. All 1,471,668 IDs, 1,505,119 provisions, 822,473 references, 186,767 notes and 3,425 direct Māori language marks join. All reference targets, sites and site statuses match. All 19,752 notes omitted from the old projection in jointly accepted documents have counterparts, as do the 851 in the formerly refused file.

The original run uses the `82bed04` adapter and Astra at `41a4de9`. The middle run keeps that adapter and updates only Astra’s reading to the published format. The direct run compares Claude at `11eefe3` against the same new Astra extract. Thus a change in the first two columns is attributable to the Astra migration. The final step includes both the change in Claude revision and the removal of the projection. The table counts all files. Missing means absent from Claude. Classes can overlap.

| Difference | Original | Adapter against v1 | Direct | Direct minus original | Cause and explanation |
|---|---:|---:|---:|---:|---|
| accepted-by-one-only | 1 | 1 | 0 | −1 | Adapter gap. SR 2016/225 admitted at `2078856`. |
| id missing | 5,863 | 5,863 | 0 | −5,863 | Adapter gap. Same refusal. |
| provision missing | 7,433 | 7,433 | 0 | −7,433 | Adapter gap. Same refusal. |
| ref missing | 3,025 | 3,026 | 0 | −3,025 | Adapter gap. Same refusal, including the newly counted linked quotation. |
| ref site differs | 155,831 | 475,001 | 0 | −155,831 | Adapter gap. The projected site is different from the identified enclosing target. |
| language record differs | 3,425 | 3,425 | 0 | −3,425 | Adapter gap. The old span lists lacked element identities. |
| note missing | 20,603 | 20,603 | 0 | −20,603 | Adapter gap. Provision histories and refusal. |
| note identifiers differ | 20,106 | 20,106 | 0 | −20,106 | Adapter gap. Full citation sequences replace projected identifiers. |
| note provision differs | 145 | 145 | 0 | −145 | Adapter gap. Nearest enclosing prov now agrees. |
| note titles differ | 450 | 450 | 0 | −450 | Adapter gap. All tagged titles retained. |
| note dates differ | 272 | 272 | 0 | −272 | Adapter gap. All tagged date strings retained. |
| file metadata differs | 898 | 898 | 0 | −898 | Scope choice. Explicit and effective root languages are separate. |
| provision label differs | 640 | 0 | 0 | −640 | Scope choice. All were schedule path restarts, resolved on the Astra side. |
| provision host differs | 2,726 | 2,726 | 2,726 | 0 | Scope choice. Non-operative material. |
| ref host differs | 447 | 447 | 446 | −1 | Scope choice. Both now exclude the struck reference. |
| **Total** | **221,865** | **540,396** | **3,172** | **−218,693** | All other classes, including unclassified, are zero. |

| Cause | Original | Adapter against v1 | Direct |
|---|---:|---:|---:|
| `adapter-gap` | 217,154 | 536,325 | 0 |
| `scope-choice` | 4,711 | 4,071 | 3,172 |
| `true-disagreement` | 0 | 0 | 0 |

The two adapter runs cover 8,889 jointly accepted files, with 204,692 and 523,222 differences in that population. The pinned historical replay verified all [29 hand checks](ASTRA7-CHECKS.md). The newer adapter input at `11eefe3` also projected successfully, using a unique shared href for 24,066 of 166,795 normalized history entries. Neither projection supplies the direct comparison.

### Non-operative material

The [comparator](../../tools/verify/extract_compare.py) joins outputs first. Its `--corpus` option checks the XML ancestry of each candidate scope change using file, record ordinal, element kind and ID. Only Claude-host and Astra-non-host pairs with a confirmed enclosing exclusion qualify. Without that evidence a direct host flip remains a true disagreement. The first two numeric columns include jointly excluded content. The last two count differences only.

| Outermost context | All provisions | All references | Provision host differs | Reference host differs |
|---|---:|---:|---:|---:|
| Convention end matter | 3,056 | 567 | 2,696 | 394 |
| Signature block | 27 | 75 | 27 | 52 |
| `skeleton="yes"` | 142 | 15 | 3 | 0 |
| Struck words | 0 | 1 | 0 | 0 |
| **Total** | **3,225** | **658** | **2,726** | **446** |

No direct difference required adjudication as a true disagreement. The full-copy control still detects one isolated change in every non-error class, including the site ID, for 27 true disagreements. The direct comparison retains Astra's historical classes and join keys for comparability. File name identifies a file, ID plus occurrence identifies an ID or note, and ordinal identifies other rows within a file and type. As a separate check, I compared the two streams line by line in order after the headers. **3,995,170 records were byte-identical.** Each of the other 3,172 rows matched the diff in the same position and differed only on `host`, including a check that its ordinal was unchanged.

## Reproduction

The archived ingest accepted 8,890 files with no refusals. Two separate extract runs were byte-identical across the manifest and all 736 gzip files (`diff -qr`, exit 0). The pinned validator with `--expect results/extract/manifest.json` exited 0 with zero problems. Only the published format, the recipe in the command docstring, the validator as a black box and generated output were used for the canonical comparison.

Run from this checkout with an offline corpus and the listed objects present. All derived streams and archives go to a fresh temporary directory.

```sh
set -e
C="$(cd <corpus> && pwd)"
T=$(mktemp -d)
mkdir "$T/claude" "$T/old" "$T/control"
git archive 11eefe3646c59213f56bbc3cfa8ca33d67dd3049 | tar -xf - -C "$T/claude"
chmod -R a-w "$T/claude"
git show 1b280c2:results/corpus/refusals.json > "$T/before.json"
(
  cd "$T/claude"
  python3 -B tools/ingest.py "$C/xml" --recursive --classification pco -o "$T/norm" --quiet
  for dir in extract rerun
  do
    python3 -B tools/extract.py "$T/norm" --manifest "$C/manifest.jsonl" -o "$T/$dir"
  done
  diff -qr "$T/extract" "$T/rerun"
  python3 -B tools/extract_check.py "$T/extract/manifest.json" --expect results/extract/manifest.json
)
python3 -B tools/verify/extract.py "$C" -o "$T/astra"
python3 -B tools/verify/extract.py "$C" --check
python3 -B "$T/claude/tools/extract_check.py" "$T/astra/manifest.json" --expect results/astra/extract/manifest.json
python3 -B tools/verify/extract_compare.py "$T/extract" "$T/astra" --corpus "$C" --previous-refusals "$T/before.json" --check
python3 -B tools/verify/extract_control.py "$T/astra" --check
git archive 82bed04 tools | tar -xf - -C "$T/old"
rc=0
python3 -B "$T/old/tools/ingest.py" "$C/xml" --recursive --classification pco --quiet -o "$T/oldnorm" || rc=$?
test "$rc" = 2
python3 -B tools/verify/extract_adapter.py "$T/oldnorm" -o "$T/adapter"
python3 -B tools/verify/extract_adapter.py "$T/oldnorm" -o "$T/adapter" --check
cmp "$T/adapter/extract-summary.json" results/astra/extract-diff/adapter-summary.json
python3 -B tools/verify/extract_compare.py "$T/adapter" "$T/astra" --corpus "$C" --previous-refusals "$T/before.json" -o results/astra/extract-adapter --check
python3 -B tools/verify/extract_adapter.py "$T/norm" -o "$T/new-adapter" --revision 11eefe3646c59213f56bbc3cfa8ca33d67dd3049
git archive 41a4de9 tools/verify tools/nzlaw results/astra/extract results/astra/extract-diff | tar -xf - -C "$T/control"
(
  cd "$T/control"
  python3 -B tools/verify/extract.py "$C" --check --jsonl "$T/draft.jsonl"
  python3 -B tools/verify/extract_adapter.py "$T/oldnorm" -o "$T/draft-adapter"
  python3 -B tools/verify/extract_compare.py "$T/draft-adapter" "$T/draft.jsonl" --previous-refusals "$T/before.json" --check --jsonl "$T/draft-diff.jsonl"
)
python3 -B tools/verify/extract_review.py "$C" --check --diff-stream "$T/draft-diff.jsonl"
```

For the negative site control, `python3 -B "$T/claude/tools/extract_check.py" "$T/draft.jsonl" --allow-missing file.lang` still reports **57,557 problems** at this pin. The first is act_public_1871_23, reference 1, non-target DLM128494. The positive run above uses no allowances.

## Dates and bilingual structure

The [amendment-date filter](CHAINS.md#astra9--dates-with-additional-text) recovered 41 dates. The [schedule-label controls](ALIGNMENT-CHECKS.md#astra9--schedule-labels) remove two differences among the 115 tagged pairs. The [twelve repeated-label cases](ALIGNMENT-CHECKS.md) are unchanged. AUDIT-7 found eleven mixed-status pairs and one all-live pair.

The full offline reruns used the same `C` and `T` as above. The pilot run used its 25 XML inputs and its JSON manifest. Run the checks from the checkout with the pilot set for the tests.

```sh
P=<pilot>
python3 -B tools/parity.py "$C/xml" --json "$T/parity.json" > "$T/parity.log"
python3 -B tools/amend.py "$C/xml" --manifest "$C/manifest.jsonl" --out "$T/amend" > "$T/amend.log"
python3 -B tools/verify/amendments.py "$C" --check
python3 -B tools/verify/timeline.py "$C" --pilot-xml "$P/xml" --check
python3 -B tools/verify/alignment.py "$C" --check
python3 -B tools/verify/scale.py "$C" --pilot-xml "$P/xml" --check
NZW_PILOT_DIR="$P" python3 -B -m unittest discover -s tests -p 'test_astra_*.py'
NZW_PILOT_DIR="$P" python3 -B -m unittest discover -s tests
```

## Verification on 15 December 2026

All 177 Astra tests passed with the pilot set. Full discovery passed **207 of 209**. The two failures are the [known shared fixture comparisons](REQUESTS.md#audit-6--synthetic-expectations-at-astras-launch-revision) in `test_pipeline`, for the generated report and golden faults. Those files remain for the integrator. The offline Claude ref was still `11eefe3` at the end of the checks.

All 18 Astra tools offering `--check` passed. The commands above cover the five extract tools, amendments, timeline, alignment and scale. The remaining nine replay earlier checks against their own pinned inputs. The older refusal counts refer to those revisions. The memory check completed 25 builds with none over target on macOS.

```sh
for tool in evidence repealed reuse
do
  python3 -B "tools/verify/$tool.py" "$C" --check
done
for tool in round6 round5 queue review
do
  python3 -B "tools/verify/$tool.py" "$C" "$P/xml" --check
done
python3 -B tools/verify/failclosed.py 79fb26a "$C" --pilot-xml "$P/xml" --check
python3 -B tools/verify/memory.py 79fb26a "$P/xml" --unsplit 1edf99b --split-done --check
```
