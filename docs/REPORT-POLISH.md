# Report polish (backlog B8)

Structural checks of published text. Not legal advice. Not an official version.

Backlog B8 asked for five things. This note says where each is and what the
corpus run gives. Everything below is a structural check of published text,
not a statement about the law.

| B8 point | Where it is |
|---|---|
| Every headline count shows its denominator from counts.json: references parsed by element and site kind, checked, and excluded by reason | Summary "Out of" column (brief 2 item 9, kept). New: report.md now prints the totals of counts.json under "References read, by kind", in four parts. Parsed / host / excluded / results by element. Host references by kind of site. Excluded references by the block that excludes them. What each checked reference came to (`render_markdown`, `_denominator_tables`). |
| Coverage warnings: an instrument with zero host refs, unknown reference-like markup, unknown deletion-status values | `tools/nzlaw/coverage.py`; `coverage` in report.json; "Coverage warnings" in report.md, before the Summary |
| Every report header: "Structural checks of published text. Not legal advice. Not an official version." | unchanged constant `nzlaw.DISCLAIMER` at the top of every report; see "Header" below |
| Copyright wording everywhere; no "Crown copyright" or "CC BY" about legislation; plan wording proposed here | README, docs/DESIGN.md, docs/astra/WORDING.md, docs/PRIOR-ART-djcopp.md and the Crimes Act excerpt now carry the backlog's sentence word for word. `tests/test_wording.py` checks every tracked text file. The plan wording is below. |
| The evidence label column (B3) and a short "How to read this report" section | evidence column since B3; "How to read this report" in report.md, before the coverage warnings (`coverage.HOW_TO_READ`) |
| README: what the kernel proves and what it does not | README section of that name (kept); a paragraph on the coverage warnings added |

## Coverage warnings

A list can be empty because its check found nothing, or because the check
had nothing to read. The warnings count the second kind. Each is a
mechanical count with its denominator, not a Lean claim and not a finding:

- **Ingest refusals.** tools/report.py reads the refusal list that
  tools/ingest.py writes beside its output folder (`<normalized>.refusals.json`),
  or the one given with `--refusals`. It reports how many files were read,
  normalized and refused, and how many were refused for reference-like
  markup: an href on an element not read as a reference (`unread-href`), or
  link metadata that does not classify (`unclassified-link`). It also reports
  how many were refused for an unseen deletion-status value. A refused file
  is not in the report at all, so it is listed. With no refusal list, the
  report says the refusals were not counted. The report names the file only,
  never a path on this machine.
- **Reference kinds the report has no description for** (role `unknown` in
  `faults.reference_counts`). None is expected: the parser refuses a file
  with an href on an element it does not read as a reference.
- **deletion-status values** on provision records and id-bearing elements,
  host and non-host, and on a provision's body. The warning gives every
  value read and any outside the parser's table (`parse_xml.DELETION_STATUS`:
  expired, not-in-force, repealed, revoked, spent). None is expected, as the
  parser refuses such a file; the census checks that on what was loaded.
- **Host references without a result.** A host `intref`, `extref`,
  `leg-title` or `term` gets exactly one result in counts.json; the warning
  gives any that did not.
- **Host reference elements no check reads**, by kind, with the number of
  instruments that hold them.
- **Instruments with no reference of any kind in host text** (the backlog's
  "zero host refs"), and the wider set with **no host cross-reference**
  (`intref`, `extref`, `leg-title`), where the reference checks read
  nothing. Each instrument in the wider set is in one class. Arbortext links
  in host text. Other host references only (defined-term, page or
  amending-provision links). References in non-host text only. No reference
  parsed at all. The report also counts them by number of host provisions.
  report.md lists the 25 with the most host provisions, and report.json
  lists them all.

### On the corpus (8,890 instruments)

`python3 docs/review/report_memory.py N S/ids.json.gz results/corpus/tereo-parity.json S/corpus-rep-b8`
(N: the run's normalized folder, with `norm.refusals.json` beside it; S: the
scratch folder): rc 0, 90.3 s, peak 2.52 GiB, under the 2.61 GiB limit
(`ok: peak 2.52 GiB, recorded 2.37 GiB (75225b5), limit 2.61 GiB`). The
summary is in `results/corpus/report-summary.json`, under `coverage`.

