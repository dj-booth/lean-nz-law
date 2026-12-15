"""Excerpts for Astra's live duplicate groups that Claude does not report.

Committed unchanged from work2/run5/xreview_dups.py (queue 05 item 0).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ASTRA_TOOLS, PILOT, REPORT, OUT = map(Path, sys.argv[1:5])
sys.path.insert(0, str(ASTRA_TOOLS))
from verify.links import walk  # noqa: E402
from verify.pilot_review import duplicate_groups, host, raw_windows, work  # noqa: E402

report = json.loads(REPORT.read_text())
result = {}
for path in sorted(PILOT.glob("*.xml")):
    root = ET.parse(path).getroot()
    iid = root.get("id")
    serial = {n: i for i, n in enumerate(root.iter(), 1)}
    parents = {c: p for p in root.iter() for c in p}
    labels = {}
    for n, stack, lang, _, deleted, block in walk(root, {"prov", "subprov", "label-para"}):
        labels[n] = (host(stack + [n]), lang, block or deleted)
    mine = [set(r["ids"]) for r in report["duplicate_labels"] if r["instrument_id"] == iid]
    groups = []
    for (ctx, scope), group in duplicate_groups(root).items():
        nodes = [n for n in group if labels[n][0]]
        live = defaultdict(list)
        for n in nodes:
            _, lang, skip = labels[n]
            if not skip:
                live["en" if lang in ("en", "en-NZ") else lang].append(n)
        for language, members in live.items():
            if len(members) < 2:
                continue
            ids = {m.get("id") for m in members}
            if any(ids & s for s in mine if None not in ids):
                continue
            examples = []
            for m in members[:3]:
                anc = m
                while not anc.get("id") and anc in parents:
                    anc = parents[anc]
                examples.append({"position": serial[m], "id": m.get("id"), "anchor_id": anc.get("id"),
                                 "label": m.findtext("label"), "language": language})
            groups.append({"ctx": ctx, "scope": "/".join(scope), "examples": examples})
    if groups:
        windows = raw_windows(path, {e["position"] for g in groups for e in g["examples"]})
        for g in groups:
            for e in g["examples"]:
                e["excerpt"] = windows[e["position"]]
        result[work(path)] = groups
        print(work(path), len(groups))
OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
