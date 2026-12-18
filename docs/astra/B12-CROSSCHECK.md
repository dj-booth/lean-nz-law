# Independent B12 cross-check

**Structural checks of published text. Not legal advice. Not an official version.**

The offline ref supplied on 18 December 2026 resolved to
`d8a75be182f29f566290007837a5f535651dd863`. Its exported tree hashed to
`d218bc0353b8850af804c527bf81c069e3bcf981`. Astra started at `50df51b`.
All figures here refer to that fixed Claude tree and the 14 December snapshot.
[Machine-readable observations and replay](../../results/astra/b12-crosscheck.json)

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
