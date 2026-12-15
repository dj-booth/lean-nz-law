# Defect report

**Structural checks of published text. Not legal advice. Not an official version of New Zealand legislation.**

Inputs are synthetic fixtures written for this repository. They are not an extract of the New Zealand statute book, and they are not findings about New Zealand law.

These lists are produced by the same position-and-status lookup the Lean
modules ask the kernel to check. An empty list is a pass for that check.

## Summary

| List | Count |
|---|---|
| Dangling references | 3 |
| References to repealed provisions | 2 |
| References to expired provisions | 0 |
| References to repealed instruments | 1 |
| Reference element type mismatches | 0 |
| References on any list above, each counted once | 6 |
| References the loaded corpus cannot check (not findings) | 1 |
| Duplicate provision labels | 1 |
| Duplicate ids | 0 |

Rows by the status of the citing site. A reference from inside a repealed or
expired provision or schedule is an artefact of that repeal more often than a
drafting slip.

| List | from live text | from repealed text | from expired text | from not-in-force text |
|---|---|---|---|---|
| Dangling references | 3 | 0 | 0 | 0 |
| References to repealed provisions | 2 | 0 | 0 | 0 |
| References to expired provisions | 0 | 0 | 0 | 0 |
| References to repealed instruments | 1 | 0 | 0 | 0 |
| Reference element type mismatches | 0 | 0 | 0 | 0 |

## References read, by kind

Finding counts depend on which references are host text, so they are
stated with these counts.

| Element | Host | All | What it is | Checked |
|---|---|---|---|---|
| `amending-provision` | 0 | 1 | history link | sits in history notes, never host text |
| `extref` | 5 | 5 | cross-reference | checked when the target id is in a loaded instrument; otherwise unverified |
| `intref` | 7 | 12 | cross-reference | checked against the citing instrument's host targets |

Host cross-references (`intref`, `extref`, `leg-title`): 12.

## Dangling references

The reference resolves to no provision, Part, schedule, heading or other structural element in host text. The reason says what the id is: absent (nothing loaded carries it), quoted or amending text, a non-target element such as a history note, or a target in another loaded instrument.

- `DLM-SYN-HOST` `body:6/1/a/ii` → `DLM-NOPE` (internal, absent)
- `DLM-SYN-HOST` `sch1:2` → `DLM-H-SCH1-9` (internal, absent)
- `DLM-SYN-HOST` `body:10` → `DLM-C-MISSING` in `DLM-SYN-OTHER` (external, absent-from-named-instrument)

## References to instruments outside the corpus (not checked)

The target instrument is not in this corpus, or the reference names no target document. These references are unverified. They are not dangling references.

- `DLM-SYN-HOST` `body:10` → `DLM-GHOST` in `DLM-NOT-IN-CORPUS` (external, target instrument not in loaded corpus)

## References to repealed provisions

- `DLM-SYN-HOST` `body:8` → `DLM-H-7` (internal, repealed-provision)
- `DLM-SYN-HOST` `body:10` → `DLM-C-4` in `DLM-SYN-OTHER` (external, repealed-provision)

## References to expired provisions

None.

## References to repealed instruments

- `DLM-SYN-HOST` `body:10` → `DLM-P-3` in `DLM-SYN-REPEALED` (external, repealed-instrument)

## Reference element type mismatches

An external reference element whose target is in its own instrument. It resolves; the markup uses the wrong element type. An internal reference whose target is in another instrument is listed under dangling references with that reason.

None.

## Duplicate provision labels

- `DLM-SYN-HOST` context `body` path `8`: `DLM-H-8`, `DLM-H-8-DUP`

## Amendment chains

TODO: match each history note's amending legislation to a corpus instrument by '(YYYY No N)' when present, otherwise by title; check the amending provision exists; check the note date is on or after that instrument's assent and that a commencement date exists; check a repealed provision has a history note recording the repeal, and the converse; check version dates are monotonic.

## Te reo parity

TODO: for instruments that carry mi-NZ spans, compare structure only (provision counts, order, and headings present in both languages). Māori and English texts may differ in meaning. Nearly all New Zealand legislation is English-only, so this check covers a small set.
