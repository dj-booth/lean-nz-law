# Claude 1177a5c · Act citations, terms and history

Structural checks only, never legal advice.

Verified commit `1177a5c882de46c321f8cddf87c7941dc4caa522` and archive tree `ac098db2520ee08ae2f1f645fea87d8ce55fd4e6`. The extracted copy passed 57 Python tests. I used local files for the 25-Act pilot, generated Lean and checked clause 17 separately. The pilot report runs without a corpus index.

The pilot-only replay now separates 2,281 unverified Act citations from 5,190 unverified external references. Adding the two would change the denominator in the earlier Astra comparison. The 63 term findings split into 28 absent IDs, 34 repealed definitions and one non-host definition. There are 30,371 amendment links. Zero recorded faults in this pilot-only mode gives no assurance about target ownership in other works. The original history comparison used the 1177a5c index. [AUDIT-6](SUMMARY.md#audit-6) reruns it with SL support at 3a6ed75.

Two source checks illustrate why a unanimous history vote cannot certify identity. In the ITA note DLM4985808, “2009 No 34” disagrees with DLM2226641, section 126 of 2009/63. In Local Government Act notes LMS599194, LMS599197, LMS599199 and LMS599201, “LI 2021/247” is unanimous for LMS265638, yet the target is section 14 of 2019/59. The former href is absent from the 39,449 votes at 1177a5c and the latter included. The text does not settle the role of the LI.

[Recorded counts and digests](../../results/astra/review-claude-1177a5c.json) · [Reproduction](SUMMARY.md)

```sh
python3 -B tools/verify/round5.py "$C" "$P" --archives "$T" --check
```
