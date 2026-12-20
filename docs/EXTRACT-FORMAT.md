# Canonical extract format: `nzlaw-extract`, version 3

Two parsers read the same New Zealand legislation XML: Claude's
(`tools/ingest.py`, then `tools/extract.py`) and Astra's independent reader.
Each writes this format for the whole corpus, so the two readings can be
compared row by row (`docs/review/compare_extracts.py`). The extract holds
structure only: ids, element kinds, labels, statuses, languages and links. It
holds no text of provisions. Since version 3 it also holds what the report
needs to know about the element a reference names, so the report's
reference counts can be recounted from the extract alone, with no XML
([Target facts and the recount](#target-facts-and-the-recount-version-3)).

These are structural checks of published markup, not legal advice.

This file is the committed spec asked for by queue 07 item 1. It starts from
the draft in that brief. Every change from the draft, and every place where
Astra's extract at 41a4de9 reads a field differently, is listed with its
reason in [Changes from the draft](#changes-from-the-draft). The points the
queue 06 addendum A6 asked to settle are in [Decisions](#decisions-queue-06-addendum-a6).

| Version | Commit | Change |
|---|---|---|
| 1 | 3cecb4f (spec), 11eefe3 (Claude's extract) | the first version |
| 2 | queue 06 addendum A6 item 4 | `non_operative` on `provision` and `ref` records; Claude's `host` leaves out non-operative matter |
| 3 | queue 12 | the target facts: `status` on `file` records, `status` and `scope` on `id` records, `citation_titles` on `ref` records |

The validator and the comparison read all three versions; a record is
checked against the version its header declares. Each version only adds
fields, and keeps every earlier field with the same value. So a version 3
extract without the fields version 3 added is the version 2 extract of the
same input, byte for byte, apart from the header's `version`:
`tools/extract.py --format-version 2` writes that projection (and
`--format-version 1` the version 1 one), for tools written to an earlier
version. Astra's extract reader (`tools/verify/extract_report.py`) takes
version 2 only.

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
  {"format": "nzlaw-extract-manifest", "version": 3, "parser": "claude",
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
  The version 2 projection's manifest is committed beside it
  (`results/extract/manifest-v2.json`), and is checked the same way.

## Records

Every record has `type`, `file` (the XML file's name, without its directory)
and `ordinal`. The ordinal is the record's 1-based position among the records
of its type in its file, in document order. A file record's ordinal is 1.

### `header` (first line, once)

| Field | Value |
|---|---|
| `type` | `"header"` |
| `format` | `"nzlaw-extract"` |
| `version` | `3` (`2` or `1` for an extract of an earlier version) |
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
| `status` | the instrument's status, read from its root: `repealed` if the root's `date.terminated` (the synthetic fixtures' `terminated`) is set and is neither empty nor `nulldate`; otherwise `not-in-force` if its `stage` is `not-in-force` or `prospective-consolidation`; otherwise `in-force`. `null` for a refused file. Version 3. |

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
| `status` | the status (see [Status](#status)) at the element itself, its own `deletion-status` included: what a reference that lands on the element finds. The root's is `live`; the instrument's own status is the file record's. Version 3. |
| `scope` | `"host"`, `"non-operative"` or `"non-host"`: whether the element is the instrument's own operative text, is outside it only because it is in non-operative matter, or is in other non-host text (see [Host](#host) and [Target facts](#target-facts-and-the-recount-version-3)). Version 3. |

The class does not depend on host status. A provision inside quoted text is
still a target kind. The corpus id index has a third class, `unparsed`, for
ids in refused files; it cannot occur here, because a refused file has no id
rows.

`scope` is decided as `host` and `non_operative` are for a provision: by
the first non-host block met walking down from the root, a non-operative
block giving way to any other non-host block inside it. One exception: an
amendment schedule's groups (`schedule.amendments.group1` to `.group3`)
are the instrument's own structure, though what they hold is amending text.
A group's scope is read with amendment schedules and non-operative matter
opening no block: `host` unless quoted, amending or other non-host text
encloses it, and then `non-host`. A host reference may land on a target
whose scope is `host` or `non-operative`, never on one whose scope is
`non-host` (see [Non-operative matter](#non-operative-matter)).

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
| `non_operative` | `true` if the provision is not host text only because it is in non-operative matter (see [Host](#host)); never `true` with `host`. Version 2. |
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
| `non_operative` | `true` if the reference is not the instrument's own only because it is in non-operative matter (see [Host](#host)); never `true` with `host`. Version 2. |
| `site_id` | the id of the nearest enclosing element that is the root or of a target kind **and has an id**; `null` only if no enclosing element qualifies |
| `site_status` | the status (see [Status](#status)) at the reference element itself |
| `citation_titles` | for an `extref`: the `href` of each `leg-title` in the nearest enclosing `citation`, in document order, each once (`""` for a leg-title with no `href`). `[]` when no citation encloses it, when that citation's `jurisdiction` is other than `nz` (absent or empty counts as `nz`), or when it holds another citation; and `[]` for every other kind of reference. Version 3. |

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
- **non-operative matter (parent decision, 2026-12-15):** a convention's end
  matter `conv.end`, a `signature-block`, an element whose `skeleton`
  attribute is `yes`, and words an amendment struck out (`struckoutwords`)

A provision's `host` is `true` if it is not inside such a block. A reference's
`host` is `true` on the same terms. An `amending-provision` link inside a
history note is therefore never host.

### Non-operative matter

The parent decision of 2026-12-15 (queue 06 addendum A6, item 4) reads:
"convention end matter, signature blocks, skeleton=yes content and struck
words are NOT host. Report them as a separate "non-operative" class in every
count". The rule:

- **The four blocks.** `conv.end` (the end matter of a convention set out in
  a schedule: its signatures and annexed schedules, after its articles), a
  `signature-block`, an element with `skeleton="yes"` (the DTD allows it on
  `prov`, `subprov` and `label-para`, default `no`), and `struckoutwords`.
  Any other value of `skeleton` makes Claude's parser refuse the file
  (`unseen-value`); the corpus has only `no` (285,381) and `yes` (113).
- **`non_operative`** is `true` for a provision or reference that is not host
  text only because it is inside one of the four blocks. Walking down from
  the root, the first non-host block met decides, except that a
  non-operative block gives way to any other non-host block inside it:
  amending text, a quotation or a history note inside a convention's end
  matter is amending text, a quotation or a history note, and its rows have
  `non_operative` `false`. Two non-operative blocks: the outer one decides.
  So the class holds exactly the rows that would be host but for the rule,
  and `host` and `non_operative` are never both `true`.
- **The articles of a convention stay host text.** Only its end matter is
  non-operative; `conv.front` and `conv.body` are read as before.
- **Not part of the extract, but of Claude's checks:** a target or a
  definition inside non-operative matter stays one that a host reference may
  land on. Host clauses cite the schedules a convention's end matter holds
  (the Takeovers Code in SR 2000/210, a `conv` in its schedule, cites its own
  schedules, which sit in its `conv.end`), and such a reference is not
  dangling. A target in quoted or amending text still is. A non-operative
  provision keeps its own history notes.
- **Counts.** Every count that splits host from non-host gives the class
  apart: the extract's field, `docs/review/extract_totals.py`, and Claude's
  report (`provision_counts`, `reference_counts` and `non_operative` in
  `tools/nzlaw/faults.py`: the class's provisions and references by block and
  kind, and what each check finds when it reads the class alone, as if it
  were host text).
- **Tests.** `NonOperativeMatterTests` in `tests/test_vocabulary.py` (each
  block, the precedence cases, a host reference into a convention's annex, a
  non-operative provision's notes, every count), and `test_non_operative_matter`
  in `tests/test_extract.py` (the emitted rows).

Over the corpus (8,890 files, 66 of them with non-operative matter):

| Block | Files | Provisions | References |
|---|---:|---:|---:|
| `convention-end` | 49 | 2,696 (label-para 2,377, subprov 177, prov 142) | 394 (intref 291, pageref 51, extref 29, atidlm:link 13, leg-title 10) |
| `signature-block` | 14 | 27 (label-para) | 52 (extref 35, intref 16, leg-title 1) |
| `skeletonised` (`skeleton="yes"`) | 2 | 3 (label-para: Care of Children Act 2004 s 139(a) and (b); Income Tax Act 2007 s FE 2(1)(cd)) | 0 |
| `struck-out` | 1 | 0 | 1 (extref, SR 1999/238 form EA 4) |
| all | 66 | 2,726 | 447 |

These are the 3,173 rows the addendum names: 2,696 provisions and 394
references in convention end matter, 27 and 52 in signature blocks, 3
skeleton provisions and 1 struck reference. Before this version, Claude's
parser read all but the struck reference as host text (2,726 provisions and
446 references); the struck reference was already outside host. 96 history
notes sit on non-operative provisions. The largest holders are the Chemical
Weapons (Prohibition) Act 1996 (the Convention's annexes: 1,010 provisions,
118 references), the Takeovers Regulations 2000 (the Takeovers Code's
schedules: 347 and 112, with 74 notes), the Hazardous Substances and New
Organisms Act 1996 (271 provisions), the Double Tax Agreements (USA—FATCA)
Order 2014 (270) and the Māori Purposes (Wi Pere Trust) Act 1991 (136, a
trust's constitution).

A structural observation, not legal advice: PCO marks more than treaties as
`conv` (domestic codes and constitutions too), and their end matter can hold
schedules that New Zealand amendments change (history notes with New Zealand
identifiers). The class keeps all of it visible rather than dropping it, and a
host reference into it still resolves.

## Status

Walk down from the root. The status starts as `live`. At each element that
has a `deletion-status` attribute:

- if the status is already `repealed` or `expired`, it stays: the outermost
  repeal or expiry wins over everything inside it;
- otherwise it becomes `repealed` for `repealed` or `revoked`, `expired` for
  `expired` or `spent`, and `not-in-force` for `not-in-force`.

Any other value of `deletion-status` makes Claude's parser refuse the file.

A provision's `status` is the status at the provision element. A reference's
`site_status` is the status at the reference element. An id row's `status`
(version 3) is the status at its element, so a section inside a repealed
Part is `repealed` though it carries no `deletion-status` of its own. The
root's is `live`: the walk starts there, and the instrument's own status is
the file record's `status`. No root in the corpus carries a
`deletion-status` (3,003 roots carry a block attribute, all
`in.amend="false"`).

## Target facts and the recount (version 3)

The report (`tools/report.py` with the corpus index; `nzlaw.faults`)
decides each reference from facts about the element it names: whether a
host reference may land there, the status the element has there, the
instrument's status and, for an extref whose id is nowhere in the corpus,
the instrument the citation around it names. Version 2 held such facts for
provisions only. It had none for the other elements a reference may name
(Parts, schedules, headings, forms, definitions, amendment groups,
non-targets), no instrument status and no citation. A recount from a
version 2 extract alone came out short unless it read the XML again: Astra's
streaming recount (`docs/astra/EXTRACT-REPORT.md`, `docs/PILOT-claude.md`,
queue 10 item 3) found 296 dangling references against the report's 342,
91 to expired targets against 109, 7,708 to repealed targets against 8,582
and 13,613 unverified against 13,608, and matched only with a pass over
every XML file. Version 3 adds those facts and nothing else: `file.status`,
`id.status`, `id.scope` and `ref.citation_titles`. They are what Astra's
"Fields that would remove the XML dependency" asks for, apart from the
numbering scope of a duplicate label, which the reference counts do not
need.

Corpus facts the fields rest on (a scan of all 8,890 XML files):

- 17,234 amendment-schedule groups, none in non-operative matter, so no
  group is both `host` by the group rule and inside non-operative matter.
- No file holds two target elements with one id, and no element inside an
  Arbortext link has an id.
- No extref has a `document` attribute (the synthetic fixtures' way to
  name an instrument; it is not in the extract).

### The recount

`tools/extract_recount.py SOURCE [-o OUT] [--expect-report REPORT]` reads a
version 3 extract once, in stream order, one file at a time, and counts
what the report counts for its reference findings. It reads no XML and no
normalized JSON. Its rules (`tools/nzlaw/extract_recount.py`) are a second
implementation of the report's, written from the extract's rows, and it
imports none of the report's code; `tests/test_extract_recount.py` checks
that the names and patterns it shares with the report are the report's own.

- An `intref` lands on its own instrument's first target with that id whose
  scope is `host` or `non-operative`. With none it is dangling; otherwise
  that target's `status` decides whether it is a reference to a repealed or
  an expired target.
- A `term` link reads its own instrument's first target with the id, else
  its first non-target with it. It is a fault unless that is a `def-term` or
  `def-para` whose scope is not `non-host`, `live` or `not-in-force`.
- An `extref` or an Act citation (`leg-title`) is resolved after the last
  file, against every file. An empty `href` is dangling; a web address is
  unverified. Otherwise the id decides: the one file holding a copy a host
  reference may land on (copies in two or more files are a clash, and the
  reference is unverified); with none, the first file in root-id order that
  holds any copy. An id no file holds names its instrument only through the
  citation around it: one `citation_titles` entry that is a read file's root
  id makes the reference dangling (absent from the instrument it names). An
  id with no copy and no such citation is dangling if it is not shaped like
  a PCO id (`DLM` or `LMS` and digits), and unverified if it is. Then a
  citation whose `href` is not its instrument's root id, or an extref into
  its own instrument, is a type mismatch; the target's `status` gives a
  repealed or expired target; the instrument's `status` gives a repealed
  instrument.
- Each reference is counted on every list it is on, by kind of reference and
  by the status of its site, once in `references_with_findings`, and again
  over live sites. References in non-operative matter are counted apart, as
  if they were host text, as the report counts them.

It writes, under the report's own names: `summary` (the counts of these
lists, by kind and by site status, unverified references by reason, host
clashes, and the same over live sites), `list_lengths` (the lists,
`shared_ids` and `duplicate_ids`), `reference_counts` (references by kind:
all, host, host from live sites, non-operative; and the cross-reference
totals) and `non_operative.if_read_as_host.checks`. With
`--expect-report` it puts its counts and the report's (a full
`report.json`, or the committed `results/corpus/report-summary.json`, which
has no non-operative section) in one shape, serializes both the same way and
requires equal bytes. It measures its own peak memory and fails at 1 GiB
(`--max-rss-mib`). Exit status: 0 when equal, 1 when the counts differ or
the memory limit is reached, 2 when the extract cannot be recounted
exactly.

It mirrors the corpus report: every file of the extract loaded, a corpus
index of the same files, PCO input. It refuses an extract of an earlier
format version; one with a refused file, because the report's corpus index
still reads a refused file's ids and the extract does not hold them; and
one in which two read files share a root id (ingest refuses the second as
a collision).

What it does not reproduce: each row's reason below the list level (that
needs the name of the block around a non-host target), designations below
section level, amendment links and chains, duplicate labels, te reo parity,
coverage warnings, and how many unverified references a history note names
(that needs the history links). None of these is a fact about a reference's
target.

**Duplicate labels need more than version 3 (Astra 13, open).** Astra 13
showed that version 3 cannot hold what the duplicate-label check reads
(`tools/verify/v3_check.py`, `results/astra/brief13/extract.json`). Two
sections labelled 1 in one table `entry` make one duplicate group. The same
two sections in separate `entry` elements make none. Yet the two inputs
give identical version 3 rows. A `provision` row has the element's
`label`, label `path`, `status` and `lang`, but not the numbering scope the
check keys labels by. Astra asks that a later version export what an
XML-free recount of duplicate groups would need. The check
(`nzlaw.faults.duplicate_labels`) reads these fields of each normalized
provision, which version 3 leaves out:

- `ctx` and `scope`: the context (the body or which schedule) and the
  label chain, which restarts inside a definition (`def-para`), a table
  cell (`entry`), a form, a schedule Part and a heading group;
- `parallel_run`: which of a bilingual Act's parallel Māori and English
  runs the provision is in;
- `alternative`: whether it is one of the alternative versions of a
  clause.

Queue 14 records the request and leaves the format unchanged. A version 4
is a format decision, like version 3 was, and needs a second
implementation of the duplicate rules (`nzlaw.faults.duplicate_labels`)
written from rows. Until then, duplicate labels are counted from the XML
only. Astra's separate XML pass under the same rules matched all 1,052
groups by kind (141 live, 477 reused after a repeal, 49 all repealed, 202
parallel text, 146 note marks, 35 unlabelled and 2 alternatives).

On the corpus, the recount of the version 3 extract equals the report byte
for byte: against a full `report.json` written at this tree (4,252 bytes of
counts: `summary`, `list_lengths`, `reference_counts` and `non_operative`)
and against the committed `results/corpus/report-summary.json` (3,962
bytes; the same less the non-operative section). It took 8.5 s at a peak
of 0.39 GiB; the report takes 89 s at 2.53 GiB. Its output is
`results/extract/recount.json`:

| Count | Report | Recount, version 3 alone | Version 2 alone (Astra) |
|---|---:|---:|---:|
| dangling | 342 | 342 | 296 |
| to an expired target | 109 | 109 | 91 |
| to a repealed target | 8,582 | 8,582 | 7,708 |
| to a repealed instrument | 0 | 0 | — |
| type mismatch | 294 | 294 | 294 |
| unverified external | 13,608 | 13,608 | 13,613 |
| defined-term faults | 63 | 63 | — |
| references with findings | 9,319 | 9,319 | — |
| host cross-references (at live sites) | 414,195 (413,333) | 414,195 (413,333) | 414,195 (413,333) |

```sh
python3 tools/extract.py <scratch>/norm --manifest <corpus>/manifest.jsonl -o <scratch>/extract
python3 tools/extract_recount.py <scratch>/extract/manifest.json -o <scratch>/recount.json \
    --expect-report results/corpus/report-summary.json
```

`tests/test_extract_recount.py` runs invented instruments through ingest,
the report (with a corpus index) and the extract, one reference for each
case above, and requires the recount to equal the report byte for byte; it
also checks that `results/extract/recount.json` equals
`results/corpus/report-summary.json` and names the committed extract.

## Checking an extract

`python3 tools/extract_check.py SOURCE` checks an extract against this spec.
SOURCE is a manifest, a directory of shards or one `.jsonl[.gz]` file. It
checks every line's canonical form, the header, each record type's fields and
their shapes, the stream order, ordinals `1..n`, one file record per file, no
other records for a refused file, and the header's file count. Inside each
file it checks that the ids other records name have id rows of the right kind
and class: a provision's id is a target of its kind, a `ref_id` is an id of
the reference's kind, a `site_id` is a target, a note's id is a
`history-note` and its `provision_id` a `prov`, a `lang` id exists, a
path ends in its own label, and no provision or reference is both `host` and
`non_operative`. The fields are those of the version the header declares (1,
2 or 3). In version 3 it also checks that the target facts agree with the
rows that describe the same element: a read file has an instrument status
and a refused one has none; the root's id row is `host` and `live`; a
provision's id row (a target of its kind) has the provision's status and
the scope its `host` and `non_operative` give; the id row of a reference
that has an id (a non-target of its kind) has the reference's site status
and scope; and only an extref has citation titles. With a manifest it
checks every shard's rows, size and uncompressed hash, and that the
manifest's version is the header's. It exits 0 if nothing is wrong. `--allow-missing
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
invented XML the rows describe. `tests/golden/extract/example-v3.jsonl` is
the same example in version 3; without the version 3 fields it is
`example.jsonl`, byte for byte. `tests/test_extract.py` checks that both
examples pass and that each kind of break is caught.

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
| file | `file missing` and `file extra` (a file only one extract has; all its rows count there), `accepted-by-one-only`, and `file <field> differs` for `work`, `root`, `root_id`, `root_lang`, `lang`, `reasons`, `status` |
| id | `id missing`, `id extra`, and `id <field> differs` for `kind`, `class`, `status`, `scope` |
| provision | `provision missing`, `provision extra`, and `provision <field> differs` for `id`, `kind`, `label`, `path`, `host`, `non_operative`, `status`, `deletion-status`, `lang` |
| ref | `ref missing`, `ref extra`, and `ref <field> differs` for `kind`, `ref_id`, `href`, `host`, `non_operative`, `site_id`, `site_status`, `citation_titles` |
| note | `note missing`, `note extra`, and `note <field> differs` for `id`, `provision_id`, `identifiers`, `titles`, `dates` |
| lang | `lang missing`, `lang extra`, and `lang <field> differs` for `id`, `kind`, `lang` |

A pair that differs in two fields counts once in each class. The rows of a
file that only one side read count under `accepted-by-one-only`, not as
missing or extra.

Anything else is `unclassified`, and it must be zero: a line that is not a
JSON object, an unknown record type, a row with fields its type does not have,
a field that only some rows of one side carry, a repeated `(file, type,
ordinal)`. A field that one side's rows of a type never carry is reported
once, under `schema`, and left out of the comparison of that type: a version
1 extract against a version 2 one lists `provision.non_operative` and
`ref.non_operative` there and compares every other field, and a version 2
extract against a version 3 one lists `file.status`, `id.scope`,
`id.status` and `ref.citation_titles`. A field neither side carries (a
version 3 field, when both are version 2) is left out and not listed.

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
| `host` | not defined | excludes non-operative matter | excludes non-operative matter | parent decision of 2026-12-15 (queue 06 addendum A6). Claude's parser applies it since version 2. |
| `non_operative` | not in draft | not written (Astra's census counts the class) | a field of its own on `provision` and `ref` (version 2) | the parent decision: the class is counted apart everywhere, so a reader of the extract sees it without knowing the block rules |
| `note.identifiers` order | not defined | text order, repeats kept | text order, repeats kept | as Astra; matches `titles` and `dates` |
| `note.provision_id` | "the provision id it annotates" | nearest enclosing `prov` | nearest enclosing `prov` | as Astra; a history note annotates a section-level provision |
| Shard encoding | not stated | gzip | gzip; the canonical hash is over the uncompressed bytes | the compressed bytes depend on the zlib build |

## Decisions (queue 06 addendum A6)

Items 3 and 4 of the addendum ask to check each representation gap AUDIT-A6
found, fix only what is real, and write down three scope decisions. The
gaps AUDIT-A6 counted (its A7 [3]: 20,106 note identifier, 155,831 site and
19,752 missing-note differences) came from Astra's adapter projection of
Claude's normalized JSON, made before Claude wrote this format (its A1): the
JSON holds provision histories, not every note, and its `site_id` is the
citing provision the checks use, not this spec's site. In the extracts none
of them is a difference: Claude's version 2 extract, with `non_operative`
dropped, is byte-identical to Astra's at 4de6617 (see
[Expected totals](#claudes-extract-version-2-queue-07-item-2-queue-06-addendum-a6-item-4)).

| Point | Rule here | In Claude's extract | Test |
|---|---|---|---|
| SR 2016/225 (item 1) | a `quote.in` with an `href` is a reference of kind `quote.in`, non-host (2078856) | read: 8,890 of 8,890 files. Its 5,863 ids, 7,433 provisions, 3,026 references and 851 notes are in the extract. It is the one Māori-language instrument outside the te reo parity work (`docs/PILOT-claude.md`, queue 07 item 0). | `tests/test_ingest_gate.py` |
| Multi-event notes: Cook Islands Act 1957, note DLM316987, a 1960 insertion and a 1967 repeal (item 3) | `note.dates`, `identifiers` and `titles` hold every `amendment-date`, identifier and `amending-leg` of the note, in order, repeats kept | DLM316987: dates `17 October 1960` and `1 January 1967`; identifiers `Act 1960 No 32` and `Act 1966 No 39`; both amending Acts' titles. That the amendment-chain check read only a note's first date was a check bug, not the extract's: queue 09 item 1, bug 2, fixed in 21a335e and f48ea59 (the check now reads every event; DLM316987 is a named test). | `test_the_cases_the_spec_settles` (note DLM113: two dates, four identifiers) |
| Note citations after the `amending-leg`: note LMS1624741, SL 2026/92 (item 3) | identifiers are read from the note's collapsed text, wherever they sit | LMS1624741: identifiers `SL 2026/92` | `test_the_cases_the_spec_settles` (`(2002 No 3)` and `(1996 No 1 (P))` after an `amending-leg`) |
| Notes outside provisions (item 3; AUDIT-A6's 19,752 = 186,767 notes − 851 in SR 2016/225 − 166,164 history entries on host provisions in Claude's JSON at 82bed04) | every `history-note` is a `note` row, wherever it sits; `provision_id` is the id of the nearest enclosing `prov`, or `null` | 186,767 notes; 19,347 with `provision_id` `null` (no enclosing `prov`, or the nearest has no id). Note DLM2569524 (SR 2002/261, under a form in a schedule) is recorded with `null`; note DLM6556913 (Lawyers and Conveyancers rules) has `provision_id` DLM1437857. The chain checks do not read the notes outside host provisions; since queue 09 item 3 (007bad0) the report counts them (`notes_outside_provisions`). | `test_the_cases_the_spec_settles` (note DLM116 outside every provision, DLM117 whose nearest `prov` has no id) |
| Site ids: does site mean provision only? (item 3; 155,831) | no. `ref.site_id` is the nearest enclosing element that is the root or of a target kind and has an id | no `null`. Of 822,473 references the site is a `prov` for 609,241, the root for 76,478 (regulation 56,640, act 19,838), a `def-para` for 36,212, a `schedule` for 36,041, an amendment group for 32,226, a `form` for 10,360, a heading for 11,786 (head1 9,968, head5 1,383, head2 435), a `part` or `subpart` for 9,761, a `preamble` for 368 | `test_the_cases_the_spec_settles` (a reference in a subsection and paragraph without ids is sited at the section; one in a definition at the `def-para`) |
| Per-element language (item 3; 3,425 direct `mi-NZ` tags in 38 files) | a `lang` row for each element whose own `xml:lang` is `mi-NZ`; `provision.lang` is the effective language | 3,425 `lang` rows in 38 files; 2,976 `mi-NZ` provision rows (2,960 host, 16 non-host) in 36 files: the auditor's counts | `test_the_cases_the_spec_settles` (a Māori span without an id) |
| Non-operative matter (item 4) | [Non-operative matter](#non-operative-matter): not host, `non_operative` `true`, counted apart everywhere | 2,726 provisions and 447 references in 66 files | `NonOperativeMatterTests` (`tests/test_vocabulary.py`), `test_non_operative_matter` (`tests/test_extract.py`) |
| Label paths in inserted schedules (item 4; Astra's literal `2/2/1` against a restart, 640 rows in six files) | the **schedule-restart path**: a `schedule` starts a new path wherever it sits, so only the `prov`, `subprov` and `label-para` labels inside the nearest enclosing schedule count | Act 1998/115 Schedule M clause 1 is `["1"]`; Astra writes the same since 8e009ba | `test_the_cases_the_spec_settles` (a schedule inserted inside section 3(1): its clauses are `["1"]` and `["2"]`) |
| Root language (item 4) | both fields: `file.root_lang`, the root's own `xml:lang` or `null`, and `file.lang`, the effective language | `root_lang` `en-NZ` on 7,992 roots and `null` on 898; `lang` `en-NZ` on all 8,890 | `test_a_refused_file_gives_only_its_file_record` (both fields, read and refused files); the validator checks that `lang` is `root_lang` or `en-NZ` (`test_each_break_is_caught`) |
| "3,001 files" (item 6) | none needed | no document in the repository says "3,001 files". This spec's one 3,001 (Baseline, below) reads "3,001 provisions (not files; AUDIT-A6 D5)". | — |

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

### Claude's extract (version 2; queue 07 item 2, queue 06 addendum A6 item 4)

Written by `tools/extract.py` from `tools/ingest.py`'s JSON of all 8,890
files (none refused), with the work ids of the corpus manifest. Until queue
12 its manifest was `results/extract/manifest.json`; since version 3 that
is the version 3 extract's, and version 2 is written as its projection, with
the manifest `results/extract/manifest-v2.json` (below). The totals below
are in `results/extract/totals.json` (`docs/review/extract_totals.py`, which
counts any parser's extract the same way). The shards are not committed
(parent decision of 2026-12-15: commit the manifest with its hashes and the
generator, and check by regenerating):

```sh
python3 tools/ingest.py <corpus>/xml --recursive --classification pco -o <scratch>/norm --quiet
python3 tools/extract.py <scratch>/norm --manifest <corpus>/manifest.jsonl -o <scratch>/extract-v2 \
    --format-version 2
python3 tools/extract_check.py <scratch>/extract-v2/manifest.json --expect results/extract/manifest-v2.json
```

- 3,998,343 lines in 788 shards: the header and 3,998,342 records. The
  validator finds no problem. Two extracts, written from two separate ingest
  runs, give the same bytes in all 788 shards and the manifest. Ingest takes
  120 s (peak 1.3 GB); the extract 40 s (peak 0.8 GB).
- Files: 8,890, all read; 2,992 Acts and 5,898 regulations; `root_lang`
  `en-NZ` on 7,992 roots and absent on 898 (`lang` is `en-NZ` for all).
- Ids: 1,471,668 rows (target 419,674, non-target 1,051,994); 1,471,522
  distinct. This is the baseline's 1,465,805 plus SR 2016/225's 5,863.
- Provisions: 1,505,119 rows. Host 1,142,506 = prov 218,938 + subprov
  367,257 + label-para 556,311. Non-host 362,613, of which non-operative
  2,726 (label-para 2,407, subprov 177, prov 142). Before version 2, host was
  1,145,232: the baseline's 1,137,799 plus SR 2016/225's 7,433. Host
  provision language: `en-NZ` 1,139,546, `mi-NZ` 2,960. Labels: 369 host and
  37 non-host `prov`s have an empty label. Every `subprov` and `label-para`
  row has no id.
- References: 822,473 rows = extref 294,893, intref 214,244,
  amending-provision 176,618, leg-title 59,211, atidlm:link 51,609, term
  25,556, pageref 340, resourcepair 1, quote.in 1. This is the baseline's
  819,447 plus SR 2016/225's 3,026. Host 478,260; non-host 344,213, of which
  non-operative 447 (intref 307, extref 65, pageref 51, atidlm:link 13,
  leg-title 11). Before version 2, host was 478,706. No `site_id` is `null`.
  References without a `ref_id`: as in the baseline, plus atidlm:link
  51,609 (a link's id is in `atidlm:xmlId`), pageref 12 and resourcepair 1.
  The quote.in has an id of its own.
- Notes: 186,767 (186,766 with an id, 167,420 with a `provision_id`);
  185,684 identifiers, 185,598 titles, 186,902 dates; 1,913 notes name no
  identifier.
- Language: 3,425 `lang` rows in 38 files; 2,976 provision rows in `mi-NZ`
  (2,960 host, 16 non-host) in 36 files. These are the auditor's counts
  (AUDIT-A6 D5).

Against version 1 (`compare_extracts.py`, the queue 07 extract as A): 3,172
differences, all of two classes, `provision host differs` 2,726 and `ref
host differs` 446: the rows the non-operative rule moves out of host. The
schema lists `non_operative` as never carried by version 1. Nothing else
differs, and nothing is unclassified.

Against Astra's extract at 4de6617 (`results/astra/extract/manifest.json`
on `codex/astra-tooling`, version 1): with `non_operative` dropped and
Astra's header line in place of Claude's, Claude's extract is
**byte-identical to Astra's in all 736 shards** (`jsonl_sha256` and row
count per shard; 3,998,343 rows). Astra's comparison at b78bbb0 found 3,172
host-scope rows apart; those are the rows above. Against Astra's extract at
41a4de9, before Astra conformed to version 1, `docs/review/EXTRACT-COMPARE.md`
joins the two extracts row by row and classifies every difference.

### Claude's extract (version 3; queue 12)

Written the same way, with the same code but for the extract's own files
(`tools/extract.py`, `tools/nzlaw/extract_format.py`); the parser's files
are unchanged. Its manifest is `results/extract/manifest.json`, its totals
`results/extract/totals.json`, and the recount from it
`results/extract/recount.json`:

```sh
python3 tools/extract.py <scratch>/norm --manifest <corpus>/manifest.jsonl -o <scratch>/extract
python3 tools/extract_check.py <scratch>/extract/manifest.json --expect results/extract/manifest.json
python3 tools/extract_recount.py <scratch>/extract/manifest.json --expect-report results/corpus/report-summary.json
```

- 3,998,343 lines in 853 shards: the same rows as version 2, each with the
  version 3 fields. The validator, with the version 3 checks, finds no
  problem (38 s, peak 0.28 GiB). The extract takes 39 s (peak 0.78 GiB).
- Projected to version 2 (`docs/review/match_manifest.py`), it equals the
  version 2 extract of queue 11 (`parser_revision` 932a1357…, the manifest
  committed before this version) in all 788 shards, and, with Astra's header
  line, Astra's committed version 2 extract (`results/astra/extract/`) in
  all 788. The version 2 projection written by `--format-version 2`
  (`results/extract/manifest-v2.json`) differs from the queue 11 manifest
  only in `parser_revision`, and so only in shard 0, which holds the header.
- Files: `status` `in-force` 7,789, `not-in-force` 1,101, `repealed` 0
  (no root carries a `date.terminated` other than `nulldate`).
- Ids by scope: targets `host` 358,523, `non-operative` 601, `non-host`
  60,550; non-targets `host` 508,629, `non-operative` 596, `non-host`
  542,769. Host targets by status: `live` 337,349, `repealed` 20,954,
  `expired` 219, `not-in-force` 1. All ids by status: `live` 1,414,123,
  `repealed` 56,914, `expired` 628, `not-in-force` 3.
- References with citation titles: 4,068 extrefs (4,054 with one title, 14
  with several; 4,136 titles, none empty).
