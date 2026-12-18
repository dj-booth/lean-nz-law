# Independent B12 cross-check

**Structural checks of published text. Not legal advice. Not an official version.**

The offline ref supplied on 18 December 2026 resolved to
`d8a75be182f29f566290007837a5f535651dd863`. Its exported tree hashed to
`d218bc0353b8850af804c527bf81c069e3bcf981`. Astra started at `50df51b`.
All figures here refer to that fixed Claude tree and the 14 December snapshot.
[Machine-readable observations and replay](../../results/astra/b12-crosscheck.json)

## Verification result

**Astra passed 213 unit tests and all 19 strict checks.** Both commands
exited 0 with no skips. The strict run includes the 18 historical checks
and a fresh B12 replay. The first run's scale check picked up the new
reports in its file inventory. After restricting that inventory to exclude
the two new reports, the full suite passed. Both standalone audits also
reproduced their saved results. The offline Claude ref still pointed to
d8a75be at completion.

The corpus figures agree. The historical pilot table overstates resolved
external links by 10. The [second reader](SECOND-READER.md) agrees on 99
of 100 classifications and all three false positives. See the [requests
for Claude](REQUESTS.md) for the corrections and runner issue.

## Extract and recount

Both writers accepted **8,890 of 8,890** files. Astra checked the manifest
hash of every XML input. Claude's v2 validator reported zero problems on both
streams, including a match to its pinned 788-shard manifest. The comparison
with `--corpus` matched **3,998,342 of 3,998,342 body rows** on every field.
Only the headers identify different writers and revisions. There were zero
diff rows. The positive control caught all 29 injected changes.

| Body record | Matched |
|---|---:|
| File | 8,890 |
| ID | 1,471,668 |
| Language | 3,425 |
| History note | 186,767 |
| Provision | 1,505,119 |
| Reference | 822,473 |

| Host metric unless specified | v2 alone | v2 with XML | Claude report |
|---|---:|---:|---:|
| Cross-references | 414,195 | 414,195 | 414,195 |
| At live sites | 413,333 | 413,333 | 413,333 |
| Non-operative cross-references | 383 | 383 | 383 |
| Dangling | 296 | 342 | 342 |
| Repealed | 7,708 | 8,582 | 8,582 |
| Expired | 91 | 109 | 109 |
| Unverified | 13,613 | 13,608 | 13,608 |
| Type mismatch | 294 | 294 | 294 |
| Duplicate groups | unavailable | 1,052 | 1,052 |

All per-kind subtotals and all seven duplicate categories match. The two
XML-assisted results are byte-identical to the [73b17bf recount](../../results/astra/brief11/extract-report-73b17bf.json).
The default 6094348 rule and report remain unchanged. [The v2 limitations](EXTRACT-REPORT.md)
still apply to structural targets, citation ancestry and numbering scope.

The Claude shards peaked at **379,781,120 bytes** and the Astra JSONL at
**404,389,888 bytes**, both below 1,073,741,824. The reader checks peak RSS
after processing. On this Mac `/usr/bin/time -l` failed its final clock-rate
query. The reader's own resource usage supplied both peaks. The parent
also measured the Claude reader with `wait4`, obtaining the same peak and
child exit 0. Both full reports matched the saved expectation.

## Mutations

| Cases | Observed | Comparison |
|---|---|---|
| M1–14 | 13/14 complete, 35/36 injections | M13 alone missed |
| M15–34 | 20/20 | exact |
| M35–50 | 16/16 | exact |
| Numbering scope removed in a temporary copy | Both suites fail M35, 37, 39, 41, 43 and 45 | Same six, ten unaffected |
| Real history links, deletion notes, dates before assent or signature, boundary day | 147/147, 40/40, 165/165, 165/165 | All 317 round-trip controls unchanged |
| Subdivision mutations | S1, S2 and S3 each 12/12 | exact |
| Lean forgeries | 22/22 rejected at the relevant declarations, six controls accepted | exact |

The original AUDIT-6 title probe expected a unique XML title to bind without a
manifest. It fails at this revision. Holding XML fixed, the current pipeline
bound one matching manifest work, and declined both no manifest and two
matching works. M13 supplies no index. Its missing signal agrees with B12.
The history mutations had three additional effects, also present in Claude's
saved results. One fake ID added an identifier mismatch and each of two date
edits added a date-order finding. All saved chain and forgery details matched
after removing elapsed times. The subdivision result matched in full.

## Reproduction

Use C for the offline corpus, P for pilot/xml and T for an empty temporary
directory. The [new replay](../../tools/verify/b12.py) verifies the pinned tree,
ingests from XML, validates both streams, compares with `--corpus`, checks the
recount and runs the Astra controls. It compares the deterministic fields.
The separate `observations` object records this run's RSS and supplementary
checks. The strict runner shares its already verified Astra JSONL with B12.
It keeps each historical check at its original revision.

