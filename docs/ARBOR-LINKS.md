# Arbortext links: where they point, and what checking them would take

Structural checks of published text. Not legal advice. Not an official
version.

Queue 12 item 2: open question 4 of `docs/PR-DESCRIPTION.md`. This memo is a
measurement. It changes no count, no list and no Lean claim.

## In short

- **Who.** 1,912 of the 8,890 corpus instruments have Arbortext links in
  host text and no host `intref`, `extref` or Act citation (`leg-title`).
  They hold 39,028 of the corpus's 40,745 host links. The other 1,717 links
  are in 10 instruments that also have ordinary cross-references. Most of
  the 1,912 are amending instruments (`docs/REPORT-POLISH.md`: 1,585 have
  "Amendment" in the title).
- **Where the links point.** Of the 39,028 links:
  - 77.2% point at a live element of a corpus instrument (every instrument
    an external link names is in force);
  - 9.9% point at a repealed or expired element;
  - 12.8% point at an id that is nowhere in the corpus;
  - 0.1% point at an element no reference may land on.
- **What a check would count.** Read as the references they stand for,
  under the report's existing rules, the links would add:
  - 3,818 references to repealed targets and 64 to expired ones;
  - 26 dangling references and 1 type mismatch;
  - 5,007 unverified occurrences, referring to 2,126 distinct ids, that
    cannot be checked because their id is nowhere in the corpus.
- **Feasibility.** Checking them is feasible. The parser already reads each
  link's kind and target, and the version 3 extract holds every target
  fact, but not the link's kind. This measurement read all the links with
  the report's rules in 30 s, with the targets from the extract and each
  link's kind from the normalized JSON. Three things are not settled yet:
  - links are link-manager metadata, not the markup's own references, so a
    hand-checked sample should come first;
  - most of the repealed targets are in amending Acts, which name what they
    amended;
  - Lean would need its own claim chunks for the links, so that today's
    proved counts stay apart.

## What an Arbortext link is

An `atidlm:link` is a link that the Arbortext link manager recorded
(`docs/DESIGN.md`, "Arbortext links"). It has no `href`. It stands where an
`intref`, `extref`, `leg-title` or `amending-provision` would. Its kind is
the `atidlm:markupType` of its one resource pair, and its target is the
pair's `atidlm:targetXmlId`.

None of the corpus's 51,609 links sits inside or beside a reference element
that carries its target (`docs/review/atidlm_census.py`). So each link is
the only record of its reference. The parser reads each one as a reference
of kind `atidlm:link`, with `link_kind` taken from the pair and `href` set
to the pair's target. It refuses a file with a link it cannot classify;
none is refused.

No check reads the links. The report's coverage warnings count them: 40,744
links in host text, and one `resourcepair` outside any link.

## Where the targets are

Each host link's target id was looked up across the corpus. The table shows
where the id is, and what the first element that holds it is. The
measurement for all 1,922 instruments with links is unchanged from
`results/review/atidlm-targets.json`, which was made from the corpus id
index; this run reproduces it from the extract's target facts. The tables
by link kind below also need each link's kind, which this run read from the
normalized JSON (the extract does not carry it).

| Target id | 1,912 instruments | % | All 1,922 |
|---|---:|---:|---:|
| a live host element of an instrument in the corpus | 30,112 | 77.2 | 31,286 |
| a repealed host element | 3,811 | 9.8 | 3,913 |
| an expired host element | 64 | 0.2 | 64 |
| a non-target element (a history note, a defined term) | 23 | 0.1 | 26 |
| non-host copies in several instruments | 7 | 0.0 | 7 |
| nowhere in the corpus | 5,011 | 12.8 | 5,449 |
| **links** | **39,028** | | **40,745** |

By the kind the link stands for, the 1,912 instruments hold:

| Link kind | Links | In the citing instrument | In another instrument | Nowhere |
|---|---:|---:|---:|---:|
| `extref` | 27,194 | 1 | 23,196 | 3,997 |
| `intref` | 6,178 | 6,175 | 0 | 3 |
| `leg-title` | 5,653 | 0 | 4,643 | 1,010 |
| `amending-provision` | 3 | 0 | 2 | 1 |

All the instruments that the links name are in force:

- the 27,831 external links whose target has one host holder land in 844
  in-force instruments, and none in an instrument not yet in force;
- the 6,175 internal links point into their own instrument: 5,997 in
  in-force instruments and 178 in instruments not yet in force.

The instruments named most often are:

| Instrument | Links |
|---|---:|
| Fisheries Act 1996 | 1,507 |
| Tax Administration Act 1994 | 1,355 |
| Resource Management Act 1991 | 1,027 |
| Hazardous Substances and New Organisms Act 1996 | 612 |
| Land Transport Act 1998 | 526 |

"Nowhere in the corpus" means that no corpus instrument holds the id. These
are most likely ids in repealed or revoked works and in older versions,
which the corpus, of in-force works only, does not hold. They are the same
class as the report's 13,410 unverified references whose target id is
nowhere in the corpus (open question 5).

## Read as the references they stand for

`docs/review/arbor_links.py` runs the recount from the version 3 extract
(`tools/extract_recount.py`, which equals the report byte for byte) three
times in one pass, reading each link's kind from the normalized JSON:

- on the extract as it is;
- with every host link of kind `intref`, `extref` or `leg-title` read as
  that kind;
- with only the links of the 1,912 instruments read so.

The differences are what the report's existing rules would add. The three
`amending-provision` links stay unread: the amendment-link check reads
history notes, not text.

