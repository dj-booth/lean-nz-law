# ASTRA7 · Independent parser coverage

Paths in angle brackets (`<pilot>`, `<corpus>`, `<local>`) are local folders outside the repository: the 25-document pilot, the downloaded corpus, and other local files.

**Historical adapter control at `41a4de9`.** Use [the published v1 replay](ASTRA9.md) for the current extract. The commands below use the tools and results from `41a4de9`.

Structural checks only, never legal advice. The source is the offline PCO in-force snapshot of 14 December 2026. The 8,890 downloaded versions comprise 2,992 public Acts and 5,898 PCO-drafted instruments. The manifest's unavailable Electoral Amendment Regulations 2001 have no XML in this snapshot.

**Core agreement is 100% of jointly accepted files. Agreement across all compared fields is 13.7%.** The largest difference is the enclosing site ID. The adapter exposes a narrower set of sites in Claude's normalized JSON. All 155,831 affected references still agree on reference ID, kind, href and site status.

| Measure in jointly accepted files | Count | Denominator | Rate | Interpretation |
|---|---:|---:|---:|---|
| Core agreement | 8,889 | 8,889 files | 100% | All ID, provision and reference keys and core fields agree |
| Representation agreement | 1,214 | 8,889 files | 13.7% | No difference in any compared field |
| Reference site ID differs | 155,831 | 819,447 references | 19.0% | Adapter gap in enclosing site information |
| Provision host differs | 2,726 | 1,497,686 provisions | 0.18% | Scope choice for non-operative content |
| Provision label path differs | 640 | 1,497,686 provisions | 0.04% | Scope choice for numbering inside schedules |
| Reference host differs | 447 | 819,447 references | 0.05% | Scope choice for non-operative content |

Core fields cover ID kind and target class, provision identity, printed label, status, direct deletion marker and effective language, plus reference ID, kind, href and site status. This agreement includes all 7,608 newly admitted files. Representation also covers file metadata, direct language marks, notes, both host flags, paths and site IDs. Of the 7,675 files with differences, **7,569** differ on host, path or site and **106** differ only in metadata, language marks or notes. Row classes can overlap. The rates measure structural differences and do not estimate parser error rates.

**Comparison limit.** This control uses draft v1 and [an adapter](../../tools/verify/extract_adapter.py) over the normalized JSON from `82bed040fb02b989d4c291f1ff788de32863bc65`. At the ASTRA8 offline check, `origin/claude/pilot-real-data` was `406377fa796d7b69247a365fd1ead91f474d1990`. Neither `docs/EXTRACT-FORMAT.md` nor `tools/extract.py` was present. The direct comparison and its delta from this control remain unmeasured. Gaps in the adapter, particularly per-element language and complete history lists, cannot establish parser errors.

The intervening corpus reconciliation at `5fcdf53` reports 8,889 joined files. The build report at `85be3cf` covers 17,794 modules. The `406377f` notes describe changed normalized citation fields, including `note_amending_legs`, which the adapter uses. The control stays pinned to its original ingest.

[Adapter totals](../../results/astra/extract-diff/adapter-summary.json) · [Difference summary](../../results/astra/extract-diff/diff-summary.json) · [Difference manifest](../../results/astra/extract-diff/diff-manifest.json) · [29 XML hand checks](ASTRA7-CHECKS.md) · [Source contexts](../../results/astra/extract-diff/review.json)

## Population and definitions

The [Astra reader](../../tools/verify/extract.py) checks the manifest file set and every SHA-256. It uses ElementTree with no vocabulary gate. A malformed file gets a file row and a parse reason. An integrity failure stops the run. Claude's archived ingest ran twice with identical normalized output, exit 2 and a single refusal. The earlier refusal list at `1b280c259f95507f3afd1b1bba02737c6aa433dd` supplies the 7,609 exact filenames for the admission comparison. One remains refused and 1,281 were already admitted.

