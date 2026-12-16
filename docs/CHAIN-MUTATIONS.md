# Amendment-chain mutations on real XML (backlog B5)

Structural checks of published text. Not legal advice. Not an official
version of New Zealand legislation.

The brief (B5): "Mutation tests: point an amending-provision href at a fake
id; remove a repeal history note; move a date before assent. Report the
detection table."

`docs/review/chain_mutation.py` makes each mutation in the XML of a real
corpus instrument. It makes one mutation at a time, on a fresh copy. The
instrument then goes through the report's own path: `parse_instrument`,
then `defect_lists` with the corpus id index (`tools/corpus_index.py`,
which records each root's assent or signature date). Two lists are compared
with the unmutated run:

- `amendment_faults`, the history-link check (`faults.amendment_links`);
- `amendment_chain_findings`, the chain checks (`nzlaw.chains`).

## Cases

| Case | Mutation | Expected | Picked |
|---|---|---|---|
| C0 | none: the XML parsed, written back unchanged and parsed again | both lists unchanged | every instrument read |
| C1 | a history note's `amending-provision` href set to an id of PCO shape that no corpus file carries (`DLM9000000nn`) | one new amendment-link fault at that link: "dangling: the instrument the note names is in the corpus and carries no element with this id" | notes with exactly one link and exactly one instrument identifier, whose work is in the corpus, and whose link has one host holder in the corpus index, in that same work. So the link resolves before the mutation |
| C2 | the history note recording a provision's repeal, revocation or expiry taken out of the XML (with its `history` element, when that is left empty) | one new `deleted-unrecorded` row for the provision | provisions in the body whose own `deletion-status` is repealed, revoked or expired, with no ancestor marked deleted. The provision's history holds exactly one note with a deleting operation, recording one event and naming the provision itself ("Section 12", or a bare "Repealed, ..."). No other deleting note in the instrument sits in or above the provision, names its label, or names a range, list, Part or schedule |
| C3 | the note's `amendment-date` set to the day before its amending instrument's assent (an Act) or signature (secondary legislation) | one new `assent` or `signature` row for the note, at that date | notes with one event and one `amendment-date`, with no "with effect" words. The chain check's own binder (`_Dates.amending`) binds each to a corpus instrument with that date, and none is already before it |
| C3= | the same note's date set to the assent or signature day itself (the boundary) | no `assent` or `signature` row for the note | the C3 picks |

The C1 and C2 picks are read from the XML and the parse, not from the code
under test, so the expected row does not depend on it. C3 uses the
binder to find the amending instrument: the mutation tests the date reading
and the comparison, not the binding (the binding was checked in queue 09
item 1).

"Caught" means every expected row is new (for C3=, that no such row
appears). "Exact" means nothing else changed either. Rows about a removed
note go with it; that is expected, not a side effect. So does a note's
`after-version` row when its date moves before the version date.

## Instruments

The draw is a seeded shuffle of the corpus Acts and secondary legislation
(seed 20261217), read in turn (Act, secondary, ...). It stops once every case
has at least 40 applications. Each instrument gives up to two picks per
case, drawn with the same seed. 317 instruments were read: 159 Acts and 158
secondary instruments.

- **C1:** 147 picks in 81 instruments.
- **C2:** 40 picks in 27 instruments (35 repealed, 5 revoked).
- **C3:** 165 picks in 96 instruments.
  - Compared with: 139 assent dates and 26 signature dates.
  - Found by: 161 by the note's identifier and 4 by the link's holder.

C2 is the rarest case. Most deleted provisions fail one of its conditions:
- they are inside a deleted Part;
- they carry several deleting notes;
- they share a range note ("Sections 26 to 28").

## Detection table

`python3 docs/review/chain_mutation.py OUT --index ids.json.gz --corpus-xml corpus/xml --seed 20261217 --per-case 2 --target 40 --max-instruments 600`
(273.6 s, peak RSS 778 MB):

| Case | Applied | Caught | Exact | Other changes |
|---|---:|---:|---:|---|
| C0 control | 317 | 317 | 317 | none |
| C1 fake link id | 147 | 147 | 146 | 1 new `identifier-mismatch` row |
| C2 repeal note removed | 40 | 40 | 40 | none |
| C3 date one day before assent or signature | 165 | 165 | 164 | 1 new `not-monotone` row |
| C3= date on the assent or signature day | 165 | 165 (no row) | 164 | 1 new `not-monotone` row |

The three side effects are each a true consequence of the mutation:

- **C1, Lake Taupo Compensation Claims Act 1947 s 3, note
  `DLM4973802`.** The note's identifier is Act 1989 No 140. Its link no
  longer bears that identifier out, and the note's text does not give that
  Act's title. So the binder reports the identifier as a mismatch, as
  designed (queue 09 item 1).
- **C3 and C3=, Juries Amendment Act 2008 s 11, note `DLM3103918`.** The
  note was dated 7 July 2010. Moving it to 5 or 6 July puts the provision's
  amendment dates out of order, so `not-monotone` reports them.

The results are in `results/review/chain-mutation.json`: every run, with
its note, provision, the date set and the rows that changed.

### The first run, and the bug in the harness

The first full run reported C3 as 163 of 165. Both misses were in the
Taxation (Annual Rates, Trans-Tasman Savings Portability, KiwiSaver, and
Remedial Matters) Act 2010, on notes of a subsection record that has no
id. The check's row gives such a record's holder id as `null`, but the
harness expected `""`. In both cases the expected `assent` row was there,
listed as a side effect. The harness now keys a record with no id as
`None`, as the row does. The rerun above is after that fix. No check code
changed.

## A switched-off check shows as missed

`tests/test_chain_mutation.py` runs the script on two synthetic Acts in PCO
markup (`fixtures/chain-mutation`): a host Act, and the Act that amends it.
The corpus id index is built from both. It asserts:

- each case finds its candidates;
- every mutation is caught exactly;
- the fake id is in no file, and the link dangles;
- the removed note takes its own rows with it;
- the day before assent is flagged, and the assent day is not.

It also drops every `deleted-unrecorded` row from the lists, as a check
switched off would. C2 is then reported as not caught, and the other
cases still are. So the table cannot pass by default.

## Limits

- **C1** picks only links that resolve to the instrument the note names.
  A fake id in a note that names an instrument outside the corpus is not a
  fault, by design. That covers most notes, because most amending Acts are
  not in the in-force corpus. Such a fake id is counted as "nowhere".
- **C2** picks only provisions whose deletion one note on the provision
  records.
  - A provision inside a deleted Part or schedule is counted as not
    checked, not as a finding (`nzlaw.chains`, check 2).
  - So is a provision whose deletion only a range or Part note records.
  - So the table says nothing about those cases.
- **C3** moves the date of single-event notes only. Notes with several
  events are covered by the unit tests in `tests/test_chains.py`
  (queue 09 item 1).
- The amendment-chain rows are `mechanical` (B3). These mutations test the
  checks; they do not make the rows proved.
