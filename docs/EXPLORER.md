# The static explorer (private preview)

**Structural checks of published text. Not legal advice. Not an official version of New Zealand legislation.**

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.

`tools/build_site.py` builds a static site of the corpus findings for private review: seven HTML pages, a style sheet and a script, with no web fonts, no external scripts or styles, and no build step beyond Python's standard library. The site is not published. GitHub Pages is not enabled, every page asks search engines not to index it (`noindex, nofollow`), and the built folder, `site/`, is git-ignored. Open `site/index.html` from disk.

## Build

```sh
python3 tools/build_site.py              # writes site/ from committed files, about a second
python3 -m unittest tests.test_build_site
```

`--out DIR` writes elsewhere. `--commit SHA` names the commit the footer and the methodology page show; by default it is the checkout's, marked `-dirty` when `tools/` or `results/` has changes. The same commit gives the same bytes. The tool empties the output folder first, and refuses a non-empty folder it did not write.

The build reads only committed files: `results/corpus/` (the report summary, the Lean build summary, the te reo parity results, the amendment-chain rows and the corpus run), the review results the methodology page cites (`results/review/`, `results/astra/extract-direct-v2/`), `lean-toolchain`, and the explorer data below. Before it writes anything it checks every count it will show against `results/corpus/`: each category's rows, evidence labels and live sites, the duplicate kinds, the chain checks and their keys, the te reo findings, the non-operative references, the instrument types against the Lean build, and the explorer data's checksums. Any difference stops the build.

## The explorer data

The rows come from the full corpus report (`report.json`, 16.5 MB), which is not committed. `tools/build_site.py extract` reads it with the corpus id index, the PCO manifest and the normalized instruments of a local corpus run, and writes `results/corpus/explorer/` (about 1 MB, committed):

| File | Holds |
|---|---|
| `rows.jsonl.gz` | one record for each of the report's 30,298 rows, in the report's order: the fields the site shows, and an anchor |
| `instruments.jsonl.gz` | the 8,890 corpus instruments with their PCO metadata (title, type, year, number, page address), and 25 works named outside the corpus |
| `nonoperative.jsonl.gz` | the 2,726 non-operative provisions and 447 non-operative references |
| `meta.json` | the inputs' sha256, the counts, how each anchor was found, and the files' sha256 |

```sh
python3 tools/build_site.py extract --report R/report.json --index W/ids.json.gz \
    --manifest C/manifest.jsonl --normalized W/norm --report-commit d8a75be
```

The committed data was extracted from the report that `docs/review/report_memory.py` wrote at `d8a75be` (sha256 `f77d7453c35a38decac4dedffd7ac6f359be3eefaa46e664eadd984df8c4969b`), whose summary is byte-identical to `results/corpus/report-summary.json`. Running the extract again gives the same bytes. It took 13 s and 1.3 GB.

No XML is kept. Link text is cut at 200 characters and note excerpts at 300; the report's own are shorter. The extract fails if a list's length or a non-operative count differs from the report's, or if a row's anchor is in no corpus file.

## Links to legislation.govt.nz

Each instrument's address is its PCO page from the manifest, such as `https://www.legislation.govt.nz/act/public/1991/70/en/latest/`. A row's link adds an element id as the fragment: the anchor, the id of the nearest element with an id at the row's site. The anchor is found this way:

| How | Rows |
|---|---:|
| the citing reference's nearest target (`site_target` in the normalized instrument) | 27,678 |
| the history note's holder | 1,392 |
| the nearest enclosing provision, schedule or form with an id | 749 |
| a duplicate label's own id | 421 |
| a te reo pair's site, or the first start of its runs that has an id | 52 |
| none: the link is the instrument's page | 6 |

A target's link is the page of the instrument that holds the target id, with the id as the fragment. Nothing was fetched from legislation.govt.nz to build or test any of this, so no link was checked against the live site. A fragment is the element's id in the published XML; whether the site's page has an element with that id was not checked.

## The pages

- Overview: the corpus, the Lean build, one card for each category with its count, evidence labels and denominator, the unverified references apart, the non-operative text apart, and eight hand-checked examples (`tools/site_assets/examples.json`, each a row of `docs/FINDINGS-SAMPLE.md`; the build fails if an example does not match exactly one row or a count it states is wrong).
- Explorer: every row, with filters for category, kind, evidence label, instrument type, year, live sites and free text (title, citation, DLM id, link words), ordering, pages, and a CSV of the rows the filters match. Filters are kept in the address's fragment, so a filtered view can be linked.
- Te reo Māori parity: the 58 findings by class and by instrument.
- Amendment chains: the nine checks, two examples and the 1,510 rows in the explorer.
- Non-operative text: the 3,173 rows counted apart, by block, element and instrument.
- Methodology: what the kernel proves and what is mechanical, the two readers, the samples, the mutation tests, the limits, and how to reproduce.
- Data: the downloads (CSV with a byte-order mark, and JSON Lines) with their sizes and sha256, and the fields.

## Tests and their limits

`tests/test_build_site.py` builds the site twice from the committed files and checks that the bytes are equal; that every page carries the banner and the copyright sentence; that every count matches `results/corpus/`; that no output holds XML markup, a credential pattern, an email address, a phone number or a local path; that pages link only to their own files and to PCO pages on legislation.govt.nz; that the script and the style sheet load and send nothing; and that the build stops when the data drifts.

The tests do not run the explorer's script: the standard library has no JavaScript engine. The script is plain JavaScript in ES5 syntax with no dependencies. In queue 11 it was read line by line and checked lexically, but it was not run in a browser or any other engine. Opening the explorer in a browser is the first review step.
