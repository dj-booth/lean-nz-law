# V2 recount at 6094348 and 73b17bf

Structural checks only, never legal advice. **David’s run on all 8,890 files** at Claude `6094348da8aa8c273e9d74d14a9bcfc054eff7ed` supplied the comparison figures in ASTRA10 C2. The historical `results/corpus/report-summary.json` at that pin lists 8,890 inputs but covers only 8,889 loaded files and records one refusal. The table uses David’s full run.

[Extract alone](../../results/astra/brief10/extract-only.json) · [6094348 with XML](../../results/astra/brief10/extract-report.json) · [73b17bf with XML](../../results/astra/brief11/extract-report-73b17bf.json) · [Reader](../../tools/verify/extract_report.py) · [XML supplement](../../tools/verify/extract_context.py)

**The v2 stream reproduces the cross-reference totals and the type-mismatch count exactly.** Some target IDs have no extract row carrying their scope or status. The separate XML-assisted count agrees with all the supplied numbers. The two runs preserve the extract-only result unchanged.

| Measure | David’s 6094348 run | Extract alone | Difference | With XML | Result with XML |
|---|---:|---:|---:|---:|---|
| Dangling | 342 | 296 | −46 | 342 | Equal |
| ↳ Internal | 269 | 231 | −38 | 269 | Equal |
| ↳ External | 61 | 53 | −8 | 61 | Equal |
| ↳ Act citation | 12 | 12 | Equal | 12 | Equal |
| Expired target | 109 | 91 | −18 | 109 | Equal |
| Repealed target | 8,582 | 7,708 | −874 | 8,582 | Equal |
| Unverified external, including Act citations | 13,608 | 13,613 | +5 | 13,608 | Equal |
| Type mismatch | 294 | 294 | Equal | 294 | Equal |
| Duplicate label groups | 1,052 | Insufficient scope data | — | 1,052 | Equal |
| Host cross-references | 414,195 | 414,195 | Equal | 414,195 | Equal |
| ↳ At live sites | 413,333 | 413,333 | Equal | 413,333 | Equal |
| Non-operative cross-references | 383 | 383 | Equal | 383 | Equal |

## What can be counted from rows

The reader streams 3,998,343 lines once, retains compact owners for 1,471,522 distinct IDs and writes a temporary sequence of references. It resolves them after the last file so forward references and multiple copies are visible. The optional XML pass reads one source file at a time during indexing. It joins provisions and references by ordinal, kind and ID, checks labels or hrefs, then records only the missing information. The result separates host, non-operative and remaining non-host sites. Headline findings cover host sites of every status. A reference may contribute to more than one finding.

* **Cross-references** comprise intref, extref and leg-title. Host counts are 208,621, 170,471 and 35,103. Live sites exclude repealed and expired sites. Non-operative counts are 307, 65 and 11. The 64 remaining non-operative references are 51 page references and 13 Arbortext links.
* **Resolution** uses a local owner for an intref and corpus owners for the two external kinds. Non-operative targets remain addressable. A non-target ID or an exclusively embedded target cannot satisfy the link. An external ID with no corpus copy generally stays unverified. An empty href is dangling. A web address stays unverified. Where an ID exists in several files, only one eligible owner can settle an external link.
* **Type mismatch** uses the file of the owner and the root ID. The 249 external links into their own file and 45 leg-title links to a non-root target sum to 294. These rules need no citation wording. Their result agrees here despite uncertainty about the eligibility of some structural IDs.
* **Unknown target facts** affect 83,574 host cross-references. For a structural ID without a matching provision row the extract-only pass admits the target provisionally and leaves its deletion status unknown. The partial counts cannot distinguish a live Part, an expired Part and a Part embedded in an amendment. A row's site_status describes the source. It cannot supply the status of the target.

## Hand checks of the differences

I reopened each source XML reference by its one-based ref ordinal, checked its href, and inspected the target element and its ancestors. For the missing target I checked the enclosing citation instead. The JSON records up to ten source locators per change, including every transition listed here.