```sh
python3 -m unittest discover -s tests -p 'test_astra_*.py'
python3 -B tools/verify/b12.py "$C" --pilot-xml "$P" --check
python3 -B tools/verify/run_all.py "$C" --pilot-xml "$P" --strict --jobs 7
```

For the additional mutation runs, use a verified d8a75be archive as the
working directory, the corpus runner's b9d ID index as I, and a disposable
copy of the b9q pilot norm and compiled proj directories under T/pilot.
The pilot's NzLaw/Basic.lean matched the pin. These commands use Python 3.14.3
and the local Lean 4.23.0 toolchain.

```sh
python3 -B docs/review/chain_mutation.py "$T/chain.json" --index "$I" --corpus-xml "$C/xml" --seed 20261217 --per-case 2 --target 40 --max-instruments 600
python3 -B docs/review/subdiv_mutation.py "$T/subdiv.json" "$P"/act_public_1961_43_*.xml "$P"/act_public_1993_105_*.xml "$P"/act_public_2000_24_*.xml
python3 -B docs/review/forged_claims.py "$T/pilot" "$T/forged.json" --instrument DLM58316 --instrument DLM64784 --instrument DLM6830821
```

## Lean source and proof records

**No use of the four forbidden proof tactics was found.** A literal
zero-occurrence claim is inaccurate. The 10 pinned Lean sources (three
in NzLaw, six in Gen and NzLaw.lean) contain zero matches. The generated
corpus contains two whole-word matches for `admit`, both complete string
entries in `Gen/Data/Dlm142994.lean`, Family Court Rules 2002.

| Line | Literal |
|---:|---|
| 1170 | `"notice to admit documents"` |
| 1171 | `"notice to admit facts"` |

The scan found no `sorry`, `native_decide` or `decide +native`, including
whitespace variations. The two literals agree with the caveat in
BACKLOG-claude.md. The PR description omits that caveat.

The full runner used `ce465ddb03621faf60660d07b1ca2ee69312e0c7` with clean
tools. Git shows no intervening changes to tools, NzLaw or Gen through
d8a75be. I checked the saved b9d run against the pinned source and the
separate b9d-equiv outputs. This audits the completed build artifacts.
I did not recompile the full corpus.

* All **17,796** source files match the separate generator byte for byte.
  There are 8,890 data, 8,890 main check and 16 split check modules.
  Each has one successful proofs.jsonl entry, no kill or error, matching
  kind, instrument and byte length, and a nonempty compiled .olean.
* I recomputed each proof key in dependency order from the source hash,
  imported module keys, recorded Lean version and four pinned files
  (lean-toolchain, lake-manifest.json, lakefile.toml and NzLaw/Basic.lean).
  Every key matched. The aggregate source digest also matched.
* Counting constructors per instrument, including split parts, gives
  **208,621 IntRef + 191,965 ExtRef = 400,586**. This also equals 414,195
  host cross-references less 13,608 unverified and one empty href.
  Both corpus-run.json and the older lean-build-summary.json agree.
* All 8,890 normalized files match byte for byte after joining version
  names to root IDs. Both decompressed ID indexes hash to
  `03730ad565d5273f180222217f1fd5ab5b910ce7c26147345de1fddde5591c13`.
  The two gzip files differ at zero-based bytes 4 and 5 in the timestamp.
  The PR's byte-for-byte claim should specify decompressed index data.

[Proof and headline audit](../../results/astra/brief12/proof-audit.json) ·
[Verifier](../../tools/verify/proof_audit.py). W is the local backlog-20261215
directory containing b9d, b9d-equiv, b12-pilot-rep and corpus-rep-b8.
P still denotes the pilot XML directory.

```sh
python3 -B tools/verify/proof_audit.py "$W" --pilot-table "$P/../pilot_table.md" --expect results/astra/brief12/proof-audit.json
```

## PR description at d8a75be

**One numerical transcription error in the headline tables.** The
pilot.patch column gives **1,442** external references resolved by global
ID. The original 25 pilot_table.md rows sum to **1,432**. Replaying
pilot.patch on a temporary 72d3321 export gives the same 1,432 from
resolve_instrument. The complete host total is 28,620 internal + 1,432
resolved external + 4,329 outside = 34,381. The same typo occurs in the
B12 backlog table. It does not affect the final corpus figures.

### Pilot

