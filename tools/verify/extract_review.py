#!/usr/bin/env python3
"""Trace the draft extract differences to source contexts and verify hand-check offsets."""
import argparse
from collections import Counter, defaultdict
from itertools import groupby
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
from xml.parsers import expat

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.amend import text
from verify.corpus import NOTICE, inputs
from verify.extract import DLM, LANG, NON_OPERATIVE, PROVISIONS, REFERENCE, qname
from verify.extract_compare import GAP, SCOPE
from verify.extract_io import metadata, read_rows

# Replay the 41a4de9 control ordinals, including standalone resourcepair
# but excluding the quote.in newly counted by the published format.
DRAFT_REFS = REFERENCE | {"resourcepair"}
TABLE = ROOT / "docs/astra/ASTRA7-CHECKS.md"
SETS = {"newly-admitted": "N", "previously-admitted": "P", "astra-only": "R"}


def anchors(table):
    cases = defaultdict(dict)
    for line in table.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| ") or not line[2].isdigit():
            continue
        number, cohort, filename, label, ordinal, offset, reading = line[2:-2].split(" | ")
        key = (label, int(ordinal))
        if not reading or key in cases[filename]:
            raise ValueError("Missing observation or repeated locator")
        cases[filename][key] = (int(number), cohort, int(offset))
    return cases


def positions(raw):
    parser = expat.ParserCreate()
    offsets = []
    parser.StartElementHandler = lambda tag, attrs: offsets.append(parser.CurrentByteIndex)
    parser.Parse(raw, True)
    return offsets


def context(row, stack, kinds, stats):
    a, b = row["claude"], row["astra"]
    label = row["class"]
    # This replay is specific to the reviewed adapter. Stop for any new cause.
    scope = row["both_accepted"] and row["fields"] in (["host"], ["path"], ["root_lang"])
    if row["cause"] != (SCOPE if scope else GAP):
        raise ValueError("New difference requires cause review " + label)
    stats["cause"][row["cause"]] += 1
    if not row["both_accepted"]:
        stats["refusal"][label] += 1
        return
    tags = [n.tag for n in stack]
    if "host" in row["fields"]:
        reason = next((n.tag if n.tag in NON_OPERATIVE else "skeleton=yes" for n in stack
                       if n.tag in NON_OPERATIVE or n.get("skeleton") == "yes"), None)
        if reason is None or not a["host"] or b["host"]:
            raise ValueError("Host difference outside reviewed non-operative contexts")
        stats["non-operative"][row["type"]] += 1
        stats[label][reason] += 1
        stats["host_direction"][str(a["host"]) + " to " + str(b["host"])] += 1
    elif label == "ref site differs":
        pair = [kinds[r["site_id"]] if r["site_id"] else "null" for r in (a, b)]
        stats[label][" to ".join(pair)] += 1
        for area in ("explnote", "promulgation"):
            if area in tags:
                stats["site_areas"][area] += 1
    elif label == "provision label differs":
        if "schedule" not in tags:
            raise ValueError("Path restart outside a schedule")
        stats[label]["nested schedule"] += 1
    elif label == "note missing":
        stats[label]["enclosing prov ID" if b["provision_id"] else "no prov ID"] += 1
    elif label == "note identifiers differ":
        ids = b["identifiers"]
        if len(ids) != 1:
            reason = "multiple" if ids else "none"
        elif ids[0].endswith(("(P)", "(L)")):
            reason = ids[0][-3:]
        else:
            reason = ids[0].split()[0]
        stats[label][reason] += 1
    elif label == "note provision differs":
        stats[label]["adapter null" if a["provision_id"] is None else "different IDs"] += 1
    elif label == "file metadata differs":
        stats[label][str(a["root_lang"]) + " to " + str(b["root_lang"])] += 1
    elif label in ("note dates differ", "note titles differ"):
        field, = row["fields"]
        stats[label][f"{len(a[field])} to {len(b[field])}"] += 1
    elif label == "language record differs":
        stats[label][b["kind"]] += 1
    else:
        raise ValueError("New difference requires source review " + label)


