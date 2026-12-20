#!/usr/bin/env python3
"""Te reo parity over the corpus: label claims for Astra's Māori and English runs.

Reads the pairs recorded from Astra's pairing at 8600dd4
(results/corpus/tereo-runs.json, written by docs/review/tereo_runs.py) and the
corpus XML. For every pair it lists the labels of both runs (nzlaw.tereo) and
compares them. Writes OUT_JSON: per pair, Astra's outcome and difference
records, the label counts and status, and the Lean theorem when the labels
match; the findings (Astra's difference records, with their classes, and any
pair whose labels differ); and the summary. With --lean DIR it also writes one
Lean module per instrument with a matching pair to DIR/Gen/TeReo/, each
theorem a ``labelsMatch`` claim for ``decide +kernel``
(docs/review/tereo_lean.py builds them).

The generated Lean carries labels taken from the corpus, so it is written
outside the repository, like the pilot's modules.

usage: tereo_parity.py RUNS_JSON CORPUS OUT_JSON [--lean DIR]

Structural checks only, never legal advice. Labels are compared, never
text: the Māori and English texts may differ in meaning.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw import DISCLAIMER  # noqa: E402
from nzlaw import tereo as T  # noqa: E402

GROUPS = ("same structure", "differences in other classes only", "numbered-structure differences")
RULE = (
    "Every element with a non-empty label child, in document order, with its depth (labelled ancestors in the "
    "run), tag and label (NFC, spaces collapsed). Compared: depth, tag and number. The number is the label, "
    "less a container word (Te Wāhanga, Wāhanga, Te Āpitihanga, Āpitihanga, Part, Schedule); a language label "
    "(Whakaritenga ki te reo Māori, Provisions in English) is one shared number; and a subsection or paragraph "
    "label shown as written (denominator=\"no\") with its brackets, \"(b)\", is the bare \"b\" the stylesheet "
    "brackets. Labels inside a definition (def-para) are compared per definition, in any order. Notes, "
    "history, contents, footnotes and editorial notes are skipped."
)


def group_of(pair: dict) -> str:
    if pair["astra_same_structure"]:
        return GROUPS[0]
    return GROUPS[2] if "numbered_structure" in pair["astra_classes"] else GROUPS[1]


def check(runs: dict, corpus: Path, lean_dir: Path | None) -> dict:
    instruments, findings, modules = [], [], []
    for instrument in runs["per_instrument"]:
        root = T.parse(corpus / instrument["file"])
        rows = T.check_instrument(root, instrument)
        entry = {k: instrument[k] for k in ("work_id", "title", "file", "outcome", "undetermined")}
        entry["root_id"] = root.get("id")
        if any(row["status"] in (T.MATCH, T.REORDERED) for row in rows):
            module, text, names = T.lean_module(instrument, rows)
            entry["lean_module"] = f"Gen.TeReo.{module}"
            entry["lean_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
            modules.append({"module": entry["lean_module"], "work_id": instrument["work_id"],
                            "theorems": len(names), "sha256": entry["lean_sha256"]})
            if lean_dir is not None:
                path = lean_dir / "Gen" / "TeReo" / f"{module}.lean"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
        where = {"work_id": instrument["work_id"], "title": instrument["title"], "root_id": entry["root_id"]}
        pairs = []
        for row in rows:
            row = {k: v for k, v in row.items() if k != "labels"}
            row["group"] = group_of(row)
            if row["status"] in (T.MATCH, T.REORDERED):
                row["theorem"] = f"{entry['lean_module']}.{T.theorem_name(row)}"
            pairs.append(row)
            pair = {**where, "pair": row["number"], "site": row["site"], "basis": row["basis"]}
            for record in row["astra_differences"]:
                findings.append({**pair, "source": "Astra 8600dd4", **record})
            if row["status"] == T.DIFFER:
                findings.append({**pair, "source": "labels", "category": "label sequence",
                                 "astra_group": row["group"], "first_difference": row["first_difference"]})
        entry["pairs"] = pairs
        instruments.append(entry)
    pairs = [p for i in instruments for p in i["pairs"]]
    by_group = {g: dict(sorted(Counter(p["status"] for p in pairs if p["group"] == g).items())) for g in GROUPS}
    claims = {g: sum(p["group"] == g and "theorem" in p for p in pairs) for g in GROUPS}
    astra = Counter(f["category"] for f in findings if f["source"] != "labels")
    rules = Counter()
    for p in pairs:
        rules.update(p["mi_rules"])
        rules.update(p["en_rules"])
    summary = {
        "instruments": len(instruments),
        "pairs": len(pairs),
        "pairs_by_astra_group": {g: sum(p["group"] == g for p in pairs) for g in GROUPS},
        "labels_by_astra_group": by_group,
        "labels_by_number_rule": dict(sorted(rules.items())),
        "lean_claims": {**claims, "total": sum(claims.values())},
        "lean_modules": len(modules),
        "astra_classes": {c: {"instruments": len({f["work_id"] for f in findings if f.get("category") == c
                                                   and f["source"] != "labels"}), "records": astra[c]}
                          for c in ("numbered_structure", "paragraph_breaks", "headings", "empty_elements")},
        "label_findings": sum(f["source"] == "labels" for f in findings),
        "undetermined_instruments": [{"work_id": i["work_id"], "title": i["title"], "unpaired_marked_elements":
                                      i["undetermined"]} for i in instruments if i["outcome"] == "undetermined"],
    }
    return {
        "kind": "te-reo-parity",
        "disclaimer": DISCLAIMER,
        "notice": ("Structural checks only, never legal advice. Labels are compared, never text: the Māori and "
                   "English texts may differ in meaning. Pairs are Astra's (tools/verify/parallels.py at "
                   f"{runs['astra_commit'][:7]}); untagged parallel texts are Astra's E4 and not looked for here."),
        "astra_commit": runs["astra_commit"],
        "rule": RULE,
        "summary": summary,
        "lean_modules": modules,
        "findings": findings,
        "per_instrument": instruments,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", type=Path)
    parser.add_argument("corpus", type=Path, help="directory holding xml/ (as in the runs file)")
    parser.add_argument("out", type=Path)
    parser.add_argument("--lean", type=Path, help="write the Lean modules under DIR/Gen/TeReo/")
    args = parser.parse_args(argv)
    runs = json.loads(args.runs.read_text(encoding="utf-8"))
    result = check(runs, args.corpus, args.lean)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    s = result["summary"]
    print(f"{s['instruments']} instruments, {s['pairs']} pairs, {s['lean_claims']['total']} Lean claims "
          f"in {s['lean_modules']} modules; labels by Astra group: {s['labels_by_astra_group']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