| Warning | Corpus |
|---|---|
| Ingest (norm.refusals.json) | 8,890 files read, 8,890 normalized, 0 refused; 0 for reference-like markup, 0 for a deletion-status value |
| Reference kinds with no description | none |
| deletion-status values (2,976,787 records read) | provisions: repealed 21,102, revoked 2,917, expired 189, spent 3, not-in-force 2; non-host provisions: repealed 114, revoked 8; id-bearing elements: repealed 18,304, revoked 2,603, expired 194, spent 7, not-in-force 2; provision bodies: repealed 6, revoked 3, expired 2. Outside the table: 0 |
| Host references without a result | 0 of `intref` 208,621, `extref` 170,471, `leg-title` 35,103, `term` 22,915 |
| Host reference elements no check reads | `atidlm:link` 40,744 in 1,921 instruments; `pageref` 278 in 6; `amending-provision` 127 in 45 (outside history notes); `resourcepair` 1 in 1 |
| Instruments with no reference of any kind in host text | 184 (163 with references in non-host text only, 21 with none parsed) |
| Instruments with no host cross-reference | 2,099 of 8,890: Arbortext links in host text 1,912; other host references only 3; non-host references only 163; no reference parsed 21 |
| The same 2,099 by host provisions | 0: 20; 1-3: 351; 4-10: 929; 11-50: 618; over 50: 181 |

By title (`docs/review/no_cross_titles.py`, title patterns only), the 2,099
are mostly amending instruments:

| Title pattern | Instruments |
|---|---:|
| has "Amendment" | 1,585 |
| order | 290 |
| other Act | 74 |
| regulations, rules, notice, warrant or proclamation | 59 |
| other | 37 |
| Taxation Act | 36 |
| Reserves and Other Lands Disposal Act | 18 |

Of the 25 with the most host provisions:
- 10 are Taxation Acts (1997 to 2006);
- 9 are Reserves and Other Lands Disposal and Public Bodies Empowering Acts
  (1910 to 1925);
- 6 are other amendment Acts (1993 to 2005).

All 25 are in the Arbortext class. For example, the Taxation (Venture
Capital and Miscellaneous Provisions) Act 2004 (DLM325336) has 1,074 host
provisions. Its 767 host references are all Arbortext links.

The corpus report is otherwise the B7 report. With `coverage` removed, the
two report.json files are equal, and counts.json is byte for byte the same
(`b7_compare.py`: every list and outcome unchanged).

### What the Arbortext warning hides

An `atidlm:link` stands where an `intref`, `extref`, `leg-title` or
`amending-provision` would. Its kind and target come from link-manager
metadata (docs/DESIGN.md, "Arbortext links"), so it is counted but not
checked. `docs/review/atidlm_targets.py` looks up each host link's target
in the full-corpus id index (`results/review/atidlm-targets.json`, 12.3 s,
1.1 GB). This is a measurement, not findings.

| Link stands for | Target held by | Holder | Links |
|---|---|---|---:|
| intref | the citing instrument | host, live | 6,636 |
| intref | the citing instrument | host, repealed | 143 |
| intref | the citing instrument | host, expired | 2 |
| intref | the citing instrument | non-target, live | 14 |
| intref | nowhere in the corpus | — | 3 |
| extref | one other instrument | host, live | 19,963 |
| extref | one other instrument | host, repealed | 3,770 |
| extref | one other instrument | host, expired | 62 |
| extref | one other instrument | non-target, live | 12 |
| extref | several other instruments | non-host, live | 7 |
| extref | the citing instrument | host, live | 1 |
| extref | nowhere in the corpus | — | 4,421 |
| leg-title | one other instrument | host, live | 4,684 |
| leg-title | nowhere in the corpus | — | 1,024 |
| amending-provision | one other instrument | host, live | 2 |
| amending-provision | nowhere in the corpus | — | 1 |
| all | | | 40,745 in 1,922 instruments |

Most targets resolve as the element they stand for would. The three
internal links whose targets are in no corpus file are in one order, the
Corporations (Investigation and Management) Order 2006, clause 2: "Parts 1",
"2" and "Part 3" link to DLM370310 to DLM370312. That version's Parts have
the ids DLM1404111 to DLM1404113. Checking these links mechanically would
be a new list: not Lean claims, since the target is metadata. It is not part
of B8, which only counts them.

