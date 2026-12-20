# Independent full-corpus checks

Paths in angle brackets (`<pilot>`, `<corpus>`, `<local>`) are local folders outside the repository: the 25-document pilot, the downloaded corpus, and other local files.

Structural checks only, never legal advice.

Run from the checkout with Python 3 and the standard library. Set the paths once.

```sh
C="<corpus>"
P="<pilot>/xml"
R=results/astra
python3 tools/verify/scale.py "$C" --pilot-xml "$P" --check
```

The driver verifies every downloaded version and SHA-256, records every parse error with the file and innermost open element, and stops before reporting partial counts. The in-force Electoral Amendment Regulations 2001 have XML unavailable (HTTP 404). That is a coverage limit. The input is the downloaded snapshot and manifest only.

[scale.json](../../results/astra/scale.json) records preflight, the original A5, A4 and A6 screens, the five full-corpus reports and validation. Omit `--check` to refresh the saved counts and print resource observations. The check rebuilds in temporary storage, compares the corpus JSON file set (excluding revision-specific `review-claude-<sha>.json` reports) and requires byte equality for each data report. The same rule applies to scale.json. Both modes check live resource bounds. For each fresh process the clock covers enumeration and analysis. Peak resident bytes use getrusage, with platform-specific units. Preflight runs separately. File-backed SQLite holds the large indexes. Each worker reads one instrument at a time. Timings vary by machine.

A5 retains the pilot host rules and vocabulary for comparison, including the historical key other-pilot-act for another loaded instrument. Its regex pass independently counts reference tags, href attributes on those tags and history notes. A5's first-owner lookup and A6's review rows are diagnostics. Ambiguous owners, historical versions, non-calendar as-at values and nonstandard repeal notes require separate interpretation. The A4 pilot screen is limited to its original pairing rules. See the dedicated checks below for full-corpus classifications.

## Census and vocabulary

```sh
python3 tools/verify/census.py "$C" "$P"
jq '.totals' "$R/census.json" "$R/target-ids.json"
jq '{new_elements,new_attributes,new_element_attributes,new_values,distinct_new_values,large_values}' "$R/markup.json"
```

Each per_instrument key is a manifest work_id. Zip its vector with columns. census.json counts tag occurrences everywhere, including embedded and non-operative text. ids counts id attributes. leg-title@href counts linked titles. mi-NZ counts direct xml:lang attributes, including nested ones. target-ids.json restricts the requested kinds to elements with id.

Expat reads source qualified names and attribute strings, including namespace declarations. markup.json compares the two sets of element names, attribute names, element/attribute pairs and distinct values per attribute name. Sets of at most 100 values are inline. For larger sets, large_values gives the distinct count, total occurrences, ten most frequent additions with counts and a SHA-256 of all sorted value and count pairs. Ties use lexical order. The validator recounts the original attribute strings, checks the digest and checks the top ten. The full lists stay outside the checkout.

For a complete UnknownMarkup inventory, add `--full-values "$C/../astra/value-pages"` to the census command and use an empty output directory for those pages. Combine the resulting values-*.json rows with new_values. Each row holds the attribute and a value or range. A string represents itself. A tuple of prefix, width, first and last represents exactly the inclusive decimal range with zero padding. Use tools/verify/census.py decode to expand. This is a vocabulary difference. A new identifier or date by itself says nothing about parser support.

## Independent reference baseline

```sh
python3 tools/verify/baseline.py "$C"
jq '{totals,results,evidence,absent_from_corpus,moved_from_host,preferred_nonembedded,direction_mismatches}' "$R/dangling-baseline.json"
jq '.rows[]' "$R/absent-sample.json" "$R/extref-sample.json"
```

Add `--details "<local>/astra/b3.jsonl"` for every individual decision outside the checkout. Indexing and resolution each scan every document. The label and excerpt checks revisit selected files. No pipeline or kernel data is used. This is a snapshot check, including references lacking labelled ancestors. All intref and extref occurrences are accounted for.

