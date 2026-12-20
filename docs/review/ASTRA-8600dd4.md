# Astra at 8600dd4: references inside `insertwords` are host text

Structural checks of published text, not legal advice.

**Read:** `origin/codex/astra-tooling` at `8600dd4cdfd788a252f3afd573c1480e14389afe`
(tree `6e087dbaa9e29ea233683982a1d961bebb0f5b02`), fetched 2026-12-14 about
21:40 PT. Read-only, with `git show` and `git diff`. Nothing in Astra's tree
was run, edited or committed. The previous review was of `9a9b678`
(`docs/review/ASTRA-9a9b678.md`).

This note confirms one finding, as AUDIT-4 asks: **Astra's tooling at
9a9b678 wrongly left out every reference inside `<insertwords>`. Claude's
treatment, host text unless an amending or quoted block encloses it, is
correct.** The per-Act table and the parity and duplicate hand checks of
the earlier review are not repeated.

## The code

At `9a9b678`, `tools/verify/links.py` listed `insertwords` with the blocks
whose contents are another instrument's words:

```python
EMBED = {"quote", "quote.in", "amend", "amend.in", "schedule.amendments", "skeletons",
         "skeleton.act", "skeleton.reg", "insertwords", "struckoutwords"}
```

So a reference inside inserted words counted as embedded, not host. Astra's
`6e30a4c` ("Restore consolidated insertions to Astra host counts") removed
`insertwords` from that set, with the comment "Consolidated insertwords
inherit context, including any enclosing amendment". That is Claude's rule:
`parse_xml` treats `insertwords` as inline text (`INLINE_TAGS`) and never
as a non-host block (`NON_HOST_TAGS`). `struckoutwords` stays in Astra's
set. It does not change the pilot comparison here.

## Why `insertwords` is host text

In a consolidation, `<insertwords>` marks words a past amendment inserted
into the principal Act. Once inserted, they are part of its live text: a
reference in them is the principal Act's own reference. Only when an
`amend`, `amend.in`, `quote`, `quote.in` or amendment-schedule block
encloses the `insertwords` are the words an amending instrument's, and
those blocks already make them non-host.

The 25 pilot Acts (plain count of the XML): **9,204 `insertwords`
elements, and 9,191 of them are outside every amending or quoted block.**
The other 13 are inside one. (AUDIT-4, as Astra's brief 4 quotes it, gives
"9,204 of 9,217". The file count is 9,204 in all, so the outside count is
9,191 of 9,204. The share is the same: 99.86%.)

Two examples, from the Crimes Act 1961 (raw XML, whitespace collapsed):

```xml
<!-- s 1(3), live: the heading of Part 7, inserted by an amendment -->
<insertwords>Crimes against morality and decency, sexual crimes, and crimes against public
welfare (<citation jurisdiction="nz"><intref href="DLM329038" id="LMS170504">sections 124 to
150</intref></citation>)</insertwords>

<!-- s 2(1), the live definition of "aerodrome" -->
<def-term id="DLM327396">aerodrome</def-term> has the same meaning as in the <insertwords>
<citation jurisdiction="nz"><leg-title href="LMS49344" id="LMS1431846">Civil Aviation Act
2023</leg-title></citation></insertwords>
```

Both references are the Crimes Act's own. The first resolves to Part 7's
sections, live. The second cites the Act the definition now points at.

## The effect on the pilot

Claude's host references inside `insertwords`, from Claude's normalized
pilot (each XML reference joined to Claude's reference at the same document
position, kind and href checked):

| | Host refs inside `insertwords` | of which at a live citing site |
|---|---:|---:|
| `intref` | 1,679 | 1,679 |
| `extref` | 553 | 543 |
| `leg-title` | 392 | 391 |

Claude's finding rows that cite from inside `insertwords`: 7 repealed
provision, 2 type mismatch, 402 unverified `extref` and 221 unverified Act
citations.

Astra's brief 4 (D1) predicted that the fix would close the pilot
differences between the tools by exactly these amounts: "intref, extref and
leg-title differences fall by 1,679 / 553 / 392; repealed by 7; unverified
by 402". The counts here match all five. The 402 are `extref` rows; Astra
does not resolve Act citations, so the 221 do not enter its comparison.

At 9a9b678 Astra's own count had 254 repealed rows against Claude's 276.
The difference of 22 is these 7, plus the 15 rows that cite from inside a
repealed schedule. Astra's convention leaves those 15 out, Claude's
`site_status` marks them, and the difference is one of definition (see the
live-site counts in `docs/PILOT-claude.md`).

At 8600dd4, Astra's review of Claude (`docs/astra/REVIEW-CLAUDE-fcf050a.md`,
"Per-Act counts") reports Astra's pilot host counts with the fix: intref
29,645, extref 6,640 and leg-title 2,914. Claude's are 29,645, 6,642 and
2,914. The 2 extrefs Astra lacks are in front matter, which Astra leaves
out by definition. Astra's repealed (276) and unverified (5,190) counts there
equal Claude's.

## Regression test on Claude's side

`tests/test_parse.py::test_insertwords_in_live_text_is_host_text`: a
reference inside `<insertwords>` in a provision body is host, checked and a
Lean claim (and an extref there is listed as unverified, not dropped). A
reference inside `<amend>…<insertwords>` is not host and is on no list.

Script for the counts: `docs/review/insertwords_pilot.py <pilot xml dir>
<normalized dir> <report.json> <out.json>`. Machine-readable summary:
`results/review/astra-8600dd4.json`.