The historical pilot columns are outside results/corpus. I reran ingest,
report and tests on the same 25 files with the skeleton at
`72d3321e2751e0e4e1227b23a0475316e4fd0138`, review head
`3b74a647107bf555719c054cc7cf935758a31e2b` and the patched skeleton.
The last column uses the saved B12 pilot report, pilot247-join.json
and corpus-run.json's pilot section.

| Measure | Skeleton | First review | pilot.patch replay | B12 |
|---|---:|---:|---:|---:|
| Internal dangling | 2,600 | 2,600 | 1 | 1 |
| External | 12,007 instrument absent | 12,007 no target document | 1,432 resolved | 7,471 unverified |
| Duplicate labels | 1,717 | 1,038 | 0 | 72, zero live |
| Repealed including expired | 231 | 231 | 247 | 283 |
| Python tests | 18 | 28 | 18, three failures | 582 discovered |

The single B12 dangling reference is the Employment Relations Act's
Schedule 1AA intref to DLM5160239 in another Act. The unverified total
is 6,439 + 1,003 + 29 = 7,471. The 72 duplicates split 61 reused and
11 all repealed. The inactive total reconciles as 276 + 7 = 247 + 36,
with all 247 earlier rows matched. All 25 pilot Acts have completed
checks, 56 modules in total. REVIEW-claude.md records the synthetic
500-provision failure in N27. Its table contains 49 findings and nine
fixed entries. The two named merges have Astra parents 4de6617 and
50df51b respectively.

### Corpus

Every numeric finding headline agrees with the pinned
results/corpus/report-summary.json, including its evidence subtotals,
and with the local B8 report's summary. The XML-assisted recount above
independently covers the reference and duplicate categories. The
remaining categories here are checks of the published figures against
their underlying report.

| PR measure | Verified | Evidence |
|---|---:|---|
| Loaded | 8,890 | 2,992 Acts and 5,898 regulations, zero refusals |
| Dangling | 342 | 341 proved and one mechanical empty href, LMS1572385 ref 3 |
| Repealed / expired targets | 8,582 / 109 | proved |
| Element type mismatches | 294 | mechanical |
| Unverified external | 13,608 | mechanical, outside finding totals |
| Defined-term / amendment links | 63 / 62 | mechanical |
| Amendment chains | 1,510 | mechanical |
| Duplicate groups | 1,052 | mechanical, 141 live |
| Below section level | 4,618 | mechanical designation rows across 4,072 references |
| Te reo parity | 58 | mechanical |

The PR's runner numbers match results/corpus/corpus-run.json. The cold
invocations took 268.6 + 36.9 + 3,730.2 = **4,035.7 seconds** or 67.26
minutes, rounded to 67. Stage-only times sum to 4,024.7 seconds. The
warm invocation took **7.7 seconds** with all 17,796 modules cached.
The work folder occupied **7,220,708,609 bytes**, or 7.22 decimal GB.
The largest Lean process was Gen/Check/Dlm147087 at **2,043 MiB** with
a 6,144 MiB guard. The runner divides RSS by 1,048,576, so MiB and GiB
are the precise units. The 3,112 MiB generation process was larger.
The older lean-build-summary.json records a separate run peaking at
2,073 MiB. Neither figure contradicts the 2,043 MiB Lean peak for b9d.

### Qualifications and verification claims

* Open item 4 combines two populations. The corpus has 40,745 host
  Arbortext entries (40,744 links and one resourcepair). The 1,912
  instruments with Arbortext and no host cross-reference contain
  **39,028** of those entries.
* Open item 5's 13,410 is a count of **reference occurrences**, covering
  **5,578 distinct target IDs**. The remaining 198 are web addresses.
  The report alone does not establish repeal as the cause of absence.
* The manifest lists 35,913 works. Of the 27,023 without XML, one in-force
  work outside the agency-drafted group is the Electoral Amendment
  Regulations 2001. The manifest records HTTP 404. Coverage claims should
  specify the 8,890 available XML files.
* [The second reading](SECOND-READER.md) confirms the 47/50 and 50/50
  structural results. Joining the original complete sampled rows to the
  local final report found 97 matches. Only sample 1 rows 25, 29 and 31
  are absent. The mutation and forgery figures above agree.
* A fresh pinned archive built successfully in **12 Lake jobs**. Python
  3.14.3 discovered 582 Claude tests. The archive run reported 577 run,
  two failures and two skips. I separately passed the skipped pilot case
  with its explicit input and all five wording tests with the pinned
  git ls-tree file list in place of git ls-files. This accounts for
  **580 passes and two sandbox failures**. The memory and timeout guard
  tests could not kill their children because the sandbox denied ps and
  the polling thread exited. The count of 582 is supported. I could not
  reproduce Claude's all-green result in this sandbox.