* The host split excludes the A5 BLOCKS, skeleton.reg, explanatory notes, legislative history, reprint indexes, readers' notes, embedded material, end, promulgation, issue-authority, conv.end and signature-block. Earlier exclusions take priority within end matter so moved_from_host isolates the new exclusions. The deleted_site bucket retains otherwise host references under deletion-status. The rest are nonhost. A5 retains its older split for comparability. The sites field records the exclusion reason.
* Lookup uses literal href and id. Internal references require a local match. An ID found only elsewhere is a separate direction mismatch. External references search every file, including the source. For multiple candidates, prefer a unique non-embedded target. All other ties stay undetermined. An unambiguous hit is classified first by quotation or amendment (including embedded skeletons, positive quote, true in.amend and struck words), then inherited deletion status, then membership in the census target kinds. Consolidated insertwords inherit their surrounding context. An enclosing amendment or quotation still excludes them. Other IDs include roots. Raw revoked and spent remain separate. Direction counts overlap the outcome counts.
* A missing external ID has an identifiable owner only with evidence. Use a unique linked root or a unique normalized manifest title in the same NZ citation. A suffix after “of [the]” must match a complete title. Multiple titles, conflicting owners, URLs, missing hrefs and insufficient context remain undetermined. outside.absent means the explicit title is absent under this matching rule. Historical aliases and renamings remain possible. Known outside-work rows record scope.kind, work_id, outcome, evidence, manifest status, group, fetch state and count. Agency drafting and XML unavailable are distinct coverage limits.
* truly_absent requires a nonempty href missing from the entire ID index and either an internal link or an external citation with one identified loaded root. It asserts absence of that ID from this snapshot only. The separate truly_absent.loaded_owner outcome records a missing external ID in a work identified by title alone. The absent_from_corpus dimension counts all nonempty extref hrefs missing from the index, including URLs, unknown owners and outside works. The extref-sample.json hand check rotates over owner, source file and outside status for the three respective strata, ordering values by SHA-256. The sample's id field is the source attribute.
* The absent-sample.json round-robin sample stratifies host occurrences by link kind, source group and site, ordered by a deterministic SHA-256 within strata. Since the XML is often minified, the three excerpt lines show the preceding context, exact start tag and following context at the Expat byte offset, with line breaks flattened. In the sample id is the searched target (href), reference_id is the optional source id and ordinal is one-based within the kind and file. The complete absent pages and optional details use id for the source attribute. Instrument pages contain work_id followed by lists of scope.kind, outcome and count.

For missing IDs, the evidence includes the reference text and the enclosing citation's unit and schedule number where available. A section or regulation uses body numbering. A clause can be a provision, a clause heading or a schedule list item. Parts and articles may be head elements. The match is at the labelled parent, so 14(2) tests section 14. Candidates omit quoted and nonhost structures and include inherited deletion markers. A bare number can use a shared introducer such as “Article 7 or 14”. Unparsed references are undetermined. A label without an ID stays visible.

A probable intref hint means that the matched number uses a different numbering scope, as when an agreement clause shares a number with a body section. Multiple candidates retain individual scope flags. Empty matches concern the supported XML labels only. These hints cannot resolve a historical citation or validate any inferred correction.

## Duplicate keys

```sh
python3 tools/verify/duplicates.py "$C"
jq '{totals,affected,possible_untagged_parallel}' "$R/duplicates.json"
```

IDs cover the entire document. Provision numbers are nonempty direct prov labels, normalized for NFC, whitespace and U+FEFF. Body sections share the work's numbering space across Parts. Elsewhere schedules, Parts, subparts, head levels, forms, conventions and table entries scope the key. Unnumbered containers use document position. Parallel schedule and Part prefixes are normalized. Group counts represent repeated keys, regardless of multiplicity. Unlabelled article, convention and alternative headings also open local scopes for following siblings, up to the next peer or higher heading. A generic Clause label with a code such as A1 before a dash in the heading takes that code into its key. Bracketed clauses with the same label separated by “or” are reported as alternatives.

Within-language keys inherit xml:lang, defaulting to en. One en and one mi-NZ occurrence alone form parallel_only. The host groups exclude deleted and nonhost sites. includes_excluded separately shows raw collisions involving those sites and can overlap host groups. A per_instrument row gives kind, group, scope, key and occurrences by language, including the one-based element position. Absent works in this map have zero groups.

The Mokomoko Act has parallel-looking untagged runs. The Rua Kēnana Act's LMS215387 has a mi-NZ subprov and an unmarked provision. possible_untagged_parallel records the signals on same-language pairs and excludes them from within_language while retaining the inherited XML language. Whether numbering is erroneous remains undetermined.

## Full te reo Māori screen

