# Claude 15e0550 · Where the live groups went

Structural checks only, never legal advice.

Verified commit `15e05506e3b0854e7b96d5b52f3191af289bb705` and archive tree `ee0d65b14a25bd274e0fd21d2b0d48a735b9ad42`. All 74 archived tests passed. The tools tree is identical through 3a6ed75. I compared c88297e with 3a6ed75 on the same 8,890 documents. With the newer vocabulary gate off for this comparison, both versions read 8,889 and refuse SR 2016/225.

At c88297e the 1,134 groups include **412 live**. Reapplying Astra's ordered classification to their actual XML members gives 148 note marks, 74 forms, 44 explanatory notes, 95 schedules, 44 body groups and seven others. The withdrawn rough count of 155 included quoted or bracketed numbers.

At 3a6ed75 the **1,091** groups comprise 185 live, 459 reused after repeal, 49 all repealed, 213 parallel, 148 note marks, 35 unlabelled and two alternatives.

## The net gap of 42

Subtracting the four newer categories from 412 gives 42. Group identities tell a more precise story. I joined on file and one-based XML element positions, including members with absent IDs, and checked for partial overlaps and unaccounted new groups.

| Destination of the old live groups | Old groups | New groups |
|---|---:|---:|
| Still live | 185 | 185 |
| Note marks with unchanged members | 144 | 144 |
| Note marks split between distinct lists | 2 | 4 |
| Unlabelled | 34 | 34 |
| Alternatives | 2 | 2 |
| No counterpart | 45 | 0 |
| Total | 412 | 369 |

The **45 without counterparts** span 18 works and include 20 form groups, 18 schedule groups, five body groups and two note marks. I rechecked the member scopes in the 3a6ed75 parser. In every case the old members are now in distinct unnumbered containers. The two split checkbox groups occur in 2008/310 and 2021/188. One previously all-repealed row in Act 2002/40, positions 58901 and 58913, now counts as unlabelled. Hence the net gap is 45 less two extra split rows and that one incoming row. All 459 reused groups and all 213 parallel groups keep their members.

[Row mapping](../../results/astra/review-claude-15e0550.json) · [Archive replay](SUMMARY.md#audit-6)

**Join limit.** The live rows in `dup_corpus` lack usable IDs for a complete join. The 45 no-counterpart findings depend on position. Rechecking their 93 member positions against the snapshot gives 85 label-para and seven subprov elements without an ID, plus one identified prov (DLM396861) paired with an anonymous subprov. An ID-only comparison cannot independently establish these group transitions.

Use `work` to find the snapshot file (the filename before `_en_`). For each number `p` in `positions`, take `list(root.iter())[p - 1]`, counting the root as 1 and including every element. Each `after` entry pairs the new kind with its member positions. An empty list means no member appeared in a new duplicate group. The archive replay checks the numbering scopes separately.

```sh
jq '.duplicates.mapping[] | select(.outcome=="no counterpart")' results/astra/review-claude-15e0550.json
```
