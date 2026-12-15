"""Structural checks only, never legal advice. Compare tagged runs, never translation quality."""
import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nzlaw.amend import text
from nzlaw.parity import LANG, MI, IGNORE, label, value
from verify.corpus import NOTICE, dump, inputs, records

NODES = set("part subpart schedule head1 head2 head3 head4 head5 head6 prov subprov "
            "preamble-block label-para crosshead subprov.crosshead label-para.crosshead "
            "schedule.amendments.group1 schedule.amendments.group2 schedule.amendments.group3 "
            "def-para form entry explnote.subhead2".split())


def key(n):
    raw = label(n)
    if n.tag in ("part", "schedule"):
        raw = re.sub(r"^(?:āpitihanga|wāhanga)\s+", "", raw, flags=re.I)
        if raw.casefold() in {"whakaritenga ki te reo māori", "provisions in english"}:
            raw = "language heading"
    return (n.tag + " " + raw).strip()


def structure(nodes):
    """Sibling order, headings, and para counts at paths qualified by occurrence."""
    rows = defaultdict(list)
    counts = Counter()
    def descend(n, path):
        if n.tag in IGNORE:
            return
        if n.tag in NODES:
            name = key(n)
            rows[path].append(name)
            path = path + "/" + name + "#" + str(rows[path].count(name))
            if value(n, "heading") or (n.tag.endswith("crosshead") and text(n)):
                rows[path].append("heading")
        if n.tag == "para":
            rows[path].append("para")
        if n.tag in NODES or n.tag == "para":
            counts[n.tag] += 1
        for child in n:
            descend(child, path)
    for n in nodes:
        descend(n, "")
    return rows, counts


def compare(left, right):
    a, ac = structure(left)
    b, bc = structure(right)
    differences = []
    for path in sorted(a.keys() | b.keys()):
        x, y = a[path], b[path]
        if x != y:
            first = next((i for i, (u, v) in enumerate(zip(x, y)) if u != v), min(len(x), len(y)))
            differences.append(dict(path=path or "/", sizes=[len(x), len(y)], first=first + 1,
                                    mi=x[first:first+3], en=y[first:first+3]))
    return dict(mi=ac, en=bc, differences=differences)


def marked(node):
    return node.get(LANG) == MI


def has_marker(node):
    return any(marked(n) for n in node.iter())


def split(nodes, unit, allow_continuous=False):
    """A repeated leading number locates the boundary even with missing local tags."""
    units = [(i, n) for i, n in enumerate(nodes) if n.tag == unit]
    if len(units) < 2:
        return
    numbered = [(i, n) for i, n in units if label(n)]
    repeats = [i for i, n in numbered if key(n) == key(numbered[0][1])]
    if len(repeats) == 2:
        pos = repeats[1]
        while pos > 0 and nodes[pos - 1].tag.endswith(("crosshead", "subhead2")):
            pos -= 1
        basis = "number restart"
    else:
        signs = [marked(n) for _, n in units]
        if not any(signs) and len(units) == 2:
            signs = [has_marker(n) for _, n in units]
        transitions = [i for i in range(1, len(signs)) if signs[i] != signs[i-1]]
        if len(transitions) != 1 or (numbered and not allow_continuous):
            return
        pos = units[transitions[0]][0]
        while pos > 0 and nodes[pos - 1].tag.endswith(("crosshead", "subhead2")):
            pos -= 1
        basis = "language runs"
    a, b = nodes[:pos], nodes[pos:]
    counts = [sum(marked(n) for n in side if n.tag == unit) for side in (a, b)]
    if not any(counts):
        counts = [sum(has_marker(n) for n in side if n.tag == unit) for side in (a, b)]
    if counts[0] == counts[1]:
        return
    mi, en = (a, b) if counts[0] > counts[1] else (b, a)
    return mi, en, basis


