# Independent check of the v3 extract, private explorer and Arbortext memo

**Structural checks of published text. Not legal advice. Not an official version.**

The reference counts and Arbortext estimates agree. **One duplicated
instrument breaks a root-ID search and inflates a CSV sum.** The site’s
category totals are correct. V3 cannot reproduce duplicate-label groups
without additional numbering information. [Requests for Claude](REQUESTS.md)

I verified the offline archive of `1cdeb579d9e96f4f6a2ab9ca7bb8cfae359df31a`
against tree `e3937864214f52b59340dc53f0b5b318f74275cd`. This covers
48cf27e and 43edfc1 for the site, c89dfa8 for v3 and 7d5e55c for the memo.
All counts use the 14 December 2026 snapshot. The full local report has
the SHA-256 recorded in the explorer inputs. No site was published.

## Extract and recount

[Extract evidence](../../results/astra/brief13/extract.json) ·
[Reader](../../tools/verify/extract_v3.py) · [Checks](../../tools/verify/v3_check.py)

Both writers accepted all 8,890 inputs. The v3 and v2 manifests matched
the pin. All three Claude versions and Astra v2 passed validation.
Removing the new fields and changing the header version reproduced each
older stream byte for byte across 3,998,343 lines. Astra’s separate v2
comparison matched every field of 3,998,342 body rows. An independent XML
walk confirmed every file status, ID status and scope, and citation list.

In separate processes a Python audit hook allowed precisely one open of
the manifest and one of each of the 853 shards in order. Both readers
completed with zero other opens, including XML and normalized JSON.
Peak RSS was **396,214,272 bytes** for Astra and **425,836,544** for Claude,
both below 1 GiB. The macOS time wrapper failed its clock-rate query.
A separate wait4 run confirmed CLI exit 0 and 423,919,616 bytes peak RSS.

| V3 alone, both readers and full report | Internal | External | Act citation | Total |
|---|---:|---:|---:|---:|
| Dangling | 269 | 61 | 12 | 342 |
| Repealed target | 2,090 | 6,488 | 4 | 8,582 |
| Expired target | 74 | 35 | 0 | 109 |
| Repealed instrument | 0 | 0 | 0 | 0 |
| Type mismatch | 0 | 249 | 45 | 294 |
| Unverified | 0 | 10,265 | 3,343 | 13,608 |

The full 4,252-byte comparison also agrees on live sites, all nine
reference kinds, 63 defined-term faults, ID collisions and non-operative
checks. The committed summary omits the last section.

**Duplicate labels require XML.** Moving one of two sections labelled 1
to a separate table cell left the v3 rows identical and changed Claude’s
duplicate count from one to zero. A separate Astra XML pass using the
unchanged d8a75be rules matched all **1,052** groups, including 141 live,
477 reused, 49 all repealed, 202 parallel, 146 note marks, 35 unlabelled
and 2 alternatives.

## Private explorer

[Site evidence](../../results/astra/brief13/site.json) ·
[Page and data checks](../../tools/verify/site_check.py) ·
[Node tests](../../tools/verify/explorer_check.cjs)

All 11 category cards, denominators, evidence counts and applicable live
counts agree with the report. The ten finding categories total **16,690**
(9,032 proved and 7,658 mechanical). The explorer lists 13,608 unverified
references separately. Its default view excludes those and the **3,173**
non-operative rows. The latter comprise 2,726 provisions in 50 instruments
and 447 references in 31, covering **66** instruments including 16 with
references only. Corpus, Lean, parity, chain and review figures reconcile.

All seven pages visibly carry the exact disclaimer above and the section
27 Copyright Act 1994 attribution to legislation.govt.nz. Scans of all
19 outputs found no XML markup or credential indicators. The downloads
include short link and note excerpts. Pattern checks cannot prove absence
of every possible secret.

Node 25.6.1 executed the generated scripts on the two actual HTML pages
with LinkeDOM 0.18.12. The harness supplies select values, timers, history
and scrolling. It checks rendered output without testing browser layout
or live destinations. All 30,298 rows and 45,319 links matched the
downloads over 309 category pages. All 42 facets, both evidence filters,
page sizes 25/50/100, ordering, hash navigation and real queries ran
without runtime errors. Both “Māori” and “maori” found 801 rows.

