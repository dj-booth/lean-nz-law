# Independent checks over the in-force XML snapshot

Structural checks only, never legal advice.

The independent resolver found **72 host intrefs and 1 host extref** with a missing ID and an identifiable loaded work. Reproduce with `jq '.results["host.intref"].truly_absent, .results["host.extref"].truly_absent' results/astra/dangling-baseline.json`. These are link occurrences. Absent IDs do not establish an error in the law.

[Methods and limitations](FULL.md) · [Requests for the pipeline owner](REQUESTS.md) · [Results](../../results/astra/)

All commands run offline from the checkout. Set the paths once. The build commands below regenerate the JSON. The adjacent jq commands read the saved observations. Rerun times and peak memory will vary.

```sh
C="$HOME/lean-nz-law-context/corpus"
P="$HOME/lean-nz-law-context/pilot/xml"
R=results/astra
```

## Input and resource measurements

The manifest lists 35,913 works. All 8,890 downloaded files matched their hashes and parsed, comprising 2,992 public Acts and 5,898 PCO instruments. Electoral Amendment Regulations 2001, secondary-legislation_pco-drafted_2001_007, is in force with XML unavailable (HTTP 404). It contributes no defect. The recount found zero lexical differences.

```sh
python3 tools/verify/scale.py "$C"
jq '{manifest_works,files,groups,errors,missing_downloads,unexpected_or_changed,unavailable}, .checks.recount.mismatches' "$R/scale.json"
```

| Original check | Files | Seconds | Peak RSS in bytes | Saved measurement |
|---|---:|---:|---:|---|
| Recount | 8,890 | 31.141 | 354,861,056 | `jq '[.checks.recount.totals.files,.checks.recount.elapsed_seconds,.checks.recount.peak_rss_bytes]' "$R/scale.json"` |
| Te reo parity | 8,890 | 14.839 | 161,759,232 | `jq '[.checks.parity.totals.files,.checks.parity.elapsed_seconds,.checks.parity.peak_rss_bytes]' "$R/scale.json"` |
| Amendment chain | 8,890 | 34.563 | 490,864,640 | `jq '[.checks.amend.totals.files,.checks.amend.elapsed_seconds,.checks.amend.peak_rss_bytes]' "$R/scale.json"` |

The original screens preserve the pilot definitions. Use the dedicated reports below for classification. The parity screen now has additional pairing rules. The resolver now separates excluded sites, non-unique targets and uncertain external ownership.

## Census

The XML contains 1,471,668 id attributes, 214,244 intrefs, 294,893 extrefs and 59,211 leg-title elements, of which 59,209 have href. Compared with the 25-Act pilot, the corpus adds 54 element names, 51 attribute names and 280 element/attribute combinations. All new values, including identifiers, are indexed by markup.json.

```sh
python3 tools/verify/census.py "$C" "$P"
jq '.totals' "$R/census.json" "$R/target-ids.json"
jq '[.pilot_files, (.new_elements|length), (.new_attributes|length), (.new_element_attributes|length)]' "$R/markup.json"
```

## Reference resolution

Of 199,865 host internal links, 108 have an ID found only in another work. The resolver keeps these separate from the 72 missing IDs. Of 157,517 host external links, 1 meets the strict absence rule and 9,465 remain undetermined. Unmarked sites without provision labels remain eligible. Nonhost and deletion-marked sites have separate denominators. The stratified [sample](../../results/astra/absent-sample.json) contains 50 host occurrences. Each excerpt shows the context before, at and after the start tag.

```sh
python3 tools/verify/baseline.py "$C"
jq '.totals,.results,.evidence,.direction_mismatches' "$R/dangling-baseline.json"
jq '.rows|length' "$R/absent-sample.json"
```

## Duplicate keys

There were 0 duplicate ID groups within an instrument. Across instruments the original recount found 146 shared ID strings. The language-aware screen found 26 repeated host provision-label groups, including 10 body groups. Another 169 labels occur only as an en and mi-NZ pair, including 116 in bodies. Some same-key groups have untagged parallel text signals. XML language attribution is preserved.

```sh
python3 tools/verify/duplicates.py "$C"
jq '.totals,.affected,.possible_untagged_parallel' "$R/duplicates.json"
jq '.checks.recount.totals.shared_ids' "$R/scale.json"
```

## Te reo Māori

There are 3,425 direct mi-NZ tags in 38 instruments. The full screen compared 115 pairs of groups. It recorded structural differences in 25 instruments, matching compared groups in 11 and no supported pairing in 2. The latter are the Public Audit Act and Te Awa Tupua. Untagged prose is outside these totals. Differences can arise from heading placement, list order, paragraph breaks and translation layout.

```sh
python3 tools/verify/parallels.py "$C"
jq '{explicit,instruments,pairs,outcomes}, (.per_instrument[]|select(.outcome=="undetermined")|.title)' "$R/parity.json"
```

## Inactive targets and history notes

The manifest check associated 1,706 host extrefs and 3,291 host leg-title elements with repealed works. Of these, 540 and 357 respectively are under explicit transitional or savings headings. The other 1,166 and 2,934 remain undetermined. No staleness was established. The two element counts can describe the same citation. Revocations, legacy links and historical mentions are separate.

```sh
python3 tools/verify/chains.py "$C"
jq '.status["host.extref"],.status["host.leg-title"],.inactive_context["repealed.host.extref"],.inactive_context["repealed.host.leg-title"]' "$R/chains.json"
```

The checker read 186,767 history notes and 185,598 amending-leg elements. In 3,375 notes, 3,386 nonempty name occurrences had no normalized title match. Of these, 1,577 matched by annual number and 19 by loaded href. Another 1,243 missed both title and number, and 303 cited local or private series outside the manifest. Those last two categories span 1,544 notes. The remaining 241 title-only cases and 3 conflicts are undetermined.

```sh
jq '.history,.unmatched_title' "$R/chains.json"
```

## Verification

```sh
python3 tools/verify/validate.py "$C" "$P"
python3 -m unittest discover -s tests -p 'test_astra_*.py'
```

The validator checks the source bytes, coverage, counts, pilot delta including every expanded value, absence evidence, sample windows and inactive-work statuses. This work makes no claim about the correctness of the kernel, effective legal status beyond the manifest, translation fidelity or legal meaning.

Earlier pilot documentation remains available for [fetching](FETCH.md), [wording](WORDING.md), [mutations](MUTATION.md), [parity](PARITY.md), [recounting](RECOUNT.md) and [amendment history](AMEND.md).
