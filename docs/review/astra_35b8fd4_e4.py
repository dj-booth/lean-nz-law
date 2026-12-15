"""Compare Astra's E4 label alignment at 35b8fd4 with Claude's te reo label claims (AUDIT-5 item 8).

usage (repo root):
  python3 docs/review/astra_35b8fd4_e4.py CORPUS OUT_JSON

Astra's E4 (results/astra/alignment.json at 35b8fd4, read with `git show`)
gives, for each of the 115 tagged pairs, the ordered (depth, tag, label)
triples of Astra's `ordered_structure` on each side and a verdict: "same",
"reordered" or "different labels". Claude's item 7
(results/corpus/tereo-parity.json, results/corpus/tereo-runs.json) gives a
status for the same pairs: labels match, match with definitions in another
order, no labels, or labels differ. The pairs are joined on (work, pair
number) and must have the same site and starts.

For every pair where the verdicts disagree, both readings: Astra's first
position where its two sides differ (from alignment.json), and Claude's
label rows for the pair recomputed from the raw XML with nzlaw.tereo
(depth, tag, raw label, written, number), with Claude's first difference
when Claude's labels differ. Astra's untagged screen (candidates) and its
join with Claude's duplicate-group review are summarized as counts.
Structural checks only, never legal advice.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw import tereo  # noqa: E402

TIP = "35b8fd4"


def show(path: str):
    out = subprocess.run(["git", "-C", str(ROOT), "show", f"{TIP}:{path}"], capture_output=True, check=True).stdout
    return json.loads(out)


def first_difference(a: list, b: list) -> dict | None:
    for index, (left, right) in enumerate(zip(a, b)):
        if left != right:
            return {"position": index, "mi": left, "en": right, "mi_before": a[max(0, index - 2):index]}
    if len(a) != len(b):
        index = min(len(a), len(b))
        return {"position": index, "mi": a[index] if index < len(a) else None,
                "en": b[index] if index < len(b) else None, "mi_before": a[max(0, index - 2):index]}
    return None


def agree(order: str, status: str) -> bool:
    if status == tereo.DIFFER:
        return order != "same"
    return order == "same" or (order == "reordered" and status == tereo.REORDERED)


def main() -> None:
    corpus, out = Path(sys.argv[1]), Path(sys.argv[2])
    astra = show("results/astra/alignment.json")
    parity = json.loads((ROOT / "results/corpus/tereo-parity.json").read_text(encoding="utf-8"))
    runs = json.loads((ROOT / "results/corpus/tereo-runs.json").read_text(encoding="utf-8"))
    ours = {(i["work_id"], p["number"]): p for i in parity["per_instrument"] for p in i["pairs"]}
    anchors = {(i["work_id"], p["number"]): p for i in runs["per_instrument"] for p in i["pairs"]}
    files = {i["work_id"]: i["file"] for i in runs["per_instrument"]}
    numbers = Counter()
    table, rows, mismatched = Counter(), [], []
    for pair in astra["tagged"]:
        numbers[pair["work"]] += 1
        key = (pair["work"], numbers[pair["work"]])
        mine = ours.get(key)
        if mine is None or mine["site"] != pair["site"] or mine["starts"] != pair["starts"]:
            mismatched.append({"work": key[0], "number": key[1], "astra_site": pair["site"],
                               "astra_starts": pair["starts"], "claude": mine and [mine["site"], mine["starts"]]})
            continue
        table[pair["order"], mine["status"]] += 1
        if agree(pair["order"], mine["status"]) and (pair["same_counts"] or mine["status"] != tereo.MATCH):
            continue
        root = tereo.parse(corpus / files[key[0]])
        mi, en = tereo.pair_labels(root, anchors[key])
        rows.append({
            "work": key[0], "number": key[1], "site": pair["site"], "basis": pair["basis"],
            "astra_order": pair["order"], "astra_same_counts": pair["same_counts"],
            "astra_counts": {"mi": pair["mi"]["counts"], "en": pair["en"]["counts"]},
            "astra_labels": [len(pair["mi"]["labels"]), len(pair["en"]["labels"])],
            "astra_first_difference": first_difference(pair["mi"]["labels"], pair["en"]["labels"]),
            "claude_status": mine["status"], "claude_group": mine["group"],
            "claude_labels": [tereo.label_count(mi), tereo.label_count(en)],
            "claude_first_difference": tereo.compare(mi, en).get("first_difference"),
            "claude_rules": {"mi": mine["mi_rules"], "en": mine["en_rules"]},
        })
    data = {
        "notice": "Structural checks only, never legal advice. Astra's E4 at 35b8fd4, read with git show; "
                  "Claude's item 7.",
        "astra": {"files": astra["files"], "explicit": astra["explicit"], "instruments": astra["instruments"],
                  "tagged_pairs": len(astra["tagged"]), "undetermined": astra["undetermined"],
                  "order": dict(Counter(p["order"] for p in astra["tagged"])),
                  "same_counts": dict(Counter(str(p["same_counts"]) for p in astra["tagged"])),
                  "candidates": len(astra["candidates"]),
                  "candidates_by_basis_and_order": dict(Counter(f"{c['basis']} | {c['order']}"
                                                                for c in astra["candidates"])),
                  "claude_groups": len(astra["claude_groups"]), "candidates_in_claude_groups": astra["overlaps"]},
        "claude": {"pairs": len(ours), "status": dict(Counter(p["status"] for p in ours.values()))},
        "joined": len(astra["tagged"]) - len(mismatched), "not_joined": mismatched,
        "astra_order_by_claude_status": {f"{order} | {status}": n for (order, status), n in sorted(table.items())},
        "pairs_where_the_readings_differ_or_counts_differ": rows,
    }
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: data[k] for k in ("astra", "claude", "joined", "astra_order_by_claude_status")},
                     ensure_ascii=False, indent=1))
    for row in rows:
        print(row["work"], row["number"], row["astra_order"], row["astra_same_counts"], "|", row["claude_status"],
              "| astra first difference:", json.dumps(row["astra_first_difference"], ensure_ascii=False)[:200])


if __name__ == "__main__":
    main()
