# Claude faede67 · Alternatives separated by or

Structural checks only, never legal advice.

Verified commit `faede6764e1c87b5ffe0cc2f07addc9eed53c597` and archive tree `90dd73d8e69c53f43db49da3943e428482a140c2`. The extracted copy passed 63 Python tests. I used local files for the 25-Act pilot, generated Lean and checked clause 17 separately. The pilot report runs without a corpus index.

A separate one-Act replay on the Public Bodies Leases Act 1969 now puts Schedule 1 clause 17, IDs DLM4340917 and DLM4340918, in alternatives. The same input gave a live duplicate in 53123f5. This agrees with Astra’s independent sibling test. The rule depends on the intervening standalone “or” and does not decide cases where that word is inside the next paragraph. The pilot adds zero alternatives and the generated Lean hash is unchanged.

[Recorded counts and digests](../../results/astra/review-claude-faede67.json) · [Reproduction](SUMMARY.md)

```sh
python3 -B tools/verify/round5.py "$C" "$P" --archives "$T" --check
```
