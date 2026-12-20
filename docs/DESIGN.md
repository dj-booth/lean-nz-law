# Design notes

Structural checks of published text. Not legal advice. Not an official version.

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.

This skeleton follows the Canadian project's kernel check: a reference carries
the index of its target, and Lean recomputes the result with one list lookup
and one comparison, proved by `decide`. New Zealand labels are not integers, and
a reference can land on a live provision, a repealed one, or nothing. Those are
different faults, so the reference also carries a status and the kernel checks
the claim.

Lean checks a position hint against the requested ID and searches the supplied
rows if the hint misses. For nonempty IDs, absence means absence from those rows.
The choice of rows and their correspondence to published XML remain Python
assumptions. See `NzLaw/Basic.lean` and the synthetic examples in `Gen/Data/`
and `Gen/Check/`.
The Canadian project's corrected dangling count is 132 (101 internal + 31 external)
(see its `CORRECTIONS.md`, lines 92–94). That total describes the Canadian data.

## What is proved

For each instrument the fixture shard proves the following statements.

- the generator's status claims match the lookup
- the dangling internal references are exactly the stated list
- the internal references to repealed and expired provisions are exactly the stated list
- the external lists identify missing instruments and provisions, repealed
  and expired provisions, and repealed instruments

`not-in-force` is a status of its own. It is not a dangling reference and it is
not a reference to a repealed provision.