| Measure | Astra, all 8,890 | Claude, 8,889 normalized |
|---|---:|---:|
| Accepted | 8,890 | 8,889 |
| ID occurrences | 1,471,668 | 1,465,805 |
| Target / non-target | 419,674 / 1,051,994 | 417,964 / 1,047,841 |
| All provision records | 1,505,119 | 1,497,686 |
| Host / non-host provisions | 1,142,506 / 362,613 | 1,137,799 / 359,887 |
| Host prov / subprov / label-para | 218,938 / 367,257 / 556,311 | 217,886 / 365,081 / 554,832 |
| Host prov with empty label | 369 | 369 |
| Host provision en-NZ / mi-NZ | 1,139,546 / 2,960 | 1,134,839 / 2,960 |
| References, all contexts | 822,472 | 819,447 |
| Host / non-host references | 478,260 / 344,212 | 476,609 / 342,838 |
| History notes / projected provision histories | 186,767 | 166,164 |
| Direct mi-NZ elements | 3,425 | unavailable in normalized JSON |

Astra finds **1,471,522 distinct ID strings**, matching the auditor's full-corpus index. The 146 surplus occurrences stay in the extract. Target kinds are the [census structural kinds](../../tools/verify/census.py), head6 and the root, regardless of host. All other IDs are non-target. No element is marked unparsed in this snapshot.

The auditor's raw figures for four elements count occurrences **with an ID**. Counting every element accounts for the apparent discrepancy. No label or ID is manufactured for an anonymous element.

| Element | All XML elements | With id | Without id |
|---|---:|---:|---:|
| prov | 253,532 | 253,485 | 47 |
| intref | 214,244 | 202,344 | 11,900 |
| extref | 294,893 | 229,980 | 64,913 |
| amending-provision | 176,618 | 171,165 | 5,453 |
| history-note | 186,767 | 186,766 | 1 |

Astra emits every prov, including 406 with empty labels across both contexts. It emits subprov and label-para only with nonempty direct labels, respectively 472,781 of 580,866 and 778,806 of 781,144. The path contains every nonempty provision label in ancestry order. Unnumbered wrappers add no step. Host status is independent of deletion. The outermost inactive status prevails, with revoked grouped under repealed and spent under expired. The direct deletion-status remains available separately. Effective language inherits from the nearest xml:lang and defaults to en-NZ. Root language and language rows preserve explicit attributes.

Astra treats enacting front matter as host. The [exclusions](../../tools/verify/extract.py) cover amendment and quotation contexts, history, examples, editorial matter, skeletons, struck words, cover, explanatory notes and end matter. Inserted words inherit their enclosing context. A reference site is the nearest emitted provision or structural site from the reader's SITES set. This can give a null site ID even with an identified outer provision. Site status follows the effective status at the reference.

The 15 December host decision places four contexts in a separate **non-operative** class within non-host. The [extract summary](../../results/astra/extract/extract-summary.json) counts all occurrences, including material both readers exclude. The outermost of the four contexts wins. The last two columns count only rows where Claude marks the element host and Astra excludes it.

| Non-operative context | All provisions | All references | Provision host differences | Reference host differences |
|---|---:|---:|---:|---:|
| Convention end matter (`conv.end`) | 3,056 | 567 | 2,696 | 394 |
| Signature block | 27 | 75 | 27 | 52 |
| `skeleton="yes"` | 142 | 15 | 3 | 0 |
| Struck words | 0 | 1 | 0 | 1 |
| **Total** | **3,225** | **658** | **2,726** | **447** |

### Counting Māori language

- In the 8,889 normalized files, select host rows in `provisions` with a nonempty `maori_spans` list. Sum the list lengths for **4,649 spans**, count each qualifying row once for **3,001 provisions** and count distinct source files for **37 files**. Of those provisions, 41 have effective language en-NZ.
- Across all 8,890 Astra files, select `type == "provision"` and `lang == "mi-NZ"`, including inherited language. The result is **2,976 rows in 36 files**, comprising 2,960 host and 16 non-host. The same filter on the adapter's combined host and non-host rows gives the same counts.
- Select `type == "lang"` for **3,425 elements in 38 files** with a direct mi-NZ declaration. These include elements outside provisions. Act 2001/10 has one such mark on a schedule paragraph outside the host provision spans.

### Reference coverage

