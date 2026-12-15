# Claude's and Astra's extracts, row by row (queue 07 item 3)

Two independent readings of the same 8,890 XML files, each written in the
canonical format of `docs/EXTRACT-FORMAT.md`, joined row by row. Every
difference is put in a class, checked against the raw XML, and reconciled
with Astra's own classifier. These are structural checks of published
markup, not legal advice.

## Inputs and commands

- **A: Astra's extract at 41a4de9** (`codex/astra-tooling`; header
  `parser_revision` `sha256:7edad01f…`), 3,998,342 rows in 742 shards. All
  742 shards match Astra's manifest (row counts and uncompressed sha256).
  Astra wrote it to the draft, so it has no `file.lang`, and its manifest
  has the draft's fields.
- **B: Claude's extract at this commit** (`tools/extract.py`; manifest
  `results/extract/manifest.json`), 3,998,343 rows in 736 shards.

The direction is Astra's: **missing** means a row Astra has and Claude does
not; **extra** means a row Claude has and Astra does not. Astra's
classifier counts the same way ("missing from Claude / extra in Claude").

```sh
python3 docs/review/compare_extracts.py <astra>/manifest.json <claude>/manifest.json -o <scratch>/compare
python3 docs/review/check_extract_diffs.py <scratch>/compare <corpus>/xml -o <scratch>/xml-check.json
python3 docs/review/handcheck_extract_diffs.py <corpus>/xml
```

Committed outputs, in `results/extract-compare/`:
- `summary.json`: the counts per class, both over all files and over the
  files both sides read;
- `rows-manifest.json`: the hashes of the 93 shards of difference rows (the
  rows themselves are derived data and stay outside the repository);
- `xml-check.json`: the verdict on every difference row, with sample rows
  and their ancestor chains.

The comparison takes 48 s (peak 0.5 GB). Two runs wrote the same bytes in
all 95 output files. The XML check takes about 25 s.

## Result

Both extracts read all 8,890 files. No file is `accepted-by-one-only`,
`file missing` or `file extra`, so the totals over all files and over the
files both read are the same.

There are **387,063 differences, in six classes. Unclassified: 0.** One
field is in the schema list: Astra's 8,890 file rows never carry `lang`, so
`file.lang` is left out of the comparison.

| Class | Rows | Where the readings differ | The spec gives |
|---|---:|---|---|
| `ref site_id differs` | 380,117 | the site rule: Astra's site is `null` (322,560) or an element that is not a target (57,557) | Claude's, on all 380,117 |
| `lang id differs` | 3,133 | the element has no id of its own: Astra gives `null`, Claude its nearest ancestor's id | Claude's, on all 3,133 |
| `provision host differs` | 2,726 | non-operative matter: `conv.end` 2,696, `signature-block` 27, `skeleton="yes"` 3 | Astra's, on all 2,726 |
| `provision path differs` | 640 | a schedule inside a numbered provision: Astra nests literally, Claude restarts the path at the schedule | Claude's, on all 640 |
| `ref host differs` | 446 | non-operative matter: `conv.end` 394, `signature-block` 52 | Astra's, on all 446 |
| `ref extra` | 1 | SR 2016/225's `quote.in` with an href: Claude writes it, Astra does not | the spec lists it (queue 07 item 0) |

Every other class is zero. Both extracts agree on:
- every id row (1,471,668): kind and class;
- every file field Astra writes: work, root, root id, root `xml:lang` and
  reasons;
- every note (186,767): id, provision id, identifiers, titles, dates;
- every provision's id, kind, label, status, deletion status and language;
- every reference's kind, `ref_id`, href and site status.

The host differences are Claude's gap. Its parser does not yet apply the
parent decision of 2026-12-15 on non-operative matter, which is item 4 of the
queue 06 addendum A6. The site, lang-id and path differences are Astra's
extract following the draft where the spec settled these rules differently
(spec, "Changes from the draft"). All 640 path rows are non-host provisions
in amending text, in six files: 1998/115 (16 rows), 2007/94 (75), 2009/34
(16), 2020/13 (6), 2021/42 (176) and 2022/16 (351). By kind they are
`label-para` 358, `subprov` 204 and `prov` 78. AUDIT-A6 and Astra's diff
(`results/astra/extract-diff/diff-summary.json` on `codex/astra-tooling`)
count 640 label-path rows too, in six files, with the same three kind counts.