Duplicate labels are an executable check in the defect report. The same label
path in one context (`body` or `sch1`) and one language (the inherited
`xml:lang`) is a duplicate. A repeated subsection number under different
sections is not, because the path includes the parents, and a Māori provision
and its English parallel are not, because their languages differ. Paragraph
labels also restart inside every definition (`def-para`), so the check
compares each provision's numbering scope, not its bare path. The scope is
the label path plus one step per enclosing element that restarts numbering:
a definition, a schedule Part, a heading group (`head1`–`head6`), a form, a
table cell, a formula variable, a preamble and each of its blocks, or a
block that opens a new list with its own lead-in text. Label-paras that follow a definition as its siblings take
its step. Paragraph (a) of two definitions in one interpretation section is
not a duplicate. A duplicated section number is one finding: its colliding
subsections and paragraphs are listed under it (`cascade`). Each finding says
whether two copies are live, the number was reused after a repeal, every
copy is repealed, or the copies have the label-order shape of a parallel
Māori and English text without `xml:lang` (`parallel-text`: one container's
labels run S then S again, or two containers hold sections with the same run
of labels), or the copies are versions of one clause to choose between
(`alternatives`: each copy after the first follows its same-numbered sibling
and a line that reads only "or", as in Public Bodies Leases Act 1969 Sch 1
cl 17). An "or" line inside a copy's own container (`<para><text>or</text>
<label-para>…`, seen only in PCO forms the gate refuses) is not read as
that shape.

## What is left out of the host's own references

References inside these blocks are stored on the JSON and marked `host: false`.
They are not emitted as the instrument's references:

- `amend` and `amend.in`, and an `in.amend` attribute of `yes`, `true`, or `1`
- `quote` and `quote.in`, and a `quote` value of 1 or 2
- `schedule.amendments` and its group elements
- `notes`, `history`, `history-note`, `editorial-note`, `amends-note`
- `example` and `footnote`
- a regulation's explanatory note (`explnote`) and promulgation statement
  (`promulgation`), a PCO note (`pcnote`), and the outlines of old Acts and
  regulations (`skeletons`, `skeleton.act`, `skeleton.reg`)
- words an amendment struck out (`struckoutwords`); inserted words
  (`insertwords`) stay host text
- a convention's end matter (`conv.end`: its signatures and annexed
  schedules, after its articles), a `signature-block`, and a provision
  marked `skeleton="yes"`

The last two bullets are **non-operative matter** (parent decision of
2026-12-15, queue 06 addendum A6 item 4): `struckoutwords`, `conv.end`,
`signature-block` and `skeleton="yes"` (`NON_OPERATIVE_BLOCKS` in
`tools/nzlaw/parse_xml.py`). It is non-host like the rest, but every count
that splits host from non-host gives it apart (the report's "Non-operative
matter" section, the extract's `non_operative` field), so the 2,726
provisions and 447 references it moves out of the host stay visible. Another
non-host block inside it wins (amending text in a convention's annex is
amending text). A convention's articles (`conv.body`) stay host text. A
target or definition inside non-operative matter is still one a host
reference may land on: host clauses cite the schedules a convention's end
matter holds (the Takeovers Code in SR 2000/210 cites its own schedules), so
such a reference is not dangling. `docs/EXTRACT-FORMAT.md`, "Non-operative
matter", has the rule in full and the corpus counts by block.

`schedule.provisions` stays part of the host. A schedule that sets out the
host's own clauses (the usual case, and the Cook Islands / High Court Rules
shape in the PCO guide) is the host's text. A schedule that reprints another
Act in that same element would be charged to the host. Real files have to show
how reprints are marked before that rule should change.

## Markup the parser has not seen

The rules above were first written against the 25 pilot Acts and the synthetic
fixtures. A file with markup outside them is refused (`UnknownMarkup`), not
guessed at: an unknown element might be text that is not the host's, or a link
the parser would drop. A file is refused for:

- an element or attribute name outside the vocabulary
- an unseen value of an attribute the parser reads (`deletion-status`,
  `quote`, `in.amend`) or checks (`prospective.consolidation`, `amend.level1`)
- a link attribute on an element the parser does not read as a reference
- link metadata that does not classify (below)

A refusal lists every reason the file has, not only the first. The corpus id
index classifies a refused file's ids outside its unseen markup by the checked
rules and marks the rest `unparsed`.

**Vocabulary decisions (AUDIT-5 item 2).** Every name the 8,890-file corpus
uses outside the pilot vocabulary was decided one by one: 52 elements and 44
attributes. All 8,890 files are read. The last refused file was SR 2016/225:
its `quote.in` (DLM6955623) carries an `href` to the root id of the Māori
Language Act 2016, a quoted bilingual title inside a citation in a form.
Since queue 07 item 0, a `quote.in` with an `href` is read as a reference of
kind `quote.in`. It is quoted text, so the reference is never the host's.
Any other element with a link attribute still refuses the file. Before the decisions, 7,609 files
were refused, and 115,112 of the corpus's 568,298 citation hrefs sat under
unseen markup; now none do. In the tables, *Rule* is how the walk reads the
element: `root` (an instrument root, with `act`'s status rules), `non-host`,
`host` (with a rule of its own), `inline`, `inherit` (host or not, live or not,
as the element it sits in), `link` or `metadata` (no text). *Files* and
*Citation refs under* are counted with the vocabulary as it was before
(`intref`, `extref` and `leg-title` hrefs under the name). *Links under*
counts `atidlm:link` elements. The tables are generated by
`docs/review/vocab_table.py` from `docs/review/vocab_survey.py --vocabulary
audit4`.

A regulation's enacting words (`pursuant`) are host text, like an Act's long
title and preamble. 10,770 of the 10,781 citation hrefs under `pursuant` are
outside the old-regulation skeletons, and every one with an id is read as host
except one in an `amends-note`. The history notes inside `pursuant` give
non-host `amending-provision` links. An explanatory note's references are
non-host and counted on their own, under block `explnote`: 10,935 extref,
3,458 intref and 2,962 leg-title hrefs, 15 `amending-provision` links and 4,688
Arbortext links (`docs/review/vocab_counts.py`).

**Arbortext links.** An `atidlm:link` is a link with no `href`. It stands
where an `intref`, `extref`, `leg-title` or `amending-provision` would. Its
kind is the `atidlm:markupType` of its one `atidlm:resourcepair`, and its
target is that pair's `atidlm:targetXmlId`. All 51,609 links in 2,025 files
were checked: none sits inside or beside a reference element whose `href`
carries its target, so every one is in the class `link-metadata-only`
(`docs/review/atidlm_census.py`). Each is read as a reference of kind
`atidlm:link`, with `ref_kind` `link-metadata-only`, `link_kind` from the pair,
and `href` the pair's target. Links are counted and their targets located in
the report, but they are not Lean claims and not cross-reference findings:
their target comes from link-manager metadata, not from the markup's own
references. One `resourcepair` outside any link (SL 2014/179) is read the same
way. A link that does not have exactly one pair of one of those four kinds with
a target, or holds text outside its `atidlm:linkcontent`, refuses the file
(`unclassified-link`). None does.

| Element | Rule | Host | Target | Text read | Files | Citation refs under | Links under | Note |
|---|---|---|---|---|---:|---:|---:|---|
| `regulation` | root | host | yes (root id) | yes | 5,898 | 164,772 | 17,498 | secondary legislation; same status attributes as act |
| `pursuant` | host | host | no | yes | 5,882 | 10,781 | 2,056 | enacting words in front; site and numbering scope 'pursuant' |
| `promulgation` | non-host | non-host (`promulgation`) | no | yes | 5,884 | 4,755 | 965 | issuing authority, Gazette date, administering office |
| `gazette-date` | inherit | as enclosing element | no | yes | 5,883 | 0 | 0 | in promulgation |
| `issue-authority` | inherit | as enclosing element | no | yes | 5,877 | 4,755 | 965 | in promulgation; cites the publication Act |
| `explnote` | non-host | non-host (`explnote`) | no | yes | 4,709 | 17,355 | 4,688 | 'not part of the regulations' |
| `explnote.group` | inherit | as enclosing element | no | yes | 620 | 1,855 | 0 | in explnote |
| `explnote.subhead1` | inherit | as enclosing element | no | yes | 37 | 0 | 0 | in explnote |
| `explnote.subhead2` | inherit | as enclosing element | no | yes | 1,984 | 7 | 0 | in explnote |
| `explnote.crosshead` | inherit | as enclosing element | no | yes | 49 | 0 | 0 | in explnote |
| `explnote.part` | inherit | as enclosing element | no | yes | 3 | 88 | 0 | in explnote |
| `explnote.ris` | inherit | as enclosing element | no | yes | 4 | 7 | 0 | in explnote (regulatory impact statement) |
| `gg` | inherit | as enclosing element | no | yes | 4,369 | 0 | 0 | in cover (non-host) |
| `made` | inherit | as enclosing element | no | yes | 4,330 | 0 | 0 | in cover (non-host) |
| `made.at` | inherit | as enclosing element | no | yes | 4,293 | 0 | 0 | in made |
| `made.present` | inherit | as enclosing element | no | yes | 4,289 | 0 | 0 | in made |
| `title.former` | inherit | as enclosing element | no | yes | 179 | 0 | 0 | in cover (non-host) |
| `sig.officer` | inherit | as enclosing element | no | yes | 1,051 | 0 | 0 | in signature-block |
| `sig.separator` | inherit | as enclosing element | no | yes | 2 | 0 | 0 | empty, in signature-block |
| `authorisation` | inherit | as enclosing element | no | yes | 267 | 1,564 | 17 | in form: the form's own words |
| `proclamation` | inherit | as enclosing element | no | yes | 23 | 0 | 0 | closing words in end |
| `pcnote` | non-host | non-host (`pco-note`) | no | yes | 1 | 0 | 0 | PCO note on the release |
| `skeleton.reg` | non-host | non-host (`skeleton`) | no | yes | 26 | 48 | 0 | outline of an old regulation, in skeletons |
| `skeleton.reg.cover` | inherit | as enclosing element | no | yes | 26 | 0 | 0 | in skeleton.reg |
| `skeleton.reg.front` | inherit | as enclosing element | no | yes | 26 | 11 | 0 | in skeleton.reg |
| `skeleton.reg.body` | inherit | as enclosing element | no | yes | 26 | 37 | 0 | in skeleton.reg |
| `skeleton.reg.end` | inherit | as enclosing element | no | yes | 26 | 0 | 0 | in skeleton.reg |
| `conv.front` | inherit | as enclosing element | no | yes | 47 | 0 | 6 | front of a convention, like conv.body |
| `preamble.headlev2` | inherit | as enclosing element | no | yes | 28 | 1 | 0 | heading in a preamble block |
| `preamble.headlev3` | inherit | as enclosing element | no | yes | 1 | 0 | 0 | heading in a preamble block |
| `quoted-heading` | inherit | as enclosing element | no | yes | 3 | 0 | 0 | in quote (non-host) |
| `date.text` | inherit | as enclosing element | no | yes | 5 | 0 | 0 | in history-item (non-host) |
| `changeable` | inline | as enclosing element | no | yes | 21 | 16 | 0 | wraps a citation |
| `subscript` | inherit | as enclosing element | no | yes | 131 | 0 | 0 | formatting |
| `leader` | inherit | as enclosing element | no | yes | 51 | 0 | 0 | formatting (dot leader) |
| `fraction` | inherit | as enclosing element | no | yes | 5 | 0 | 0 | formatting |
| `numerator` | inherit | as enclosing element | no | yes | 5 | 0 | 0 | in fraction |
| `denominator` | inherit | as enclosing element | no | yes | 5 | 0 | 0 | in fraction |
| `graphic-text` | inherit | as enclosing element | no | yes | 29 | 0 | 0 | text of a graphic |
| `external-document` | metadata | no text | no | no | 3 | 0 | 0 | fileref names a PDF; its text is not in the XML |
| `info` | metadata | no text | no | no | 5 | 0 | 0 | editor information, empty |
| `user` | metadata | no text | no | no | 5 | 0 | 0 | editor user, empty |
| `atict:info` | metadata | no text | no | no | 3 | 0 | 0 | editor information, empty |
| `atict:user` | metadata | no text | no | no | 3 | 0 | 0 | editor user, empty |
| `atidlm:link` | link | as enclosing element | no | kind and target from its pair | 2,025 | 0 | 51,609 | a link with no href; kind and target from its pair |
| `atidlm:linkcontent` | link | as enclosing element | no | yes (the link's text) | 2,025 | 0 | 0 | the link's visible text |
| `atidlm:resourcepair` | link | as enclosing element | no | no (link data) | 2,025 | 0 | 0 | the link's kind (markupType) and target (targetXmlId) |
| `atidlm:metadata` | link | as enclosing element | no | no (link data) | 2,025 | 0 | 0 | name/value metadata in a pair |
| `atidlm:delete` | link | as enclosing element | no | no (link data) | 6 | 0 | 0 | empty link-manager marker |
| `resourcepair` | link | as enclosing element | no | no (link data) | 1 | 0 | 0 | a resource pair outside a link |
| `metadata` | link | as enclosing element | no | no (link data) | 1 | 0 | 0 | name/value metadata in a pair |
| `delete` | link | as enclosing element | no | no (link data) | 2 | 0 | 0 | empty link-manager marker |

| Attribute | Rule | On | Files | Citation refs under | Note |
|---|---|---|---:|---:|---|
| `series` | metadata | `regulation`, `schedule`, `explnote`, `part` | 4,010 | 152,164 | instrument metadata, repeated below the root |
| `gazette-only` | metadata | `regulation`, `explnote`, `schedule`, `part` | 5,898 | 164,772 | instrument metadata, repeated below the root |
| `imperial` | metadata | `regulation`, `explnote`, `schedule`, `part` | 5,898 | 164,772 | instrument metadata, repeated below the root |
| `sr.type` | metadata | `regulation`, `explnote`, `schedule`, `part` | 5,898 | 164,772 | instrument metadata, repeated below the root |
| `date.gazetted` | metadata | `regulation`, `explnote`, `schedule`, `part` | 5,896 | 164,762 | instrument metadata, repeated below the root |
| `date.signed` | metadata | `regulation`, `explnote`, `schedule`, `part` | 5,422 | 164,742 | instrument metadata, repeated below the root |
| `rule-after` | metadata | `explnote` | 4,709 | 17,355 | a rule printed after an explanatory note |
| `rule-before` | metadata | `explnote` | 4,709 | 17,355 | a rule printed before an explanatory note |
| `auto.number` | metadata | `label` | 4,389 | 0 | label numbered by the editor; an empty label stays empty |
| `date.instructed` | metadata | `act`, `part`, `schedule`, `subpart` | 447 | 19,769 | drafting-office metadata |
| `instructing.office` | metadata | `act`, `part`, `schedule`, `subpart` | 554 | 22,765 | drafting-office metadata |
| `hard.copy.reprint` | metadata | `regulation`, `explnote`, `schedule`, `act` | 684 | 18,606 | drafting-office metadata |
| `sonz` | metadata | `regulation`, `explnote`, `schedule`, `act` | 684 | 18,606 | drafting-office metadata |
| `description` | metadata | `regulation`, `explnote`, `schedule`, `act` | 683 | 18,606 | drafting-office metadata |
| `footer` | metadata | `part`, `schedule`, `explnote` | 4 | 224 | printed page footer |
| `charoff` | metadata | `colspec` | 67 | 0 | table alignment |
| `char` | metadata | `colspec`, `entry` | 47 | 5 | table alignment |
| `ref` | metadata | `info`, `atict:info` | 8 | 0 | editor information |
| `tracking` | metadata | `info`, `atict:info` | 8 | 0 | editor information |
| `fullname` | metadata | `user`, `atict:user` | 8 | 0 | editor user (a name; never printed) |
| `user` | metadata | `user`, `atict:user` | 8 | 0 | editor user (an id; never printed) |
| `color` | metadata | `user` | 3 | 0 | editor user |
| `prospective.consolidation` | checked | `regulation`, `explnote`, `schedule`, `act` | 1,637 | 42,827 | 'F' only: not a prospective consolidation |
| `prospective.consolidation.based.on` | checked | `regulation`, `explnote`, `schedule`, `act` | 678 | 18,567 | empty only |
| `prospective.consolidation.base.version` | checked | `regulation`, `act` | 678 | 18,567 | empty only |
| `amend.level1` | checked | `entry` | 3 | 0 | struck out at a bill stage; only on an element with no text |
| `atidlm:markupType` | link | `atidlm:resourcepair`, `resourcepair` | 2,026 | 0 | read: the reference element the link stands for (link_kind) |
| `atidlm:targetXmlId` | link | `atidlm:resourcepair`, `resourcepair` | 2,026 | 0 | read: the link's target (href) |
| `atidlm:sourceXmlId` | link | `atidlm:resourcepair`, `resourcepair` | 2,026 | 0 | recorded as link_source |
| `atidlm:xmlId` | link | `atidlm:link` | 2,025 | 0 | recorded as link_id |
| `atidlm:key` | link | `atidlm:link`, `atidlm:delete`, `delete` | 2,032 | 0 | link-manager metadata |
| `atidlm:branchLabel` | link | `atidlm:link`, `atidlm:delete`, `delete` | 2,032 | 0 | link-manager metadata |
| `atidlm:name` | link | `atidlm:metadata`, `atidlm:link`, `metadata` | 2,026 | 0 | link-manager metadata |
| `atidlm:state` | link | `atidlm:metadata`, `atidlm:link`, `atidlm:resourcepair`, `resourcepair` | 2,026 | 0 | link-manager metadata |
| `atidlm:isIncludeOrRef` | link | `atidlm:resourcepair`, `resourcepair` | 2,026 | 0 | link-manager metadata |
| `atidlm:seqNum` | link | `atidlm:resourcepair`, `resourcepair` | 2,026 | 0 | link-manager metadata |
| `atidlm:targetKey` | link | `atidlm:resourcepair`, `resourcepair` | 2,026 | 0 | link-manager metadata |
| `atidlm:targetName` | link | `atidlm:resourcepair`, `resourcepair` | 2,026 | 0 | link-manager metadata |
| `atidlm:sourceName` | link | `atidlm:resourcepair`, `resourcepair` | 2,026 | 0 | link-manager metadata |
| `atidlm:targetLocator` | link | `atidlm:resourcepair`, `resourcepair` | 2,026 | 0 | link-manager metadata |
| `atidlm:sourceLocator` | link | `atidlm:resourcepair`, `resourcepair` | 2,026 | 0 | link-manager metadata |
| `atidlm:value` | link | `atidlm:metadata`, `metadata` | 2,026 | 0 | link-manager metadata |
| `atidlm:locale` | link | `atidlm:metadata`, `metadata` | 2,026 | 0 | link-manager metadata |
| `atidlm:parentFolderId` | link | `atidlm:link` | 1,123 | 0 | link-manager metadata |

## Open questions

Each question as first written, then where it stands at the end of the
standing backlog (B12; the commits and counts are in
[BACKLOG-claude.md](BACKLOG-claude.md)).

1. **Implicit subsection (1).** The PCO guide says a provision with a single
   subprovision omits the printed `(1)`, and a citation of "section 3(a)" may
   mean `3(1)(a)`. This parser does not invent that `(1)`. An empty label adds
   no path step. Real files will show whether that misses targets.
   *Now:* still true of the parser. References below section level are read
   from link text (`nzlaw/subdiv.py`, 5a34e80): `(1)(a)` of a provision with
   no subsection (1) but an `(a)` straight under it is the outcome
   `implicit (1)`, and `(a)` of a provision whose one `(a)` is in subsection
   `(N)` is `under (N)`; both are listed apart as readings
   (`subdivision_readings`, 720 in the corpus), not as findings.

2. **`deletion-status`.** The guide says the attribute's presence means the
   structure was deleted, and the value table also includes `not-in-force`.
   This code reads `repealed` and `revoked` as repealed, `expired` and
   `spent` as expired (a list of its own), and `not-in-force` as its own
   status. Any other value is refused (see below). Whether an expired or
   spent target is a fault at all is undecided. A not-in-force target is not
   currently a fault.
   *Now:* unchanged. References to expired provisions are their own
   kernel-proved list (corpus 109), next to the repealed ones (8,582), and
   the classes of question 3 cover both. Not-in-force targets are counted in
   `counts.json`; the corpus has none.

3. **Legitimate references to repealed provisions.** Transitional text and
   "as it read before" citations will show up as repealed-target faults. The
   plan was to classify those, not only count them. That classification is not
   built.
   *Now:* built (B4, 9dbd045; [INACTIVE-REFS.md](INACTIVE-REFS.md)). Ordered
   rules put each reference to a repealed, expired or revoked target in one
   of five classes: (a) stale operative text, (b) transitional or savings,
   (c) "as it read before" or "despite the repeal", (d) the citing site is
   itself repealed or not in force, (e) unclear. It is a mechanical reading
   of the surrounding words, so class (a) is a list of candidates: in the
   second hand-checked sample, 13 of 18 (a) rows were stale on reading, and
   43 of 50 rows overall were in the right class.

4. **External targets.** The pilot's `extref` elements use IDs without a
   document attribute. Resolution tries the loaded ID index first. The
   fixture `document` attribute and citation wording are fallbacks. A title
   inferred from prose needs independent review.
   *Now:* an `extref` (and an Act citation, `leg-title`) is resolved by its
   id alone: PCO ids are unique across the statute book, and real `extref`
   elements carry only `href` and `id`. The `document` attribute is read
   only in the synthetic fixtures. The words of a citation are never used to
   resolve or attribute a reference (AUDIT-2 item 3, 2569077). An id no
   loaded instrument holds is listed as unverified with its reason, from the
   full-corpus id index (bb6f038): in an unloaded corpus instrument, nowhere
   in the corpus, a web address, or held by several instruments.

5. **Corpus index in every shard.** The fixture index is small. A full statute
   book cannot copy every provision into every shard and still stay near the
   memory bound that made the position trick necessary. A later design should
   keep the kernel check as one lookup, against a list that contains only what
   that shard needs, or against a shared index built once.
   *Now:* the second design. Each instrument has a data module (its target
   rows) and a check module; a check module imports the data modules of the
   instruments its external references name, and a check module with more
   than 12 reference chunks is split into Part modules (fdaadd5). A missed
   position hint makes the kernel search the whole list, so a claimed absence
   is proved against all of that instrument's rows (e34f0e0; forged claims
   rejected, B1(f)). All 8,890 corpus instruments are checked this way, one
   `lean` process at a time ([CORPUS-RUNNER.md](CORPUS-RUNNER.md)).

6. **Latest version.** Fresh descending pages must account for the declared
   total. The client chooses the latest date through today in New Zealand.
   Equal dates sort by suffix length then alphabetically. The server's
   suffix policy and paging support still need confirmation.
   *Now:* Astra's fetch hardening (504b551, [astra/FETCH.md](astra/FETCH.md))
   tests listing, sorting, the total check, future-dated versions, suffixes
   and 403/429 handling offline with injected transports. The live server's
   behaviour is still unconfirmed: this project makes no request to
   legislation.govt.nz.

7. **Reprints inside `schedule.provisions`.** See above. The Canadian project's
   largest false-positive class was reprinted text charged to the host. The
   blocks listed above are excluded from day one. A reprinted Act that is not
   in one of those blocks will still be counted.
   *Now:* still open. The excluded blocks are audited rule by rule on the
   pilot in [BACKLOG-claude.md](BACKLOG-claude.md) (pilot.patch rule 7), and
   every excluded reference is counted by the block that excludes it
   (`counts.json`).

8. **Definitions.** `def-term` text inside a host `def-para` is collected.
   A defined-term link (`term`) is checked in the report against its own
   instrument: its href should be a host `def-term` or `def-para`, and the
   definition should not be repealed or expired. It is not a kernel check:
   `def-term` ids are not reference targets, so the Lean rows do not hold
   them. An Act citation (`leg-title`) points at an instrument's root id,
   which is a host target of that instrument (kind `act`), so it resolves
   like an `extref` and is a Lean `ExtRef` claim when the instrument is
   loaded.

9. **Single-subprovision and schedule clause numbering.** Schedule context is
   `sch` plus the schedule's label (`1` becomes `sch1`). Two schedules with
   the same label would share a context.

10. **Amendment chains and te reo parity.** History notes are parsed
    (structured elements, plus `(YYYY No N)`, `(YYYY No N (L))` or
    `(YYYY No N (P))` for a local or private Act, `(SR YYYY/N)`,
    `(LI YYYY/N)` or `(SL YYYY/N)` when the note has it). Each note's
    `amending-provision` link is resolved by id and compared with the
    instrument the note names by structure: its one identifier or, with
    none, the one instrument whose root id a `leg-title` or `citation` in the
    note links. With neither, the title route (queue 09 item 6): a note with
    exactly one `amending-leg` names the instrument whose title it is, when
    exactly one manifest work has that title (compared case-, space- and
    diacritic-insensitively, so a different year is a different title). The
    title route is its own category (`named_by` "amending-leg title", its own
    row in the series table and its own "nowhere" outcome), never counted as
    an identifier match. The corpus index keeps only the titles such notes
    give, so an index built without the manifest names nothing by title. In
    a note of secondary legislation, `(YYYY No N)` whose link's one holder
    is SR YYYY/N is a format variant, not a fault.
    `nzlaw.chains` also checks each note's commencement date (present; not
    before the amending instrument's assent or signature, from the corpus
    index's root dates; not after the version's as-at date), that a deleted
    provision has a note recording its deletion and the converse, and that
    one provision's amendment dates are monotone. Its findings are
    descriptive, report only, not Lean claims. Māori spans are the text whose
    effective `xml:lang` is `mi-NZ`. Parity (`nzlaw.tereo`) compares labels
    only: for each of Astra's pairs of a Māori run and its English run, a
    Lean `labelsMatch` claim where the labels of the two runs agree. These
    checks, and Astra's separate XML analyses, check structure. They cannot
    establish equivalence of meaning or legal effect.

11. **XML downloads.** The dated XML URL may be on the www host. The client
    authenticates both approved hosts directly and stops at a challenge.
    See [fetch verification](astra/FETCH.md) for the offline test boundary.
