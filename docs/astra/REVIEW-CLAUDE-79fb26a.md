# Claude 79fb26a · Lower-level duplicate controls

Structural checks only, never legal advice.

Verified commit `79fb26acd2c19f167481a48dbd0c8081f7b1b65d` and extracted tree `58ace3c6918706643f55725667f836efb0223c31`. All 71 archived Python tests passed.

The new test for true lower-level collisions passed. I repeated the 412-group source comparison and found the same memberships as at 4e3f1b3. All six confirmed cases remain live, including the two repeated paragraph labels and the repeated subsection (5). Seven of twelve hand-classified tool errors remain live.

The tools tree matches 6ad420b. The pilot has 61 reused-after-repeal groups, eleven all-repealed groups and zero live groups. The [independent ITA split run](../../results/astra/memory-79fb26a.json), [dual refusal check](../../results/astra/failclosed-79fb26a.json) and [amendment join](../../results/astra/timeline.json) use this same tree.

[Review data](../../results/astra/review-claude-79fb26a.json) · [Reproduction and archive method](SUMMARY.md#queue-archive-replay)

The mutation results use 6ad420b and cover 33/34 main cases and 16/16 numbering controls. Only M13 was missed.
