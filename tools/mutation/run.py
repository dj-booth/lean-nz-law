#!/usr/bin/env python3
"""Measure reference and numbering fault detection via the two public CLIs."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The pilot folder is the checkout's name plus "-context", under the home folder; NZW_PILOT_DIR overrides it.
PILOT = Path(os.getenv("NZW_PILOT_DIR", Path.home() / (ROOT.name + "-context") / "pilot"))
NONHOST = set(("amend amend.in quote quote.in schedule.amendments history history-note "
               "editorial-note amends-note notes example footnote cf skeletons skeleton.act "
               "reprint.note reprint.notes cover.reprint-note end.reprint-note cover front").split())
DANGLING = ("dangling_refs",)
DELETED = ("repealed_provision_refs",)
DUP = ("duplicate_labels",)
INVALID = DANGLING + ("non_target_refs", "non_host_target_refs", "invalid_target_refs")
CASES = [
    ("section intref → absent", DANGLING),
    ("table/schedule intref → absent", DANGLING),
    ("repeal cited section", DELETED),
    ("duplicate section number", DUP),
    ("duplicate paragraph label", DUP),
    ("leg-title → absent", DANGLING + ("act_citation_refs", "external_unverified_refs")),
    ("intref → reference ID", INVALID),
    ("intref → history ID", INVALID),
    ("intref → quoted/amending provision", INVALID),
    ("intref → def-term ID", INVALID),
    ("extref → absent in loaded Act", DANGLING),
    ("term → absent", DANGLING + ("defined_term_faults", "dangling_term_refs")),
    ("amending-provision → absent", ("amendment_chains", "amendment_faults")),
    ("intref → inherited repeal", DELETED),
]


def default_xml():
    files = sorted((PILOT / "xml").glob("act_public_1961_43_*.xml"))
    if len(files) != 1:
        raise ValueError("expected one Crimes Act XML, supply --xml")
    return files[0]


def chain(node, parents):
    while node in parents:
        node = parents[node]
        yield node


def host(node, parents):
    return not any(e.tag in NONHOST or e.get("quote", "").strip() not in ("", "0")
                   or e.get("in.amend") in ("1", "yes", "true")
                   for e in chain(node, parents))


def live(node, parents):
    return not node.get("deletion-status") and all(
        not e.get("deletion-status") for e in chain(node, parents))


def prepare(root):
    """Extend the input with controls, then plan reversible edits."""
    parents = {child: parent for parent in root.iter() for child in parent}
    ids = {e.get("id"): e for e in root.iter() if e.get("id")}
    available = (f"LMS{i}" for i in range(900000001, 999999999) if f"LMS{i}" not in ids)
    section, table = [], []
    for ref in root.iter("intref"):
        target = ids.get(ref.get("href"))
        if target is None or not host(ref, parents) or not live(ref, parents):
            continue
        tags = {a.tag for a in chain(ref, parents)}
        if tags & {"entry", "empowering-prov"}:
            table.append(ref)
        elif "prov" in tags and live(target, parents):
            section.append(ref)

    def change(nodes, values):
        return [(node, "href", value) for node, value in zip(nodes, values)]

    cases = [(change(section[:5], available), None), (change(table[:3], available), None)]
    cited = Counter(ref.get("href") for ref in section if ids[ref.get("href")].tag == "prov")
    if cited:
        target, count = cited.most_common(1)[0]
        cases.append(([(ids[target], "deletion-status", "repealed")], count))
    else:
        cases.append(([], None))

    def duplicate(nodes, offset=0):
        labels = [e.find("label") for e in nodes if live(e, parents) and host(e, parents)
                  and (e.findtext("label") or "").strip()]
        for a, b in zip(labels[offset:], labels[offset + 1:]):
            if a.text != b.text:
                return [(b, None, a.text)]
        return []

    body = root.find(".//body")
    if body is None or not section:
        raise ValueError("expected a body and a live section intref")
    edits = duplicate(body.iter("prov"), 10) or duplicate(body.iter("prov"))
    cases.append((edits, None))
    cases.append((next((edits for sp in root.iter("subprov")
                if (edits := duplicate(sp.findall("para/label-para")))), []), None))
    # Controls have a known owner. A bare unknown PCO ID alone cannot establish
    # which Act it belongs to. Both sides of each pair contain the same controls.
    owner, provision, term, inherited = (next(available) for _ in range(4))
    companion = ET.fromstring(f"""<act id="{owner}"><cover><title>Mutation Act 2001</title></cover>
      <body><prov id="{provision}"><label>1</label></prov></body></act>""")
    text = parents[section[0]]
    ext = ET.SubElement(text, "extref", document=owner, href=provision)
    ext.text = "section 1"
    ET.SubElement(text, "def-term", id=term).text = "fixture"
    link = ET.SubElement(text, "term", href=term)
    site = next(a for a in chain(section[0], parents) if a.tag == "prov")
    history = ET.SubElement(site, "history")
    note = ET.SubElement(history, "history-note", id=next(available))
    ET.SubElement(note, "amended-provision").text = "Section " + site.findtext("label", "")
    ET.SubElement(note, "amending-operation").text = "amended"
    ET.SubElement(note, "amendment-date").text = "1 January 2002"
    amendment = ET.SubElement(note, "amending-provision", href=provision)
    ET.SubElement(note, "amending-leg").text = "Mutation Act 2001"
    part = ET.SubElement(body, "part", {"deletion-status": "repealed"})
    child = ET.SubElement(part, "prov", id=inherited)
    ET.SubElement(child, "label").text = "9999X"

    title = ET.SubElement(text, "leg-title", href=owner)
    title.text = "Mutation Act 2001"
    cases.append((change([title], available), None))
    def targets(tags):
        return [e for e in ids.values() if e.tag in tags]

    nested = [e for e in targets({"prov", "subprov", "label-para"})
              if any(a.tag in {"quote", "quote.in", "amend", "amend.in", "schedule.amendments"}
                     or a.get("quote") in ("1", "2") for a in chain(e, parents))]
    if not nested:
        # E.g. Crimes Act has only skeleton provisions outside host text.
        quote = ET.SubElement(body, "quote")
        for i in range(3):
            quoted = ET.SubElement(quote, "prov", id=next(available))
            ET.SubElement(quoted, "label").text = str(i + 1)
            nested.append(quoted)
    for candidates, limit in [(targets({"intref", "extref"})[::-1], 3),
                              (targets({"history-note"}), 3), (nested, 3),
                              (targets({"def-term"}), 2)]:
        targets_for_case = [e.get("id") for e in candidates if e not in section[:limit]]
        cases.append((change(section[:limit], targets_for_case), None))

    for node in (ext, link, amendment):
        cases.append((change([node], available), None))
    cases.append((change(section[:1], [inherited]), None))
    return companion, cases


def report(root, companion, temp, pipeline=ROOT):
    with tempfile.TemporaryDirectory(dir=temp) as work:
        folder = Path(work)
        source = folder / "xml"
        source.mkdir()
        for name, tree in (("test", root), ("control", companion)):
            if tree is not None:
                ET.ElementTree(tree).write(source / (name + ".xml"), encoding="utf-8")
        for script, src, dest, extra in [
            ("ingest", source, "norm", ["--classification", "pco"]),
            ("report", folder / "norm", "rep", []),
        ]:
            subprocess.run([sys.executable, "-B", str(pipeline / "tools" / (script + ".py")),
                            str(src), "-o", str(folder / dest), *extra],
                           check=True, timeout=180, stdout=subprocess.DEVNULL)
        return json.loads((folder / "rep/report.json").read_text(encoding="utf-8"))


def field(data, key):
    if not isinstance(data, dict):
        return None
    value = data.get(key)
    if value is None and isinstance(data.get("counts"), dict):
        value = data["counts"].get(key)
    if isinstance(value, dict):
        if value.get("status") == "stub":
            return 0
        value = value.get("count", value.get("findings"))
    if isinstance(value, list):
        return len(value)
    return value if type(value) is int else None


def compare(number, before, after, injected):
    desc, keys = CASES[number - 1]
    deltas = {}
    for name in keys:
        old, new = field(before, name), field(after, name)
        if old is not None and new is not None:
            deltas[name] = new - old
    caught = missed = "?"
    if not injected:
        why = "no eligible site"
    elif not deltas:
        why = "unknown report field"
    else:
        # One defect can appear in multiple categories, or in the descendant
        # paths of a relabelled section. Never award extra detections for these.
        caught = min(injected, max(0, max(deltas.values())))
        missed = injected - caught
        why = ", ".join(f"{k} {v:+d}" for k, v in deltas.items() if v)
        if number == 4 and caught:
            why += " (one number)"
        if not why:
            why = {2: "no increase at unlabelled sites", 6: "no whole-Act signal",
                   12: "no term signal", 13: "no amendment signal"}.get(
                       number, "no increase in target faults")
    return [f"M{number}", desc, injected, caught, missed, why]


def run(xml, out, pipeline=ROOT):
    root = ET.parse(xml).getroot()
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        companion, cases = prepare(root)
        baseline = report(root, companion, tmp, pipeline)
        for i, (edits, count) in enumerate(cases, 1):
            originals = []
            for node, key, value in edits:
                originals.append((node, key, node.get(key) if key else node.text))
                if key:
                    node.set(key, value)
                else:
                    node.text = value
            result = report(root, companion, tmp, pipeline) if edits else baseline
            for node, key, value in originals:
                if not key:
                    node.text = value
                elif value is None:
                    node.attrib.pop(key)
                else:
                    node.set(key, value)
            injected = count or len(edits)
            rows.append(compare(i, baseline, result, injected))
    (out / "detection.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xml", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pipeline", type=Path, default=ROOT, help="directory containing tools/ingest.py and tools/report.py")
    args = parser.parse_args()
    try:
        rows = run(args.xml or default_xml(), args.out, args.pipeline)
    except (ValueError, OSError, ET.ParseError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    print("id | description | injected | caught | missed | why")
    for row in rows:
        print(" | ".join(map(str, row)))


if __name__ == "__main__":
    main()
