"""Mutations of real Acts for the check below section level (brief 2 item 3).

For each Act given, the script reads the designations its links make that
are present and live (``nzlaw.subdiv``), picks some by a fixed seed, and
mutates the XML at each one's subdivision:

  S0  control: the XML parsed, written back unchanged, and parsed again;
      the subdivision lists must not change.
  S1  the subdivision is marked repealed (deletion-status="repealed");
      every designation of it must become a "present, repealed" finding.
  S2  the subdivision's label is changed to one the provision does not
      have; every designation of it must become an "absent" finding.
  S3  the link's words lose the designation (the text after the label is
      cut); the findings must not change (a negative control).

Only leaf subdivisions (no labelled subdivision below them) are picked, so
the expected change is exactly the designations of that one element.
Each mutation is applied alone to a fresh copy. ``expected`` is computed
from the unmutated reading; ``observed`` from the mutated report lists.

usage: subdiv_mutation.py OUT_JSON XML [XML ...] [--per-act N] [--seed S]

Offline; reads local XML only. Structural checks of published text, not
legal advice.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from nzlaw.faults import CorpusIndex, defect_lists, resolve_instrument  # noqa: E402
from nzlaw.parse_xml import parse_instrument  # noqa: E402
from nzlaw.subdiv import LIVE, bare, clean, designations, label_trees, look_up  # noqa: E402

SUBDIVISION_TAGS = {"subprov", "label-para"}


def label_of(element) -> str:
    label = element.find("label")
    return bare("".join(label.itertext())) if label is not None else ""


def find_subdivision(prov, path):
    """The element at ``path`` under ``prov``: labelled subprov/label-para
    descendants, never inside a nested prov."""

    node = prov
    for label in path:
        found = None
        stack = list(node)
        while stack:
            child = stack.pop(0)
            if child.tag == "prov":
                continue
            if child.tag in SUBDIVISION_TAGS and label_of(child):
                if label_of(child) == label:
                    found = child
                    break
                continue
            stack.extend(list(child))
        if found is None:
            return None
        node = found
    return node


def has_labelled_child(element) -> bool:
    stack = list(element)
    while stack:
        child = stack.pop()
        if child.tag in SUBDIVISION_TAGS and label_of(child):
            return True
        if child.tag != "prov":
            stack.extend(list(child))
    return False


def present_designations(document: dict) -> list[dict]:
    """Designations of internal links that are present and live, with the ref."""

    index = CorpusIndex.build([document])
    resolved = resolve_instrument(document, index)
    hosts = index.hosts[document["id"]]
    trees = label_trees(document)
    out = []
    for ref in resolved["int_refs"]:
        if ref["status"] not in LIVE or hosts[ref["position"]]["kind"] != "prov":
            continue
        tree = trees.get(ref["target"])
        if tree is None:
            continue
        got = designations(ref["text"], hosts[ref["position"]].get("label") or "")
        for item in got["items"]:
            result = look_up(tree, item["path"])
            if result["outcome"] == "present" and result["subdivision_status"] == "live":
                out.append({"target": ref["target"], "path": item["path"], "ref_index": ref["ref_index"],
                            "text": ref["text"], "label": hosts[ref["position"]].get("label")})
    return out


def lists_of(xml: bytes, name: str) -> dict:
    document = parse_instrument(xml, name, classification="pco")
    lists = defect_lists([document], with_non_operative=False)
    return {key: lists[key] for key in ("subdivision_refs", "subdivision_readings", "subdivision_counts")}


def keyed(rows: list[dict]) -> set:
    return {(row["ref_index"], row["designation"], row["outcome"], row.get("subdivision_status")) for row in rows}


def serialise(root) -> bytes:
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="utf-8")


def run_act(path: Path, per_act: int, seed: int) -> dict:
    raw = path.read_bytes()
    base_doc = parse_instrument(raw, path.name, classification="pco")
    root = ET.fromstring(raw)
    control = lists_of(serialise(root), path.name)
    original = lists_of(raw, path.name)
    s0 = control == original
    candidates = present_designations(base_doc)
    by_element: dict[tuple, list[dict]] = {}
    for item in candidates:
        by_element.setdefault((item["target"], item["path"]), []).append(item)
    # Leaf subdivisions only, sorted, then a seeded sample.
    leaves = []
    for key in sorted(by_element):
        prov = next((el for el in root.iter("prov") if el.get("id") == key[0]), None)
        element = find_subdivision(prov, key[1]) if prov is not None else None
        if element is not None and not has_labelled_child(element):
            leaves.append(key)
    picked = random.Random(seed).sample(leaves, min(per_act, len(leaves)))
    base_rows = keyed(original["subdivision_refs"])
    runs = []
    for target, sub_path in picked:
        items = by_element[(target, sub_path)]
        designation = "".join(f"({label})" for label in sub_path)
        refs = sorted({item["ref_index"] for item in items})
        for case in ("S1", "S2", "S3"):
            mutated = ET.fromstring(raw)
            prov = next(el for el in mutated.iter("prov") if el.get("id") == target)
            element = find_subdivision(prov, sub_path)
            if case == "S1":
                element.set("deletion-status", "repealed")
                expected = {(item["ref_index"], designation, "present", "repealed") for item in items}
            elif case == "S2":
                label = element.find("label")
                label.text = "zzq"
                for child in list(label):
                    label.remove(child)
                expected = {(item["ref_index"], designation, "absent", None) for item in items}
            else:
                # Cut the designation from the first link's words.
                first = items[0]
                links = [el for el in mutated.iter("intref") if el.get("href") == target
                         and clean("".join(el.itertext())) == clean(first["text"])]
                if not links:
                    runs.append({"case": case, "target": target, "designation": designation,
                                 "result": "not applied: link not found"})
                    continue
                link = links[0]
                cut = clean(first["text"]).split(first["label"], 1)[0] + first["label"]
                for child in list(link):
                    link.remove(child)
                link.text = cut
                expected = set()
            after = lists_of(serialise(mutated), path.name)
            rows = keyed(after["subdivision_refs"])
            new = rows - base_rows
            gone = base_rows - rows
            if case == "S3":
                caught = not new and not gone
                result = "unchanged findings, as expected" if caught else "findings changed"
            else:
                caught = new == expected and not gone
                result = "caught" if caught else "missed or extra"
            runs.append({"case": case, "target": target, "designation": designation, "references": refs,
                         "expected_new": len(expected), "observed_new": len(new), "gone": len(gone),
                         "caught": caught, "result": result})
    return {"act": path.name, "title": base_doc["title"], "control_unchanged": s0,
            "present_live_designations": len(candidates), "leaf_subdivisions": len(leaves), "runs": runs}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path)
    parser.add_argument("xml", type=Path, nargs="+")
    parser.add_argument("--per-act", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261215)
    args = parser.parse_args()
    acts = [run_act(path, args.per_act, args.seed) for path in args.xml]
    table: dict[str, dict[str, int]] = {}
    for act in acts:
        for run in act["runs"]:
            row = table.setdefault(run["case"], {"applied": 0, "caught": 0})
            if "caught" in run:
                row["applied"] += 1
                row["caught"] += int(run["caught"])
    payload = {"notice": "Structural checks of published text, not legal advice. Not an official version.",
               "command": "python3 docs/review/subdiv_mutation.py OUT " + " ".join(p.name for p in args.xml)
               + f" --per-act {args.per_act} --seed {args.seed}",
               "controls_unchanged": all(act["control_unchanged"] for act in acts),
               "table": table, "acts": acts}
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"controls_unchanged": payload["controls_unchanged"], "table": table}))
    for act in acts:
        for run in act["runs"]:
            print(act["title"][:30], run["case"], run["target"], run["designation"], run.get("expected_new"),
                  run.get("observed_new"), run.get("gone"), run["result"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
