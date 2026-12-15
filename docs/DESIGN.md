# Design notes

This skeleton follows the Canadian project's kernel check: a reference carries
the index of its target, and Lean recomputes the result with one list lookup
and one comparison, proved by `decide`. New Zealand labels are not integers, and
a reference can land on a live provision, a repealed one, or nothing. Those are
different faults, so the reference also carries a status and the kernel checks
the claim.

The inputs in this repository are synthetic. Nothing here is a count of faults
in New Zealand legislation.

## What is proved

For each instrument the shard proves:

- the generator's status claims match the lookup
- the dangling internal references are exactly the stated list
- the internal references to repealed provisions are exactly the stated list
- the same four lists for external references: missing instrument, missing
  provision, repealed provision, repealed instrument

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
- `quote` and `quote.in`, and a non-empty `quote` attribute
- `schedule.amendments` and its group elements
- `notes`, `history`, `history-note`, `editorial-note`, `amends-note`
- `example` and `footnote`

`schedule.provisions` stays part of the host. A schedule that sets out the
host's own clauses (the usual case, and the Cook Islands / High Court Rules
shape in the PCO guide) is the host's text. A schedule that reprints another
Act in that same element would be charged to the host. Real files have to show
how reprints are marked before that rule should change.

## Markup the parser has not seen

The rules above were written against the 25 pilot Acts and the synthetic
fixtures. A file with markup outside them is refused (`UnknownMarkup`), not
guessed at. An unknown element might be non-host text: a regulation's
`explnote` is "not part of the regulations", and read as host text it would
add references and labels that are not the instrument's. A file is refused for:

- an element or attribute name outside the vocabulary: every name in the
  pilot Acts and fixtures, plus names the parser handles by rule (`head6`,
  `footnote`, `deletewords`, `in.amend`, `sr.no`, `bill.no`)
- an unseen value of an attribute the parser reads (`deletion-status`,
  `quote`, `in.amend`)
- a link attribute on an element the parser does not read as a reference

The check is by name. The attributes the parser reads (`id`, `href`,
`deletion-status`, `quote`, `in.amend`, `xml:lang`) are read the same way on
every element, so a known name on a new element is not refused. A corpus run
keeps going after a refusal, writes every refused file with its reason, names
and nearest id to a refusal list, and exits non-zero. The corpus id index
records a refused file's ids by a plain scan, with class `unparsed`. Adding a
name to the vocabulary means first deciding what the element is: host or
non-host text, a target or not.

## Open questions

1. **Implicit subsection (1).** The PCO guide says a provision with a single
   subprovision omits the printed `(1)`, and a citation of "section 3(a)" may
   mean `3(1)(a)`. This parser does not invent that `(1)`. An empty label adds
   no path step. Real files will show whether that misses targets.

2. **`deletion-status`.** The guide says the attribute's presence means the
   structure was deleted, and the value table also includes `not-in-force`.
   This code reads `repealed` and `revoked` as repealed, `expired` and
   `spent` as expired (a list of its own), and `not-in-force` as its own
   status. Any other value is refused (see below). Whether an expired or
   spent target is a fault at all is undecided. A not-in-force target is not
   currently a fault.

3. **Legitimate references to repealed provisions.** Transitional text and
   "as it read before" citations will show up as repealed-target faults. The
   plan was to classify those, not only count them. That classification is not
   built.

4. **`extref` `document`.** Resolution treats `document` as the target
   instrument's root `id`. Real files may use a work id or some other
   identifier. Until an API extract is available, that mapping is a guess.
   The external provision key is `instrumentId#provisionId`.

5. **Corpus index in every shard.** The fixture index is small. A full statute
   book cannot copy every provision into every shard and still stay near the
   memory bound that made the position trick necessary. A later design should
   keep the kernel check as one lookup, against a list that contains only what
   that shard needs, or against a shared index built once.

6. **Latest version.** The version list in the published API schema has no
   `is_latest` flag (search results do, on `latest_matching_version`). The
   client picks the greatest `YYYY-MM-DD` in `version_id`. That should be
   checked against a real payload.

7. **Reprints inside `schedule.provisions`.** See above. The Canadian project's
   largest false-positive class was reprinted text charged to the host. The
   blocks listed above are excluded from day one. A reprinted Act that is not
   in one of those blocks will still be counted.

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
    (structured elements, plus `(YYYY No N)`, `(SR YYYY/N)` or `(LI YYYY/N)`
    when the note has it). Each note's `amending-provision` link is resolved
    by id and compared with the note's one identifier; titles in
    `amending-leg` are never matched. Assent, commencement and version dates
    and repeal histories are not checked yet. Māori spans are the text whose
    effective `xml:lang` is `mi-NZ`; parity is a stub, and when it exists it
    should compare structure only.

11. **XML bytes from the website.** The API returns a format URL. In the
    documentation that URL is on `www.legislation.govt.nz`, which answers
    HTTP 202 to automated clients. The client reports that and stops. It does
    not change its user agent or retry. An API key may or may not make that
    URL succeed. That is untested, because this environment has no key.
