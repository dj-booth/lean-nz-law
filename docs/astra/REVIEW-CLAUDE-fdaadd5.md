# Claude fdaadd5 · Split Lean check modules

Structural checks only, never legal advice.

Verified commit `fdaadd5538d7cb1cb72dfcf2632e72952045582c` and extracted tree `d027850c14c9bd610639c69146ce1cd9ef312500`. All 67 archived Python tests passed.

The file digest changes as the ITA and RMA checks move into parts. The reachable declarations match the unsplit 1edf99b control, including proof bodies. All 597 check declarations, 386 theorems, 336 uses of `decide +kernel`, 29,645 internal rows and 2,085 external rows survive. Every data module matches the control.

This comparison used generation without a corpus index and the separate indexed report for finding membership. The mutation path is unchanged from 4e3f1b3. The [independent per-module measurement](../../results/astra/memory-79fb26a.json) covers the same generated pilot output at 79fb26a.

[Review data](../../results/astra/review-claude-fdaadd5.json) · [Reproduction and archive method](SUMMARY.md#queue-archive-replay)

The mutation results use 4e3f1b3 and cover 30/34 main cases and 16/16 numbering controls. The missed cases are M13, M20, M21, M33.