def analyse(root):
    tags = Counter(n.tag for n in root.iter() if marked(n))
    if not tags:
        return
    serial = {n: i for i, n in enumerate(root.iter(), 1)}
    parents = {child: n for n in serial for child in n}
    covered, pairs = set(), []

    def anchor(n):
        return n.get("id") or f"{n.tag}#{serial[n]}"

    def add(site, mi, en, basis, unit=None):
        if not mi or not en:
            return
        result = compare(mi, en)
        if unit:
            result["tag_exceptions"] = [anchor(n) for side, expected in ((mi, True), (en, False))
                                        for n in side if n.tag == unit and marked(n) != expected]
        pairs.append(dict(site=anchor(site), basis=basis, starts=[anchor(mi[0]), anchor(en[0])], **result))
        for n in mi + en:
            covered.update(n.iter())

    body = root.find("body")
    if body is not None:
        blocks = [n for n in body if n.tag in ("part", "prov", "crosshead")]
        unit = "part" if any(n.tag == "part" for n in blocks) else "prov"
        if any(marked(n) for n in blocks if n.tag == unit):
            sides = split(blocks, unit, True)
            if sides:
                add(body, *sides, unit)
    for parent in root.iter():
        for kind in ("schedule", "preamble-block"):
            if parent in covered or len(parent.findall(kind)) < 2:
                continue
            sides = split(parent.findall(kind), kind, True)
            if sides:
                add(parent, *sides, kind)
    # Some pairs have different provision numbers and explicit language headings.
    headings = defaultdict(dict)
    for prov in root.iter("prov"):
        match = re.match(r"(.+?) in (M[aā]ori|English)\b", value(prov, "heading"), re.I)
        if match and prov not in covered:
            headings[match[1].casefold()][match[2].casefold() == "english"] = prov
    for pair in headings.values():
        if len(pair) == 2 and has_marker(pair[False]):
            mi, en = pair[False], pair[True]
            add(mi, mi.findall("prov.body"), en.findall("prov.body"), "matched language headings")
    for prov in root.iter("prov"):
        if prov in covered or not has_marker(prov):
            continue
        body = prov.find("prov.body")
        if body is None:
            continue
        children = [n for n in body if n.tag in ("subprov", "subprov.crosshead")]
        # A heading can be typeset as a plain, unnumbered subprov. Explicit
        # heading pairs locate the blocks even when the first heading is mistagged.
        if (children and text(children[0]).casefold() == "crown apology" and
                any(re.match(r"^(he |te )?whakapāha\b", text(n), re.I) for n in children[1:])):
            mid = next(i for i, n in enumerate(children) if
                       re.match(r"^(he |te )?whakapāha\b", text(n), re.I))
            add(prov, children[mid:], children[:mid], "apology headings", "subprov")
            continue
        sides = split(children, "subprov", any(n.tag.endswith("crosshead") for n in children))
        if sides:
            add(prov, *sides, "subprov")
        else:
            for sub in body.findall("subprov"):
                paragraphs = sub.findall("para")
                mi = [n for n in paragraphs if text(n).casefold().startswith("te reo māori")]
                en = [n for n in paragraphs if text(n).casefold().startswith("english")]
                if len(mi) == len(en) == 1 and all(n.find("label-para") is not None for n in mi + en):
                    add(sub, mi, en, "language headings inside one subsection")
            # Sometimes both language lists are inside a single subprov.
            for para in body.iter("para"):
                if para in covered:
                    continue
                children = [n for n in para if n.tag in ("label-para", "label-para.crosshead")]
                sides = split(children, "label-para")
                if sides:
                    add(para, *sides, "label-para")
    for node in root.iter():
        if node in covered:
            continue
        if node.tag == "para":
            items = node.findall("label-para")
            if (len(items) >= 4 and len(items) % 2 == 0
                    and all(marked(n) and label(n) for n in items[::2])
                    and all(not marked(n) and not label(n) for n in items[1::2])):
                add(node, items[::2], items[1::2], "alternating numbered and unnumbered paragraphs")
        if node.tag == "table" and has_marker(node):
            rows = [row.findall("entry") for row in node.iter("row")]
            if rows and all(len(r) == 3 and not text(r[1]) for r in rows):
                left, right = [r[0] for r in rows], [r[2] for r in rows]
                if sum(map(has_marker, left)) > sum(map(has_marker, right)):
                    add(node, left, right, "parallel table columns")
                    pairs[-1]["opposite_column_markers"] = [anchor(n) for e in right for n in e.iter()
                                                           if marked(n)]
        if node.tag in ("pursuant", "explnote", "subprov"):
            parts = [n for n in node if n.tag in ("para", "explnote.subhead2")]
            sides = split(parts, "para")
            if sides:
                add(node, *sides, "para")
    unpaired = []
    for n in serial:
        if not marked(n) or n in covered:
            continue
        cur = parents.get(n)
        while cur is not None and not marked(cur):
            cur = parents.get(cur)
        if cur is None:
            unpaired.append([anchor(n), key(n)])
    return dict(tags=tags, explicit=sum(tags.values()), pairs=pairs, undetermined=unpaired,
                outcome=("undetermined" if not pairs else
                         "differences" if any(r["differences"] for r in pairs) else "compared groups match"))


def build(corpus, out):
    docs = {}
    names = {r["version_id"]: r for r in records(corpus) if r["xml_path"]}
    files = inputs(corpus)
    for path in files:
        result = analyse(ET.parse(path).getroot())
        if result:
            m = names[path.stem]
            docs[m["work_id"]] = dict(title=m["title"], file=path.relative_to(corpus).as_posix(), **result)
    totals = Counter(r["outcome"] for r in docs.values())
    data = dict(files=len(files), instruments=len(docs), outcomes=totals,
                explicit=sum(d["explicit"] for d in docs.values()),
                pairs=sum(len(d["pairs"]) for d in docs.values()), per_instrument=docs)
    dump(out / "parity.json", data, compact=True)
    print(NOTICE, len(docs), totals)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--out", type=Path, default=Path("results/astra"))
    args = ap.parse_args()
    build(args.corpus, args.out)
