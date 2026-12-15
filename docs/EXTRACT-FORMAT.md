# Canonical extract format: `nzlaw-extract`, version 1

Two parsers read the same New Zealand legislation XML: Claude's
(`tools/ingest.py`, then `tools/extract.py`) and Astra's independent reader.
Each writes this format for the whole corpus, so the two readings can be
compared row by row (`docs/review/compare_extracts.py`). The extract holds
structure only: ids, element kinds, labels, statuses, languages and links. It
holds no text of provisions.

These are structural checks of published markup, not legal advice.

This file is the committed spec asked for by queue 07 item 1. It starts from
the draft in that brief. Every change from the draft, and every place where
Astra's extract at 41a4de9 reads a field differently, is listed with its
reason in [Changes from the draft](#changes-from-the-draft).

## The stream

- JSON Lines, UTF-8. One JSON object per line, and a newline after every
  line, the last one included.
- Each line is written with its keys sorted and no spaces, as Python's
  `json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`
  writes it. Two parsers that read a row the same way write the same bytes.
- The first line is the header. The records follow, sorted by file name (in
  code point order), then by record type in name order (`file`, `id`, `lang`,
  `note`, `provision`, `ref`), then by ordinal (as a number).
- The output is deterministic: the same corpus and the same code give
  byte-identical output. Nothing in it depends on the machine, the time or
  dictionary order.

### Words used below

- **Document order** is the order of start tags in the file: a pre-order walk
  from the root. The root comes first.
- **Has an id** means the element has an attribute named `id` (no namespace)
  whose value is not empty.
- An element's **kind** is its local name. An element in the Arbortext link
  namespace (`http://www.arbortext.com/namespace/atidlm`) is written
  `atidlm:<name>`, and one in the change-tracking namespace
  (`http://www.arbortext.com/namespace/atict`) `atict:<name>`.
- **Collapsed text** of an element is all its text, its descendants'
  included. U+FEFF is removed, each run of whitespace (Python's `\s`, which
  includes the no-break space) becomes one space, and both ends are trimmed.
- **Target kinds** are the kinds a reference may point at (AUDIT-2 item 1):
  `prov`, `subprov`, `label-para`, `part`, `subpart`, `schedule`, `head1` to
  `head6`, `crosshead`, `form`, `preamble`, `def-para`,
  `schedule.amendments.group1`, `schedule.amendments.group2` and
  `schedule.amendments.group3`. The root is a target too.

### Shards and the manifest

- The stream is cut into shards named `extract-00000.jsonl.gz`,
  `extract-00001.jsonl.gz`, and so on. A shard holds whole lines. It ends
  before the line that would take it past 1,000,000 bytes, uncompressed. A
  line longer than that would get a shard of its own (none is).
- Shards are cut in stream order, which is file-name order. The manifest
  gives each shard's first and last file, so the shards that hold one file can
  be found without reading the others. This is the brief's "shard by
  file-name prefix".
- Each shard is gzip, written with modification time 0 and no file name. The
  canonical hash is `jsonl_sha256`, over the uncompressed bytes. The hash of
  the compressed file (`sha256`) depends on the zlib build, so it is recorded
  but not compared across machines.
- `manifest.json` sits beside the shards:

  ```json
  {"format": "nzlaw-extract-manifest", "version": 1, "parser": "claude",
   "parser_revision": "sha256:...", "corpus_files": 8890, "rows": 0,
   "rows_by_type": {"file": 0, "header": 1, "id": 0, "lang": 0, "note": 0,
                    "provision": 0, "ref": 0},
   "encoding": "gzip, UTF-8 JSON Lines", "shard_limit_bytes": 1000000,
   "shards": [{"path": "extract-00000.jsonl.gz", "rows": 0, "jsonl_bytes": 0,
               "jsonl_sha256": "...", "bytes": 0, "sha256": "...",
               "first_file": "...", "last_file": "..."}],
   "notice": "Structural checks only, never legal advice."}
  ```

- Extract shards are derived data. They stay outside the repository. The
  manifest may be committed, and the extract is checked by regenerating it
  and comparing `jsonl_sha256` shard by shard
  (`tools/extract_check.py NEW/manifest.json --expect results/extract/manifest.json`).

## Records

Every record has `type`, `file` (the XML file's name, without its directory)
and `ordinal`. The ordinal is the record's 1-based position among the records
of its type in its file, in document order. A file record's ordinal is 1.

### `header` (first line, once)

| Field | Value |
|---|---|
| `type` | `"header"` |
| `format` | `"nzlaw-extract"` |
| `version` | `1` |
| `parser` | `"claude"` or `"astra"` |
| `parser_revision` | identifies the code that wrote the extract. Claude writes `"sha256:"` and the hash of its extract code path (`tools/extract.py`, `tools/ingest.py`, and in `tools/nzlaw/` `__init__.py`, `cite.py`, `extract_format.py`, `ingest.py`, `parse_xml.py`; the `CODE` list in `tools/extract.py`). |
| `corpus_files` | the number of `file` records |

The header has no `file` or `ordinal`.

### `file`: one per corpus XML file, read or refused

| Field | Value |
|---|---|
| `work` | the work id from the corpus manifest (`manifest.jsonl`, the row whose `xml_path` ends in this file name), or `null` |
| `root` | the root element's kind (`act`, `regulation`), or `null` if the file is not well-formed |
| `root_id` | the root's id, or `null` |
| `root_lang` | the root's own `xml:lang` attribute, or `null` if it has none |
| `lang` | the root's effective language: `root_lang`, or `"en-NZ"` when the root has none; `null` if the file is not well-formed |
| `accepted` | `true` if the parser read the file, `false` if it refused it |
| `reasons` | `[]` for a read file. For a refused file, the parser's reason codes, each once, in the order the parser lists them. Claude's codes are `unseen-markup`, `unread-href`, `unseen-value`, `unclassified-link`, `not-well-formed` and `collision`. |

**A refused file has only its file record.** None of its ids, provisions,
references, notes or language tags are in the extract, because the parser did
not read them.

### `id`: one per element that has an id

In document order, the root included. An id that occurs twice in one file
gives two rows.

| Field | Value |
|---|---|
| `id` | the id |
| `kind` | the element's kind |
| `class` | `"target"` if the element is the root or of a target kind, otherwise `"non-target"` |

The class does not depend on host status. A provision inside quoted text is
still a target kind. The corpus id index has a third class, `unparsed`, for
ids in refused files; it cannot occur here, because a refused file has no id
rows.

### `provision`

One per provision element, in document order. **Provision elements** are
every `prov`, and every `subprov` or `label-para` whose label is not empty.

| Field | Value |
|---|---|
| `id` | the element's id, or `null` |
| `kind` | `prov`, `subprov` or `label-para` |
| `label` | the collapsed text of the element's first `label` child; `""` if that label is empty; `null` if the element has no `label` child |
| `path` | the non-empty labels of the `prov`, `subprov` and `label-para` elements that enclose it, outermost first, then its own label if it is not empty. Only enclosing elements inside the nearest enclosing `schedule` count: a schedule starts a new path. |
| `host` | `true` if the provision is the instrument's own operative text (see [Host](#host)) |
| `status` | `live`, `repealed`, `expired` or `not-in-force` (see [Status](#status)) |
| `deletion-status` | the element's own `deletion-status` attribute, or `null` |
| `lang` | the effective `xml:lang`: the value on the element or its nearest ancestor that has one, or `"en-NZ"` if none does |

### `ref`

One per reference element, in document order. **Reference elements** are:

- `intref`, `extref`, `leg-title`, `amending-provision`, `term` and `pageref`,
  with or without an `href`;
- `atidlm:link`, and a `resourcepair` or `atidlm:resourcepair` that is not
  inside an `atidlm:link`;
- a `quote.in` that has an `href` (queue 07 item 0; one in the corpus).

| Field | Value |
|---|---|
| `kind` | the element's kind |
| `ref_id` | the element's id, or `null`. For a link this is its `id` attribute, not `atidlm:xmlId`. |
| `href` | the `href` attribute; for `atidlm:link` and a resource pair, the pair's `atidlm:targetXmlId`; `null` if absent. An empty `href=""` counts as absent (the corpus has none). |
| `host` | `true` if the reference is the instrument's own (see [Host](#host)) |
| `site_id` | the id of the nearest enclosing element that is the root or of a target kind **and has an id**; `null` only if no enclosing element qualifies |
| `site_status` | the status (see [Status](#status)) at the reference element itself |

### `note`

One per `history-note` element, in document order, wherever it sits. A note
outside every provision (in a form, a schedule's Part, a preamble, an
explanatory note) is recorded like any other, with `provision_id` `null`.

| Field | Value |
|---|---|
| `id` | the note's id, or `null` |
| `provision_id` | the id of the nearest enclosing `prov`; `null` if no `prov` encloses the note or the nearest one has no id |
| `identifiers` | the instrument identifiers in the note's collapsed text, in text order, repeats kept (below) |
| `titles` | the collapsed text of each `amending-leg` element in the note, in document order, repeats kept |
| `dates` | the collapsed text of each `amendment-date` element in the note, in document order, repeats kept |

Identifiers are read from the note's collapsed text with three patterns. A
number loses its leading zeros (`"0"` stays `"0"`). A match is listed at the
position where it starts.

| Pattern (Python regular expression) | Written as |
|---|---|
| `\((\d{4})\s+No\.?\s+(\d+[A-Za-z]*)\)` | `Act 1986 No 114` |
| `\((\d{4})\s+No\.?\s+(\d+[A-Za-z]*)\s*\(([LP])\)\)` | `Act 1996 No 1 (P)`, `Act 2001 No 2 (L)` (a private or local Act) |
| `\((SR\|LI\|SL)\s+(\d{4})/(\d+[A-Za-z]*)\)` | `SR 2019/7`, `LI 2021/12`, `SL 2024/195` |

The first pattern cannot match a local or private Act's identifier, so no
text is read twice.

### `lang`

One per element whose own `xml:lang` attribute is `mi-NZ`, in document order,
the root included.

| Field | Value |
|---|---|
| `id` | the element's id; if it has none, the id of its nearest ancestor that has one |
| `kind` | the element's kind |
| `lang` | `"mi-NZ"` |

## Host

Text is the instrument's own operative text unless it is inside one of these
blocks. "Inside" includes the block element itself.

- amending text: `amend`, `amend.in`, and an element whose `in.amend` is `1`,
  `yes` or `true`
- quoted text: `quote`, `quote.in`, and an element whose `quote` attribute is
  set and not `0`
- an amendment schedule: `schedule.amendments` and its groups
  `schedule.amendments.group1`, `.group2` and `.group3`
- history: `notes`, `history`, `history-note`, `editorial-note`, `amends-note`
- `example`, `footnote`, and a compare note `cf`
- reprint notes: `reprint.note`, `reprint.notes`, `cover.reprint-note`,
  `end.reprint-note`
- outlines of earlier law: `skeletons`, `skeleton.act`, `skeleton.reg`
- the `cover`
- a regulation's explanatory note `explnote`, its promulgation statement
  `promulgation`, and a PCO note `pcnote`
- words an amendment struck out: `struckoutwords`
- **non-operative matter (parent decision, 2026-12-15):** a convention's end
  matter `conv.end`, a `signature-block`, and an element whose `skeleton`
  attribute is `yes`

A provision's `host` is `true` if it is not inside such a block. A reference's
`host` is `true` on the same terms. An `amending-provision` link inside a
history note is therefore never host.

Claude's parser at this commit still reads the three non-operative blocks as
host text. Moving them out, and reporting them as a separate "non-operative"
class in every count, is item 4 of the queue 06 addendum A6. Until then
Claude's extract differs from this rule there, and the comparison counts
those rows under `provision host differs` and `ref host differs` (see
`docs/review/EXTRACT-COMPARE.md`). Struck-out words, which the parent
decision also names, are already outside host in Claude's parser.

## Status

Walk down from the root. The status starts as `live`. At each element that
has a `deletion-status` attribute:

- if the status is already `repealed` or `expired`, it stays: the outermost
  repeal or expiry wins over everything inside it;
- otherwise it becomes `repealed` for `repealed` or `revoked`, `expired` for
  `expired` or `spent`, and `not-in-force` for `not-in-force`.

Any other value of `deletion-status` makes Claude's parser refuse the file.

A provision's `status` is the status at the provision element. A reference's
`site_status` is the status at the reference element.

## Checking an extract

`python3 tools/extract_check.py SOURCE` checks an extract against this spec.
SOURCE is a manifest, a directory of shards or one `.jsonl[.gz]` file. It
checks every line's canonical form, the header, each record type's fields and
their shapes, the stream order, ordinals `1..n`, one file record per file, no
other records for a refused file, and the header's file count. Inside each
file it checks that the ids other records name have id rows of the right kind
and class: a provision's id is a target of its kind, a `ref_id` is an id of
the reference's kind, a `site_id` is a target, a note's id is a
`history-note` and its `provision_id` a `prov`, a `lang` id exists, and a
path ends in its own label. With a manifest it checks every shard's rows,
size and uncompressed hash. It exits 0 if nothing is wrong. `--allow-missing
TYPE.FIELD` lets an extract written to the draft be checked for everything
else. `--expect MANIFEST` also requires the extract's manifest to match a
committed one: the same code revision, counts, and shards with the same
uncompressed bytes.

The fields are in `tools/nzlaw/extract_format.py` and the checks in
`tools/nzlaw/extract_validate.py`. The checks are kept out of the first file
on purpose: it decides the bytes of an extract and is part of its
`parser_revision`, and a change to the checks should not change that. The golden
example `tests/golden/extract/example.jsonl` is a hand-built extract of two
invented files, one read and one refused, with every record type. It is
written by `docs/review/make_extract_example.py`, whose docstring holds the
invented XML the rows describe. `tests/test_extract.py` checks that the
example passes and that each kind of break is caught.

Astra's extract at 41a4de9, checked with `--allow-missing file.lang`, has
57,557 problems, all of one kind: a `site_id` that names an element that is
not a target (end.reprint-note 31,843, explnote 21,824, cover 3,048,
long-title 455, body 383, end 4). That is the site rule in [Changes from the
draft](#changes-from-the-draft). Its manifest follows the draft too. Checked
with it, all 742 shards match their row counts and uncompressed hashes, and
747 more problems say what the draft's manifest lacks: per shard
`jsonl_bytes`, `first_file` and `last_file`; the format, `rows_by_type` and
the header fields.

## Comparing two extracts

`docs/review/compare_extracts.py A B -o OUT` joins two extracts and puts every
difference in one class from a fixed list. *Missing* means a row of A with no
counterpart in B; *extra* means a row of B with no counterpart in A.

Rows are joined per file and record type:

- `file` on the file name;
- `id` on the id and its occurrence in the file (1 for its first row, 2 for a
  second row with the same id);
- `provision`, `ref`, `note` and `lang` by aligning the two files' rows in
  document order on an identity: provision (`kind`, `id`, `label`), ref
  (`kind`, `ref_id`, `href`), note (`id`), lang (`kind`, `id`). Equal runs
  are paired in order. A run that one side replaces with another is paired in
  order up to the shorter length, and the rest is missing or extra. A pair is
  then compared field by field, so a different label or href is a field
  difference, not a missing row and an extra one.

The classes:

| Record | Classes |
|---|---|
| file | `file missing` and `file extra` (a file only one extract has; all its rows count there), `accepted-by-one-only`, and `file <field> differs` for `work`, `root`, `root_id`, `root_lang`, `lang`, `reasons` |
| id | `id missing`, `id extra`, `id kind differs`, `id class differs` |
| provision | `provision missing`, `provision extra`, and `provision <field> differs` for `id`, `kind`, `label`, `path`, `host`, `status`, `deletion-status`, `lang` |
| ref | `ref missing`, `ref extra`, and `ref <field> differs` for `kind`, `ref_id`, `href`, `host`, `site_id`, `site_status` |
| note | `note missing`, `note extra`, and `note <field> differs` for `id`, `provision_id`, `identifiers`, `titles`, `dates` |
| lang | `lang missing`, `lang extra`, and `lang <field> differs` for `id`, `kind`, `lang` |

A pair that differs in two fields counts once in each class. The rows of a
file that only one side read count under `accepted-by-one-only`, not as
missing or extra.

Anything else is `unclassified`, and it must be zero: a line that is not a
JSON object, an unknown record type, a row with fields its type does not have,
a field that only some rows of one side carry, a repeated `(file, type,
ordinal)`. A field that one side's rows of a type never carry is reported
once, under `schema`, and left out of the comparison of that type.

Totals are given two ways: over all files, and over the files both parsers
read.

The output is `OUT/summary.json` (the counts) and `OUT/rows/`: one row per
difference, in stream order, in gzip shards of at most 1,000,000
uncompressed bytes with a manifest. The exit status is 0 when the run
completed and every difference has a class, 1 when some rows are
unclassified, and 2 when an input cannot be read.
`docs/review/check_extract_diffs.py OUT XML_DIR` then reads the XML again
for every difference row and says which side's value is the spec's.

The comparison of Claude's extract with Astra's at 41a4de9, and the hand
check of its differences against the raw XML, is
`docs/review/EXTRACT-COMPARE.md`. It runs with Astra's extract as A, so
*missing* means missing from Claude, as Astra's own classifier counts it.

## Changes from the draft

The draft is the shape proposed in queue 07 item 1. Astra's extract at
41a4de9 follows it. Where this spec differs from the draft, or settles
something the draft left open differently from Astra's extract, the reason
is here.

| Point | Draft | Astra at 41a4de9 | This spec | Why |
|---|---|---|---|---|
| Record order inside a file | "record type" | type name order | type name order | as Astra; one order, stated |
| `file.lang` | not in draft | absent | effective language beside `root_lang` | queue 06 addendum A6, item 4: hold both the explicit attribute and the effective language, not one |
| `ref.site_id` | "site id", not defined | nearest of a set of site elements (provisions, `def-para`, Parts, schedules, amendment groups, `explnote`, `end.reprint-note`, `cover` ...), `null` when that element has no id: 322,560 of 822,472 refs are `null` | nearest enclosing target with an id | a site should locate the reference. Most `null`s in Astra's rule are references in a `label-para` or `subprov`, which never carry an id in this corpus; the rule here passes over those to the nearest enclosing target that has one, usually the section. It is always an id row of class `target` in the same file, so it can be checked. |
| `provision.path` | "path", not defined | literal nesting of labels | a schedule starts a new path | a schedule numbers its own clauses. Only schedules inside a labelled provision (inserted by an amendment) differ: Act 1998/115 Schedule M clause 1 is `["1"]` here and `["2","2","1"]` in literal nesting. AUDIT-A6 counted 640 such rows in six files (queue 06 addendum A6, item 4). |
| `lang.id` | "id if it has one, else its nearest id-bearing ancestor" | the element's own id, else `null` (3,133 of 3,425 rows `null`) | as the draft | it locates the Māori span; a `null` id says nothing |
| `ref` for `quote.in` with an `href` | not in draft | no row (counted as "other href") | a row of kind `quote.in` | every link in the corpus gets a row (queue 07 item 0) |
| `host` | not defined | excludes non-operative matter | excludes non-operative matter | parent decision of 2026-12-15 (queue 06 addendum A6). Claude's parser does not yet. |
| `note.identifiers` order | not defined | text order, repeats kept | text order, repeats kept | as Astra; matches `titles` and `dates` |
| `note.provision_id` | "the provision id it annotates" | nearest enclosing `prov` | nearest enclosing `prov` | as Astra; a history note annotates a section-level provision |
| Shard encoding | not stated | gzip | gzip; the canonical hash is over the uncompressed bytes | the compressed bytes depend on the zlib build |

## Expected totals

### How each count is defined

Several counts in the queue 07 brief are the same words for different things.
Each is defined here by the records above.

| Count | Definition |
|---|---|
| ids | `id` rows: elements with an id. Over all 8,890 files this is the raw number of id attributes. |
| distinct ids | ids counted once however many files hold them (the corpus id index counts these) |
| "raw element count" of a kind in the brief (prov 253,485, intref 202,344, extref 229,980, amending-provision 171,165, history-note 186,766) | `id` rows of that kind: elements of the kind **that have an id** |
| Astra census element counts (prov 253,532, intref 214,244, extref 294,893) | all elements of that kind: `provision` rows of kind `prov`, `ref` rows of kind `intref` or `extref` |
| provisions | `provision` rows, host and non-host. Claude's normalized JSON lists host provisions (`provisions`) and the rest (`non_host_provisions`) apart; its 1,137,799 at 82bed04 is the host list only. |
| refs | `ref` rows, host and non-host |
| history notes | `note` rows: every `history-note`. "History entries attached to provisions" (166,164 at 82bed04) is Claude's JSON's `history` lists: the notes whose nearest enclosing provision record (any of `prov`, `subprov`, `label-para`) is a host provision. That is a different count. |
| Māori language | provision rows with `lang` `mi-NZ` (by host), and `lang` rows (elements tagged `mi-NZ` directly) |

### Baseline: the auditor's run of Claude at 82bed04 (8,889 files read)

These are Claude's normalized output before this format existed, with SR
2016/225 refused. They are kept for reference.

- Ids: 1,465,805 rows (targets 417,964 + non-targets 1,047,841). SR 2016/225
  holds 5,863 more: 1,465,805 + 5,863 = 1,471,668, Astra's census of id
  attributes. Distinct ids: 1,471,522.
- Host provisions: 1,137,799 = prov 217,886 + subprov 365,081 + label-para
  554,832; 369 host provs have an empty label. Host provision language: en-NZ
  1,134,839, mi-NZ 2,960. Māori text spans on host provisions: 4,649, in
  3,001 provisions (not files; AUDIT-A6 D5).
- References: 819,447 = extref 294,327, intref 212,828, amending-provision
  175,765, leg-title 59,021, atidlm:link 51,609, term 25,556, pageref 340,
  resourcepair 1. References without a `ref_id` (an id of their own):
  extref 64,913, intref 11,900, amending-provision 5,453, term 2,641,
  leg-title 2,290.
- History entries attached to host provisions: 166,164. History-note elements
  with an id: 186,766 (Astra's census).
- Full-corpus report with the corpus index (report numbers, not extract
  rows): dangling_refs 341; repealed_provision_refs 8,548;
  expired_provision_refs 109; duplicate_labels 1,047 (live 141,
  reused-after-repeal 459, all-repealed 49, parallel-text 213, note-mark 148,
  unlabelled 35, alternatives 2); amendment_chains 174,545 links, 91 faults,
  168,436 resolved; named by identifier 172,956, amending-leg title 52,
  nothing 1,537; the index has 43,324 history links.

### Astra's extract at 41a4de9 (8,890 files read)

1,471,668 ids (target 419,674, non-target 1,051,994); 1,505,119 provisions
(host 1,142,506); 822,472 references (host 478,260); 186,767 notes (167,420
with a `provision_id`); 3,425 lang rows in 38 files.

### Claude's extract (queue 07 item 2)

Written by `tools/extract.py` from `tools/ingest.py`'s JSON of all 8,890
files (none refused), with the work ids of the corpus manifest. Its manifest
is `results/extract/manifest.json`, and the totals below are
`results/extract/totals.json` (`docs/review/extract_totals.py`, which counts
any parser's extract the same way). The shards are not committed. To check
them, regenerate and compare:

```sh
python3 tools/ingest.py <corpus>/xml --recursive --classification pco -o <scratch>/norm --quiet
python3 tools/extract.py <scratch>/norm --manifest <corpus>/manifest.jsonl -o <scratch>/extract
python3 tools/extract_check.py <scratch>/extract/manifest.json --expect results/extract/manifest.json
```

- 3,998,343 lines in 736 shards: the header and 3,998,342 records. The
  validator finds no problem. Two runs give the same bytes in every shard
  and the manifest. Ingest takes 134 s (peak 1.3 GB); the extract 45 s (peak
  0.8 GB).
- Files: 8,890, all read; 2,992 Acts and 5,898 regulations; `root_lang`
  `en-NZ` on 7,992 roots and absent on 898 (`lang` is `en-NZ` for all).
- Ids: 1,471,668 rows (target 419,674, non-target 1,051,994); 1,471,522
  distinct. This is the baseline's 1,465,805 plus SR 2016/225's 5,863.
- Provisions: 1,505,119 rows. Host 1,145,232 = prov 219,080 + subprov
  367,434 + label-para 558,718: the baseline's 1,137,799 plus SR 2016/225's
  7,433. Non-host 359,887. Host provision language: `en-NZ` 1,142,272,
  `mi-NZ` 2,960. Labels: 369 host and 37 non-host `prov`s have an empty
  label. Every `subprov` and `label-para` row has no id.
- References: 822,473 rows = extref 294,893, intref 214,244,
  amending-provision 176,618, leg-title 59,211, atidlm:link 51,609, term
  25,556, pageref 340, resourcepair 1, quote.in 1. This is the baseline's
  819,447 plus SR 2016/225's 3,026. Host 478,706. No `site_id` is `null`.
  References without a `ref_id`: as in the baseline, plus atidlm:link
  51,609 (a link's id is in `atidlm:xmlId`), pageref 12 and resourcepair 1.
  The quote.in has an id of its own.
- Notes: 186,767 (186,766 with an id, 167,420 with a `provision_id`);
  185,684 identifiers, 185,598 titles, 186,902 dates; 1,913 notes name no
  identifier.
- Language: 3,425 `lang` rows in 38 files.

Against Astra's extract at 41a4de9, counted the same way: the same numbers
for files (but `file.lang`, which Astra does not write), every id count,
the provision total, every note count, and the `lang` rows by kind. Where
the totals differ: one more reference (the quote.in, which Astra does not
write); 2,726 more host provisions and 446 more host references (host
scope; Claude's parser does not yet apply the parent decision on
non-operative matter); Astra's 322,560 `null` site ids and 3,133 `null`
lang ids (the site and lang id rules above). `docs/review/EXTRACT-COMPARE.md`
joins the two extracts row by row and classifies every difference.
