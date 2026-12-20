"""How labels are marked up in the 38 instruments with te reo runs (AUDIT-5 item 7).

Review evidence for the bracket rule in nzlaw.tereo and NzLaw/TeReo.lean.

1. Census: every element with a non-empty `label` child in the 38 files that
   results/corpus/tereo-runs.json lists, counted by tag, the label's
   `denominator` attribute, and shape: "bare", "bracketed" ("(b)"), or
   "quote then bracket" ("“(a)").
2. Hand-check: for each pair given as WORK_ID:PAIR, the labels of the
   Māori and English runs as marked up (tag, denominator, text).

usage: tereo_labels.py RUNS_JSON CORPUS OUT_JSON [WORK_ID:PAIR ...]

Writes labels and counts only, never other text of the legislation.
Structural checks only, never legal advice.
"""

import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET


def text(element) -> str:
    return unicodedata.normalize("NFC", " ".join("".join(element.itertext()).split()))


def shape(label: str) -> str:
    if re.fullmatch(r"\(.*\)", label):
        return "bracketed"
    if re.match(r"^[“\"‘']\(", label):
        return "quote then bracket"
    return "bare"


def main() -> None:
    runs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    corpus, out = Path(sys.argv[2]), Path(sys.argv[3])
    wanted = [tuple(arg.rsplit(":", 1)) for arg in sys.argv[4:]]
    census = Counter()
    checks = []
    for instrument in runs["per_instrument"]:
        root = ET.parse(corpus / instrument["file"]).getroot()
        found = {}
        for serial, element in enumerate(root.iter(), 1):
            found.setdefault(element.get("id") or f"{element.tag}#{serial}", element)
            label = element.find("label")
            if label is not None and text(label):
                census[(element.tag, label.get("denominator") or "(none)", shape(text(label)))] += 1
        for work_id, number in wanted:
            if work_id != instrument["work_id"]:
                continue
            pair = next(p for p in instrument["pairs"] if p["number"] == int(number))
            sides = {}
            for side in ("mi", "en"):
                rows = []
                for anchor in pair[side]:
                    for element in found[anchor].iter():
                        label = element.find("label")
                        if label is not None and text(label):
                            rows.append([element.tag, label.get("denominator"), text(label)])
                sides[side] = rows
            checks.append({"work_id": work_id, "title": instrument["title"], "pair": int(number), **sides})
    rows = [{"tag": tag, "denominator": den, "shape": kind, "labels": n}
            for (tag, den, kind), n in sorted(census.items(), key=lambda kv: (-kv[1], kv[0]))]
    data = {
        "notice": "Structural checks only, never legal advice. Labels and counts only.",
        "files": len(runs["per_instrument"]),
        "census": rows,
        "denominator_yes_by_shape": dict(sorted(Counter(
            r["shape"] for r in rows for _ in range(r["labels"]) if r["denominator"] == "yes").items())),
        "bracketed_with_denominator_no": sum(r["labels"] for r in rows
                                             if r["denominator"] == "no" and r["shape"] == "bracketed"),
        "hand_checks": checks,
    }
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in data.items() if k not in ("census", "hand_checks")}, ensure_ascii=False))
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