```sh
python3 tools/verify/parallels.py "$C"
jq '{instruments,explicit,pairs,outcomes,classes}' "$R/parity.json"
jq '.per_instrument | to_entries[] | [.key,.value.title,.value.outcome,.value.undetermined]' "$R/parity.json"
```

This screen lists all instruments with direct mi-NZ tags. It does not promote the A4 prose heuristic to a language annotation. Untagged texts, including the Treaty and Mokomoko, remain outside this denominator.

Compare candidate runs identified by matching language headings, a repeated leading label and mi-NZ markers, or a change of language with a layout cue. Units include Parts, schedules, preambles, subsections, paragraph lists, explanatory material and parallel table columns. A switch heading starts the next run, including a heading typeset as an unnumbered subprovision. A heading reading “Te reo Māori” inside a numbered sequence may be topical. Explicit “Te reo Māori” and “English” switches require a leading heading and a fresh sequence or unnumbered material. For number restarts and language runs the side with more markers is treated as Māori. A numbering restart can retain individual unmarked nodes, as in Rua Kēnana section 8. tag_exceptions shows differences between the run and the direct unit tags. An isolated marker without a supported pair is undetermined. Pairing is a layout heuristic. A tagged ancestor can contain both languages and a marked cell can occur in the opposite column.

Each comparison gives source anchors and counts by kind. A generated tag#position locator is one-based in document order. Paths use the nearest numbered ancestors and the occurrence of each repeated label. The comparison ignores history and notes. The four classes can overlap in one instrument.

* Numbered structure compares sibling label sequences after stripping surrounding quotation marks and parentheses. For a constant offset between consecutive runs of the same length, record one difference and align corresponding descendants. Other changes compare descendants of common labels only. Definitions form an unordered multiset of structural shapes per numbered parent. Sorting the shapes retains multiplicity without assuming translated terms share alphabetical order. It cannot verify which term corresponds to which translation.
* Headings include heading, crossheads, preamble.headlev elements and unlabelled heading-only subprovisions. Evidence pairs the number of preceding labelled children with the heading kind.
* Paragraph breaks record the number of preceding labelled children at each paragraph start under the same parent. Incomparable label sequences suppress a secondary paragraph report at that parent.
* Empty elements record empty headings, paragraphs, subprovisions and definitions separately. An empty wrapper contributes once. A graphic, table, figure or equation counts as content.

A match applies only to compared groups. Neither semantic equivalence nor an omission of translated content follows.

## Manifest and history checks

```sh
python3 tools/verify/chains.py "$C"
jq '{status,inactive_context,history,unmatched_title}' "$R/chains.json"
```

Every source must have manifest status in_force. Count reference elements separately. An extref and a leg-title can occur in the same citation. Keep the legacy Arbortext resourcepair rows separate from literal elements. They use targetXmlId and a leg-title targetName when available. File locators and URLs are never opened. Ordinary extrefs use the baseline rules. Whole-work leg-title uses the linked root or unique normalized title. Title-based results are evidence of the named citation, without certifying the provision ID or resolving a historical version.

The inactive pages group source, target, manifest status, scope.kind, evidence, context and count. Each group includes a first example with the one-based ordinal within the element kind in the source, optional site ID, optional href and any qualifying heading. For history.amending-leg the ordinal counts names. Literal amending-provision links use only unique loaded IDs. Status for the named amender is recorded independently on amending-leg. A reference under a structural heading beginning with Transitional or the specified Saving(s) patterns is classified by that explicit heading context. A repeal alone cannot establish staleness. No explicit stale marker was identified. Other contexts remain undetermined, including those outside host text.

History names are direct readings of amending-leg in history-note, normalized by NFC, case, whitespace and removal of U+FEFF. For each name, check complete adjacent annual references (year No number, SR or SL year/number), preserving local (L) and private (P) series. Compare against work IDs using numeric serials. A single named amender can also be checked against loaded href owners. Disjoint signals stay undetermined. Name, href and note totals have different denominators.

The unmatched pages list every unmatched nonempty name as printed with normalized spacing, annual key if present, matched work if any, reason and all occurrences as source work, note ID and name ordinal. absent_title_and_number is a double miss in this manifest. outside_series covers explicit local or private citations with no matching title or loaded owner. Names without enough evidence stay undetermined. Neither finding establishes nonexistence. For example, the printed Pae Ora (Healthy Futures) Act 2022 is absent under exact title matching. Its annual citation still identifies act_public_2022_30.
