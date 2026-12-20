# Claude 42db77e · Numbering boundaries

Structural checks only, never legal advice.

Verified commit `42db77eedd94e1978fd8866b1416b24e5a87de01` and archive tree `f08cbf94abe9a725c595ceacc709273943674554`. All 75 archived tests passed, including the M35–M50 subtests.

I copied only the verified archive's tools and tests into a temporary directory. There I substituted the visible label path for the parser's recorded numbering scope, retaining labels and the repeated-run logic. I ran Claude's numbering test and Astra's independent CLI probes against that copy.

| Probe | Lost boundary | Control still passes |
|---|---|---|
| M35 | Level-six heading | M36 |
| M37 | Heading without an ID | M38 |
| M39 | Preamble | M40 |
| M41 | Preamble block | M42 |
| M43 | Sibling definition list | M44 |
| M45 | New lead-in | M46 |

Both suites failed exactly these six cases. All ten remaining cases passed, including M47–M50 for equal and unequal runs within a parent and across Parts. The check fails if the two failure lists differ or either loses a boundary case.

[Results](../../results/astra/review-claude-42db77e.json) · [Archive replay](SUMMARY.md#audit-6)
