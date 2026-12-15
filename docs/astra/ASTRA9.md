# ASTRA9 · Canonical extract

Structural checks only, never legal advice. The source is the 14 December 2026 offline corpus. The format and validation pin is `11eefe3646c59213f56bbc3cfa8ca33d67dd3049` on Claude’s branch.

## Conformance

[Reader](../../tools/verify/extract.py) · [Manifest](../../results/astra/extract/manifest.json) · [Counts](../../results/astra/extract/extract-summary.json)

Both extracts cover 8,890 files and contain **3,998,343 lines in 736 shards**, including the header. The pinned validator exited **0** on Astra's manifest with zero problems and no allowances. All 7,992 explicitly English roots and 898 unmarked roots have effective `lang` of `en-NZ`. The latter retain null `root_lang`. A malformed input has null for both fields.

**Correction to the site explanation in AUDIT-7.** The 57,557 non-target site problems from `3cecb4f` are gone in the new extract. The published `docs/EXTRACT-FORMAT.md` at `11eefe3` requires the nearest enclosing target with an ID, including the root. The pinned validator still rejected an identified `explnote` as a site in a minimal probe. Astra therefore changed its draft rule. It skips both non-target IDs and anonymous targets. The [regression control](../../tests/test_astra_extract.py) distinguishes a reference site from a language anchor, which may use any nearest ID. A schedule restarts provision label paths. A linked `quote.in` contributes one non-host reference in SR 2016/225. Absent and empty labels remain distinct.

The writer cuts whole lines at 1,000,000 uncompressed bytes, with no break at the Act / regulation boundary. Both manifest inputs and the header and rows on each side require the exact v1 keys, including nested shard metadata and the type counts. The reader checks counts, file ranges, header identity and both hashes for stored shards. Regeneration checks the plain JSONL bytes so a different gzip encoder can reproduce the release. Only manifests and small reports are kept here.

## Adapter provenance

The [normalized adapter](../../tools/verify/extract_adapter.py) is a control only. `35e8ac5` introduced `note_amending_legs`, retained at the control pin `82bed04`. `406377f` replaced it with `note_cited_hrefs`. The values also changed. The former contains titles and supports matching a unique pair of amending-provision href and title. The latter contains citation targets. With that input the adapter requires an unambiguous shared amending-provision href in both directions before using link identifiers. Otherwise it falls back to structured year and number or an empty list. An explicit `--revision` identifies another export. Only the original pin receives the reviewed adapter exceptions.