## Every difference against the raw XML

`docs/review/check_extract_diffs.py` reads each file with differences again,
independently of both parsers. It uses ElementTree and the spec's own
definitions of provision, reference and language elements. For each
difference row it:

1. finds the element by ordinal and checks it against the row's key: kind,
   id, `ref_id`, label and href. Astra's ref ordinals in SR 2016/225 sit one
   below the spec's after the `quote.in`, so either side's ordinal is tried;
2. works out the spec's value from the element and its ancestors;
3. records which side agrees.

All 387,063 rows matched their element. In every row, exactly one side
agrees with the spec, as in the table above. The reasons:

| Astra's `site_id`, where it is not the spec's | Rows |
|---|---:|
| `null`; nearest target-kind element is a `subprov` without an id | 180,505 |
| `null`; nearest target-kind element is a `label-para` without an id | 125,052 |
| `null`; only the root `regulation` encloses it: the pursuant clause in `front` 11,208, the `promulgation` statement 5,729, an `end.reprint-note` 30, `skeletons` 11 | 16,978 |
| `null`; only the root `act` encloses it: an `end.reprint-note` without an id | 9 |
| `null`; nearest target-kind element is a `prov` without an id | 7 |
| `null`; nearest target-kind element is a `head5` without an id | 7 |
| `null`; nearest target-kind element is a `def-para` without an id | 2 |
| names an `end.reprint-note`, not a target kind | 31,843 |
| names an `explnote` | 21,824 |
| names the `cover` | 3,048 |
| names a `long-title` | 455 |
| names the `body` | 383 |
| names the `end` | 4 |

The `null`s add up to 322,560. The non-targets add up to 57,557, the same
number `tools/extract_check.py` reports for Astra's extract. In each case
the spec's site, and Claude's, is the nearest enclosing element that is the
root or a target kind and has an id.

`lang id differs`: all 3,133 rows are elements tagged `mi-NZ` that have no
id of their own. Astra writes `null`; the spec, and Claude, give the nearest
ancestor's id. The other 292 `lang` rows carry an id of their own, and both
agree on them.

## Hand check: 26 rows against the raw XML

These were read in the raw file text by
`docs/review/handcheck_extract_diffs.py`. It runs `docs/review/xml_context.py`,
a plain scan of the tags with no XML library and no parser code, and prints
the open elements at the row's element. The 26 rows cover all six classes
and every reason in the site table. Rows 1, 2 and 24 are found by counting:
the Nth element tagged `mi-NZ`, and the Nth reference element. That checks
the ordinals as well. In all 26, the XML is as described and the reading
named in the last column is the spec's.

