"""Duplicate XML IDs and provision numbers. Structural checks only, never legal advice."""
import argparse
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nzlaw.amend import text
from nzlaw.parity import LANG, MI, prose_mi
from verify.corpus import NOTICE, dump, inputs, records
from verify.links import source_scope, walk


def number(node):
    raw = unicodedata.normalize("NFC", text(node.find("label")))
    if node.tag in ("part", "schedule", "subpart"):
        raw = re.sub(r"^(?:(?:te )?(?:āpitihanga|wāhanga)|schedule|part|subpart)\s+", "", raw, flags=re.I)
    if node.tag == "prov" and raw.casefold() == "clause":
        # Building Code labels are split across <label>Clause</label> and the heading.
        code = re.match(r"^([A-Z]\d+)\s*[—–-]", text(node.find("heading")))
        if code:
            return raw + " " + code[1]
    return raw


def sibling_scopes(parent, serial):
    """Flat schedule headings govern following siblings until a peer heading."""
    active, scopes = {}, {}
    for node in parent:
        if re.fullmatch(r"head[1-6]|crosshead", node.tag):
            level = int(node.tag[-1]) if node.tag[-1].isdigit() else 7
            active = {k: v for k, v in active.items() if k < level}
            heading = node.find("heading")
            title = " ".join(heading.itertext()) if heading is not None else text(node)
            marker = re.match(r"^(Alternative|Article|Convention)\b", title.strip(), re.I)
            if marker:
                active[level] = marker[1].lower() + " #" + str(serial[node])
        elif active:
            scopes[node] = list(active.values())
    return scopes


def alternatives(nodes, parent):
    if len(nodes) != 2 or parent[nodes[0]] is not parent[nodes[1]]:
        return False
    siblings = list(parent[nodes[0]])
    i, j = (siblings.index(n) for n in nodes)
    return (j == i + 2 and text(siblings[i+1]).casefold() == "or"
            and all(re.match(r"^\[[^]]+\]", text(n.find("prov.body"))) for n in nodes))


def location(stack, serial, node, scopes):
    schedule = next((i for i, n in enumerate(stack) if n.tag == "schedule"), None)
    if schedule is None:
        return "body" if any(n.tag == "body" for n in stack) else "other"
    steps = []
    for parent, n in zip(stack[schedule:], stack[schedule+1:] + [node]):
        if parent not in scopes:
            scopes[parent] = sibling_scopes(parent, serial)
        steps.extend(scopes[parent].get(n, ()))
        if parent.tag == "schedule":
            unit = number(parent)
            if not unit or unit.casefold() == "schedule":
                unit = "#" + str(serial[parent])
            steps.insert(0, "schedule " + unit)
        if n.tag in ("part", "subpart", "head1", "head2", "head3", "head4", "head5",
                     "head6", "form", "entry", "conv"):
            unit = number(n) or "#" + str(serial[n])
            steps.append(n.tag + " " + unit)
    return "/".join(steps)


def groups(index):
    for (area, key), entries in index.items():
        if len(entries) < 2:
            continue
        by_language = defaultdict(list)
        for language, value in entries:
            by_language[language].append(value)
        if set(by_language) == {"en", "mi-NZ"} and len(entries) == 2:
            yield "parallel_only", area, key, dict(by_language)
        else:
            for lang, values in sorted(by_language.items()):
                if len(values) > 1:
                    yield "within_language", area, key, {lang: values}


def inspect(root):
    ids, labels = defaultdict(list), defaultdict(list)
    serial = {n: i for i, n in enumerate(root.iter(), 1)}
    counts, scopes = Counter(), {}
    for n, stack, lang, _, deletion, block in walk(root, {"prov"}, ids=True):
        lang = "en" if lang in ("en", "en-NZ") else lang
        if n.get("id"):
            ids["document", n.get("id")].append((lang, [n.tag, serial[n]]))
            counts["ids"] += 1
        if n.tag != "prov":
            continue
        site = source_scope(block, deletion)
        label = number(n)
        counts[site + (".labelled" if label else ".unlabelled")] += 1
        if not label:
            continue
        location_key = location(stack, serial, n, scopes)
        labels[location_key, label].append((lang, [n.get("id"), serial[n], site]))
    rows = []
    for kind, records_ in (("id", ids), ("prov", labels)):
        for result, scope, key, values in groups(records_):
            if kind == "prov":
                # Live host groups are recomputed below so a third, quoted copy
                # cannot hide a pair or turn a cross-language pair into a collision.
                if all(v[2] == "host" for vs in values.values() for v in vs):
                    continue
                result = "includes_excluded." + result
            rows.append([kind, result, scope, key, values])
            counts[kind + "." + result] += 1
    live = {k: [(lang, v) for lang, v in values if v[2] == "host"]
            for k, values in labels.items() if len(values) > 1}
    groups_live = list(groups(live))
    if any(g[0] == "within_language" for g in groups_live):
        nodes = list(serial)
        parent = {child: n for n in nodes for child in n}
    for result, scope, key, values in groups_live:
        if result == "within_language":
            members = [nodes[pos-1] for entries in values.values() for _, pos, _ in entries]
            if alternatives(members, parent):
                result = "alternatives"
            elif signals(scope, values, nodes, parent):
                result = "possible_untagged_parallel"
        counts["prov." + result] += 1
        counts["prov." + result + (".body" if scope == "body" else ".other")] += 1
        rows.append(["prov", result, scope, key, values])
    return counts, rows


def signals(scope, values, nodes, parent):
    """Retain the source language and report the independent signal separately."""
    if scope != "body" or len(values.get("en", [])) != 2:
        return
    evidence = {}
    for ident, pos, _ in values["en"]:
        prov = nodes[pos - 1]
        heading = text(prov.find("heading"))
        part = parent[prov]
        if any(n.get(LANG) == MI for n in prov.iter()):
            basis = "mi-NZ descendant"
        elif any(prose_mi(" ".join(n.itertext())) for n in prov.iter("text")):
            basis = "prose screen"
        elif part.tag == "part" and text(part.find("label")).startswith("Wāhi "):
            basis = "Wāhi label"
        else:
            continue
        evidence[ident or str(pos)] = [heading, basis]
    if len(evidence) == 1:
        return evidence


def build(corpus, out):
    names = {r["version_id"]: r["work_id"] for r in records(corpus) if r["xml_path"]}
    totals, affected, evidence = Counter(), Counter(), {}
    candidates = {}
    files = inputs(corpus)
    for path in files:
        root = ET.parse(path).getroot()
        counts, rows = inspect(root)
        totals.update(counts)
        if counts["prov.possible_untagged_parallel"]:
            nodes = list(root.iter())
            parent = {child: n for n in nodes for child in n}
            candidates[names[path.stem]] = [
                [key, signals(scope, values, nodes, parent)]
                for _, result, scope, key, values in rows if result == "possible_untagged_parallel"]
        if rows:
            evidence[names[path.stem]] = rows
            affected.update({k: 1 for k in counts if k.startswith(("id.", "prov."))})
    for kind in ("id", "prov"):
        for result in ("parallel_only", "within_language"):
            totals[kind + "." + result] += 0
    dump(out / "duplicates.json", dict(files=len(files), totals=totals, affected=affected,
         possible_untagged_parallel=candidates,
         omitted="All other scanned works have zero groups.", per_instrument=evidence), compact=True)
    print(NOTICE, totals)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--out", type=Path, default=Path("results/astra"))
    args = ap.parse_args()
    build(args.corpus, args.out)
