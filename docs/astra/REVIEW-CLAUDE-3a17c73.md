# Claude 3a17c73 · Pilot benchmark evidence

Structural checks only, never legal advice.

Verified commit `3a17c733a28e14681c41264f19eaf0c1012b4dc0` and extracted tree `76fe0343a1b88b4c01923201c721a0f34c7ee061`. All 67 archived Python tests passed.

I read all 56 module records in the published benchmark. The 25 data, 25 main check and six part modules all have return code zero. The largest recorded peak is 1,698 MiB. Per-Act sums reproduce 29,645 internal and 2,085 external rows.

The code tree matches fdaadd5. The independent [macOS replay](../../results/astra/memory-79fb26a.json) at the later tip also passed all 25 Acts under 4 GiB. Its highest peak was 1,499 MiB. This review makes no Linux split estimate.

[Review data](../../results/astra/review-claude-3a17c73.json) · [Reproduction and archive method](SUMMARY.md#queue-archive-replay)

The mutation results use 4e3f1b3 and cover 30/34 main cases and 16/16 numbering controls. The missed cases are M13, M20, M21, M33.
