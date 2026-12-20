# Mutation measurements at e95e2bb

Paths in angle brackets (`<pilot>`, `<corpus>`, `<local>`) are local folders outside the repository: the 25-document pilot, the downloaded corpus, and other local files.

Structural checks of published text, not legal advice.

The tested pipeline files are unchanged from the requested base. From the checkout, S is <local>/astra. The diff printed nothing.

```text
$ git --no-optional-locks diff --stat e95e2bb -- tools/nzlaw/{parse_xml,faults,ingest,cite,report,generate}.py tools/{ingest,report}.py
$ timeout 600 python3 tools/mutation/run.py --out "$S/mut"
id | description | injected | caught | missed | why
M1 | section intref → absent | 5 | 5 | 0 | dangling_refs +5
M2 | table/schedule intref → absent | 3 | 0 | 3 | no increase at unlabelled sites
M3 | repeal cited section | 10 | 10 | 0 | repealed_provision_refs +10
M4 | duplicate section number | 1 | 1 | 0 | duplicate_labels +9 (one number)
M5 | duplicate paragraph label | 1 | 1 | 0 | duplicate_labels +1
M6 | leg-title → absent | 1 | 0 | 1 | no whole-Act signal
M7 | intref → reference ID | 3 | 0 | 3 | no increase in target faults
M8 | intref → history ID | 3 | 0 | 3 | no increase in target faults
M9 | intref → quoted/amending provision | 3 | 0 | 3 | no increase in target faults
M10 | intref → def-term ID | 2 | 0 | 2 | no increase in target faults
M11 | extref → absent in loaded Act | 1 | 1 | 0 | dangling_refs +1
M12 | term → absent | 1 | 0 | 1 | no term signal
M13 | amending-provision → absent | 1 | 0 | 1 | no amendment signal
M14 | intref → inherited repeal | 1 | 1 | 0 | repealed_provision_refs +1
```

Use --xml PATH for another Act. The default takes the unique act_public_1961_43_*.xml from the xml directory under NZW_PILOT_DIR or <pilot>. The runner writes detection.json. It gives every control and mutant fresh input, normalized and report directories and calls only tools/ingest.py and tools/report.py as subprocesses. No XML remains after a normal run.

| Cases | Classification | Explanation |
|---|---|---|
| M2 | expected miss at e95e2bb (Claude's open item) | N02 excludes references with no labelled site. |
| M6 | expected miss at e95e2bb (Claude's open item) | No resolution of whole-Act titles. |
| M7, M8, M9, M10 | expected miss at e95e2bb (Claude's open item) | Reference, history, quoted and defined-term IDs are all indexed as valid targets. |
| M12 | expected miss at e95e2bb (Claude's open item) | Defined-term links have no fault list. |
| M13 | expected miss at e95e2bb (Claude's open item) | The integrated amendment report is a stub. |

M3 measures affected citations. M4 counts a single relabelling once even when descendants share paths too. Numeric and list fields are read by name, including a nested counts object. The largest relevant increase is capped at injections to avoid double credit. An unrecognised metric yields “unknown report field”. An absent site is unscored. A stable net count can conceal offsetting changes or the wrong row. These are detection probes, without a proof of precision.

The pair shares a small synthetic companion Act and controlled sites for M6 and M11–M14. They make the original links resolvable, exercise the explicit document attribute (synthetic only), supply a term link and history link, and put a provision with no local deletion flag under a repealed Part. Crimes has no term element. Its non-host provisions are in skeletons, so M9 supplies quoted provisions when no quoted or amending candidate exists. The same control material occurs in the baseline. Is a separate fault field planned for each invalid target kind? Extend CASES as those names settle.

## Test transcript

From the checkout with bytecode disabled and TMPDIR set to the Astra scratch directory.

```text
$ python3 -m unittest discover -s tests -p 'test_astra_mutation.py'
...
----------------------------------------------------------------------
Ran 3 tests in 2.099s

OK
$ timeout 600 python3 -m unittest discover -s tests 2>&1 | tee "$S/tests3" | tail -5

----------------------------------------------------------------------
Ran 42 tests in 2.145s

FAILED (failures=2)
```

Only the two existing test_pipeline fixture comparisons failed.

## Brief 4 · Numbering scope controls

Structural checks only, never legal advice.

Run on a pristine extracted tree with the local pilot. The same command applies to c88297e and fcf050a.

```sh
python3 -B tools/mutation/review.py "$T/fcf050a" <pilot>/xml --numbering
```

M35–M50 add eight pairs to the original 34. The first six pairs check that a new boundary separates matching numbers, then require a live collision after removing that boundary. The last two require both parallel groups, then one live collision when the final number differs. The oracle checks group kinds and the exact IDs in each result. Both revisions pass all 16 and 28 of the original 34. M6, M12, M13, M20, M21 and M33 still miss.

| Case and control | Boundary or shape |
|---|---|
| M35 / M36 | Two head6 headings versus one |
| M37 / M38 | Two id-less head3 headings versus one |
| M39 / M40 | Recital and section versus two recitals in one preamble |
| M41 / M42 | Two preamble blocks versus one |
| M43 / M44 | Sibling list after each definition versus two labels after one definition |
| M45 / M46 | Later block with a lead-in versus whitespace |
| M47 / M48 | Repeated halves in one parent versus unequal halves |
| M49 / M50 | Identical section runs across Parts versus unequal runs |