## Header

Every report starts with `nzlaw.DISCLAIMER`: "Structural checks of published
text. Not legal advice. Not an official version of New Zealand legislation."
That is the backlog's header word for word, with the last sentence running
on by four words. It is kept because changing it would change every
committed report and the generated Lean headers for no gain in meaning.
`tests/test_wording.py` checks three things: the disclaimer starts with the
backlog's three sentences, and the fixture report.md and report.json each
open with it. README and docs/DESIGN.md now use the backlog's header exactly.

## Copyright wording

`tests/test_wording.py` reads every tracked or new text file
(`git ls-files --cached --others --exclude-standard`). Every statement that
New Zealand legislation has no copyright must be the backlog's sentence:
"New Zealand legislation is not subject to copyright under section 27 of the
Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel
Office). This project is not an official version." "Crown copyright" or "CC
BY" may appear only in a file listed with its reason. There are seven such
files. Three say the PCO's DTD (not legislation) is treated as CC BY. Two
record that the wording was removed: this note and the backlog table. Two
are the tests that look for it. A planted file fails both checks. It held
a short form of the copyright sentence (section 27 in brackets, no source,
no "This project") and a line calling legislation "Crown copyright under
CC BY 4.0". The probe was removed after.

Changed in B8:
- README.md and docs/DESIGN.md: the sentence ended "an official version of
  any legislation"; now the backlog's words. The README's "Licence: … to be
  confirmed" sentence now says where the statement comes from. That is
  section 27, the PCO's API terms of use (clauses 10 and 11) and its
  copyright page, as the pilot notes record them; neither page was fetched.
- docs/astra/WORDING.md: the proposed paragraph now ends with the backlog's
  words, and a note says so.
- docs/PRIOR-ART-djcopp.md: no longer quotes djcopp's licence line.
- tests/golden/pco/crimes-act-1961-excerpt.xml (the comment on line 2 only)
  and make_excerpt.py, which writes it: the excerpt's comment had a short
  form of the sentence. The parser does not read comments, and the tests
  that parse the excerpt are unchanged and pass.

### Proposed wording for the plan

The plan (`~/lean-nz-law-context/nz-lean-law-plan.md`) is outside the
repository and was not edited. Its licence row (line 26) now reads, in part:
"**No copyright in NZ legislation** (Copyright Act 1994 s 27) … Other site
content is Crown copyright under CC BY (3.0 NZ on the disclosure site)." The
proposal for that row:

> | Licence | New Zealand legislation is not subject to copyright under
> section 27 of the Copyright Act 1994. Source: legislation.govt.nz
> (Parliamentary Counsel Office). This project is not an official version.
> PCO asserts no copyright in its compilation of data about legislation (API
> terms of use, clauses 10 and 11). Section 27 does not cover works
> incorporated by reference. The site's other material, such as the DTD, is
> not legislation and has its own terms. | https://www.legislation.govt.nz/copyright/ ;
> api-terms-of-use cl 9-12 |

The plan's sources column is kept as it is. No page was fetched for this
note.

## Golden files

`python3 tools/report.py fixtures/synthetic/normalized -o results/fixtures`,
an intended change:
- `results/fixtures/counts.json`: unchanged.
- `results/fixtures/report.json`: +101 lines, the `coverage` section only.
  The two fixture Acts with no reference in host text are listed, of class
  `no-reference-parsed`. Their deletion-status values are not-in-force 1 and
  repealed 2, on provisions and on targets. The ingest refusals are "not
  given".
- `results/fixtures/report.md`: the intro's last sentence changed. Added:
  "How to read this report", "Coverage warnings", and the denominator
  tables under "References read, by kind". The diff (`git diff -U0`), with
  the long lines cut here:

