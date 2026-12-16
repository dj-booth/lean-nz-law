# References to repealed, expired and revoked targets: corpus-rep-ev

**Structural checks of published text. Not legal advice. Not an official version of New Zealand legislation.**

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.

Each row's class comes from the first rule that fires (`tools/nzlaw/inactive.py`). The class is mechanical: the rules read words and headings. Whether a citation is really stale is a reading question; see docs/INACTIVE-REFS.md for the hand-checked sample.

| Class | Meaning | Rows |
|---|---|---:|
| (a) | stale operative text | 2,874 |
| (b) | deliberate transitional, savings or commencement provision | 9,165 |
| (c) | words acknowledge the repeal or cite the earlier text | 1,928 |
| (d) | citing site itself repealed, expired or not in force | 388 |
| (e) | unclear | 73 |
| | total | 14,428 |

| Rule | Class | Rows | What fires it |
|---|---|---:|---|
| `site-inactive` | (d) | 388 | the citing site is repealed, expired or not in force |
| `amending-words` | (b) | 5,445 | the citing sentence is an amendment instruction, or sits under an amending heading |
| `acknowledged` | (c) | 1,161 | words in the same sentence name the repeal, expiry or revocation, or the earlier text |
| `repeal-heading` | (c) | 767 | the citing provision's heading is about a repeal, expiry or revocation |
| `commencement` | (b) | 219 | the citing provision is headed as a commencement provision, or the citing sentence brings a list of provisions into force |
| `enacting-words` | (b) | 674 | the citing words are the enacting words of secondary legislation (the power it was made under) |
| `recital` | (b) | 138 | the citing sentence is a recital ("Whereas ...") |
| `transitional-heading` | (b) | 1,983 | a heading above the site is transitional, savings, terminating, background or a historical table |
| `transition-words` | (b) | 101 | the citing sentence turns on this instrument's commencement or a moment before it |
| `savings-words` | (b) | 29 | the citing sentence says something continues to apply or remains in force |
| `alternative-act` | (b) | 239 | the citing sentence or its list also names the target instrument's title with another year |
| `successor-act` | (b) | 97 | the citing instrument has the target instrument's title with a later year |
| `repealed-here` | (b) | 240 | the citing instrument itself repealed, revoked or ended the target |
| `label-live` | (e) | 73 | a live provision of the same container holds the cited label |
| `no-cue` | (a) | 2,874 | live text with none of the above |

## By list and scope

| | (a) | (b) | (c) | (d) | (e) | total |
|---|---:|---:|---:|---:|---:|---:|
| expired provision / external | 10 | 19 | 6 | 0 | 0 | 35 |
| expired provision / internal | 12 | 33 | 25 | 3 | 1 | 74 |
| inactive instrument (manifest) / act-citation | 765 | 1,396 | 845 | 1 | 0 | 3,007 |
| inactive instrument (manifest) / external | 664 | 1,674 | 392 | 0 | 0 | 2,730 |
| repealed provision / act-citation | 0 | 4 | 0 | 0 | 0 | 4 |
| repealed provision / external | 765 | 5,379 | 326 | 3 | 15 | 6,488 |
| repealed provision / internal | 658 | 660 | 334 | 381 | 57 | 2,090 |

## By target status

| | (a) | (b) | (c) | (d) | (e) | total |
|---|---:|---:|---:|---:|---:|---:|
| expired | 22 | 52 | 31 | 3 | 1 | 109 |
| repealed | 2,695 | 8,683 | 1,462 | 385 | 72 | 13,297 |
| revoked | 157 | 430 | 435 | 0 | 0 | 1,022 |

## External references whose target id is nowhere in the corpus

How the instrument was named (history link, or the title in the citation matched against the manifest), and the named works' manifest status:

| Named by | References |
|---|---:|
| no title | 5,438 |
| leg-title text | 2,997 |
| citation words | 2,710 |
| no title (other) | 870 |
| citation words: no manifest work | 587 |
| leg-title text: no manifest work | 324 |
| no title (anaphor) | 293 |
| history-link | 105 |
| citation words: no year | 81 |
| leg-title text: several manifest works | 5 |

| Manifest status of the named work | References |
|---|---:|
| repealed | 4,715 |
| revoked | 1,022 |
| in_force | 61 |
| not_yet_in_force | 14 |

## Per-reference results in counts.json

| Element: result | References |
|---|---:|
| extref: expired target | 35 |
| extref: repealed target | 6,488 |
| intref: expired target | 74 |
| intref: repealed target | 2,090 |
| leg-title: repealed target | 4 |

Structural checks of published text, not legal advice.