def trace(path, rows, selected, stats, checked):
    raw = path.read_bytes()
    root = ET.fromstring(raw)
    offsets = positions(raw) if selected else []
    kinds = {n.get("id"): qname(n.tag) for n in root.iter() if n.get("id")}
    pending = defaultdict(list)
    for row in rows:
        pending[row["type"], row["astra"]["ordinal"]].append(row)
    order, stack = Counter(), []
    pos = 0

    def inspect(kind, node):
        order[kind] += 1
        for row in pending.pop((kind, order[kind]), ()):
            astra = row["astra"]
            if (astra.get("kind", astra.get("root")) not in (None, qname(node.tag))
                    or astra.get("id", astra.get("ref_id", astra.get("root_id"))) != node.get("id")):
                raise ValueError("Element identity changed in " + path.name)
            context(row, stack, kinds, stats)
            key = row["class"], order[kind]
            if key in selected:
                number, cohort, offset = selected.pop(key)
                if offsets[pos - 1] != offset or cohort != SETS[row["cohort"]]:
                    raise ValueError(f"Wrong offset or cohort in hand check {number}")
                checked.append(dict(number=number, file=path.name, element=qname(node.tag),
                                    ordinal=order[kind], byte=offset, cohort=cohort, category=key[0],
                                    id=node.get("id") or node.get(DLM + "xmlId"),
                                    ancestors=[qname(n.tag) for n in stack[:-1]]))

    def visit(node):
        nonlocal pos
        pos += 1
        stack.append(node)
        if node is root:
            inspect("file", node)
        if "id" in node.attrib:
            inspect("id", node)
        if node.get(LANG) == "mi-NZ":
            inspect("lang", node)
        if node.tag == "history-note":
            inspect("note", node)
        if node.tag in DRAFT_REFS:
            inspect("ref", node)
        if node.tag in PROVISIONS and (node.tag == "prov" or text(node.find("label"))):
            inspect("provision", node)
        for child in node:
            visit(child)
        stack.pop()

    visit(root)
    if pending or selected:
        raise ValueError("Unmatched differences or hand checks in " + path.name)


def review(corpus, directory, table=TABLE, stream=None):
    paths = {p.name: p for p in inputs(corpus)}
    summary = json.loads((directory / "diff-summary.json").read_bytes())
    cases, checked, stats = anchors(table), [], defaultdict(Counter)
    rows = read_rows(directory / "diff-manifest.json", stream)
    for filename, group in groupby(rows, lambda row: row["file"]):
        trace(paths[filename], group, cases.pop(filename, {}), stats, checked)
    checked.sort(key=lambda case: case["number"])
    if cases or len(checked) < 20 or [c["number"] for c in checked] != list(range(1, len(checked) + 1)):
        raise ValueError("Incomplete hand-check table")
    for label, total in summary["counts_all"].items():
        if sum(stats.get(label, {}).values()) + stats["refusal"][label] != total:
            raise ValueError("Source review population changed for " + label)
    if stats["cause"] != +Counter(summary["cause"]):
        raise ValueError("Source review cause totals changed")
    return dict(notice=NOTICE, contexts=stats, hand_checks=checked)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--diff", type=Path, default=ROOT / "results/astra/extract-diff")
    ap.add_argument("--diff-stream", type=argparse.FileType("rb"),
                    help="read regenerated JSONL and verify each page against diff-manifest.json")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    try:
        result = review(args.corpus, args.diff, stream=args.diff_stream)
    except FileNotFoundError as error:
        name = Path(error.filename).name
        if name.startswith("diff-") and name.endswith(".jsonl.gz"):
            ap.error(f"missing {name}. Supply --diff-stream with the regenerated draft diff "
                     "or --diff with the complete shards. run_all.py can rebuild them.")
        ap.error(f"missing input {name}")
    metadata(args.diff, "review.json", result, args.check)
    print(NOTICE, len(result["hand_checks"]), "source positions verified")
