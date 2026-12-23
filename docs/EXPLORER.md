# The static explorer

**Structural checks of published text. Not legal advice. Not an official version of New Zealand legislation.**

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.

`tools/build_site.py` builds a static site of the corpus findings: eight HTML pages, a style sheet and a script, with no web fonts, no external scripts or styles, and no build step beyond Python's standard library. It is written for lawyers, parliamentary drafters and legislators as well as for reviewers of the code.

Since queue 15 the build is ready to publish on GitHub Pages at `https://dj-booth.github.io/lean-nz-law/`:

- every page has a title, a description, its canonical address, and Open Graph and Twitter Card tags (`og:title`, `og:description`, `og:url`, `og:type`, `twitter:card`);
- nothing asks search engines to keep away (queue 11's `noindex, nofollow` and its "private preview" line are gone);
- every link within the site is relative, so it works from disk and under the `/lean-nz-law/` sub-path;
- the built folder has an empty `.nojekyll`, so GitHub Pages serves the files as they are.

The site is **not published**. The repository is private, GitHub Pages is not enabled, no `gh-pages` branch exists, and the built folder, `site/`, is git-ignored. Open `site/index.html` from disk. Publishing is a manual step for the repository's owner ([Publishing](#publishing-not-done-here), below).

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

Queue 14 finished the fix after merging Astra 13 (209136a):

- **Rows 7343 and 7344.** Both stay unverified. Their target link is now the Act's page with no fragment, because the Act has no element `DLM229808` and a fragment would say it does. Their particulars now read "that work is in the corpus but has no element with this id". The rule (`target_absent()`) covers any unverified row whose history note names a work the corpus holds while no corpus file has the target id. Only these two rows meet it. The 103 rows naming works outside the corpus keep the fragment their history link gives, since the corpus cannot check those works either way. The explorer's data marks the two rows with a fifteenth value, and the script's `targetLink()` reads it for both the table and the CSV of a view.
- **The build checks what it writes.** Before writing anything, `output_problems()` checks that `instruments.csv` lists each work once, that its `findings` and `not_findings` columns sum to the site's 16,690 findings and 13,608 references that are not findings, and that every row's instrument in the explorer data has the root id the search reads. Any break stops the build. At 1cdeb57 the build counted categories but never added up this file, so the extra 2 went unnoticed.
- **A regression test of the whole defect.** `DuplicateWorkRegressionTests` puts queue 11's second entry back into a copy of the committed data. The copy equals 48cf27e's `instruments.jsonl.gz` byte for byte. The test then builds the site from the copy. With each work once, the sums are 16,690 and 13,608, 24 works are outside the corpus, a search for `DLM229597` (the script's search, done again in Python) finds rows 1730 and 535, and rows 7343 and 7344 link the page alone. The site matches the one built from the committed data byte for byte. `docs/review/site_dup_regression.py` ran the test against three versions of `tools/build_site.py` (`results/review/site-dup-regression.json`):

| `tools/build_site.py` | Tests passed | `instruments.csv` rows, findings sum | Outside the corpus | Search for `DLM229597` | Rows 7343 and 7344 |
|---|---:|---|---:|---|---|
| 1cdeb57, the build Astra 13 checked | 1 of 6 | 8,915, 16,692 | 25 | row 1730 only | `#DLM229808`, "not in the corpus" |
| 3a1f449, the end of queue 13 | 4 of 6 | 8,914, 16,690 | 24 | rows 1730 and 535 | `#DLM229808` |
| queue 14 | 6 of 6 | 8,914, 16,690 | 24 | rows 1730 and 535 | the page alone |

The one test that passes at 1cdeb57 checks the copy itself. At 3a1f449 the link test fails, and the test of `output_problems()` errors because that function is new.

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

A target's link is the page of the instrument that holds the target id, with the id as the fragment. An unverified reference's target is in no corpus file, so its link goes to the work its history note names, if the site lists that work. The fragment is kept for a work outside the corpus and dropped for a work the corpus holds, since that work has no element with the id (queue 14, the two rows above). Nothing was fetched from legislation.govt.nz to build or test any of this, so no link was checked against the live site. A fragment is the element's id in the published XML; whether the site's page has an element with that id was not checked. Astra 13 checked the fragments offline against the XML. Of 25,162 distinct pairs of a corpus work and a fragment, the only one missing was `DLM229808`, which these two rows no longer use.

## The pages

Every page has the banner: the queue 11 header, a sentence of scope (the 8,890 instruments, 2,992 public Acts and 5,898 pieces of PCO-drafted secondary legislation, and the snapshot date, 14 December 2026, computed from the committed data) and the section 27 sentence. The footer repeats the disclaimer and the section 27 sentence, says the findings are structural checks to be read against legislation.govt.nz, and links to the repository.

- Overview: a landing page first. It has the headline, links to the explorer, the guide and the downloads, links to filtered views of the explorer (their counts come from the data), what each kind of reader can do, and five findings as cards. The cards are `BUGS` in `tools/build_site.py`: the build fails unless each matches exactly one report row and links to its provision, and each badge is the row's own evidence label. The banner is folded to its first line on this page only; its full text stays in the page, and the footer repeats the disclaimer and the copyright notice. Below that, the corpus and the headline figures (16,690 findings, 17,796 Lean modules, 208,621 `IntRef` and 191,965 `ExtRef` claims, 400,586 in all, 1,471,522 element ids indexed), a "Read this first" panel (a finding is a structural fact, the two kinds of evidence, the independent checks with their figures, what is not a finding, and how to check a row), nine hand-checked examples, then one card for each category with its count, evidence labels, denominator and a link to its guide, the unverified references apart, and the non-operative text apart. The examples are `tools/site_assets/examples.json`, each a row of `docs/FINDINGS-SAMPLE.md` that both readers judged true; the build fails if an example does not match exactly one row, a count it states is wrong, or its sample row is not that row. Queue 15 put the amendment-chain example (Statutes Amendment Act 1947 s 45) on the overview too, so the examples there cover dangling and repealed targets, te reo parity, amendment chains and duplicate labels, among others. In queue 13 the Whakatōhea example (sample 2, row 35) was corrected as the second reading corrected the sample's reason. The two texts of section 9 first differ in subsection (7) and again in (11). The English (5) is there, tagged `mi-NZ`.
- How to read the findings (`guide.html`, queue 15): the two kinds of evidence and what the kernel does and does not prove, how to read a row, the two samples' verdicts by category, then one entry for each category: what is checked, when a row is worth a look, when it is deliberate drafting (with examples from the sample rows), the samples' verdicts for it, its rows by kind (each linked to the explorer), and its code and write-up in the repository. The repealed and expired entries add the rule-based classes of `tools/nzlaw/inactive.py` (backlog B4) with their sample (43 of 50 right, 13 of 18 in class (a)). A scope section covers what the findings leave out: the 13,608 unverified references (13,410 to an id in no corpus file, of which 5,812 name a work the manifest gives a status for, and 198 web addresses), non-operative text, the 40,745 Arbortext links no check reads (`docs/ARBOR-LINKS.md`), the history notes outside provisions, and other limits. The guide's prose is in `GUIDE` in `tools/build_site.py`; its figures come from committed files, and the build checks them (`guide_problems()`).
- Explorer: every row, with filters for category, kind, evidence label, instrument type, year, live sites and free text (title, citation, DLM id, link words), ordering, pages, and a CSV of the rows the filters match. Filters are kept in the address's fragment, so a filtered view can be linked. Since queue 15 each row also links to its category's guide and to the code that made it on GitHub: `NzLaw/Basic.lean` for a proved row, the category's check (such as `tools/nzlaw/chains.py`) for a mechanical one.
- Te reo Māori parity: the 58 findings by class and by instrument.
- Amendment chains: the nine checks, two examples and the 1,510 rows in the explorer.
- Non-operative text: the 3,173 rows counted apart, by block, element and instrument.
- Methodology: what the kernel proves and what is mechanical, with links to the Lean library and the generator, and the independent checks: the two parsers, Astra 12's cross-check of the corpus run and its audit of the Lean build records, and the recount from the version 3 extract alone. Then the samples and their second reading, the mutation tests, the limits, how to reproduce, and (queue 15) how to check it yourself: `lake build`, `python3 -m unittest discover -s tests` and the site build.
- Data: the downloads (CSV with a byte-order mark, and JSON Lines) with their sizes and sha256, the fields, and where the counts come from. Since queue 15 each row of `findings` and `unverified-external-refs` has two more fields: `guide`, its category's entry in the guide at the site's published address, and `checked_by`, the file of the repository whose code makes it.

Links leave the site for two places only: pages of legislation.govt.nz made from the PCO's metadata, and the repository on GitHub (`https://github.com/dj-booth/lean-nz-law`, or a file on its `main` branch). The build fails if a repository file the pages name is not there, and the tests check each one is tracked by git. Both kinds open in a new tab with `rel="noopener noreferrer"`, and the pages send no referrer.

## Tests and their limits

`tests/test_build_site.py` builds the site twice from the committed files and checks that the bytes are equal; that every page carries the banner and the copyright sentence; that every count matches `results/corpus/`; that no output holds XML markup, a credential pattern, an email address, a phone number or a local path; that pages link only to their own files and to PCO pages on legislation.govt.nz; that the script and the style sheet load and send nothing; and that the build stops when the data drifts.

Queue 13 added static checks, in Python with no `node`, of what the script needs and what the data says:

- **The script against the pages.** Every element id the script looks up (`$("…")`) is on each page that loads it, as the element the script uses it as (a `select` where it reads `.options`, a `button` where it listens for clicks). The category filter is the one id the script may miss, and it is missing exactly where the page fixes the category. No id is used twice. `querySelector("tbody")` finds one body. The data file loads before the script. The options the script compares with (`EV`, `TYPE_CODES`, `SIZES`, the default page size, the orders and `live`) are the pages' options. Every link into the explorer uses only the script's address keys and names a category, a kind and a report row it has. Every fragment link names an element of the page it opens.
- **The data, parsed strictly.** `explorer-data.js` is one comment and one assignment of JSON with no `NaN`, no `Infinity` and no repeated key. It has every field the script reads (`D.…`, `category.…`, `C[…].…`). Each row has the 15 values the script indexes, of the right types and in range (the fifteenth since queue 14). Every download parses, and each CSV row equals its JSON line. The data page's rows, bytes and sha256 are the files'.
- **No drift.** Each category's rows, evidence labels, live sites and kinds in the explorer data equal `results/corpus/`, counted from the rows themselves. Every address is its work id's page. Each download's link and target link is the link the script makes for that row (the script's `link()`, done again in Python). The pages link only to pages of works the site lists. No corpus work is said to be outside the corpus.
- **Notices, XML and secrets.** Every HTML file the build writes has the banner and the section 27 sentence, word for word as `tests/test_wording.py` has them, in its banner and in its footer with the disclaimer. Text that only an HTML entity hides (`&lt;prov&gt;`) is caught too. Every string in the explorer data, the summary, the examples and the committed explorer data is scanned for markup, credentials, contact details and local paths, more than 100,000 strings. No file in the repository sets up GitHub Pages, and no workflow deploys anything.
- **Target links and the search (queue 14).** A target link drops its fragment exactly where the target's work is in the corpus and the target id is in no corpus file: rows 7343 and 7344. Both of the script's target links come from `targetLink()`. The script's search (`haystack()` and `filtered()`) is done again in Python, and the test checks its field list, separator, folding and word split against the script's text. A search for `DLM229597` finds rows 1730 and 535.
- **The methodology.** The page states Astra 12's figures (3,998,342 rows with 0 differences, 17,796 module records, 100 of 100 and 99 of 100). It also says the second reading was not blind, since the first reader's verdicts were in view. It gives the recount's table and the corrected Whakatōhea example. In-memory changes to the recount, the first reading, the second reading, Astra's audit, an example's sample row and an address each make the build refuse its inputs.

- **Ready to publish (queue 15).** Every page has its own title, a description of at most 300 characters, one canonical link to its address under `https://dj-booth.github.io/lean-nz-law/`, and the Open Graph and Twitter Card tags with the same title, description and address. No page has `noindex`, `nofollow` or a robots tag, and no `href` or `src` starts with `/`. The folder has an empty `.nojekyll`. Every link out of the site is a PCO page or the repository; every repository file named is in the checkout and tracked by git. The banner states the scope and the snapshot date. Each category's guide link in the script's data names an element of `guide.html`. The guide has an entry for every category with its code and write-up links, its sample counts (the samples' 100 rows in all) and the scope section's figures. Every row of the downloads names its guide and its code. `README.md` and `docs/PR-DESCRIPTION.md` state the site's headline numbers and its address, and the README leads with the address.

The site checks among these were run against the site as built before queue 13: the three that pin queue 13's corrections fail on it and the rest pass. They were also run against 15 copies of the current site, each broken in one way: an id renamed, the rows' body removed, the scripts swapped, an option renamed, a link to a missing row, a fragment naming no element, `NaN` in the data, a row one value short, a CSV cell changed, a count one short, an instrument given another work's page, a footer without the notice, escaped markup and an indexable page. Every break was caught by the check written for it, and the unbroken copy passed.

The tests still do not run the explorer's script: the standard library has no JavaScript engine, and `node` needs approval these runs cannot give. They check what the script reads and what it is given, not what it does with them; the search is done again in Python, not run. The script is plain JavaScript in ES5 syntax with no dependencies, and in queue 11 it was read line by line and checked lexically. Astra 13 ran the queue 11 script in Node 25.6.1 with LinkeDOM, on its branch: all 30,298 rows, the filters, page sizes, ordering, the fragment and real searches ran with no runtime error, and layout and the live pages were not tested (`docs/astra/EXTRACT-V3-AND-SITE-CHECK.md`). Queue 14's change to the script (`targetLink()` and its two calls) was reviewed line by line and checked by the tests above. It has not run in any engine. Queue 15's change (`repoLink()` and `checkLinks()`, which add the guide and code links to each row's evidence cell) was reviewed the same way and is checked by the tests above: the fields it reads are in the data, the guide links name elements of `guide.html`, and the code links are repository files. It has not run in any engine either: `node` still needs approval in these runs. Opening the explorer in a browser is still the first review step.

Astra's audit of the private preview, `tools/verify/site_check.py` (queue 13, Astra-owned), checks the queue 13 build: it requires `content="noindex, nofollow"`, exactly the seven queue 13 pages, and links to PCO pages or the site's own files only. It fails on the queue 15 build by design, at all three: the pages are now indexable, `guide.html` is an eighth page, and the pages link to the repository on GitHub and name their canonical address. Its other checks (notices, markup, credentials, counts and links to legislation.govt.nz) still apply. It is left unchanged for Astra to update; `tests/test_astra_site.py` reads only Astra's committed results and is not affected.

## Publishing (not done here)

The repository is private and the site is not published. No run on this machine merges branches, pushes a `gh-pages` branch, changes the repository's visibility or enables GitHub Pages: those steps are for the repository's owner. Before them, the audit that queue 15 asked for must be clear (`docs/PRE-PUBLIC-AUDIT.md`). Making a repository public cannot be undone in effect, since copies and caches remain, and the audit found that the commit history carries a machine-local author address, which only a history rewrite would remove. The audit note sets out the owner's choices.

When the owner decides to publish, merge the release and work from a clean checkout of `main`:

```sh
gh pr merge 2 --repo dj-booth/lean-nz-law --merge    # this branch into main
gh pr close 1 --repo dj-booth/lean-nz-law --comment "Superseded by #2, now in main"
git switch main && git pull --ff-only
python3 -m unittest discover -s tests          # must pass
lake build                                     # must pass
python3 tools/build_site.py                    # writes site/, with .nojekyll
python3 docs/review/public_audit.py --site site  # counts only; compare with docs/PRE-PUBLIC-AUDIT.md
# Publish site/ as the root of a gh-pages branch (a worktree keeps main untouched):
git worktree add --orphan -b gh-pages ../lean-nz-law-pages
cp -a site/. ../lean-nz-law-pages/
git -C ../lean-nz-law-pages add -A
git -C ../lean-nz-law-pages commit -m "Publish the static explorer"
git -C ../lean-nz-law-pages push origin gh-pages
# Then, if the owner chooses: make the repository public and serve gh-pages at its root.
gh repo edit dj-booth/lean-nz-law --visibility public --accept-visibility-change-consequences
gh api -X POST repos/dj-booth/lean-nz-law/pages -f "source[branch]=gh-pages" -f "source[path]=/"
# Check the published site:
curl -sI https://dj-booth.github.io/lean-nz-law/ | head -1
curl -s https://dj-booth.github.io/lean-nz-law/ | grep -c "section 27 of the Copyright Act 1994"
```

`git worktree add --orphan` needs git 2.42 or later. The site needs nothing else: no build step on GitHub's side, no Jekyll, and no file outside `site/`.