| # | Class | File | What the XML shows | Astra | Claude | Spec |
|---|---|---|---|---|---|---|
| 1 | lang id | Act 2015/76 | 60th `mi-NZ` element: a `subprov` (19) with no id, in section DLM6055892 | null | DLM6055892 | Claude |
| 2 | lang id | Act 2026/58 | 39th: a `label-para` (a), no id, in a `mi-NZ` subprov with no id, in section LMS1598827 | null | LMS1598827 | Claude |
| 3 | provision host | SR 2000/210 | clause 7C (DLM6358942) in a convention's `conv.end` (schedule DLM10106, conv DLM10107, schedule DLM10702) | false | true | Astra |
| 4 | provision host | Act 1996/37 | paragraph 6. under head2 DLM2210495, in `conv.end` (schedule DLM3057619) | false | true | Astra |
| 5 | provision host | SR 2009/282 | paragraph 2 in the `signature-block` of form DLM2375745 | false | true | Astra |
| 6 | provision host | Act 2004/90 | paragraph (a) with `skeleton="yes"` in section 139 (DLM317970) | false | true | Astra |
| 7 | provision path | Act 2022/16 | subclause 5 of clause 19 (LMS654914) of schedule LMS654927, which `amend` inserts in provision 4 (LMS654928) | ["4","19","5"] | ["19","5"] | Claude |
| 8 | provision path | Act 2021/42 | subclause 6 of clause 7 (LMS558223) of schedule LMS558234, inserted by `amend` in provision 4 (LMS558235) | ["4","7","6"] | ["7","6"] | Claude |
| 9 | ref host | Act 1996/37 | `pageref` DLM3060774 in the contents table of a schedule in `conv.end` | false | true | Astra |
| 10 | ref host | SR 2026/237 | `extref` LMS1654651 in a convention nested in `conv.end` | false | true | Astra |
| 11 | ref host | SR 2003/153 | `extref` DLM7476831 in the `signature-block` of form DLM7476829 | false | true | Astra |
| 12 | ref host | Act 2000/48 | `intref` DLM2086080 in a table in the `signature-block` of form DLM75071 | false | true | Astra |
| 13 | ref extra | SR 2016/225 | the `quote.in` (href DLM6174502, id DLM6955623) in `insertwords` and a `citation`, in form DLM6953109 | no row | quote.in, host false, site DLM6953109 | spec lists it |
| 14 | ref site | SR 1995/183 | `amending-provision` DLM1811800 in a history note on the `body` (DLM204032) | DLM204032 | DLM204029 (root) | Claude |
| 15 | ref site | SR 2002/377 | the first `extref` (href DLM195466), in the cover's reprint note | DLM170189 (cover) | DLM170188 (root) | Claude |
| 16 | ref site | Act 1935/34 | `amending-provision` DLM5208784 in a history note in `end` > `skeletons` > `skeleton.act` | DLM1127905 (end) | DLM219026 (root) | Claude |
| 17 | ref site | Act 1996/88 | `intref` LMS563182 in `end` > `end.reprint-note` LMS697149 | LMS697149 | DLM394191 (root) | Claude |
| 18 | ref site | SR 2017/62 | `extref` (href DLM6732996) in `end` > `explnote` DLM7187315 | DLM7187315 | DLM7187300 (root) | Claude |
| 19 | ref site | Act 1989/103 | `atidlm:link` (target DLM327381) in `front` > `long-title` DLM192800 | DLM192800 | DLM192397 (root) | Claude |
| 20 | ref site | Act 2019/50 | `extref` (href LMS23706) in `end` > an `end.reprint-note` with no id | null | LMS169171 (root) | Claude |
| 21 | ref site | SR 2008/310 | `leg-title` DLM7189228 in a `def-para` with no id, in form DLM1597952 | null | DLM1597952 | Claude |
| 22 | ref site | SR 2000/17 | `atidlm:link` (target DLM264201) in a `head5` with no id, in form DLM3161 | null | DLM3161 | Claude |
| 23 | ref site | Act 2016/33 | `intref` DLM6896214 in a `label-para` and `subprov` with no ids, in section DLM6491624 | null | DLM6491624 | Claude |
| 24 | ref site | Act 1908/15 | 49th reference element: an `amending-provision` (no id) in history note DLM6510832 of a `prov` with no id, in `end` > `skeletons` | null | DLM137810 (root) | Claude |
| 25 | ref site | SR 2025/294 | `extref` LMS1553634 in `front` > `pursuant` | null | LMS1553624 (root) | Claude |
| 26 | ref site | Act 1989/24 | `intref` LMS225836 in inserted words in a `subprov` with no id, in section LMS222717 | null | LMS222717 | Claude |

## Reconciliation with Astra's classifier (outputs only)

Astra's own classifier (ASTRA7) is at 41a4de9, in
`results/astra/extract-diff/` (`diff-summary.json`, `review.json`). Only
those outputs were read, not Astra's code. Its comparison is not this
one: it joined Astra's extract to an **adapter over Claude's normalized
JSON at 82bed04**, written by Astra before Claude had an extract. SR
2016/225 was refused then. Astra counted 221,865 rows: adapter gap
217,154, scope choice 4,711, true disagreement 0.

Each of Astra's classes maps to this comparison as follows:

