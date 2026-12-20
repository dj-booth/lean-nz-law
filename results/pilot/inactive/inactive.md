# References to repealed, expired and revoked targets: pilot-rep-ev

**Structural checks of published text. Not legal advice. Not an official version of New Zealand legislation.**

New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.

Each row's class comes from the first rule that fires (`tools/nzlaw/inactive.py`). The class is mechanical: the rules read words and headings. Whether a citation is really stale is a reading question; see docs/INACTIVE-REFS.md for the hand-checked sample.

| Class | Meaning | Rows |
|---|---|---:|
| (a) | stale operative text | 149 |
| (b) | deliberate transitional, savings or commencement provision | 378 |
| (c) | words acknowledge the repeal or cite the earlier text | 179 |
| (d) | citing site itself repealed, expired or not in force | 16 |
| (e) | unclear | 29 |
| | total | 751 |

| Rule | Class | Rows | What fires it |
|---|---|---:|---|
| `site-inactive` | (d) | 16 | the citing site is repealed, expired or not in force |
| `amending-words` | (b) | 45 | the citing sentence is an amendment instruction, or sits under an amending heading |
| `acknowledged` | (c) | 134 | words in the same sentence name the repeal, expiry or revocation, or the earlier text |
| `repeal-heading` | (c) | 45 | the citing provision's heading is about a repeal, expiry or revocation |
| `commencement` | (b) | 22 | the citing provision is headed as a commencement provision, or the citing sentence brings a list of provisions into force |
| `enacting-words` | (b) | 0 | the citing words are the enacting words of secondary legislation (the power it was made under) |
| `recital` | (b) | 0 | the citing sentence is a recital ("Whereas ...") |
| `transitional-heading` | (b) | 248 | a heading above the site is transitional, savings, terminating, background or a historical table |
| `transition-words` | (b) | 3 | the citing sentence turns on this instrument's commencement or a moment before it |
| `savings-words` | (b) | 8 | the citing sentence says something continues to apply or remains in force |
| `alternative-act` | (b) | 29 | the citing sentence or its list also names the target instrument's title with another year |
| `successor-act` | (b) | 17 | the citing instrument has the target instrument's title with a later year |
| `repealed-here` | (b) | 6 | the citing instrument itself repealed, revoked or ended the target |
| `label-live` | (e) | 29 | a live provision of the same container holds the cited label |
| `no-cue` | (a) | 149 | live text with none of the above |

## By list and scope

| | (a) | (b) | (c) | (d) | (e) | total |
|---|---:|---:|---:|---:|---:|---:|
| expired provision / internal | 1 | 2 | 2 | 1 | 1 | 7 |
| inactive instrument (manifest) / act-citation | 44 | 127 | 80 | 0 | 0 | 251 |
| inactive instrument (manifest) / external | 29 | 160 | 28 | 0 | 0 | 217 |
| repealed provision / external | 2 | 1 | 0 | 0 | 1 | 4 |
| repealed provision / internal | 73 | 88 | 69 | 15 | 27 | 272 |

## By target status

| | (a) | (b) | (c) | (d) | (e) | total |
|---|---:|---:|---:|---:|---:|---:|
| expired | 1 | 2 | 2 | 1 | 1 | 7 |
| repealed | 147 | 344 | 164 | 15 | 28 | 698 |
| revoked | 1 | 32 | 13 | 0 | 0 | 46 |

## External references whose target id is nowhere in the corpus

How the instrument was named (history link, or the title in the citation matched against the manifest), and the named works' manifest status:

| Named by | References |
|---|---:|
| no title | 456 |
| leg-title text | 248 |
| citation words | 213 |
| citation words: no manifest work | 29 |
| no title (anaphor) | 17 |
| leg-title text: no manifest work | 16 |
| no title (other) | 13 |
| history-link | 7 |
| citation words: no year | 4 |

| Manifest status of the named work | References |
|---|---:|
| repealed | 422 |
| revoked | 46 |

## Per-reference results in counts.json

| Element: result | References |
|---|---:|
| extref: repealed target | 4 |
| intref: expired target | 7 |
| intref: repealed target | 272 |

Structural checks of published text, not legal advice.