| Reference kind | Astra | Claude | Difference |
|---|---:|---:|---:|
| extref | 294,893 | 294,327 | 566 |
| intref | 214,244 | 212,828 | 1,416 |
| amending-provision | 176,618 | 175,765 | 853 |
| leg-title | 59,211 | 59,021 | 190 |
| atidlm:link | 51,609 | 51,609 | 0 |
| term | 25,556 | 25,556 | 0 |
| pageref | 340 | 340 | 0 |
| resourcepair | 1 | 1 | 0 |
| **Total** | **822,472** | **819,447** | **3,025** |

All differences in this table come from **SR 2016/225**, version 2026-09-04. At byte 1,892,674, quote.in DLM6955623 has href DLM6174502 under insertwords and citation in form DLM6953109. Claude gives `unread-href`. Astra records the ID and counts this sole href outside the reference vocabulary separately. It does not infer a reference kind. The file contributes 5,863 IDs, 7,433 provisions, 3,025 reference elements and 851 notes. Its rejection explains all one-sided IDs, provisions and references.

All occurrences of the named reference elements count, including empty hrefs. The 51,609 Arbortext links in 2,025 files use the sole namespaced resourcepair's targetXmlId. Claude identifies every one as `link-metadata-only`. The pair belongs to the link and adds no second row. One standalone unqualified resourcepair in 2014/179 is a separate record. No target locator was opened.

## Differences by cause

Each diff row has one `cause`. The [summary](../../results/astra/extract-diff/diff-summary.json) gives totals in `cause`, shared counts in `cause_both_accepted` and the breakdown in `cause_by_class`.

| Cause | Both accepted | Refusal and its records | All | What it covers |
|---|---:|---:|---:|---|
| `adapter-gap` | 199,981 | 17,173 | 217,154 | Site ID, direct language tags, provision-history projection and absent normalized output |
| `scope-choice` | 4,711 | 0 | 4,711 | 3,173 host boundaries, 640 path restarts and 898 root-language defaults |
| `true-disagreement` | 0 | 0 | 0 | Changes unexplained by the reviewed projection or scope rules |
| **Total** | **204,692** | **17,173** | **221,865** | Class occurrences |

For SR 2016/225, the ingest gate produced no normalized document. We count the acceptance difference and 17,172 unavailable rows as adapter gaps and show them separately. They reflect a single refusal. The shared-file comparison excludes them.

The cause rules apply only to the pinned normalized adapter. The XML review checks the ancestry of every host difference and every schedule path restart. Site ID differences are distinct from changes in site status. Projected note identifiers can omit or reorder citations. A new identifier, a changed printed label or a changed href counts as a true disagreement. Zero observed true disagreements describes this control only.

## Disagreements by class

“Missing” means absent from Claude's side. “Extra” means present only there. Each changed class gets a row, so a key can appear more than once. Both columns on the right are subsets of the jointly accepted files. A refusal and its one-sided records contribute only to All.

| Class | All | Both accepted | Newly admitted | Previously admitted |
|---|---:|---:|---:|---:|
| accepted-by-one-only | 1 | 0 | 0 | 0 |
| file metadata differs | 898 | 898 | 760 | 138 |
| id class differs | 0 | 0 | 0 | 0 |
| id extra | 0 | 0 | 0 | 0 |
| id kind differs | 0 | 0 | 0 | 0 |
| id missing | 5,863 | 0 | 0 | 0 |
| language record differs | 3,425 | 3,425 | 804 | 2,621 |
| note dates differ | 272 | 272 | 229 | 43 |
| note extra | 0 | 0 | 0 | 0 |
| note identifiers differ | 20,106 | 20,106 | 19,328 | 778 |
| note missing | 20,603 | 19,752 | 10,569 | 9,183 |
| note provision differs | 145 | 145 | 104 | 41 |
| note titles differ | 450 | 450 | 295 | 155 |
| provision extra | 0 | 0 | 0 | 0 |
| provision host differs | 2,726 | 2,726 | 2,639 | 87 |
| provision identity differs | 0 | 0 | 0 | 0 |
| provision label differs | 640 | 640 | 91 | 549 |
| provision language differs | 0 | 0 | 0 | 0 |
| provision missing | 7,433 | 0 | 0 | 0 |
| provision status differs | 0 | 0 | 0 | 0 |
| ref extra | 0 | 0 | 0 | 0 |
| ref host differs | 447 | 447 | 427 | 20 |
| ref href differs | 0 | 0 | 0 | 0 |
| ref id differs | 0 | 0 | 0 | 0 |
| ref kind differs | 0 | 0 | 0 | 0 |
| ref missing | 3,025 | 0 | 0 | 0 |
| ref site differs | 155,831 | 155,831 | 86,806 | 69,025 |
| unclassified | 0 | 0 | 0 | 0 |
| **Total** | **221,865** | **204,692** | **122,052** | **82,640** |

