# Claude 82b56a1 · Lean headroom

Structural checks only, never legal advice.

Verified commit `82b56a11d05b71b3c96b5878d7612475fd16e250` and archive tree `9cc16044d0cae1fb4917db1e63d7086f6e02209b`. The extracted copy passed 57 Python tests. I used local files for the 25-Act pilot, generated Lean and checked clause 17 separately. The pilot report runs without a corpus index.

The archive adds measurements and documentation. The reported 25 pairs of data and check return codes are all zero. The maximum check RSS in the supplied bench file is 3,770 MiB. Both generated Lean and normalized pilot hashes match 1177a5c. There is still a single ITA check module. Measurements on one platform cannot certify a limit on another. See E2 in [the summary](SUMMARY.md) for the independent builds.

[Recorded counts and digests](../../results/astra/review-claude-82b56a1.json) · [Reproduction](SUMMARY.md)

```sh
python3 -B tools/verify/round5.py "$C" "$P" --archives "$T" --check
```
