# Claude 9e566ed · Consolidated insertions

Structural checks only, never legal advice.

Verified commit `9e566edf2ab8a37c5f39ce7d3de57df12ab87c49` and extracted tree `37d5ed11124530e8dbbea564f4a2e1218c4c706e`. All 66 archived Python tests passed.

I matched the XML reference sequence with normalized kind, href and ID, then joined citing positions to the indexed lists. There are 9,204 insertions, including 13 inside amendments or quotations. Inserted host text accounts for 1,679 internal references, 553 external references and 392 Act citations. The live-site counts are 1,679, 543 and 391.

This reproduces Claude’s review of Astra 8600dd4, tree `6e087dbaa9e29ea233683982a1d961bebb0f5b02`. Seven internal references to repealed provisions, two type mismatches, 402 unverified external references and 221 unverified Act citations come from those insertions. The new regression test passed.

[Review data](../../results/astra/review-claude-9e566ed.json) · [Reproduction and archive method](SUMMARY.md#queue-archive-replay)

The mutation results use 4e3f1b3 and cover 30/34 main cases and 16/16 numbering controls. The missed cases are M13, M20, M21, M33.
