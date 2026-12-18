# Requests for the pipeline owner

Structural checks only, never legal advice.

## Corpus support

Use [the inventory](../../results/astra/markup.json) for an UnknownMarkup regression test. It gives all source qualified names and new name pairs against the pilot. Small enumerations are complete. For large sets it gives counts, frequent examples and a digest. [Regenerate full value pages locally](FULL.md#census-and-vocabulary) for any exhaustive comparison. The inventory is evidence for review. It does not determine which inputs a particular parser version rejects.

* Admit both act and regulation roots. Retain original work_id, version_id, source path, root ID, status, series and as-at data. Treat nulldate as unknown. Stage, terminated, date.terminated, deletion-status and manifest status describe different fields. Never treat the unavailable Electoral Amendment Regulations 2001 as a failed parse.
* These are the new element names, grouped for review. Preserve namespaces to distinguish atidlm:metadata from metadata. Do not dereference locators.

| Area | New element names |
|---|---|
| Regulation and publication structure | regulation, authorisation, date.text, gazette-date, gg, issue-authority, made, made.at, made.present, proclamation, promulgation, pursuant, sig.officer, sig.separator, title.former |
| Explanatory material | explnote, explnote.crosshead, explnote.group, explnote.part, explnote.ris, explnote.subhead1, explnote.subhead2 |
| Skeletons | skeleton.reg, skeleton.reg.body, skeleton.reg.cover, skeleton.reg.end, skeleton.reg.front |
| Hierarchy and text | changeable, conv.front, delete, denominator, external-document, footnote, fraction, graphic-text, head6, leader, numerator, pcnote, preamble.headlev2, preamble.headlev3, quoted-heading, subscript |
| Legacy metadata | atict:info, atict:user, atidlm:delete, atidlm:link, atidlm:linkcontent, atidlm:metadata, atidlm:resourcepair, info, metadata, resourcepair, user |

Review new_attributes and new_element_attributes in markup.json. Compare closed fields separately from open values like dates, IDs, filenames and URLs. For the latter use validation of the relevant type. Keep rejection diagnostics with file, element path, attribute and observed value. Report unhandled items explicitly.

* Preserve revoked and spent as distinct deletion values alongside repealed, expired and not-in-force. Inherit an enclosing deletion. Include quote levels 1 and 2, in.amend true and false, and skeleton yes and no. New stage values include assent, draft, in-force, not-in-force and reprint. New prov-type values include item, order, regulation and rule. See new_values for sr.type, series, jurisdiction and other enums. Keep status on the source separate from status on the target.
* Preserve legacy linkcontent for visible text and classify resourcepair markupType separately from native elements. Record targetXmlId as legacy evidence, never as an id-bearing element. Keep metadata and skeleton material out of operative text. Determine a policy for explanatory material and preambles. Report any differences from the [independent scope](FULL.md).
* Report per-work totals, labelled and unlabelled host sites, exclusion reasons, and outcomes for every reference kind. A source ID is optional. Use version, kind and one-based document ordinal as a fallback. Retain href-only references, missing hrefs, URLs, and direct quote attributes on links. Check all target kinds in target-ids.json. head6 requires a scope decision even though it is outside the requested target set.
* Index every id with every owner. Check intref locally, extref globally and leg-title against roots. Preserve direction mismatches, non-target IDs, embedded targets, status and collisions. A missing external ID alone leaves ownership undetermined. For any claimed absence verify membership against the complete appropriate index. A failed positive lookup at a supplied position or in an incomplete slice is insufficient.
* Key labels by inherited language and numbering scope. Surface potential untagged pairs independently. The Mokomoko and Rua Kēnana examples in duplicates.json illustrate why inference should retain the raw XML classification.

## Wiring the independent checks

Run the following jobs sequentially after local download verification. Pass the same corpus root and a separate output directory, then join by manifest work_id and pin the version and SHA-256 in the integrated run. The paths below are relative to the repository. C is the corpus root and OUT is the run's Astra output directory.

```sh
python3 tools/verify/parallels.py "$C" --out "$OUT"
python3 tools/verify/chains.py "$C" --out "$OUT"
python3 tools/amend.py "$C/xml" --manifest "$C/manifest.jsonl" --out "$OUT/amend"
```

* Read parity.json per_instrument. Show tags, comparison bases, source anchors, mismatches and unpaired material. Preserve the pilot prose heuristic from tools/parity.py as a separate screen for untagged material. Do not infer equivalence from a zero difference count. Preserve evidence in both languages.
* Read chains.json with all indexed inactive and unmatched pages. Keep direct citations, history names and amending-provision hrefs in separate counts. Carry manifest status, title or number evidence, and transitional context through to the report. For the independent date and repeal checks use amend/summary.json per_act keyed by version and local events.jsonl for investigation. A review row needs XML review before promotion. An undetermined case is never a verified defect.
* Label these results as mechanical XML checks. Keep them distinct from Lean-checked results. Validate file sets and denominators before comparing outputs, with a hard failure for unreadable XML, omitted works or unaccounted references. Run the commands in [the summary](SUMMARY.md) for independent replay. No pipeline, generator, Lean, golden or CI changes have been applied here.

## Historical pilot proposals

The earlier suggestions below are retained for context. The full-corpus scope and identity guidance above takes precedence.

These proposals target e95e2bb. No patch has been applied to the core pipeline. The diffs below are independent of any subsequent changes on Claude's branch.

## Recover unlabelled sites and expose denominators

Please give host references outside numbered provisions a stable site. The base currently drops them from host resolution, including table and schedule citations (M2). Retain the existing site for labelled provisions. Exclude front matter consistently with the external census and use the enclosing structure, context and reference ID for other sites. The same patch corrects the inherited-status comment.

Please expose per-instrument reference totals and host/non-host splits in counts.json. The report.py diff is a minimal data contract for the independent verifier. A richer site and outcome breakdown can coexist with it. Keep synthetic and real reports distinguishable. Recompute fixture expectations after the resolver changes settle.

```diff
--- a/tools/nzlaw/parse_xml.py
+++ b/tools/nzlaw/parse_xml.py
@@ -104,2 +104,3 @@
     "cover": "cover",
+    "front": "front",
 }
@@ -248,3 +249,3 @@

-    A repealed or expired ancestor stays in force for the whole subtree.
+    Descendants inherit a repealed or expired ancestor's status.
     Otherwise the element's own value decides. ``expired`` is kept apart
@@ -485,3 +486,13 @@
         node = stack[-1] if stack else None
-        host = state.host and (node["host"] if node else False)
+        host = state.host and state.block == "operative" and (node is None or node["host"])
+        site = node["site"] if node else "frontmatter"
+        if host and node is None:
+            ancestor = parent_map().get(el)
+            while ancestor is not None and local(ancestor.tag) not in {
+                "entry", "table", "empowering-prov", "schedule.misc", "form",
+                "heading", "part", "subpart", "schedule", "body",
+            }:
+                ancestor = parents.get(ancestor)
+            kind = local(ancestor.tag) if ancestor is not None else "root"
+            site = f"{state.ctx}:{kind}:{el.get('id') or len(refs) + 1}"
         tag = local(el.tag)
@@ -498,3 +509,3 @@
                 "cited_act": cited_act(el, parent_map()) if tag in {"intref", "extref"} else None,
-                "site": node["site"] if node else "frontmatter",
+                "site": site,
                 "site_id": node["record"]["id"] if node and node["record"] else None,
--- a/tools/nzlaw/report.py
+++ b/tools/nzlaw/report.py
@@ -176,2 +176,14 @@
     md_path.write_text(render_markdown(report), encoding="utf-8")
+    per_act = {}
+    for instrument in instruments:
+        counts = {}
+        for ref in instrument["refs"]:
+            row = counts.setdefault(ref["kind"], {"total": 0, "host": 0, "nonhost": 0})
+            row["total"] += 1
+            row["host" if ref["host"] else "nonhost"] += 1
+        per_act[instrument["id"]] = {"by_element": counts}
+    payload = {"classification": report["classification"], "evidence": "mechanical", "per_act": per_act}
+    (out_dir / "counts.json").write_text(
+        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
+    )
     return json_path, md_path
```

The proposed source strings parsed as Python. I did not execute them against the pilot. The site fallback uses document order only when a reference lacks an ID.

## Existing shared backlog

[MUTATION.md](MUTATION.md) records the remaining title, term, invalid target and amendment cases. Claude's structural target changes and fixture refresh remain on the core branch. The standalone amendment and parity runs use original XML. Their presence does not make the integrated placeholders functional. No change to an owned Lean file, generator or golden fixture is required to run these independent tools.

## Cross-review at bb6f038

Structural checks only, never legal advice.

The [pinned review](REVIEW-CLAUDE-bb6f038.md) includes commands and individual [mutation results](REVIEW-CLAUDE-bb6f038.md#mutations). These requests apply to that snapshot.

1. **Reconcile clash reporting in faults.py.** With two unloaded host copies and a loaded citation, M19 produces an unverified clash. M20 gets zero shared rows and zero `host_id_clashes`. Include referenced unloaded clashes in the summary and evidence, with both holders. Label any separate shared-ID inventory that is restricted to IDs touching loaded files.
2. **Keep internal ambiguity explicit.** M21 reports a clash and also writes the first holder, DLM3. Preserve the local dangling result and give all candidates without a singular holder. Test reordered inputs and one loaded plus one unloaded candidate.
3. **Clarify source-status coverage.** The five fault lists have correct site subtotals. The unverified list has 5,148 live and 42 repealed sites. Include its subtotal separately or state that only findings receive subtotals. M33 exercises an expired unverified site.
4. **Correct the pilot narrative.** Of the 31 non-target pairs, 30 belong to the stated tax pair. DLM5977537 is a table shared by the Health and Safety at Work Act 2015 and Fire and Emergency New Zealand Act 2017. Distinguish identical generated claims and stable finding membership from changed report metadata, including the ERA holder and direction.
5. **Keep the language and cascade cases in the planned duplicate work.** M27, M28 and M29 distinguish a bilingual pair, a same-language collision and a mixed triple. M30 shows the child cascade. Preserve distinct deletion and language evidence so that the 21 remaining live paragraph groups can be reviewed separately. Nineteen groups span separate para parents. Two in Income Tax Act YA 1 follow different sibling definitions, DLM2533840 and DLM2885843. Test both patterns before grouping by parent alone. Whether each is a defect is undetermined.

## Numbering review at fcf050a

Structural checks only, never legal advice.

The [review](REVIEW-CLAUDE-fcf050a.md) covers c88297e and fcf050a. All eight new mutation pairs pass in each tree. M27, M29 and M30 close the earlier language and cascade request. Keep the controls in [MUTATION.md](MUTATION.md) when changing scopes.

1. **Separate numbering spaces in the corpus run.** The Law Reform Act 1936 combines a long-title list and body sections. SR 2018/154 combines regulation numbers and explanatory-note items. Preserve separate context for explanatory material and long titles when those nodes are admitted. Test these at the enclosing XML level.
2. **Distinguish missing labels and form markers.** Retain provisions carrying IDs as possible reference targets, while excluding empty direct labels from counts of repeated numbers. A checkbox or a bullet is a marker. The word “To” in the Employment Court form introduces different recipients. Give such rows a separate review category. Preserve ambiguous starred choices for inspection.
3. **Keep lower-level collisions visible.** The Summary Proceedings Act’s adjacent (jn) items, Family Court Act’s adjacent (gd) items and Charities Act’s two (5) subprovisions would disappear in a provision-only filter. Include positive controls for all three along with a negative control for two independent lists under separate unnumbered subprovisions. Report the Building Code’s distinct heading codes separately from the generic Clause label. Keep bracketed alternatives visible as undetermined.
4. **Document the live-row triage.** Supply the marker predicate and the order of category assignment. The six classes in the [source review](REVIEW-CLAUDE-fcf050a.md#classification-of-live-rows) use XML ancestry. The short description of 155 note marks does not specify a reproducible predicate.
5. **Retain the open reference requests.** M20, M21 and M33 still reproduce the clash and subtotal issues above. Include all host and live citing-site subtotals with front matter identified separately. Keep M6, M12 and M13 visible as coverage gaps for whole-Act, term and amendment checks.
6. **Record gate and benchmark inputs.** For the item 7 run, identify refused files, triggering element/attribute pairs and fallback coverage. For any ITA check split, record Linux toolchain, command, workload and peak RSS so the measurement can be replayed.

## Follow-up at 79fb26a

Structural checks only, never legal advice.

The [archive replay](SUMMARY.md#queue-archive-replay) closes the M20, M21 and M33 observations at 6a4e16a. M6 and M12 also pass. The shared-table correction, both site populations, the two starred forms and the lower-level positive controls are confirmed. The earlier requests describe the snapshots where those gaps were observed.

**M13 remains uncovered.** The mutation changes an amending-provision href in a note without an annual identifier. Preserve that evidence as unresolved when the target cannot be attributed. A missing identifier alone cannot establish a wrong owner. The [reconciliation](CHAINS.md#pilot-reconciliation) distinguishes unidentifiable notes from owner disagreements.

The vocabulary has not changed through 79fb26a. When the gate admits new names, retain the normalized output for comparison against [the raw ID and link inventory](SUMMARY.md#addendum--strict-and-legacy-lists), including repeated Arbortext targets. The split passed the macOS checks. A Linux split measurement is still outstanding.

## AUDIT-6 · Synthetic expectations at Astra's launch revision

**Owner — integrator.** On an unmodified archive of `35b8fd4`, `python3 -B -m unittest discover -s tests -p test_pipeline.py` passes five tests and fails two. AUDIT-A6 reproduced both failures at `35b8fd4`, `526bec9` and `0d10dbb`.

- `test_golden_faults_and_excluded_blocks` fails first on `dangling_refs`. All three rows remain, with additional `cited` and `text` fields. Some other lists also have `basis`.
- `test_generator_matches_committed_files_and_has_no_forbidden_tactics` reaches the comparison with the saved synthetic report and fails on `report.json`.

The audit traced both failures to stale shared files. Astra's branch predates Claude's golden, generated Lean and results fixture updates in `9ec77c1` and `9c68771`. With Astra's owned paths overlaid on `82bed04`, all 16 pipeline tests passed. Claude will merge Astra into `claude/pilot-real-data`. Preserve the provenance and structural-check notices in README.md and docs/DESIGN.md during integration. Astra will not edit Claude's paths or change shared files to work around the failures.

The M13 title fallback at 35e8ac5 and the supplied Linux split series address the two later questions above. The fallback depends on a title match. Keep its evidence separate from the annual identifier counts.

## ASTRA7 · Canonical extract at the next parser revision

The ASTRA7 control uses `82bed04`. The offline ref at `406377f` still has no canonical extract specification. Please specify how to choose the site ID when a reference lies inside a definition, amendment group, explanatory note or table, and whether an anonymous inner site can fall back to an outer ID. [The comparison](ASTRA7.md) finds 155,831 site ID differences with matching site status and target href.

The 15 December host decision settles the [hand-checked cases](ASTRA7-CHECKS.md). Treat convention end matter, signature blocks, `skeleton="yes"` content and struck words as non-operative and exclude them from host counts.

For the direct comparison, please preserve direct language markers separately from spans, keep a note row even outside a provision, and distinguish the nearest provision from the outer amending section. Check 18 shows a note naming 43ZZH(2) inside section 5. The adapter cannot reconstruct every identifier from single-value histories or match links uniquely in all notes. These are limits on comparison at this revision.

## ASTRA8 · Duplicate group positions

Please include one-based XML element positions alongside member IDs in future `dup_corpus` output. Empty IDs in live groups prevent a full ID join. Astra's [existing position mapping](REVIEW-CLAUDE-15e0550.md) includes the positions for all 45 groups without a counterpart.

## B12 · Second-reader corrections at d8a75be

Please correct the reason for sample 2 row 35 in the verdict data, scored
output and FINDINGS-SAMPLE.md. The English text has subsection (5) with
`xml:lang="mi-NZ"`. The different structures in (7) support the finding.
Please also record the [second opinion on sample 1 row 9](SECOND-READER.md)
and update PR open item 7 with the 99/100 exact agreement. Retain both
original draws and the first reader's verdicts for reproducibility.

## B12 · PR figures and runner diagnostics at d8a75be

[Full audit](B12-CROSSCHECK.md). Please correct pilot.patch's resolved
external count in PR-DESCRIPTION.md and the B12 table from 1,442 to
1,432. Both the replay and the 25 original pilot rows give 1,432.

Please qualify the forbidden-tactic statement (two quoted uses of
`admit`), byte equality for the ID index (decompressed payload), the
2,043 MiB peak (Lean processes), and coverage (available XML). In open
items 4 and 5 distinguish 40,745 host Arbortext entries overall from
39,028 in the 1,912 instruments, and 13,410 references from 5,578
distinct missing IDs. The pilot and corpus figures otherwise reconcile.

In tools/nzlaw/runner.py, denial of ps raises PermissionError in the
guard thread. Both the time and memory checks then stop. Please make
unavailable monitoring explicit, keep the timeout effective and add
a test for denied process inspection. The two guard tests failed in
this sandbox. The completed corpus ledger has 17,796 successful jobs.

## Astra 13 · Private explorer at 1cdeb57

Please exclude work IDs already in the corpus when appending history-named
works in `tools/build_site.py extract`. Regenerate the explorer inputs and
add a regression test for a history link naming a loaded work with a missing
target. The two unverified rows 7343 and 7344 name `act_public_1991_38`
but their target DLM229808 is absent. Keep both unverified. A page link
without a fragment would avoid implying the missing element is present.

The extra row with no ID overwrites DLM229597 in the work lookup. It
also repeats the Act's two findings in instruments.csv. Expect 8,890
loaded works plus 24 outside, 8,914 distinct rows and a findings column
sum of 16,690. Searching DLM229597 should retrieve both repealed row
1730 and below-section row 535. Only the first appeared in Node.
Please also apply the earlier sample 2 row 35 correction to the example
on the overview and te reo pages. [Site evidence](../../results/astra/brief13/site.json)

## Astra 13 · Duplicate groups and extract scope at 1cdeb57

The v3 specification correctly limits the recount to references. To enable
a future XML-free duplicate recount, please export the numbering context,
scope, parallel-run identity and alternative markers. A pair of sections
labelled 1 in a single table cell and the same pair in separate cells
produce identical v3 rows and different duplicate counts. [Reproducer](../../tools/verify/v3_check.py)

## Astra 13 · Arbortext memo at 1cdeb57

All headline numbers match. Please qualify “from the extract alone”
in ARBOR-LINKS.md and the arbor-links.json note. The v3 targets are
sufficient once the link kind is known, but the memo's script reads that
kind from normalized JSON. Astra read the resource pair in raw XML.
Please also change “5,007 ids” to “5,007 unverified occurrences referring
to 2,126 distinct IDs” in the 1,912-instrument discussion.
[Independent counts](../../results/astra/brief13/arbor.json)
