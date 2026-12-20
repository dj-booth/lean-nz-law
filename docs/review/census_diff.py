"""Compare two corpus-build censuses, instrument by instrument (queue 09 item 5).

usage: python3 docs/review/census_diff.py OLD_CENSUS.jsonl NEW_CENSUS.jsonl
                                          [--gen NEW_GEN_DIR] [--json OUT]

``bench_corpus.py`` writes WORK_DIR/census.jsonl as it generates: one row per
instrument, with its IntRef and ExtRef claim counts, the data modules its
check module imports, and its check parts. This script says what changed
between two builds: instruments added or dropped, the change in each claim
total, and the instruments whose claim counts, imports or check parts differ,
largest change first.

With ``--gen`` (the new build's ``proj/Gen``) it also counts, in every check
module, the ``ExtRef`` claims whose target is an added instrument. Those
references could not be claims before, as their target was not in the
corpus. The rest of the change in the other instruments' ``ExtRef`` counts
is then given apart. Standard library and the generator's own naming only.
Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from nzlaw import generate as G  # noqa: E402

# One ExtRef claim per line: ExtRef.mk "<site>" <target data> "<href>" ...
EXT_CLAIM = re.compile(r'ExtRef\.mk "(?:[^"\\]|\\.)*" (\S+) "')


def claims_to(gen: Path, targets: set[str], module_ids: dict[str, str]) -> tuple[dict[str, int], int, int]:
    """ExtRef claims, in Gen/Check, whose target is one of ``targets`` (ids):
    (claims by citing instrument id, check module files citing, total claims)."""

    names = {G.def_name(G.module_name(ident)) for ident in targets}
    by_instrument: dict[str, int] = collections.Counter()
    files = total = 0
    for path in sorted((gen / "Check").rglob("*.lean")):
        count = sum(1 for match in EXT_CLAIM.finditer(path.read_text(encoding="utf-8")) if match.group(1) in names)
        if count:
            module = path.relative_to(gen / "Check").parts[0].removesuffix(".lean")
            by_instrument[module_ids[module]] += count
            files += 1
            total += count
    return dict(by_instrument), files, total


def load(path: Path) -> dict[str, dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {row["id"]: row for row in rows}


def compare(old: dict[str, dict], new: dict[str, dict]) -> dict:
    added = sorted(new.keys() - old.keys())
    dropped = sorted(old.keys() - new.keys())
    changed = []
    for ident in sorted(old.keys() & new.keys()):
        a, b = old[ident], new[ident]
        row = {"id": ident, "title": b["title"], "kind": b["kind"],
               "int_refs": b["int_refs"] - a["int_refs"], "ext_refs": b["ext_refs"] - a["ext_refs"]}
        imports_added = sorted(set(b["imports"]) - set(a["imports"]))
        imports_dropped = sorted(set(a["imports"]) - set(b["imports"]))
        if imports_added:
            row["imports_added"] = imports_added
        if imports_dropped:
            row["imports_dropped"] = imports_dropped
        if a["check_parts"] != b["check_parts"]:
            row["check_parts"] = [a["check_parts"], b["check_parts"]]
        if row["int_refs"] or row["ext_refs"] or len(row) > 5:
            changed.append(row)
    changed.sort(key=lambda r: (-(abs(r["int_refs"]) + abs(r["ext_refs"])), r["id"]))

    def totals(rows: dict[str, dict]) -> dict:
        return {"instruments": len(rows),
                "modules": sum(2 + len(r["check_parts"]) for r in rows.values()),
                "IntRef": sum(r["int_refs"] for r in rows.values()),
                "ExtRef": sum(r["ext_refs"] for r in rows.values())}

    old_totals, new_totals = totals(old), totals(new)
    in_added = {"IntRef": sum(new[i]["int_refs"] for i in added), "ExtRef": sum(new[i]["ext_refs"] for i in added),
                "modules": sum(2 + len(new[i]["check_parts"]) for i in added)}
    in_dropped = {"IntRef": sum(old[i]["int_refs"] for i in dropped),
                  "ExtRef": sum(old[i]["ext_refs"] for i in dropped)}
    in_changed = {"IntRef": sum(r["int_refs"] for r in changed), "ExtRef": sum(r["ext_refs"] for r in changed)}
    for key in ("IntRef", "ExtRef"):
        assert new_totals[key] - old_totals[key] == in_added[key] - in_dropped[key] + in_changed[key]
    return {
        "notice": "Structural checks only, not legal advice.",
        "old": old_totals,
        "new": new_totals,
        "added": [{"id": i, "title": new[i]["title"], "kind": new[i]["kind"], "int_refs": new[i]["int_refs"],
                   "ext_refs": new[i]["ext_refs"], "check_parts": new[i]["check_parts"]} for i in added],
        "dropped": [{"id": i, "title": old[i]["title"]} for i in dropped],
        "claims_from_added": in_added,
        "claims_from_dropped": in_dropped,
        "claims_from_changed": in_changed,
        "instruments_changed": len(changed),
        "instruments_changed_by_sign": {
            key: {"up": sum(1 for r in changed if r[field] > 0), "down": sum(1 for r in changed if r[field] < 0)}
            for key, field in (("IntRef", "int_refs"), ("ExtRef", "ext_refs"))},
        "imports_changed": sum(1 for r in changed if "imports_added" in r or "imports_dropped" in r),
        "check_parts_changed": [r["id"] for r in changed if "check_parts" in r],
        "changed": changed,
    }


def split_by_added(result: dict, old: dict[str, dict], new: dict[str, dict], gen: Path) -> dict:
    """The other instruments' ExtRef change, split into the claims on added
    instruments and the rest."""

    added = {row["id"] for row in result["added"]}
    module_ids = {row["module"]: ident for ident, row in new.items()}
    by_instrument, files, total = claims_to(gen, added, module_ids)
    from_added_ones = sum(count for ident, count in by_instrument.items() if ident in added)
    rest = {ident: new[ident]["ext_refs"] - old[ident]["ext_refs"] - by_instrument.get(ident, 0)
            for ident in old.keys() & new.keys()}
    imports_gained = sum(1 for row in result["changed"] if added & set(row.get("imports_added", [])))
    for row in result["changed"]:
        row["ext_refs_on_added_instruments"] = by_instrument.get(row["id"], 0)
    if set(by_instrument) - added - {row["id"] for row in result["changed"]}:
        raise SystemExit("an instrument with claims on an added instrument is not among the changed ones")
    return {
        "claims_on_added_instruments": total,
        "check_module_files_with_them": files,
        "instruments_with_them": len(by_instrument),
        "of_which_in_added_instruments": from_added_ones,
        "instruments_that_now_import_an_added_one": imports_gained,
        "ExtRef_change_in_other_instruments_net_of_them": sum(rest.values()),
        "instruments_with_that_rest": {"up": sum(1 for v in rest.values() if v > 0),
                                       "down": sum(1 for v in rest.values() if v < 0)},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("old", type=Path)
    ap.add_argument("new", type=Path)
    ap.add_argument("--gen", type=Path, help="the new build's proj/Gen, to count claims on added instruments")
    ap.add_argument("--json", type=Path, help="write the whole comparison here")
    ap.add_argument("--top", type=int, default=15)
    args = ap.parse_args()
    old, new = load(args.old), load(args.new)
    result = compare(old, new)
    if args.gen:
        result["split_by_added"] = split_by_added(result, old, new, args.gen)
    if args.json:
        args.json.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for key in ("old", "new", "claims_from_added", "claims_from_dropped", "claims_from_changed",
                "instruments_changed", "instruments_changed_by_sign", "imports_changed", "check_parts_changed",
                "split_by_added"):
        if key in result:
            print(f"{key}: {json.dumps(result[key], ensure_ascii=False)}")
    for row in result["added"]:
        print("added:", json.dumps(row, ensure_ascii=False))
    for row in result["dropped"]:
        print("dropped:", json.dumps(row, ensure_ascii=False))
    print(f"largest {args.top} changes:")
    for row in result["changed"][:args.top]:
        print("   ", json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