All 1,465,805 ID keys, 1,497,686 provision keys and 819,447 reference keys join in the shared population. Of 7,608 new files, 6,575 have at least one difference. Of 1,281 previously admitted files, 1,100 do. Counts include representation differences even when the underlying content agrees.

### What the source shows

- **Host scope.** All 3,173 host differences fall in the non-operative class above. The [hand checks](ASTRA7-CHECKS.md) include a full schedule in conv.end, a form signature and the struck link.
- **Sites.** The 155,831 site differences concern only site ID. Site status always agrees. Common Claude-to-Astra changes are null to schedule (32,084), end to end.reprint-note (31,793), and schedule to schedule.amendments.group2 (31,326). Both readers exclude all 22,058 references in explnote and 5,729 in promulgation. Of these, 21,829 and 5,729 respectively differ on site. Among Arbortext links 8,693 differ on site and 13 on host. The classes can overlap.
- **Provision paths.** All 640 label-class differences concern paths inside schedules across six files. In Act 1998/115 an inserted Schedule M sits under 2(2). Claude restarts the label path at 1 and Astra records 2/2/1. No printed label differs.
- **Language.** Claude reports en-NZ for 898 roots lacking an explicit attribute. Astra records null there. The adapter cannot recover element identities from span text, so all direct marks appear as differences. All effective provision languages match.
- **Note coverage.** Astra records every history-note. It attaches the nearest enclosing prov ID, or null, without inferring the subject from prose. Among jointly accepted files, 19,752 notes lack an adapter row. Of these 19,077 have no enclosing prov ID and 675 have one. For the 145 attachment differences the adapter reports null in 99 and a different ID in 46. Check 18 illustrates an inserted section inside an amending section.
- **Identifiers, titles and dates.** Astra preserves ordered annual citations, including repeats, (P), (L), SR, SL and LI, along with all tagged amending-leg titles and amendment-date strings. The adapter uses normalized note identifiers from a link only for a unique href and title match in both directions (23,645 notes). Otherwise it uses structured year and number (121,417) or an empty list (21,102). It avoids rereading note prose. Of the 20,106 differences, 6,763 are single SL citations, 6,546 SR, 6,059 LI, 168 local, 73 private and 497 multiple. The adapter projects only the structured single title and date. Multiple tags account for 442 title and 268 date differences. The remaining eight and four involve empty fields. These counts measure information available through the projection.

## Draft format and reproducibility

The extract contains 3,998,342 lines including one header, split into 742 pages. Adding the cause field grew the diff from 131 to 135 pages. Starting with ASTRA8, Git holds manifests, summaries, the control and the source review. The 873 gzip files from `0d10dbb` remain in history. The release directories under `results/astra` now omit regenerated pages.

Each manifest records the page order, line counts and SHA-256 hashes for gzip and plain JSONL. Both sizes are below 1 MB per page. With `--check`, the reader and comparator regenerate each page and verify its line count and uncompressed SHA-256, so gzip encoder differences across platforms are harmless. If any gzip files are present, the check also requires a complete set with matching compressed sizes and hashes. The review accepts a fresh JSONL stream and verifies each page against the committed diff manifest before parsing it. Truncated, changed or trailing data fails the check. No provision prose, span text or raw note body is exported.

