# Defect report

**Structural checks of published text. Not legal advice. Not an official version of New Zealand legislation.**

Inputs are synthetic fixtures written for this repository. They are not an extract of the New Zealand statute book, and they are not findings about New Zealand law.

These lists are produced by the same position-and-status lookup the Lean
modules ask the kernel to check. An empty list is a pass for that check over
what it read: the coverage warnings below say what it could not read.

## How to read this report

- Each row is a structural fact about the published XML: an id that resolves to nothing, a label used twice, a history note dated after the version it is in. It is a structural check of published text, not a statement about the law, and this is not an official version.
- Read the coverage warnings first. They say what the checks could not see: files the parser refused, instruments with no host cross-reference, and link markup no check reads. An empty list means the check found nothing in what it read.
- Only host text is checked: the instrument's own operative words. Quoted and amending text, history and explanatory notes, and the rest are counted apart as non-host, with the block that makes each so, and are not checked as references.
- Every count has a denominator. The Summary gives each count over all host sites and over live sites only, with what it is out of. "References read, by kind" gives what was parsed, what was excluded and why, and what each checked reference came to. The per-instrument figures are in counts.json beside this report.
- Every row ends with its evidence label: proved (a theorem of the instrument's generated Lean module states it, and the kernel checks it when that module is built), mechanical (deterministic code, not a Lean claim) or reading-based (docs/EVIDENCE-LABELS.md).
- Many rows are deliberate drafting or publishing patterns, not slips: amending instructions that cite text they insert or remove, a label reused after a repeal, parallel Māori and English texts, a PCO editorial change recorded after the version's as-at date. docs/FINDINGS-SAMPLE.md reads two samples of 50 corpus rows in the XML and says which patterns are deliberate.
- A reference from repealed or expired text is more often an artefact of that repeal than a slip; the Summary counts it apart. References the loaded corpus cannot check are unverified, not findings.

## Coverage warnings

What the checks could not see. A list can be empty because its check found nothing, or because it had nothing to read; these warnings count the second kind. Mechanical counts, not Lean claims and not findings.

- Ingest refusals: not counted: no refusal list from the ingest was given or found beside the instruments. The parser refuses a whole file with markup outside its vocabulary, an href on an element it does not read as a reference, link metadata it cannot classify, or an unseen deletion-status value; such a file is not in this report.
- Reference element kinds this report has no description for: none.
- deletion-status values, over 58 provision records and id-bearing elements (a provision with an id is both): not-in-force 2, repealed 4. Values outside the parser's table (expired, not-in-force, repealed, revoked, spent): 0.
- Host references the checks read (`intref` 7, `extref` 5, `leg-title` 0, `term` 0): each has exactly one result.
- Host reference elements no check reads: none.
- Instruments with no reference of any kind in host text: 2 of 3. Instruments with no host cross-reference (`intref`, `extref`, `leg-title`), so the reference checks read nothing in them: 2 of 3.

Instruments with no host cross-reference, by what their references are:

| Class | Instruments |
|---|---|
| Arbortext links in host text, which no check reads | 0 |
| other host references only (defined-term, page or amending-provision links) | 0 |
| references in non-host text only | 0 |
| no reference parsed, host or not | 2 |

The same instruments by their number of host provisions:

| Host provisions | 0 | 1-3 | 4-10 | 11-50 | over 50 |
|---|---|---|---|---|---|
| Instruments | 0 | 2 | 0 | 0 | 0 |

- `DLM-SYN-OTHER` Synthetic Other Act 2010 (no-reference-parsed): host provisions 2; host references none; references parsed 0 — mechanical
- `DLM-SYN-REPEALED` Synthetic Principal Act 1999 (no-reference-parsed): host provisions 1; host references none; references parsed 0 — mechanical

## Summary

Each count is given over all host sites, and over live sites only: without the references
that cite from inside a repealed or expired provision or schedule. The fourth column gives
what each count is out of, the same two ways. Per-instrument denominators (references by
element, kind of site, non-host block and result; provisions by status; rows on each list)
are in counts.json beside this report. The last column gives each list's rows by evidence
label: proved (each row names the theorem of its instrument's generated Lean check module that
states it; the kernel checks the theorem when that module is built), mechanical (deterministic
code, not a Lean claim) or reading-based (docs/EVIDENCE-LABELS.md). A list with no rows shows
what its rows would be. Every row below ends with its label.

| List | All host sites | Live sites only | Out of (all host sites / live sites only) | Evidence |
|---|---|---|---|---|
| Dangling references | 3 | 3 | 12 / 12 host cross-references checked (intref, extref, leg-title) | proved 3 |
| References to repealed provisions | 2 | 2 | 8 / 8 host cross-references that resolve to a target in a loaded instrument | proved 2 |
| References to expired provisions | 0 | 0 | 8 / 8 host cross-references that resolve to a target in a loaded instrument | proved |
| References to repealed instruments | 1 | 1 | 3 / 3 host external references and Act citations that resolve in a loaded instrument | proved 1 |
| Reference element type mismatches | 0 | 0 | 3 / 3 host external references and Act citations that resolve in a loaded instrument | mechanical |
| References on any list above, each counted once | 6 | 6 | 12 / 12 host cross-references checked (intref, extref, leg-title) |  |
| References the loaded corpus cannot check (not findings) | 1 | 1 | 5 / 5 host external references and Act citations (extref, leg-title) | mechanical 1 |
| &nbsp;&nbsp;of which: target id in an unloaded corpus instrument | 0 | 0 |  |  |
| &nbsp;&nbsp;of which: target id nowhere in the corpus | 1 | 1 |  |  |
| &nbsp;&nbsp;of which: web address, not a legislation id | 0 | 0 |  |  |
| &nbsp;&nbsp;of which: target id is a host target of several instruments | 0 | 0 |  |  |
| &nbsp;&nbsp;of which: nowhere, and no structure names the instrument (unresolved) | 0 | 0 |  |  |
| Defined-term links that miss or reach a repealed or expired definition | 0 | 0 | 0 / 0 host defined-term links (term) | mechanical |
| Designations below section level that are absent, repealed or expired (from link text) | 0 | 0 | 0 / 0 designations below section level read from link text and looked up | mechanical |
| Amendment links that contradict their history note | 0 | 0 | 1 / 1 history-note amendment links checked | mechanical |
| Amendment-chain findings on history notes (descriptive) | 2 | — | 1 / — history notes on host provisions read; and 2 deleted host provisions checked for a note recording the deletion | mechanical 2 |
| &nbsp;&nbsp;of which: deleted-unrecorded | 2 | — |  |  |
| Duplicate provision labels | 1 | — | 23 / — host provisions read (prov, and subprov and label-para with a label) | mechanical 1 |
| &nbsp;&nbsp;of which: live | 1 | — |  |  |
| &nbsp;&nbsp;of which: reused-after-repeal | 0 | — |  |  |
| &nbsp;&nbsp;of which: all-repealed | 0 | — |  |  |
| &nbsp;&nbsp;of which: parallel-text | 0 | — |  |  |
| &nbsp;&nbsp;of which: alternatives | 0 | — |  |  |
| &nbsp;&nbsp;of which: note-mark | 0 | — |  |  |
| &nbsp;&nbsp;of which: unlabelled | 0 | — |  |  |
| Duplicate ids | 0 | — | 33 / — elements with an id read | mechanical |

Rows by reference kind: internal (`intref`), external (`extref`), act-citation (`leg-title`).
Each cell: all host sites / live sites only.

| List | external | internal |
|---|---|---|
| Dangling references | 1 / 1 | 2 / 2 |
| References to repealed provisions | 1 / 1 | 1 / 1 |
| References to expired provisions | 0 / 0 | 0 / 0 |
| References to repealed instruments | 1 / 1 | 0 / 0 |
| Reference element type mismatches | 0 / 0 | 0 / 0 |
| References the loaded corpus cannot check (not findings) | 1 / 1 | 0 / 0 |
| Designations below section level that are absent, repealed or expired (from link text) | 0 / 0 | 0 / 0 |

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
| References the loaded corpus cannot check (not findings) | 1 | 0 | 0 | 0 |
| Designations below section level that are absent, repealed or expired (from link text) | 0 | 0 | 0 | 0 |

## References read, by kind

Finding counts depend on which references are host text, so they are
stated with these counts. *Non-operative* references are not host text only
because they sit in non-operative matter (a convention's end matter, a
signature block, a provision marked `skeleton="yes"`, struck-out words).

| Element | Host | Host, live sites only | Non-operative | All | What it is | Checked |
|---|---|---|---|---|---|---|
| `amending-provision` | 0 | 0 | 0 | 1 | history link | checked in history notes against the instrument the note names (identifier, cited root, or one amending-leg title, counted apart; report only); elsewhere, host text included, counted but not checked |
| `extref` | 5 | 5 | 0 | 5 | cross-reference | checked when the target id is in a loaded instrument; otherwise unverified |
| `intref` | 7 | 7 | 0 | 12 | cross-reference | checked against the citing instrument's host targets |

Host cross-references (`intref`, `extref`, `leg-title`): 12 (12 from live sites). Non-operative: 0.

Denominators from counts.json, over the 3 loaded instruments: references parsed by element, how many are host text, how many are excluded as non-host, and how many got a result. A host `intref`, `extref`, `leg-title` or `term` gets exactly one result; every `amending-provision` link gets one, host or not; the other elements get none (no check reads them).

| Element | Parsed | Host | Excluded (non-host) | Results |
|---|---|---|---|---|
| `amending-provision` | 1 | 0 | 1 | 1 |
| `extref` | 5 | 5 | 0 | 5 |
| `intref` | 12 | 7 | 5 | 7 |

Host references by the kind of site that holds them (counts.json `site_kinds`):

| Site | `extref` | `intref` |
|---|---|---|
| labelled | 5 | 7 |

References excluded as non-host, by the block that excludes them (counts.json `blocks`):

| Block | `amending-provision` | `intref` |
|---|---|---|
| amend | 0 | 1 |
| example | 0 | 1 |
| history | 1 | 1 |
| quote | 0 | 1 |
| schedule-amendments | 0 | 1 |

What each checked reference came to (counts.json `results`):

- `amending-provision`: nowhere; the note names an instrument that is not in the corpus 1
- `extref`: live target 2; dangling 1; repealed target 1; unverified 1
- `intref`: live target 3; dangling 2; not-in-force target 1; repealed target 1

## Provisions read, by kind

| Element | Host | Non-operative | Other non-host | All |
|---|---|---|---|---|
| `label-para` | 5 | 0 | 0 | 5 |
| `prov` | 16 | 0 | 2 | 18 |
| `subprov` | 2 | 0 | 0 | 2 |
| all | 23 | 0 | 2 | 25 |

## Non-operative matter

Non-operative matter: a convention's end matter (conv.end), a signature block, a provision marked skeleton="yes", and words an amendment struck out. It is not host text, so the lists above leave it out. These are its own counts, and the counts the same checks give when they read it alone, as if it were host text. A host reference may still land on a target inside it (the Takeovers Code in SR 2000/210 cites its own schedules, which sit in its conv.end).

Instruments with non-operative matter: 0.

| Block | Provisions | References |
|---|---|---|
| `convention-end` | 0 | 0 |
| `signature-block` | 0 | 0 |
| `skeletonised` | 0 | 0 |
| `struck-out` | 0 | 0 |
| all | 0 | 0 |

Read alone, as if it were host text:

- `dangling_refs`: 0
- `repealed_provision_refs`: 0
- `expired_provision_refs`: 0
- `repealed_instrument_refs`: 0
- `type_mismatch_refs`: 0
- `external_unverified_refs`: 0
- `defined_term_faults`: 0
- `amendment_chain_findings`: 0
- `duplicate_labels`: 0
- history notes on its provisions: 0

## Dangling references

The reference resolves to no provision, Part, schedule, heading or other structural element in host text. The reason says what the id is: absent (nothing in the corpus carries it), quoted or amending text, a non-target element such as a history note, or a target in another instrument (a direction mismatch).

- `DLM-SYN-HOST` `body:6/1/a/ii` → `DLM-NOPE` (internal, absent) — proved (`dlmSynHost_int_dangling`)
- `DLM-SYN-HOST` `sch1:2` → `DLM-H-SCH1-9` (internal, absent) — proved (`dlmSynHost_int_dangling`)
- `DLM-SYN-HOST` `body:10` → `DLM-C-MISSING` in `DLM-SYN-OTHER` (external, absent-from-named-instrument) — proved (`dlmSynHost_ext_dangling`)

## Corpus

No corpus index was given: the 3 loaded instruments are the whole corpus, so "nowhere in the corpus" means "in no loaded instrument".

Shared ids decided for the loaded instruments (`shared_ids`): 0, of which 0 are host targets of several instruments (a clash: no instrument is picked, and the row names every holder). A clash is listed when a loaded instrument carries the id or a loaded reference cites it.

## External references into corpus instruments that are not loaded

The target id is in a corpus instrument this report did not load. The row names that instrument and what the element is there. Not checked, not dangling, and not a Lean claim.

None.

## External references whose target id is nowhere in the corpus

No corpus file carries the target id. Where a history note links the id with one instrument identifier, or a document attribute names one, the row names that instrument; the rest are unresolved. Most cite instruments outside the in-force corpus (repealed or revoked). Not checked, not dangling, and not a Lean claim.

- `DLM-SYN-HOST` `body:10` → `DLM-GHOST` in `DLM-NOT-IN-CORPUS` (external, target id nowhere in the corpus, named by document-attribute: DLM-NOT-IN-CORPUS) — mechanical

## External references to an id that several instruments hold as a host target

The same id is a host target of two or more instruments, so no instrument is picked. Not checked, not dangling, and not a Lean claim.

None.

## External references to web addresses

The link is a web address, not a legislation id. Not checked, not dangling, and not a Lean claim.

None.

## References to repealed provisions

- `DLM-SYN-HOST` `body:8` → `DLM-H-7` (internal, repealed-provision) — proved (`dlmSynHost_int_repealed`)
- `DLM-SYN-HOST` `body:10` → `DLM-C-4` in `DLM-SYN-OTHER` (external, repealed-provision) — proved (`dlmSynHost_ext_repealed`)

## References to expired provisions

None.

## References to repealed instruments

- `DLM-SYN-HOST` `body:10` → `DLM-P-3` in `DLM-SYN-REPEALED` (external, repealed-instrument) — proved (`dlmSynHost_ext_repealed_instr`)

## Reference element type mismatches

An external reference element whose target is in its own instrument, or an Act citation whose href is not an instrument's root id. It resolves; the markup uses the wrong element type. An internal reference whose target is in another instrument is listed under dangling references with that reason.

None.

## Defined-term links

A `term` link whose href is not a host definition (`def-term` or `def-para`) of its own instrument, or whose definition is repealed or expired. Report only: not a Lean claim.

None.

## References below section level

Subsections, paragraphs and subparagraphs have no ids, so a link names them only in its words: `section 14(2)(b)` links to section 14. The designation after the target's own label is read from the link text and looked up in the target provision's labels (`nzlaw.subdiv`). One row per designation: a list or range gives several, and only the two ends of a range are looked up. A finding is a designation the provision does not have (absent) or whose subdivision is repealed or expired. Mechanical: computed from link text and extracted structure, not a Lean claim, and a reading of the words could disagree.

References read (host `intref` and `extref` whose target is a live or not-yet-in-force section in a loaded instrument):

| Reference | read | no designation | label not in text | not read |
|---|---|---|---|---|
| internal | 0 | 3 | 0 | 0 |
| external | 0 | 2 | 0 | 0 |

Designations read: none.

Findings: 0 designations in 0 references.

None.

### Read with a missing or implicit subsection

Read with a level the words leave out, so listed apart and not counted as findings: `under (N)`, a designation such as `(a)` of a provision whose one `(a)` is in subsection (N), and `implicit (1)`, `(1)(a)` of a provision with no subsection (1) but an `(a)` straight under it.

None.

## Amendment links

History-note `amending-provision` links that contradict their note: the instrument the note's identifier names is loaded or in the corpus but carries no element with the link's id, or the id is a host target of another instrument. Report only: not a Lean claim.

None.

## Amendment-chain findings

History notes checked for dates (a commencement date, not before the amending instrument's assent or signature), deletions (a deleted provision has a note recording it, and the converse) and versions (one provision's amendment dates are monotone, and none is after the version's as-at date). Descriptive: a date before assent is usually a retrospective provision. Report only: not Lean claims.

- `DLM-SYN-HOST` `body:7` deleted-unrecorded (deletion status repealed, notes above 0) — mechanical
- `DLM-SYN-OTHER` `body:4` deleted-unrecorded (deletion status repealed, notes above 0) — mechanical

## Duplicate provision labels

- `DLM-SYN-HOST` context `body`, `en-NZ` path `8`: `DLM-H-8`, `DLM-H-8-DUP` — live — mechanical

## Amendment chains

Amendment links read: 1.

| Outcome | Links |
|---|---|
| resolved in a loaded instrument | 0 |
| in a corpus instrument that is not loaded | 0 |
| on a non-host or non-target copy only | 0 |
| host target of several instruments | 0 |
| nowhere; the note names an instrument that is not in the corpus | 1 |
| nowhere; the note's one amending-leg title names an instrument that is not in the corpus | 0 |
| nowhere; the note names no single instrument | 0 |
| undetermined: the note names another instrument; the copy is in markup the parser refuses | 0 |
| fault | 0 |

How each link's note named its instrument:

| Named by | Links |
|---|---|
| identifier | 1 |
| cited root | 0 |
| amending-leg title | 0 |
| nothing | 0 |

The same links by the series of the note's one identifier (a note with none: by how it named its instrument, or nothing):

| Series | resolved | format variant | mismatch | dangling | nowhere | other |
|---|---|---|---|---|---|---|
| Act | 0 | 0 | 0 | 0 | 1 | 0 |

History notes read: 1, of 1 in the instruments. 0 are outside every host provision and not read: the notes of Parts, subparts and schedules, of schedule paragraphs and forms, of the body element, of end-matter copies, of the front matter, and of non-host text. Chain checks, with what each could not check:

- commencement: dated 1; undated 0; dated events 1; notes with several dates 0
- assent: checked 0; before 0; checked against (assent 0, signature 0); before by date (assent 0, signature 0); found by (identifier 0, format variant 0, link holder 0); confirmed by (link 0, title 0); not checked (no corpus index) 1
- deletions: deleted provisions 2; marked on its body 0; recorded 0; recorded on it or above 0; recorded elsewhere 0; recorded by an editorial change 0; not checked inside a deleted part or schedule 0; unrecorded 2; unrecorded with no note above 2; unrecorded with a deletion note not read 0
- deletion_notes: notes 0; deleted in text 0; missing in a deleted provision 0; restored later 0; live 0; not in text 0; partial deletions words removed 0
- versions: sequences 0; rising 0; falling 0; constant 0; not monotone 0; after version date 0; after version date editorial 0; as at checked 1

Not checked: notes on a Part or schedule itself (the parser keeps the notes of provisions), so a deleted provision in a deleted Part or schedule with no note of its own is counted as not checked; deletion notes whose name is not a label path, list, range or Part with its sections (a definition, a heading, "This Act"); the date of an amending instrument outside the corpus, or with no corpus index that has dates. The chain checks never name an amending instrument by its title alone; the amendment links' title route is counted apart.

## Te reo parity

Not run for this report. tools/tereo_parity.py checks te reo parity over the corpus (results/corpus/tereo-parity.json); pass --parity with its output to include the loaded instruments. Labels are compared, never text: Māori and English texts may differ in meaning.