| Would add | 1,912 instruments | All 1,922 | The report now |
|---|---:|---:|---:|
| links read | 39,025 | 40,742 | |
| no finding | 30,109 | 31,283 | |
| to a repealed target | 3,818 (internal 134, external 3,684) | 3,920 | 8,582 |
| to an expired target | 64 (internal 2, external 62) | 64 | 109 |
| dangling | 26 (internal 17, external 9) | 29 | 342 |
| type mismatch | 1 (an extref into its own instrument) | 1 | 294 |
| to a repealed instrument | 0 | 0 | 0 |
| unverified: id nowhere in the corpus | 5,007 (Act citations 1,010), 2,126 distinct ids | 5,445, 2,276 distinct ids | 13,608 |
| references with findings | 3,909 | 4,014 | 9,319 |

The 26 dangling references are the 23 links whose target is a non-target
element and the 3 internal links whose id is nowhere (an internal
reference is checked against its own instrument). The 7 links whose target
is first held as non-host text resolve to the one host copy, in another
file, which is repealed. Every Act citation link that resolves names an
instrument's root.

## Feasibility, and what is not settled

- **The data is there.** No parser change is needed to read the links. The
  run above read all 40,742 checkable links under the report's rules. It
  took 30 s at 0.9 GiB, and the baseline recount inside it equals
  `results/extract/recount.json`. It is not a count from the extract
  alone: the version 3 targets are enough once each link's kind is known,
  but the kind came from the normalized JSON. A later extract version with
  `link_kind` would make it one (below). Astra 13 read the kind from the
  resource pairs in the raw XML instead and got the same counts.
- **The target is metadata.** A link's target comes from the link manager,
  not from a reference the markup states (`docs/DESIGN.md`). Before any of
  it becomes a finding, a hand-checked sample should show whether the
  metadata's target is the provision the words cite. The 50-row samples in
  `docs/FINDINGS-SAMPLE.md` show how.
- **Repealed targets in amending Acts.** An amending Act names the
  provisions it amended, and many of those provisions have since been
  repealed. A link to them records the amendment's history; it is not a
  broken reference. So the 3,818 belong in a descriptive list, with the
  citing instrument's kind, rather than in the findings beside today's 8,582.
- **Ids nowhere in the corpus.** The 5,007 unverified occurrences,
  referring to 2,126 distinct ids, need the repealed works' XML (open
  question 5). Some of them could be tied to an instrument by
  the citation around the link, as the report's cited-root rule does for
  extrefs. The parser records that citation for extrefs only.
- **Lean cost.**
  - The links would add about 34,000 claims in the 1,912 instruments: 6,178
    `IntRef` and 27,840 `ExtRef` (the external links not unverified). Today
    there are 400,586 claims, so that is about 8.5% more.
  - The new claims fall in check modules that have no reference claims
    today.
  - An `ExtRef` claim imports the target instrument's module. The links
    name 844 instruments, among them large Acts (above).
  - The runner's largest process is 2,043 MB under a 6 GB guard. A bench of
    the most-linked instruments should come before a corpus run.

## What would change

| Part | Change |
|---|---|
| Parser (`tools/nzlaw/parse_xml.py`) | None to read the links. Optional: record `citation_titles` for links that stand for extrefs, so the cited-root rule applies to them. |
| Report (`tools/nzlaw/faults.py`, `tools/nzlaw/instruments.py`) | Resolve a host link as its `link_kind` with the existing rules, but into lists of its own (or rows tagged `arbortext`, counted apart), so the headline counts and their history stay comparable. Keep `link_kind` in the report's slimmed copy of each instrument (`nzlaw.instruments` drops it today). The coverage warning stays for what is still unread (the 3 `amending-provision` links). |
| Extract (`docs/EXTRACT-FORMAT.md`) | A later version adds `link_kind` to `ref` rows, so the recount reads it from the extract alone. This memo read it from the normalized JSON. |
| Lean (`tools/nzlaw/generate.py`; `NzLaw/Basic.lean`) | No kernel change: a link resolves as an `intref` or `extref` does, so it fits `IntRef` and `ExtRef` and the existing lemmas. The generator would emit link claims in chunks and theorems of their own (for example `_li` and `_le`), so today's proved counts stay apart. The check modules of the 1,912 instruments gain claims and imports. |
| Tests | Fixtures with a link of each kind; mutations (a wrong `targetXmlId`, a link to a repealed provision, one into an instrument that is not loaded); the corpus runner's equivalence check over the new chunks; the recount against the report with links read. |

The order this memo suggests, for David to decide:

1. hand-check a sample;
2. a descriptive list in the report, counted apart;
3. extract `link_kind`;
4. Lean claims, after a bench.

## How the numbers were made

```sh
python3 tools/ingest.py <corpus>/xml --recursive --classification pco -o <scratch>/norm --quiet
python3 tools/extract.py <scratch>/norm --manifest <corpus>/manifest.jsonl -o <scratch>/extract
python3 docs/review/arbor_links.py <scratch>/extract/manifest.json <scratch>/norm \
    results/review/arbor-links.json <corpus>/manifest.jsonl
```

The output is `results/review/arbor-links.json`. Its placement tables equal
`results/review/atidlm-targets.json`, which `docs/review/atidlm_targets.py`
made from the corpus id index, entry for entry. The run took 30 s at a peak
of 0.89 GiB.

Queue 14 checked that the unchanged script still reproduces the committed
file byte for byte from the same extract and normalized files (36 s,
0.90 GiB). It then made two changes after Astra 13. The note now says
where the link kinds come from. The script now counts the unverified links
by distinct target id: 2,126 for the 1,912 instruments and 2,276 for all
1,922. Every other field is unchanged. Each occurrence count equals the
unverified references the recount adds. Astra 13 counted the same
populations from the raw XML (`results/astra/brief13/arbor.json`). Its
headline figures and its distinct ids, 2,126 and 2,276, are the same.
