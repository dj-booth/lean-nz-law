"""The Lean claims non-operative matter would make if read as host (queue 09 item 5).

usage: python3 docs/review/non_operative_claims.py NORMALIZED_DIR CORPUS_INDEX
                                                   [--census-diff DIFF.json]

Since 39efc2b, non-operative matter (a convention's end matter, a signature
block, a skeleton provision, struck-out words) is not host text, so the Lean
build makes no claim from it. This script reads each instrument's
non-operative matter alone, as ``faults.non_operative_view`` does, resolves it
with the corpus index exactly as ``bench_corpus.py`` builds it, and counts the
``IntRef`` and ``ExtRef`` claims it would make.

With ``--census-diff`` (the JSON of ``census_diff.py --gen``, from a build
made before 39efc2b to one made after), it compares those counts, per
instrument, with the change in each instrument's claims. The ``ExtRef``
change is taken net of the claims on instruments the newer build added;
references to an added instrument were not claims before, whatever their
text. Standard library and the repository's own code only. Structural checks
only, not legal advice.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bench_corpus import SLIM_KEYS, load  # noqa: E402
from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.faults import CorpusIndex, lean_ext_refs, non_operative_view, resolve_instrument  # noqa: E402


def claims(norm: Path, corpus: CorpusIds, added: set[str]) -> dict[str, dict]:
    paths = sorted(norm.glob("*.json"))
    index = CorpusIndex.build([{key: load(path).get(key) for key in SLIM_KEYS} for path in paths], corpus)
    found = {}
    for path in paths:
        view = non_operative_view(load(path))
        if view is None:
            continue
        resolved = resolve_instrument(view, index)
        exts = lean_ext_refs(resolved)
        found[view["id"]] = {
            "title": view["title"],
            "int_refs": len(resolved["int_refs"]),
            "ext_refs": len(exts),
            "ext_refs_on_added": sum(1 for ref in exts if ref["instr_target"] in added),
            "ext_targets": dict(collections.Counter(ref["instr_target"] for ref in exts)),
        }
    return found


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("norm", type=Path)
    ap.add_argument("corpus_index", type=Path)
    ap.add_argument("--census-diff", type=Path)
    args = ap.parse_args()
    diff = json.loads(args.census_diff.read_text(encoding="utf-8")) if args.census_diff else None
    added = {row["id"] for row in diff["added"]} if diff else set()
    found = claims(args.norm, CorpusIds.load(args.corpus_index), added)
    with_claims = {ident: row for ident, row in found.items() if row["int_refs"] or row["ext_refs"]}
    print(f"instruments with non-operative matter: {len(found)}; with claims if read as host: {len(with_claims)}")
    print(f"if read as host: IntRef {sum(r['int_refs'] for r in found.values())}, "
          f"ExtRef {sum(r['ext_refs'] for r in found.values())} "
          f"(of which on added instruments: {sum(r['ext_refs_on_added'] for r in found.values())})")
    if not diff:
        return
    split = diff.get("split_by_added")
    if split is None:
        raise SystemExit("--census-diff: run census_diff.py with --gen")
    changed = {row["id"]: row for row in diff["changed"]}
    # An instrument not among the changed ones has the same counts in both
    # builds, and no claim on an added instrument.
    disagree = []
    for ident in sorted((set(changed) | set(with_claims)) - added):
        row = changed.get(ident, {"int_refs": 0, "ext_refs": 0, "ext_refs_on_added_instruments": 0,
                                  "title": found.get(ident, {}).get("title")})
        mine = found.get(ident, {"int_refs": 0, "ext_refs": 0, "ext_refs_on_added": 0})
        expect_int = -mine["int_refs"]
        expect_ext_rest = -(mine["ext_refs"] - mine["ext_refs_on_added"])
        if row["int_refs"] != expect_int:
            disagree.append((ident, row["title"], "IntRef", row["int_refs"], expect_int))
        rest = row["ext_refs"] - row["ext_refs_on_added_instruments"]
        if rest != expect_ext_rest:
            disagree.append((ident, row["title"], "ExtRef net of added", rest, expect_ext_rest))
    lost_int = sum(r["int_refs"] for r in found.values())
    lost_ext = sum(r["ext_refs"] - r["ext_refs_on_added"] for r in found.values())
    print(f"census: other instruments' IntRef change {diff['claims_from_changed']['IntRef']}; "
          f"non-operative IntRef {-lost_int}")
    print(f"census: other instruments' ExtRef change net of claims on added instruments "
          f"{split['ExtRef_change_in_other_instruments_net_of_them']}; "
          f"non-operative ExtRef not on added instruments {-lost_ext}")
    print(f"instruments where the change is not the non-operative count: {len(disagree)}")
    for item in disagree[:30]:
        print("   ", item)


if __name__ == "__main__":
    main()
