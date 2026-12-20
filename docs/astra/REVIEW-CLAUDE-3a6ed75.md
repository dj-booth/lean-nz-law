# Claude 3a6ed75 · Closing replay

Structural checks only, never legal advice.

Verified commit `3a6ed75627b22b0094548a65cca2440c173dc90f` and archive tree `8abdccb34921e5b1decc94335e77408e095729f0`. All 75 archived tests passed. I verified the tools hashes before reusing the indexed pilot output at 15e0550 for 42db77e and 3a6ed75. The pilot Lean digest matches 35e8ac5 despite the changed numbering scopes.

- The 8,890-file index contains 43,324 unanimous history pairs. [Astra's independent comparison](../../results/astra/amend.json) agrees on every pair.
- The 25-Act pilot has 72 repeated labels, with 61 reused after repeal, 11 all repealed and none live. [The whole-corpus comparison](REVIEW-CLAUDE-15e0550.md) uses the wider population admitted with the vocabulary gate off.
- The 30,371 amendment links divide into 882 resolved, 29,108 in unloaded works, 372 absent with a named work, one absent without a name, seven faults and one undetermined. The [title evidence](REVIEW-CLAUDE-35e8ac5.md) remains separate from annual identifiers.
- All 50 mutation probes detect the expected change or preserve the control, accounting for 72 of 72 injections. M13 adds one amendment fault. [Removing numbering scope](REVIEW-CLAUDE-42db77e.md) breaks six of the 16 numbering tests.

[Indexed pilot and all mutation observations](../../results/astra/review-claude-3a6ed75.json) · [Archive replay](SUMMARY.md#audit-6)
