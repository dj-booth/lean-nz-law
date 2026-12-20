# Second reading of the B7 findings samples

**Structural checks of published text. Not legal advice. Not an official version.**

**99 of 100 verdicts agree.** The one difference concerns why a link
points to repealed text. Both readers found the same three false positives
in the original draw and none in the second. In one additional row the
verdict stands but the written explanation needs correcting.

| Draw | Seed | Claude true / deliberate / false positive | Astra true / deliberate / false positive | Exact agreement |
|---|---:|---:|---:|---:|
| Before fixes | 20261218 | 20 / 27 / 3 | 19 / 28 / 3 | 49/50 |
| After fixes | 20261219 | 21 / 29 / 0 | 21 / 29 / 0 | 50/50 |
| Total | | 41 / 56 / 3 | 40 / 57 / 3 | 99/100 |

The structural finding versus false-positive decision agrees **100/100**.
The two draws are stratified and cover different report versions. These
rates measure agreement on those draws. They cannot estimate corpus-wide
precision. The review was independent of Claude's parser and normalized
data. The first reader's decisions were visible during the review.

## Different verdict — sample 1, row 9

Land Transport Act 1998, s 175A(1), `act_public_1998_110_en_2026-11-18.xml`,
zero-based ref 4171. Claude classified this as **true** because a live
section cites a repealed one. I classify it as **deliberate**. The history
of s 175A (LMS649523) dates its insertion to 23 February 2022. The text
requires the review to start by 30 June 2024. Section 175 supplied the
targets then and its recorded repeal followed on 1 January 2026. A live
source flag alone misses that explicit deadline. I would retain the
repealed-target finding. The difference is an interpretation of the dated
instruction, with no implication about legal effect.

These are verbatim fragments of the reference and the target's history.

```xml
<text>The Minister must, not later than 30 June 2024, initiate a review of the targets for reducing carbon dioxide emissions set out in <citation jurisdiction="nz"><intref href="LMS649420" id="LMS649619">section 175</intref>
```

```xml
<prov deletion-status="repealed" id="LMS649420" toc="yes"><label denominator="yes">175</label><heading>Targets for reducing carbon dioxide emissions</heading><prov.body/><notes><history><history-note id="LMS1567686"><amended-provision>Section 175</amended-provision>: <amending-operation>repealed</amending-operation>, on <amendment-date>1 January 2026</amendment-date>
```

## Same verdict, different evidence — sample 2, row 35

Whakatōhea Claims Settlement Act 2024, s 9 (LMS379259),
`act_public_2024_15_en_2024-06-04B.xml`. Both readers classify the label
sequence difference as **true**. Claude's explanation says the English
run jumps from (4) to (6). Under the English heading the XML has (5)
and its paragraphs (a) and (b), with a Māori language attribute on the
subsection. Its opening is

```xml
<subprov xml:lang="mi-NZ"><label denominator="yes">5</label><para><text>The Crown further acknowledges that Whakatōhea
```

The actual numbering difference in (7) survives. The Māori run has
(a)–(d). The English run nests (i)–(iii) under (a), followed by (b).
The first difference in the pinned sample JSON also compares (i) with
(b). No translation judgment is involved.

## Coverage and reading criteria

| Type | Rows | Agreements | XML checked |
|---|---:|---:|---|
| Dangling | 12 | 12 | Absent ID, wrong instrument, non-target element or embedded copy |
| Repealed target | 10 | 9 | Status from ancestry, date of repeal and wording of the referring clause |
| Expired target | 6 | 6 | Expiry or spent status and temporal wording |
| Duplicate label | 8 | 8 | Numbering container, labelled path, member IDs, status and repeated runs |
| Shared ID | 6 | 6 | Both owners, element types, status and amendment ancestry |
| Amendment chain | 12 | 12 | Holder, note subjects, recorded dates, assent, commencement and version |
| Amendment link | 8 | 8 | History-note wording, work title, annual identifier and actual owner |
| Te reo parity | 8 | 8 | Headings, paragraphs, spacer, label order and language attributes |
| Defined term | 10 | 10 | Term text, ID presence, definition element and effective deletion status |
| Type mismatch | 10 | 10 | Reference element versus actual instrument and target type |
| Subdivision | 10 | 10 | Label sequence below linked provision, deletion and replacement |

I counted the structure as deliberate when text or placement explained it,
including direct amendment instructions, bounded historical uses and repeated
parallel text. For the two pre-assent rows the linked provisions are in
Part 1 and the amending Act's s 2 expressly gives 1 April 2019. For the
three deleted provisions lacking notes I inspected all 7, 7 and 9 history
notes respectively, including references to ranges. The reader records
the evidence for review. These rules are specific to these draws.

The three pre-fix false positives are confirmed individually.

* **1/25** — The repealed paragraph 329(1)(m) has no ID. The note on its
  enclosing provision, LMS1595078, explicitly names the paragraph and
  cites the editorial power in s 87(o) to show the effect of a repeal or
  amendment. This is evidence of a recorded change, without resolving
  who repealed it or when.
* **1/29** — DLM6264053 links s 109A of the same Act and separately
  names the Order numbered SR 2012/345. There is no amending-leg element
  assigning that number to the link.
* **1/31** — DLM7214918 gives a regulations title and (2017 No 29).
  The manifest matches revoked secondary 2017/29. Its XML is unavailable.
  The loaded public Act of that number has a different title.

## Reproduce offline

The [reader](../../tools/verify/second_reader.py) verifies the archive at
`d8a75be182f29f566290007837a5f535651dd863`. It joins both saved draws
by key to their verdicts, scored data and published tables, checks quotas
and uniqueness, then scans every ID in all 8,890 hash-checked XML files.
It reopens the sampled files and target owners. All 66 reference rows
are located by document order with tag, href and text checks. Excluded
history and amendment ancestry is distinguished from non-operative text.
The [100-row record](../../results/astra/second-reader-sample.json) includes
source locators, evidence and both verdicts. The original draws are fixed
inputs. No seed is rerolled.

```sh
python3 -B tools/verify/second_reader.py "$C" --expect results/astra/second-reader-sample.json
```

C contains manifest.jsonl and xml. Omit `--expect` to print a fresh report.
Use `--archives` for an offline directory of full verified trees.
