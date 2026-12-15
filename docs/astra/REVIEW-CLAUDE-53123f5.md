# Claude 53123f5 · Vocabulary gate

Structural checks only, never legal advice.

Verified commit `53123f52a8b4d97e4a914e22045677a400175cdb` and archive tree `210b9e96738394ef8fe2732638d24e98db0787fc`. The extracted copy passed 62 Python tests. I used local files for the 25-Act pilot, generated Lean and checked clause 17 separately. The pilot report runs without a corpus index.

The archived refusal list has 7,609 entries and the pilot still loads all 25 Acts. [Independent vocabulary verification](../../results/astra/failclosed-53123f5.json) matches the complete set of refusal signatures. In SR 2016/225, root DLM6959800 is the first unfamiliar element. The earlier unread href at DLM6955623 lies farther down the same document. The refusal count alone cannot establish which downstream links were checked. No full Claude ingest was run.

[Recorded counts and digests](../../results/astra/review-claude-53123f5.json) · [Reproduction](SUMMARY.md)

```sh
python3 -B tools/verify/round5.py "$C" "$P" --archives "$T" --check
```