```text
@@ -8 +8,41 @@
-modules ask the kernel to check. An empty list is a pass for that check.
+modules ask the kernel to check. An empty list is a pass for that check over
+what it read: the coverage warnings below say what it could not read.
+## How to read this report
+- Each row is a structural fact about the published XML: …
+- Read the coverage warnings first. …
+- Only host text is checked: …
+- Every count has a denominator. …
+- Every row ends with its evidence label: …
+- Many rows are deliberate drafting or publishing patterns, not slips: …
+- A reference from repealed or expired text is more often an artefact …
+## Coverage warnings
+What the checks could not see. …
+- Ingest refusals: not counted: no refusal list from the ingest was given …
+- Reference element kinds this report has no description for: none.
+- deletion-status values, over 58 provision records and id-bearing elements (a provision with an id is both): not-in-force 2, repealed 4. Values outside the parser's table (expired, not-in-force, repealed, revoked, spent): 0.
+- Host references the checks read (`intref` 7, `extref` 5, `leg-title` 0, `term` 0): each has exactly one result.
+- Host reference elements no check reads: none.
+- Instruments with no reference of any kind in host text: 2 of 3. Instruments with no host cross-reference (`intref`, `extref`, `leg-title`), so the reference checks read nothing in them: 2 of 3.
+| no reference parsed, host or not | 2 |
+| Instruments | 0 | 2 | 0 | 0 | 0 |
+- `DLM-SYN-OTHER` Synthetic Other Act 2010 (no-reference-parsed): host provisions 2; host references none; references parsed 0 — mechanical
+- `DLM-SYN-REPEALED` Synthetic Principal Act 1999 (no-reference-parsed): host provisions 1; host references none; references parsed 0 — mechanical
@@ -92,0 +118,30 @@
+Denominators from counts.json, over the 3 loaded instruments: …
+| `amending-provision` | 1 | 0 | 1 | 1 |
+| `extref` | 5 | 5 | 0 | 5 |
+| `intref` | 12 | 7 | 5 | 7 |
+| labelled | 5 | 7 |
+| history | 1 | 1 |
+- `extref`: live target 2; dangling 1; repealed target 1; unverified 1
+- `intref`: live target 3; dangling 2; not-in-force target 1; repealed target 1
```

`results/corpus/report-summary.json` gains `coverage`: the summary, the 184
ids with no reference in host text, and the 25 largest with no host
cross-reference. Nothing else in it changed.

## Tests, build, mutations, memory

- `tests/test_coverage.py`, 10 tests:
  - the fixture zero cases and the two zero-host Acts;
  - Arbortext links planted in place of cross-references (class
    `arbortext-links`, 12 links in 1 instrument);
  - an unknown reference kind;
  - a deletion-status value outside the table;
  - a host reference with no result;
  - refusals counted by reason;
  - the command line reading `norm.refusals.json` beside the source and
    writing only its name;
  - the order of the sections: header, how to read, coverage, summary,
    denominators.
- `tests/test_wording.py`, 5 tests: the constants, the copyright sentence,
  "Crown copyright" and "CC BY", the fixture report headers, and that no
  file but the two tests holds either of the two phrases the backlog
  forbids. Two older notes held one in a negation and were reworded:
  docs/EVIDENCE-LABELS.md and docs/PRIOR-ART-djcopp.md.
- `python3 -m unittest discover -s tests`: 553 tests, OK (538 at B7, +10,
  +5), 8.8 s, 318 MB.
- `lake build`: "Build completed successfully (12 jobs)." No Lean file
  changed.
- Mutation suites, rerun although B8 changes no parsing, resolution or
  check (the corpus lists are identical):
  - Astra runner M1–M14: 13/14, M13 missed by design, as before.
  - Probes M15–M34: 20/20.
  - Numbering M35–M50: 16/16.
- The chain and subdivision mutation suites were not rerun. Their inputs
  and checks are unchanged, and the corpus lists they test are identical to
  B7's.
- Corpus report: 90.3 s, peak 2.52 GiB (B7: 89.0 s, 2.43 GiB). The coverage
  census adds one pass over the instruments.

## Reproduce

```sh
python3 tools/report.py fixtures/synthetic/normalized -o results/fixtures
python3 docs/review/report_memory.py N S/ids.json.gz results/corpus/tereo-parity.json S/corpus-rep-b8
python3 docs/review/report_summary.py S/corpus-rep-b8/report.json results/corpus/report-summary.json
python3 docs/review/atidlm_targets.py N S/ids.json.gz results/review/atidlm-targets.json
python3 docs/review/no_cross_titles.py S/corpus-rep-b8/report.json
python3 -m unittest discover -s tests
lake build
```
