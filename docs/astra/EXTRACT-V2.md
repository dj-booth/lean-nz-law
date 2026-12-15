# Canonical extract v2

Structural checks only, never legal advice. The comparison uses the 14 December 2026 offline corpus and Claude at `6094348da8aa8c273e9d74d14a9bcfc054eff7ed`. The mutable branch tip is outside this comparison.

Astra's [writer](../../tools/verify/extract.py) carries two pieces of state down the XML tree. An ordinary exclusion such as a quotation, amendment or history note rules out both host and non-operative status for that subtree. Among the four special blocks the outermost wins. The reference in struck words was already outside host in both v1 readings. It now has a positive class.

| Outermost block after ordinary exclusions | Provisions | References |
|---|---:|---:|
| Convention end matter | 2,696 | 394 |
| Signature block | 27 | 52 |
| `skeleton="yes"` | 3 | 0 |
| Struck words | 0 | 1 |
| **Non-operative** | **2,726** | **447** |

The [summary](../../results/astra/extract/extract-summary.json) splits host, non-operative and other non-host records into disjoint counts. The [manifest](../../results/astra/extract/manifest.json) has 788 shards and 3,998,343 lines counting the header. Claude's validator reported zero problems for Astra with no allowances.

| Comparison | Files agreeing on every field | Provision host changes | Reference host changes | Non-operative flag changes | Other changes |
|---|---:|---:|---:|---:|---:|
| [v1 control](../../results/astra/extract-direct/diff-summary.json), Claude 11eefe3 and Astra 4de6617 | 8,825 | 2,726 | 446 | Field absent | 0 |
| [v2](../../results/astra/extract-direct-v2/diff-summary.json), Claude 6094348 and Astra | 8,890 | 0 | 0 | 0 | 0 |

The [v1 manifest](../../results/astra/extract-v1/manifest.json) and summary are preserved from 4de6617. [ASTRA9](ASTRA9.md) describes that historical run and uses the paths at that revision. In v2 all 3,998,342 body rows agree. The two headers identify different writers. The [zero-row diff](../../results/astra/extract-direct-v2/diff-manifest.json) has no shards. The [positive control](../../results/astra/extract-direct-v2/control.json) detects 29 isolated changes, including both new flags, as true disagreements. The comparator rejects mixed versions, missing or extra fields, non-boolean flags and simultaneous host and non-operative flags. The v1 host-scope exceptions do not apply in v2.

## Reproduction

Use an empty scratch directory T, the offline corpus directory C and the full verified 6094348 export D. Keep the shards and normalized data outside the checkout.

```sh
python3 -B tools/verify/extract.py "$C" --check --jsonl "$T/astra.jsonl"
python3 -B "$D/tools/ingest.py" "$C/xml" --recursive --classification pco --quiet -o "$T/norm"
python3 -B "$D/tools/extract.py" "$T/norm" --manifest "$C/manifest.jsonl" -o "$T/claude"
python3 -B "$D/tools/extract_check.py" "$T/claude" --expect "$D/results/extract/manifest.json"
python3 -B "$D/tools/extract_check.py" "$T/astra.jsonl"
python3 -B tools/verify/extract_compare.py "$T/claude" "$T/astra.jsonl" --corpus "$C" --check
python3 -B tools/verify/extract_control.py "$T/astra.jsonl" --check
```

Run the comparison from the Astra checkout root. It checks the saved `results/astra/extract-direct-v2/diff-manifest.json` and `diff-summary.json`. The `--corpus` option supplies XML evidence for v1 host differences. The comparator omits `non-operative` when that evidence table is empty, so the v2 command above and the same command without `--corpus "$C"` check the same bytes.