The header gives format `nzlaw-extract`, version 1, parser, parser_revision and corpus_files. Astra's revision is the SHA-256 of its reader source. Version filenames are unique in this corpus. Rows sort by filename, type and one-based ordinal within type. The [classifier](../../tools/verify/extract_compare.py) accepts a directory, its manifest, or a plain or gzipped JSONL stream. A file has one key. ID and note keys use ID and occurrence, including null. Their ordinals preserve provenance across reordered lists. Provisions, references and direct language tags join by ordinal. A change in sequence can affect subsequent keys. The adapter restores provision order by following the normalized tree and checking the host and non-host lists against it. Separate classes cover remaining fields such as site, title and date. Unknown differences fail the run.

[The full-copy control](../../results/astra/extract-diff/control.json) injects one isolated change in every non-error class. The comparator identifies all 27 as `true-disagreement` exactly once. Only the acceptance change falls outside the shared population. The negative unit tests reject unexpected fields and exercise mixed projection, scope and substantive changes.

Run from the checkout with Python 3. The archive and generated comparison input stay in temporary storage. The following commands use no network.

```sh
set -e
C=<corpus>
T=$(mktemp -d)
R=results/astra
mkdir "$T/claude"
git archive 82bed040fb02b989d4c291f1ff788de32863bc65 tools | tar -x -C "$T/claude"
git show 1b280c259f95507f3afd1b1bba02737c6aa433dd:results/corpus/refusals.json > "$T/before.json"
rc=0
python3 -B "$T/claude/tools/ingest.py" "$C/xml" --recursive --classification pco --quiet -o "$T/norm" || rc=$?
test "$rc" = 2
python3 -B tools/verify/extract.py "$C" --check --jsonl "$T/astra.jsonl"
python3 -B tools/verify/extract_adapter.py "$T/norm" -o "$T/adapter"
cmp "$T/adapter/extract-summary.json" "$R/extract-diff/adapter-summary.json"
python3 -B tools/verify/extract_compare.py "$T/adapter" "$T/astra.jsonl" --previous-refusals "$T/before.json" --check --jsonl "$T/diff.jsonl"
python3 -B tools/verify/extract_control.py "$T/astra.jsonl" --check
python3 -B tools/verify/extract_review.py "$C" --check --diff-stream "$T/diff.jsonl"
python3 -B -m unittest discover -s tests -p 'test_astra_*.py'
```

The optional `--jsonl` output must be a new file. For local gzip pages omit `--check` and use fresh `-o` directories under the temporary directory. Review of a complete stored diff still works without `--diff-stream`. The original 29 checks passed on a fresh `git archive` of `0d10dbb` with its stored pages. A comparison without `--previous-refusals` omits the historical split. The source review is specific to this snapshot and adapter.

### ASTRA8 plan for the direct comparison (completed in [ASTRA9](ASTRA9.md))

Reconcile names, keys, ordering and null conventions with the published specification before using the new output. The comparator checks the exact field names of the header and every row on each side independently. A missing or extra field stops the comparison with the source, line, record type and field names, even when both readers use the same unexpected spelling. Keep the adapter control intact. Compare the canonical output against the same Astra input with the same refusal baseline in a separate output directory, then report the changes in acceptance, class counts and shared-file agreement.

## PCO fallback record

Coverage of 8,889 exceeds 8,800. No DTD fallback was run. The [PCO XML page](https://www.legislation.govt.nz/learn-more/legislation-data/xml-data/) links the 285-page LENZ DTDs guide of September 2015 and the [DTD archive](https://assets.ctfassets.net/hb0zmgb5uir1/6SuqRcv9eNUyacNPxZKyUd/5fbbafa1e17550dd783ae3e494de0ab5/New_Zealand_legislation_XML_DTD.zip). The auditor saved guide.pdf, dtd.zip and dtd/ under `/workspace/nz-law-data/schema/`. No DTD-specific licence was stated. The site describes other Crown copyright material as CC BY. No schema material was copied into the checkout.

The auditor's approximate screen reported 13 of 184 corpus names absent from the declarations, including Arbortext atict and atidlm names plus delete, info, metadata, resourcepair, table and user. A future verification would expand parameter entities by document type and compare names in both directions. This run makes no independent DTD coverage claim.