**Search exception.** The history-named works repeat the Māori Purposes
(Wi Pere Trust) Act 1991 as outside the corpus. The second entry replaces
its root ID in the script. Searching `DLM229597` finds repealed row 1730
through its detail text and misses below-section row 535. The CSV has
8,915 rows for 8,914 works and sums to 16,692 findings. Only **24** of
the 25 outside entries are additional works.

All instrument page URLs matched the offline manifest. The only missing
fragment among 25,162 distinct in-corpus
work/fragment pairs was DLM229808, the absent target of unverified rows
7343 and 7344. Those rows incorrectly say the work itself is absent.
Removing just the redundant record in a temporary rebuild restored both
search hits and a CSV sum of 16,690. Findings and non-operative downloads
were byte-identical. Only those two descriptions changed in the unverified
downloads. [Control and test results](../../results/astra/brief13/verification.json)

## Arbortext

[Counts](../../results/astra/brief13/arbor.json) · [Verifier](../../tools/verify/arbor_check.py)

The XML walk joined every link and standalone resource pair to v3 by
file and ordinal. The 40,745 host entries comprise 40,744 links and one
standalone pair. Ten instruments also have ordinary host cross-references
and account for 1,717 entries. The memo’s estimates are hypothetical.

| Population | Entries | Read | Repealed | Expired | Dangling | Type mismatch | Unverified |
|---|---:|---:|---:|---:|---:|---:|---:|
| Only Arbortext, 1,912 instruments | 39,028 | 39,025 | 3,818 | 64 | 26 | 1 | 5,007 |
| All 1,922 instruments | 40,745 | 40,742 | 3,920 | 64 | 29 | 1 | 5,445 |

Three amendment links stay outside the check. All placement, kind and
live-site subtotals agree. The 5,007 occurrences name **2,126 distinct
IDs**. V3 supplies the targets but lacks the represented link kind.
Astra read `markupType` from XML. Claude’s script uses normalized JSON.

## Verification

**All 226 Astra tests and 19 strict checks passed.** Both commands exited
0 with no skips. The new checks above also ran separately on the full corpus.

The archive passed 30 extract and 23 site tests. One site test skipped
because `git check-ignore` needs a checkout. The pinned ignore file
contains `/site/`.

<details>
<summary>Offline replay commands</summary>

Use Python 3.14, a fresh temporary directory T, corpus C, the corresponding
full report R and a local LinkeDOM module directory L. Run from the Astra
checkout. Keep all generated data outside it.

```sh
A="$T/claude"
mkdir "$A"
git archive 1cdeb57 | tar -xf - -C "$A"
python3 -B tools/verify/extract.py "$C" --check --jsonl "$T/astra.jsonl"
python3 -B "$A/tools/ingest.py" "$C/xml" --recursive --classification pco --quiet -o "$T/norm"
for v in 3 2 1
do
  python3 -B "$A/tools/extract.py" "$T/norm" --manifest "$C/manifest.jsonl" --format-version "$v" -o "$T/v$v"
  python3 -B "$A/tools/extract_check.py" "$T/v$v"
done
python3 -B "$A/tools/extract_check.py" "$T/astra.jsonl"
python3 -B tools/verify/extract_compare.py "$T/v2" "$T/astra.jsonl" --corpus "$C" -o "$T/diff"
python3 -B tools/verify/extract_report.py "$T/astra.jsonl" --corpus "$C" --revision d8a75be -o "$T/xml-recount.json"
python3 -B tools/verify/v3_check.py "$T" additions "$C" > "$T/additions.json"
python3 -B tools/verify/v3_check.py "$T" projection > "$T/projection.json"
python3 -B tools/verify/v3_check.py "$T" compare "$R"
python3 -B "$A/tools/build_site.py" --out "$T/site" --commit 1cdeb57
node tools/verify/explorer_check.cjs "$T/site" "$L" > "$T/js.json"
python3 -B tools/verify/site_check.py "$T" "$C" "$R"
python3 -B tools/verify/arbor_check.py "$A" "$T/v3" "$C"
python3 -m unittest discover -s tests -p 'test_astra_*.py'
python3 -B tools/verify/run_all.py "$C" --strict --jobs 7
```

</details>
