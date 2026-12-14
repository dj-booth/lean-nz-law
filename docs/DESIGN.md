# Design notes

Structural checks of published text, not legal advice.

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version of any legislation.

Lean checks a position hint against the requested ID and searches the supplied
rows if the hint misses. For nonempty IDs, absence means absence from those rows.
The choice of rows and their correspondence to published XML remain Python
assumptions. See `NzLaw/Basic.lean` and the synthetic examples in `Gen/Shard0.lean`.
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
path in one context (`body` or `sch1`) is a duplicate. A repeated subsection
number under different sections is not, because the path includes the parents.
Paragraph labels also restart inside every definition (`def-para`), so the
check compares each provision's numbering scope (its label path plus one step
per enclosing definition), not its bare path. Paragraph (a) of two definitions
in one interpretation section is not a duplicate.

## What is left out of the host's own references

References inside these blocks are stored on the JSON and marked `host: false`.
They are not emitted as the instrument's references:

- `amend` and `amend.in`, and an `in.amend` attribute of `yes`, `true`, or `1`
- `quote` and `quote.in`, and a `quote` value of 1 or 2
- `schedule.amendments` and its group elements
- `notes`, `history`, `history-note`, `editorial-note`, `amends-note`
- `example` and `footnote`

`schedule.provisions` stays part of the host. A schedule that sets out the
host's own clauses (the usual case, and the Cook Islands / High Court Rules
shape in the PCO guide) is the host's text. A schedule that reprints another
Act in that same element would be charged to the host. Real files have to show
how reprints are marked before that rule should change.

## Open questions

1. **Implicit subsection (1).** The PCO guide says a provision with a single
   subprovision omits the printed `(1)`, and a citation of "section 3(a)" may
   mean `3(1)(a)`. This parser does not invent that `(1)`. An empty label adds
   no path step. Real files will show whether that misses targets.

2. **`deletion-status`.** The guide says the attribute's presence means the
   structure was deleted, and the value table also includes `not-in-force`.
   The parser groups revoked with repealed and spent with expired. Unknown
   values stop ingestion. A not-in-force target is not currently a fault.

3. **Legitimate references to repealed provisions.** Transitional text and
   "as it read before" citations will show up as repealed-target faults. The
   plan was to classify those, not only count them. That classification is not
   built.

4. **External targets.** The pilot's `extref` elements use IDs without a
   document attribute. Resolution tries the loaded ID index first. The
   fixture `document` attribute and citation wording are fallbacks. A title
   inferred from prose needs independent review.

5. **Corpus index in every shard.** The fixture index is small. A full statute
   book cannot copy every provision into every shard and still stay near the
   memory bound that made the position trick necessary. A later design should
   keep the kernel check as one lookup, against a list that contains only what
   that shard needs, or against a shared index built once.

6. **Latest version.** Fresh descending pages must account for the declared
   total. The client chooses the latest date through today in New Zealand.
   Equal dates sort by suffix length then alphabetically. The server's
   suffix policy and paging support still need confirmation.

7. **Reprints inside `schedule.provisions`.** See above. The Canadian project's
   largest false-positive class was reprinted text charged to the host. The
   blocks listed above are excluded from day one. A reprinted Act that is not
   in one of those blocks will still be counted.

8. **Definitions.** `def-term` text inside a host `def-para` is collected.
   References to definitions are not a kernel check yet.

9. **Single-subprovision and schedule clause numbering.** Schedule context is
   `sch` plus the schedule's label (`1` becomes `sch1`). Two schedules with
   the same label would share a context.

10. **Amendment chains and te reo parity.** The integrated report still
    contains placeholders. Separate XML analyses can check structure.
    They cannot establish equivalence of meaning or legal effect.

11. **XML downloads.** The dated XML URL may be on the www host. The client
    authenticates both approved hosts directly and stops at a challenge.
    See [fetch verification](astra/FETCH.md) for the offline test boundary.
