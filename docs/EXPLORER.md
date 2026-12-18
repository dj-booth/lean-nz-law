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

The build reads only committed files: `results/corpus/` (the report summary, the Lean build summary, the te reo parity results, the amendment-chain rows and the corpus run), the review results the methodology page cites (`results/review/`, `results/astra/extract-direct-v2/`, and since queue 13 the version 3 recount `results/extract/recount.json` and Astra 12's `results/astra/b12-crosscheck.json`, `results/astra/brief12/proof-audit.json` and `results/astra/second-reader-sample.json`), `lean-toolchain`, and the explorer data below. Before it writes anything it checks every count it will show against `results/corpus/`: each category's rows, evidence labels and live sites, the duplicate kinds, the chain checks and their keys, the te reo findings, the non-operative references, the instrument types against the Lean build, and the explorer data's checksums. Any difference stops the build.

Queue 13 added these to the build's checks, so the methodology page cannot state what its files do not bear out:

- The version 3 recount equals `results/corpus/report-summary.json`, compared the way `tools/extract_recount.py --expect-report` compares them (`nzlaw.extract_recount.compare`).
- The second reader's rows add up to its totals and to what Astra's cross-check says of them. Its seeds are the samples' seeds. Its copy of the first reading is the committed first reading, row for row, so a verdict changed later stops the build until the second reading is redone.
- When Astra's cross-check names the report's own commit, its file, module and claim counts are those of `results/corpus/`. Its proof audit names the same commit.
- Each example's sample row (its `checked`, such as `sample 2, row 35`) is in the example's instrument, and both readers judged it true.
- Each instrument's address is the page of its work id, and no two corpus entries share a root id or a work id.

## The explorer data

The rows come from the full corpus report (`report.json`, 16.5 MB), which is not committed. `tools/build_site.py extract` reads it with the corpus id index, the PCO manifest and the normalized instruments of a local corpus run, and writes `results/corpus/explorer/` (about 1 MB, committed):

| File | Holds |
|---|---|
| `rows.jsonl.gz` | one record for each of the report's 30,298 rows, in the report's order: the fields the site shows, and an anchor |
| `instruments.jsonl.gz` | the 8,890 corpus instruments with their PCO metadata (title, type, year, number, page address), and 24 works named outside the corpus |
| `nonoperative.jsonl.gz` | the 2,726 non-operative provisions and 447 non-operative references |
| `meta.json` | the inputs' sha256, the counts, how each anchor was found, and the files' sha256 |

```sh
python3 tools/build_site.py extract --report R/report.json --index W/ids.json.gz \
    --manifest C/manifest.jsonl --normalized W/norm --report-commit d8a75be
```

The committed data was extracted from the report that `docs/review/report_memory.py` wrote at `d8a75be` (sha256 `f77d7453c35a38decac4dedffd7ac6f359be3eefaa46e664eadd984df8c4969b`), whose summary is byte-identical to `results/corpus/report-summary.json`. Running the extract again gives the same bytes. It took 13 s and 1.3 GB.

No XML is kept. Link text is cut at 200 characters and note excerpts at 300; the report's own are shorter. The extract fails if a list's length or a non-operative count differs from the report's, or if a row's anchor is in no corpus file.

Until queue 13, one of the 25 works the extract named outside the corpus was in it. Two unverified references in the Māori Purposes Act 2017 (report rows 7343 and 7344) name the Māori Purposes (Wi Pere Trust) Act 1991 by history link. Their target id is in no corpus file, but the Act is in the corpus as `DLM229597`, so `instruments.jsonl.gz` listed it twice, and the build let the second entry win. As a result:

- those two rows said "that work is not in the corpus";
- `instruments.csv` listed the Act twice, with its two findings counted twice;
- the explorer had no root id for the Act, so a search for `DLM229597` found only one of its two rows.

Astra 13 found the same and asked for these fixes. The extract now leaves out works in the corpus (`named_works()`), and the build keeps a work's corpus entry whatever the data (`works()`). Queue 13 re-ran the extract from the same inputs (the d8a75be report, sha256 `f77d7453…`, with the same index, manifest and normalized files, 11.9 s, 1.24 GiB). `rows.jsonl.gz` and `nonoperative.jsonl.gz` came out byte-identical. `instruments.jsonl.gz` drops the second entry, and `meta.json` records its new sha256 and 24 works outside the corpus.

## Links to legislation.govt.nz

Each instrument's address is its PCO page from the manifest, such as `https://www.legislation.govt.nz/act/public/1991/70/en/latest/`. That is the page of its work id (`act_public_1991_70`): the build checks it for every instrument (`pco_page()`), so a link depends on nothing but the work and the element's id. A row's link adds an element id as the fragment: the anchor, the id of the nearest element with an id at the row's site. The anchor is found this way:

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

- Overview: the corpus, the Lean build, one card for each category with its count, evidence labels and denominator, the unverified references apart, the non-operative text apart, and eight hand-checked examples (`tools/site_assets/examples.json`, each a row of `docs/FINDINGS-SAMPLE.md` that both readers judged true; the build fails if an example does not match exactly one row, a count it states is wrong, or its sample row is not that row). In queue 13 the Whakatōhea example (sample 2, row 35) was corrected as the second reading corrected the sample's reason. The two texts of section 9 first differ in subsection (7) and again in (11). The English (5) is there, tagged `mi-NZ`.
- Explorer: every row, with filters for category, kind, evidence label, instrument type, year, live sites and free text (title, citation, DLM id, link words), ordering, pages, and a CSV of the rows the filters match. Filters are kept in the address's fragment, so a filtered view can be linked.
- Te reo Māori parity: the 58 findings by class and by instrument.
- Amendment chains: the nine checks, two examples and the 1,510 rows in the explorer.
- Non-operative text: the 3,173 rows counted apart, by block, element and instrument.
- Methodology: what the kernel proves and what is mechanical, and the independent checks: the two parsers, Astra 12's cross-check of the corpus run and its audit of the Lean build records, and the recount from the version 3 extract alone. Then the samples and their second reading, the mutation tests, the limits, and how to reproduce.
- Data: the downloads (CSV with a byte-order mark, and JSON Lines) with their sizes and sha256, and the fields.

## Tests and their limits

`tests/test_build_site.py` builds the site twice from the committed files and checks that the bytes are equal; that every page carries the banner and the copyright sentence; that every count matches `results/corpus/`; that no output holds XML markup, a credential pattern, an email address, a phone number or a local path; that pages link only to their own files and to PCO pages on legislation.govt.nz; that the script and the style sheet load and send nothing; and that the build stops when the data drifts.

Queue 13 added static checks, in Python with no `node`, of what the script needs and what the data says:

- **The script against the pages.** Every element id the script looks up (`$("…")`) is on each page that loads it, as the element the script uses it as (a `select` where it reads `.options`, a `button` where it listens for clicks). The category filter is the one id the script may miss, and it is missing exactly where the page fixes the category. No id is used twice. `querySelector("tbody")` finds one body. The data file loads before the script. The options the script compares with (`EV`, `TYPE_CODES`, `SIZES`, the default page size, the orders and `live`) are the pages' options. Every link into the explorer uses only the script's address keys and names a category, a kind and a report row it has. Every fragment link names an element of the page it opens.
- **The data, parsed strictly.** `explorer-data.js` is one comment and one assignment of JSON with no `NaN`, no `Infinity` and no repeated key. It has every field the script reads (`D.…`, `category.…`, `C[…].…`). Each row has the 14 values the script indexes, of the right types and in range. Every download parses, and each CSV row equals its JSON line. The data page's rows, bytes and sha256 are the files'.
- **No drift.** Each category's rows, evidence labels, live sites and kinds in the explorer data equal `results/corpus/`, counted from the rows themselves. Every address is its work id's page. Each download's link and target link is the link the script makes for that row (the script's `link()`, done again in Python). The pages link only to pages of works the site lists. No corpus work is said to be outside the corpus.
- **Notices, XML and secrets.** Every HTML file the build writes has the banner and the section 27 sentence, word for word as `tests/test_wording.py` has them, in its banner and in its footer with the disclaimer. Text that only an HTML entity hides (`&lt;prov&gt;`) is caught too. Every string in the explorer data, the summary, the examples and the committed explorer data is scanned for markup, credentials, contact details and local paths, more than 100,000 strings. No file in the repository sets up GitHub Pages, and no workflow deploys anything.
- **The methodology.** The page states Astra 12's figures (3,998,342 rows with 0 differences, 17,796 module records, 100 of 100 and 99 of 100). It also says the second reading was not blind, since the first reader's verdicts were in view. It gives the recount's table and the corrected Whakatōhea example. In-memory changes to the recount, the first reading, the second reading, Astra's audit, an example's sample row and an address each make the build refuse its inputs.

The site checks among these were run against the site as built before queue 13: the three that pin queue 13's corrections fail on it and the rest pass. They were also run against 15 copies of the current site, each broken in one way: an id renamed, the rows' body removed, the scripts swapped, an option renamed, a link to a missing row, a fragment naming no element, `NaN` in the data, a row one value short, a CSV cell changed, a count one short, an instrument given another work's page, a footer without the notice, escaped markup and an indexable page. Every break was caught by the check written for it, and the unbroken copy passed.

The tests still do not run the explorer's script: the standard library has no JavaScript engine, and `node` needs approval these runs cannot give. They check what the script reads and what it is given, not what it does with them: filtering, search, ordering, paging, the fragment and the CSV export have not been run in any engine. The script is plain JavaScript in ES5 syntax with no dependencies, and in queue 11 it was read line by line and checked lexically. Opening the explorer in a browser is the first review step.