| Astra's class (vs the 82bed04 adapter) | Astra | This comparison | Why |
|---|---:|---:|---|
| accepted-by-one-only | 1 | 0 | SR 2016/225 is read since queue 07 item 0 |
| id missing | 5,863 | 0 | SR 2016/225's ids |
| provision missing | 7,433 | 0 | SR 2016/225's provisions |
| ref missing | 3,025 | 0, and `ref extra` 1 | SR 2016/225's references; its `quote.in` is written by Claude only |
| note missing | 20,603 | 0 | 851 in SR 2016/225. The adapter projected only the history entries attached to host provisions (166,164). Claude's extract writes every `history-note` (186,767), as Astra does |
| note identifiers / titles / dates / provision differ | 20,106 / 450 / 272 / 145 | 0 / 0 / 0 / 0 | the adapter rebuilt these from Claude's JSON. The extract writes the spec's fields, which equal Astra's on all 186,767 notes |
| language record differs | 3,425 | `lang id differs` 3,133 | the adapter wrote no `lang` rows. Claude's 3,425 rows equal Astra's in kind and language; 3,133 differ by the id rule |
| file metadata differs (`root_lang`) | 898 | 0 | the adapter wrote the effective language as `root_lang`. Claude's extract writes the attribute itself (`null` on the same 898 roots) and the effective language as `file.lang`, which Astra does not write (schema) |
| provision host differs | 2,726 | 2,726 | the same count for each cause: `conv.end` 2,696, `signature-block` 27, `skeleton=yes` 3 in both |
| provision label differs (`path`) | 640 | `provision path differs` 640 | the same count for each kind (`label-para` 358, `subprov` 204, `prov` 78), in six files in both; Astra calls the cause "nested schedule" |
| ref host differs | 447 | 446 | `conv.end` 394 and `signature-block` 52 in both. Astra's 447th is the reference in `struckoutwords` in SR 1999/238 form EA 4 (Astra's hand check 25). Claude's parser has read struck-out words as non-host since 5fcdf53 (AUDIT-5 item 3), after 82bed04, so this extract agrees with Astra there |
| ref site differs | 155,831 | `ref site_id differs` 380,117 | different comparisons. The adapter guessed a site from Claude's JSON; the extract writes the spec's site id. All 380,117 are the spec's rule against Astra's |
| true disagreement | 0 | 0 | here too, no difference is two readings of the same rule giving different answers |

## What was left, and what became of it

At 41a4de9 two things were left:

- Claude: apply the non-operative decision (item 4 of the queue 06 addendum
  A6), so that the 2,726 provision and 446 reference host differences become
  agreement, and those rows are counted as "non-operative" in every count.
- Astra's extract at 41a4de9 followed the draft on site id, lang id and
  path, and had no `file.lang`: 383,890 rows (380,117 + 3,133 + 640). With
  the 2,726 + 446 host rows and the one `quote.in` row, that is all 387,063.

Astra moved to the spec at 8e009ba (version 1, as at 11eefe3), and its own
comparison at b78bbb0 left only the 3,172 host rows apart.

## After the queue 06 addendum A6, item 4 (format version 2)

Claude's parser now applies the non-operative decision
(`docs/EXTRACT-FORMAT.md`, "Non-operative matter"), and the extract carries
the class in a field of its own, `non_operative` (format version 2).

- **Claude's version 1 extract (A) against version 2 (B)**
  (`compare_extracts.py`; `results/extract-compare/claude-v1-v2-summary.json`):
  3,172 differences, `provision host differs` 2,726 and `ref host differs`
  446, the rows this section's first table attributes to non-operative
  matter. `non_operative` is in the schema list (version 1 never carries
  it). Nothing else differs; unclassified 0. 45 s, peak 0.5 GB.
- **Claude's version 2 extract against Astra's at 4de6617**
  (`docs/review/match_manifest.py`, against Astra's committed
  `results/astra/extract/manifest.json`, version 1;
  `results/extract-compare/astra-4de6617-match.json`): rewritten in version
  1 (`non_operative` dropped) under Astra's header line, Claude's extract is
  byte-identical to Astra's in **all 736 shards** (row count, first and last
  file, and uncompressed sha256 of each), 3,998,343 rows. The comparison
  needs no Astra shards: the manifest's hashes are enough. 32 s, 33 MB.
  As a control, the same check against Claude's own version 1 manifest
  fails (exit 1): the 3,172 changed rows change their shards' bytes, and
  every shard boundary after them.

So the two independent readings now agree on every row and every field of
version 1. Claude's extract adds one field, `non_operative`, which Astra's
does not write. Astra's own table (`docs/astra/ASTRA9.md`, "Non-operative
material") counts by the outermost context and includes content that other
non-host blocks also exclude: 3,225 provisions and 658 references in all,
of which 2,726 and 446 differed in host. Claude's field holds the rows that
are non-host only because of the four blocks: those 2,726 provisions, and
447 references (the 446, plus the reference in struck words in SR 1999/238
form EA 4, which was non-host on both sides before).
