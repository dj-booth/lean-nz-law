# Amendment-chain checks

Paths in angle brackets (`<pilot>`, `<corpus>`, `<local>`) are local folders outside the repository: the 25-document pilot, the downloaded corpus, and other local files.

Structural checks of published text, not legal advice.

## Result and limits

The independent XML checker resolved 893 of 30,441 amendment hrefs to host provisions. Of those, 703 also matched the named Act. An ID match with no explicit title is weaker evidence. The other 29,548 hrefs are outside the loaded corpus. Zero review rows in this run cannot establish the correctness of those chains. Results are **mechanical**. No Lean proof or legal interpretation is involved.

The separate [full-corpus recount](CHAINS.md#audit-6--work-conflicts) found 123 work conflicts. **59 rows have no holder**, comprising 54 mismatches and five format variants. The 58 mismatches with a holder belong to the other 64 rows.

## Checks

1. Index the title of each loaded Act and the titles in the optional local JSON or JSONL manifest. Match normalized Unicode, case and whitespace. Keep absent, ambiguous, metadata-only and loaded titles separate. A missing title in this pilot cannot establish that an Act does not exist.
2. Index IDs in a temporary SQLite database. One pass builds the index and another reads histories, with one XML tree at a time. A single named Act can cover multiple links. Equal lists pair in order. Unbalanced lists are checked separately. Require a unique host prov in the identified work. Reject quoted and amending copies, wrong owners and known missing provisions. Repeated versions of one work can establish ownership but cannot establish which version applied on a historical date.
3. Compare calendar dates to the named Act's assent, falling back to the resolved owner when necessary. Qualified dates retain both the day and the collapsed text. See the [full filter and counts](CHAINS.md#astra9--dates-with-additional-text). Empty values stay unknown. When a date element is absent, a literal “on D Month YYYY” in the note can supply a date. Assent and title counters are per link/title association, including title-only records. They do not partition the href total.
4. Check direct repeal markers against whole-provision notes in both directions. Use amended-provision labels, including Schedule and Part context, preferring the enclosing provision and then a unique address. Do not treat an emphasized definition or subsection repeal as repeal of a section. Check schedule items too. Crimes Act 312L has a not-in-force marker under a repealed Part. Income Tax Act Schedule 1 uses a head1 for Part D and Schedule 21 records the repeals of clause 5 in Parts A and B against item elements. Same-day or later replacement/insertion is possible label reuse, logged separately. The checker does not certify partial repeals, reconstruct earlier versions, or decide whether commencement conditions were fulfilled.
5. Compare date.as.at with assent, the reprint date when present, dated filenames and matching manifest records. Check chronological order when several dated versions are provided. Dates after the source as-at are kept in a staged bucket, outside review. This is compatible with staged commencement and does not prove it.

The summary gives per-Act counters and review rows. events.jsonl includes coverage and staged events, each with an evidence label. Multiple observations can describe one note. Open questions include historical title variants, multi-link alignment for other XML families and how to choose a historically applicable version from a full corpus.

## Pilot transcript

P is <pilot>. S is <local>/astra.

```text
$ export SQLITE_TMPDIR=$S
$ timeout 300 python3 tools/amend.py "$P/xml" --manifest "$P/manifest.json" --out "$S/amend-run"
Structural checks of published text, not legal advice.
mechanical | after as-at | 6
mechanical | amending-provision | 30441
mechanical | assent comparisons | 893
mechanical | date comparison unavailable | 29836
mechanical | files | 25
mechanical | history notes | 30729
mechanical | host provision resolved | 893
mechanical | href matches loaded ID | 893
mechanical | hrefs | 30441
mechanical | inline date recovered | 19
mechanical | marked repealed provisions | 1535
mechanical | marked repealed schedule items | 2
mechanical | name outside corpus and metadata | 29832
mechanical | named Act loaded | 703
mechanical | no date element | 21
mechanical | no named Act | 194
mechanical | possible label reuse | 2
mechanical | provision and title agree | 703
mechanical | repeal inherited from ancestor | 1
mechanical | repeal outside whole provision scope | 3253
mechanical | schedule item repeal notes | 2
mechanical | target not in loaded corpus | 29548
mechanical | unusable amendment date | 4
mechanical | whole provision matched by address | 7
mechanical | whole provision repeal notes | 1539
mechanical | nonstandard date | (empty) | 4
mechanical | nonstandard date | 5 March 2012 (applying in relation to a proceeding for an offence that was commenced before that date) | 1
mechanical | nonstandard date | close of 1 April 2024 | 7
mechanical | nonstandard date | close of 1 October 2024 | 3
mechanical | nonstandard date | close of 30 September 2023 | 6
mechanical | nonstandard date | close of 31 December 2022 | 3
mechanical | nonstandard date | close of 31 January 2023 | 3
mechanical | nonstandard date | the close of 1 October 2024 | 1
mechanical | nonstandard date | the close of 30 November 2022 | 5
mechanical | nonstandard date | the close of 8 December 2020 | 4
mechanical | after as-at | act_public_1991_69_en_2026-11-02 | 1
mechanical | after as-at | act_public_2026_70_en_2026-09-30B | 3
mechanical | after as-at | act_public_2026_71_en_2026-09-30B | 2
mechanical | review rows | 0
$ python3 - "$S/amend-run/summary.json" <<'PY'
import sys,json
d = json.load(open(sys.argv[1]))
print(sum(d["unusual"].values()), "occurrences across", len(d["unusual"]), "forms")
for raw, notes in d["unusual_notes"].items():
    print(raw, *notes)
PY
37 occurrences across 10 forms
(empty) DLM4119008 LMS43335 LMS341126 LMS341191
5 March 2012 (applying in relation to a proceeding for an offence that was commenced before that date) DLM4341700
close of 1 April 2024 LMS954176 LMS954177 LMS954178 LMS954179 LMS954180 LMS954181 LMS954183
close of 1 October 2024 LMS998268 LMS998348 LMS998350
close of 30 September 2023 LMS921843 LMS921899 LMS921844 LMS921872 LMS921875 LMS921877
close of 31 December 2022 LMS522810 LMS522811 LMS522812
close of 31 January 2023 LMS813624 LMS813625 LMS813626
the close of 1 October 2024 LMS998352
the close of 30 November 2022 LMS801181 LMS801180 LMS801179 LMS801178 LMS801177
the close of 8 December 2020 LMS438194 LMS438199 LMS438197 LMS438203
```

## Mutation detection

These tests change separate temporary copies of the Crimes Act and load the Constitution Act as a target. Each injection produced one new review row of the intended kind.

```text
$ PYTHONPATH=tests python3 - <<'PY'
from test_astra_amend import mutations, CRIMES, CONSTITUTION
for action, findings in mutations(CRIMES, CONSTITUTION):
    print(action, len(findings), findings, sep=" | ")
PY
control | 0 | []
fake href | 1 | ['provision missing from named Act']
remove repeal | 1 | ['repeal history missing']
before assent | 1 | ['amendment before assent']
```

## Test transcript

From the checkout with bytecode disabled and TMPDIR set to the Astra scratch directory.

```text
$ python3 -m unittest discover -s tests -p 'test_astra_amend.py'
..........
----------------------------------------------------------------------
Ran 10 tests in 0.283s

OK
$ timeout 600 python3 -m unittest discover -s tests 2>&1 | tee "$S/tests6" | tail -5

----------------------------------------------------------------------
Ran 60 tests in 2.542s

FAILED (failures=2)
```

Only the two existing test_pipeline fixture comparisons failed.