| Difference | Three checked XML examples | Cause |
|---|---|---|
| Internal dangling, +38 | Act 2010/113 ref 10 → DLM2389117, Schedule 5A. Act 2010/36 ref 53 → DLM3016185, Schedule 2. Act 2010/95 ref 160 → DLM1990613, Schedule 1. | All three schedules sit under amend. Their ID rows are targets without a host flag. |
| External dangling, +8 | Act 2016/22 refs 59, 60 and 61 → DLM3387928, DLM3387929 and DLM3387930, Schedules 1A, 1B and 1C in Act 2012/23. | These schedules sit under amend. Seven external links lose embedded targets. One more gains a cited owner, detailed below. |
| Expired, +18 | Act 1982/156 refs 2 and 3 → DLM65685, Part 6, and DLM66502, Schedule 2. SR 2001/121 ref 15 → DLM385663, Part 15 in Act 1996/30. | Each target carries deletion-status expired. Seventeen additions are internal and one external. |
| Repealed, +874 | Act 1908/105 ref 79 → DLM170768, Schedule 21. Act 1950/54 ref 109 → DLM219816, Part 7 in Act 1936/31. Act 2010/137 ref 79 → DLM211029, form 16 in SR 1996/93. | The first two are repealed. The form is revoked and the leg-title also gives a type mismatch. The additions are 208 internal, 665 external and one Act citation. |
| Unverified, −5 | Act 2016/21 ref 88 → DLM1172927, subpart RH. Act 2011/24 ref 21 → DLM1172820, subpart ML. Act 1981/112 ref 14 → DLM202952, with leg-title DLM202921. | The first two IDs occur under amend in Act 2007/109 and on a live and a repealed subpart respectively in Act 2007/97. The third ID is absent. Its enclosing NZ citation names the loaded root of Act 1926/64, making it dangling. |

Four apparent clashes disappear. DLM1172927 also occurs as the target of Act 2025/9 ref 537. Act 2016/1 ref 675 reaches repealed subpart LH, DLM1172666. Together with the two subpart examples above that gives two live and two repealed resolutions. The cited owner accounts for the fifth change. The XML-assisted unverified total comprises 10,265 extrefs and 3,343 Act citations.

## Fields that would remove the XML dependency

| Record | Missing information | Effect |
|---|---|---|
| id | Effective target status and whether the target can be resolved, including amendment-schedule groups and non-operative matter | Distinguishes an embedded copy from an addressable one and supplies inherited expiry or repeal for non-provision targets. |
| ref | The distinct leg-title hrefs of the qualifying enclosing NZ citation, or its unique candidate root ID | Resolves DLM202952’s attribution. Neighbouring rows alone do not establish common ancestry. |
| provision | Numbering context and full scope, parallel-run identity and the alternative-clause flag | A schedule resets path. Separate schedules, definitions, forms, table cells, heading groups and restarted lists can have identical paths within a language. An intervening “or” is absent from v2. |

## Duplicate labels by revision

The XML-assisted check groups by file, scope and language, then folds descendants into the highest repeated key. The stream alone lacks the container information for this classification. The revision switch selects the rule for matching section runs across containers. Both rules handle repeated halves within a container identically.

| Host groups | `6094348` matching labels | `73b17bf` matching labels and effective container status |
|---|---:|---:|
| Live | 141 | 141 |
| Reused after repeal | 466 | 477 |
| All repealed | 49 | 49 |
| Parallel text | 213 | 202 |
| Alternatives | 2 | 2 |
| Note mark | 146 | 146 |
| Unlabelled | 35 | 35 |
| **Total** | **1,052** | **1,052** |

Claude’s `73b17bf11a5b7d42ea955cb91502558ec2ffb3c5` pairs runs only when the containers share a status, including inherited status. Eleven groups move from parallel text to reuse after repeal. They are sections 186JA–186JI of the Fisheries Act 1996 and sections 79–80 of the Local Government (Auckland Council) Act 2009. Their labels and IDs match Claude’s `results/review/parallel-status.json` at that revision. Both recounts retain two live groups and three note marks in non-operative matter. All reference counts are unchanged.

As a cross-check, Claude’s `results/corpus/report-summary.json` loads all 8,890 files at `717b9d5`, `73b17bf` and the reviewed tip `04ed90c`. The parent `717b9d5` matches the first column of counts. The other two revisions match the second.

## Reproduction

Use either v2 shard directory or the single JSONL from [the v2 replay](EXTRACT-V2.md#reproduction) for SOURCE. C is the offline corpus directory. The default rule is `6094348`. The switch affects only the XML-assisted duplicate check. The reader checks peak RSS **after the run** and exits unsuccessfully at 1 GiB or above. It imposes no memory cap during processing.

```sh
python3 -B tools/verify/extract_report.py "$SOURCE" --expect results/astra/brief10/extract-only.json
python3 -B tools/verify/extract_report.py "$SOURCE" --corpus "$C" --revision 6094348 --expect results/astra/brief10/extract-report.json
python3 -B tools/verify/extract_report.py "$SOURCE" --corpus "$C" --revision 73b17bf --expect results/astra/brief11/extract-report-73b17bf.json
```

In the original `6094348` run the two inputs gave identical deterministic reports. On macOS the 788 Claude shards took 39.28 seconds and **303,742,976 bytes** peak RSS for the extract alone. Including XML took 105.30 seconds and **358,121,472 bytes**. The single Astra JSONL peaked at 301,547,520 and 414,547,968 bytes respectively. The shard runs used `/usr/bin/time -l`. Its final clock-rate query was denied, so the byte measurements use the child’s `resource.getrusage` and the parent’s `wait4`, which agreed on both runs. Even the highest observation is below 40% of 1 GiB.
