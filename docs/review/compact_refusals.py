"""Write results/corpus/refusals.json from a corpus ingest's refusal list.

usage: compact_refusals.py INGEST_REFUSALS_JSON ASTRA_MARKUP_JSON OUT_JSON [OLD_REFUSALS_JSON]

INGEST_REFUSALS_JSON is ``<out>.refusals.json`` from
``python3 tools/ingest.py CORPUS --recursive --classification pco -o <out>``.
ASTRA_MARKUP_JSON is Astra's ``results/astra/markup.json``, read with
``git show origin/codex/astra-tooling:results/astra/markup.json`` (unchanged
since c3e78f5). The output keeps the schema of the AUDIT-3 file (53123f5):
summary, refused files by element and by attribute, the comparison with
Astra's list of new names, and the refused files grouped by signature (the
first reason and its names). AUDIT-5 item 2 adds ``refusals``: one row per
refused file with every reason it has (``reasons``), not only the first;
and, beside the comparison of refused names, one of decided names.

With OLD_REFUSALS_JSON (an earlier results/corpus/refusals.json), also
prints how the files refused then fare now, by the number of unknown names
in their old signature (the brief's 139 single-name files are those with
one).

Names, ids and file names only: no XML, no text. Copied from
work2/run5/compact_refusals.py (53123f5) and extended. Structural checks
only, not legal advice.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw import parse_xml as P  # noqa: E402


def main() -> None:
    src = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    astra = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    out = Path(sys.argv[3])
    groups = defaultdict(list)
    rows = []
    for row in src["refusals"]:
        key = (row["reason"], tuple(row["elements"]), tuple(row["attributes"]))
        groups[key].append([row["file"], row["id"]])
        reasons = row.get("reasons") or [row]
        rows.append({
            "file": row["file"],
            "reasons": [{key: item[key] for key in ("reason", "elements", "attributes", "id")} for item in reasons],
        })
    signatures = []
    for (reason, elements, attributes), files in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        signatures.append({"reason": reason, "elements": list(elements), "attributes": list(attributes),
                           "files": len(files),
                           "file_and_nearest_id": sorted(f"{name} {ident or '-'}" for name, ident in files)})
    summary = src["summary"]
    els, atts = summary["refused_files_by_element"], summary["refused_files_by_attribute"]
    decided_elements = {P.readable_name(name) for name in P.DECIDED_ELEMENTS}
    decided_attributes = {P.readable_name(name) for name in P.DECIDED_ATTRIBUTES}
    payload = {
        "kind": "corpus-ingest-refusals",
        "notice": "Structural checks of published text. Not legal advice.",
        "command": "python3 tools/ingest.py ~/lean-nz-law-context/corpus/xml --recursive --classification pco "
                   "-o <outside the repo>",
        "exit_code": 2 if src["refusals"] else 0,
        "summary": {k: summary[k] for k in ("files_read", "normalized", "refused", "refused_by_reason")},
        "refused_files_by_element": dict(sorted(els.items(), key=lambda kv: (-kv[1], kv[0]))),
        "refused_files_by_attribute": dict(sorted(atts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "astra_markup_json": {
            "new_elements": len(astra["new_elements"]),
            "new_attributes": len(astra["new_attributes"]),
            "new_element_attributes": len(astra["new_element_attributes"]),
            "elements_not_refused_here": sorted(set(astra["new_elements"]) - set(els)),
            "attributes_not_refused_here": sorted(set(astra["new_attributes"]) - set(atts)),
            "refused_here_not_in_astra": sorted((set(els) - set(astra["new_elements"]))
                                                | (set(atts) - set(astra["new_attributes"]))),
            # AUDIT-5 item 2: Astra's new names against the names decided here.
            "elements_not_decided_here": sorted(set(astra["new_elements"]) - decided_elements),
            "attributes_not_decided_here": sorted(set(astra["new_attributes"]) - decided_attributes),
            "decided_here_not_in_astra": sorted((decided_elements - set(astra["new_elements"]))
                                                | (decided_attributes - set(astra["new_attributes"]))),
        },
        "signatures": signatures,
        "refusals": rows,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("refused", len(rows), "signatures", len(signatures), "bytes", out.stat().st_size)
    if len(sys.argv) > 4:
        compare(json.loads(Path(sys.argv[4]).read_text(encoding="utf-8")), {Path(row["file"]).name for row in rows})


def compare(old: dict, refused_now: set[str]) -> None:
    """Files refused in ``old``, by names in their signature: refused now or not."""

    by_size: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    single: dict[str, int] = defaultdict(int)
    for signature in old["signatures"]:
        names = signature["elements"] + signature["attributes"]
        for item in signature["file_and_nearest_id"]:
            name = item.split(" ", 1)[0]
            by_size[len(names)][0] += 1
            by_size[len(names)][1] += name in refused_now
            if len(names) == 1:
                single[names[0]] += 1
    print("old signature names | files refused then | refused now")
    for size in sorted(by_size):
        print(f"  {size:2d} | {by_size[size][0]:5d} | {by_size[size][1]}")
    print("single-name files by name:", dict(sorted(single.items(), key=lambda kv: (-kv[1], kv[0]))))


if __name__ == "__main__":
    main()
