# PCO's published markup spec, and fallback (c) (queue 07 item 4)

These are structural checks of published markup, not legal advice.

## Fallback (c) is not triggered

The approved plan for parser coverage had three parts:

- (a) Claude keeps widening its vocabulary;
- (b) Astra's independent reader becomes the second parser, and both write
  one canonical extract that is compared;
- (c) only if the vocabulary stalls below 8,800 files, fall back to the
  Parliamentary Counsel Office's (PCO's) published markup spec.

Part (a) reached 8,889 of 8,890 files in queue 06, and 8,890 of 8,890 since
queue 07 item 0. Part (b) is `docs/EXTRACT-FORMAT.md` and
`docs/review/EXTRACT-COMPARE.md`. So (c) is not triggered, and no fallback
work was done.

## The spec, for the record

This section restates the auditor's findings from the queue 07 brief.
Nothing was fetched or read for this note. The project makes no request to
any legislation.govt.nz host, and the auditor's copies sit outside the
folders this run may read.

- The page https://www.legislation.govt.nz/learn-more/legislation-data/xml-data/
  links two files:
  - the guide,
    https://assets.ctfassets.net/hb0zmgb5uir1/1xfryMHMRQd9MMCAHAujX8/7df2ba94c338a7316e9b377da237ac4b/Guide_to_New_Zealand_legislation_XML_schema.pdf
    (LENZ DTDs, September 2015, 285 pages);
  - the DTD zip,
    https://assets.ctfassets.net/hb0zmgb5uir1/6SuqRcv9eNUyacNPxZKyUd/5fbbafa1e17550dd783ae3e494de0ab5/New_Zealand_legislation_XML_DTD.zip
    (62,107 bytes; sha256 `c8a321d8…f1efd`, abbreviated as the auditor
    recorded it). Its 24 entries are `catalog.xml`; the nzact, nzreg,
    nzbill, nzsop and nzbsop DTDs; `core/nzcore.dtd`; the OASIS table
    model; an SVG DTD; and ISO entity files.
- The brief records the auditor's copies (the guide PDF, the zip and the
  unpacked DTDs) in the auditor's workspace. None of them is in this
  repository, and none is to be committed.
- Licence: neither the page nor the zip states one for the DTD. The site's
  copyright page says Crown copyright material other than legislation is
  CC BY. So the DTD is treated as CC BY, with attribution to PCO if it is
  ever used.

## Coverage

The auditor's check is approximate, because the DTDs use parameter entities
and redefine some elements per document type. It found that the corpus
uses 184 element names and that 13 of them are not declared in the DTDs:
the Arbortext names `atict:info`, `atict:user`, `atidlm:delete`,
`atidlm:link`, `atidlm:linkcontent`, `atidlm:metadata` and
`atidlm:resourcepair`, and the unprefixed `delete`, `info`, `metadata`,
`resourcepair`, `table` and `user`.

Checked here against the local corpus with
`docs/review/corpus_element_names.py`, which reads local files only
(`python3 docs/review/corpus_element_names.py CORPUS_XML_DIR NAME ...`, with
the 13 names below; 28 s, peak 144 MB):

- The 8,890 files use **184 distinct element names**, with the Arbortext
  names written with their prefixes. That is the auditor's number.
- All 184 are in the parser's vocabulary (`KNOWN_ELEMENTS`). The vocabulary
  has one name more, `deletewords`, which no corpus file uses.
- The 13 names all occur:

| Name | Elements | Files |
|---|---:|---:|
| `atidlm:link` | 51,609 | 2,025 |
| `atidlm:linkcontent` | 51,609 | 2,025 |
| `atidlm:resourcepair` | 51,609 | 2,025 |
| `atidlm:metadata` | 495,504 | 2,025 |
| `atidlm:delete` | 14 | 6 |
| `atict:info` | 3 | 3 |
| `atict:user` | 3 | 3 |
| `table` | 16,182 | 2,814 |
| `info` | 5 | 5 |
| `user` | 5 | 5 |
| `delete` | 2 | 2 |
| `metadata` | 1 | 1 |
| `resourcepair` | 1 | 1 |

The unprefixed `table` is common. It is the OASIS table model's element,
and the zip includes that model, so the "not declared" for `table` may come
from the parameter entities the auditor's check approximates. That was not
checked here, because this run did not read the DTD.

The Arbortext link markup is the main point. A vocabulary taken from the
DTD alone would refuse it, but the parser reads it: 51,609 links in 2,025
files. The brief puts it as "the Arbortext markup that 82bed04 decided to
accept". So the DTD is a useful cross-check, not a replacement for the
decided vocabulary.

## If the fallback is ever triggered

Compare the DTD's and the guide's names with `DECIDED_ELEMENTS` and
`DECIDED_ATTRIBUTES` in `tools/nzlaw/parse_xml.py`, and write down every
difference. Putting the two files where a run may read them is outside
this queue.
