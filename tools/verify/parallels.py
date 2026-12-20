"""Structural checks only, never legal advice. Compare tagged runs, never translation quality."""
import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nzlaw.amend import text
from nzlaw.parity import LANG, MI, IGNORE, label, untagged_runs, value
from verify.corpus import NOTICE, dump, inputs, records

NODES = set("part subpart schedule head1 head2 head3 head4 head5 head6 prov subprov "
            "preamble-block label-para crosshead subprov.crosshead label-para.crosshead "
            "schedule.amendments.group1 schedule.amendments.group2 schedule.amendments.group3 "
            "def-para form entry explnote.subhead2".split())


def key(n):
    raw = label(n).strip('“”"()')
    if n.tag in ("part", "schedule"):
        raw = re.sub(r"^(?:āpitihanga|wāhanga)\s+", "", raw, flags=re.I)
        if raw.casefold() in {"whakaritenga ki te reo māori", "provisions in english"}:
            raw = "language heading"
    return (n.tag + " " + raw).strip()


CLASSES = ("numbered_structure", "paragraph_breaks", "headings", "empty_elements")


def heading(n):
    if n.tag.endswith("crosshead") or n.tag in ("heading", "explnote.subhead2") or n.tag.startswith("preamble.headlev"):
        return n.tag
    if n.tag == "subprov" and not label(n):
        content = text(n)
        if content and (content == text(n.find("para/text/emphasis")) or
                        content == text(n.find("heading")) or
                        content.casefold() in ("crown apology", "te reo māori", "english")):
            return "heading-only subprov"


def definition_key(n):
    """Sort by structural shape, ignoring translated text and alphabetical order."""
    children = [definition_key(c) for c in n if c.tag not in IGNORE and not heading(c)]
    if n.tag in NODES and label(n):
        return (key(n), tuple(child for child in children if child))
    return tuple(child for child in children if child)


def structure(nodes):
    """Collect siblings under the closest numbered ancestor, isolating layout."""
    groups = defaultdict(lambda: dict(numbers=[], headings=[], breaks=[], empty=[]))
    definitions = defaultdict(list)
    counts = Counter()

    def descend(n, path):
        if n.tag in IGNORE:
            return
        group = groups[path]
        position = len(group["numbers"])
        h = heading(n)
        if h:
            counts[h] += 1
            group["headings" if text(n) else "empty"].append([position, h])
            return
        if n.tag in NODES or n.tag == "para":
            counts[n.tag] += 1
        if n.tag in ("para", "subprov", "def-para") and not text(n) and not any(
                c.tag in ("graphic", "table", "figure", "eqn") for c in n.iter()):
            group["empty"].append([position, n.tag])
            return
        if n.tag == "def-para":
            definitions[path].append(n)
            return
        if n.tag in NODES and label(n):
            name = key(n)
            group["numbers"].append(name)
            path += ((name, group["numbers"].count(name)),)
        if n.tag == "para":
            group["breaks"].append(position)
        for child in n:
            descend(child, path)

    for n in nodes:
        descend(n, ())
    # Compare a multiset of definition shapes per enclosing provision. Equal
    # shapes use paragraph counts to make their comparison order-independent.
    while definitions:
        path, unordered = definitions.popitem()
        defs = sorted(unordered, key=lambda n: (
            repr(definition_key(n)), len(list(n.iter("para")))))
        groups[path]["definition_count"] = len(defs)
        for i, n in enumerate(defs, 1):
            sub = path + (("def-para", i),)
            for child in n:
                descend(child, sub)
    return groups, counts


def offset(x, y):
    if len(x) < 2 or len(x) != len(y):
        return
    labels = [re.fullmatch(r"(\S+) (\d+)", s) for s in x + y]
    if not all(labels) or len({m[1] for m in labels}) != 1:
        return
    a, b = [int(m[2]) for m in labels[:len(x)]], [int(m[2]) for m in labels[len(x):]]
    if all(v == u + 1 for side in (a, b) for u, v in zip(side, side[1:])):
        return b[0] - a[0]


def compare(left, right):
    a, ac = structure(left)
    b, bc = structure(right)
    differences = []

    def visit(p, q):
        site = "".join(f"/{name}#{i}" for name, i in p) or "/"
        first, second = a[p], b[q]
        x, y = first["numbers"], second["numbers"]
        shift = offset(x, y) if x != y else None
        if x != y:
            differences.append(dict(category="numbered_structure", path=site,
                                    reason="numbering offset" if shift else "label sequence",
                                    mi=x, en=y))
        for field, category in (("headings", "headings"), ("empty", "empty_elements"),
                                ("breaks", "paragraph_breaks")):
            u, v = first[field], second[field]
            if u != v and (field != "breaks" or x == y or shift):
                differences.append(dict(category=category, path=site, mi=u, en=v))
        m, e = first.get("definition_count", 0), second.get("definition_count", 0)
        if m != e:
            differences.append(dict(category="numbered_structure", reason="definition count",
                                    path=site, mi=m, en=e))
        for i in range(1, min(m, e) + 1):
            visit(p + (("def-para", i),), q + (("def-para", i),))
        seen = Counter()
        for i, name in enumerate(x):
            seen[name] += 1
            other = y[i] if shift else name
            if shift or seen[name] <= y.count(name):
                visit(p + ((name, seen[name]),), q + ((other, seen[name]),))

    visit((), ())
    return dict(mi=ac, en=bc, differences=differences)


def marked(node):
    return node.get(LANG) == MI


def has_marker(node):
    return any(marked(n) for n in node.iter())


def split(nodes, unit, allow_continuous=False):
    """A repeated leading number locates the boundary even with missing local tags."""
    units = [(i, n) for i, n in enumerate(nodes) if n.tag == unit and not heading(n)]
    if len(units) < 2:
        return
    numbered = [(i, n) for i, n in units if label(n)]
    repeats = [i for i, n in numbered if key(n) == key(numbered[0][1])]
    if len(repeats) == 2:
        pos = repeats[1]
        # An unnumbered dedication can follow the switch heading.
        if (pos >= 2 and not label(nodes[pos-1]) and nodes[pos-1].tag == unit
                and heading(nodes[pos-2]) and marked(nodes[pos-1]) == marked(nodes[pos])):
            pos -= 1
        while pos > 0 and heading(nodes[pos - 1]):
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
        while pos > 0 and heading(nodes[pos - 1]):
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


def analyse(root, capture=None):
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
        if capture is not None:
            capture(mi, en)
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
        children = [n for n in body if n.tag == "subprov" or heading(n)]
        switches = [(i, text(n).casefold()) for i, n in enumerate(children)
                    if heading(n) and text(n).casefold() in ("te reo māori", "english")]
        # "Te reo Māori" is also a topic within either run. A language
        # heading must start the group or introduce a fresh numbering run.
        switches = [(i, lang) for i, lang in switches if i == 0 or
                    next((label(n) for n in children[i+1:] if label(n)), "1") == "1"]
        if (len(switches) >= 2 and switches[0][0] == 0 and
                all(x[1] != y[1] for x, y in zip(switches, switches[1:]))):
            for i in range(0, len(switches) - 1, 2):
                start, lang = switches[i]
                mid, other = switches[i+1]
                end = switches[i+2][0] if i+2 < len(switches) else len(children)
                if lang != other:
                    sides = {lang: children[start:mid], other: children[mid:end]}
                    add(prov, sides["te reo māori"], sides["english"], "language headings", "subprov")
            continue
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
    classes = Counter(d["category"] for pair in pairs for d in pair["differences"])
    return dict(classes=classes, tags=tags, explicit=sum(tags.values()), pairs=pairs, undetermined=unpaired,
                outcome=("undetermined" if not pairs else
                         "differences" if any(r["differences"] for r in pairs) else "compared groups match"))


def treaty_headings(root):
    """Keep this title-based pairing separate from the tagged passage count."""
    pair, = [row for row in untagged_runs(root) if row.get("schedule") == "1"]
    headings = []
    for body in root.iter("conv.body"):
        for n in body.findall("head1"):
            if n.get("id") in pair["starts"]:
                title = n.find("heading")
                lang = next((a for el in (n, title) for k, a in el.attrib.items()
                             if k in {LANG, "lang", "language"}), None)
                headings.append(dict(id=n.get("id"), title=text(title), language=lang))
    if len(headings) != 2 or any(h["language"] is not None for h in headings):
        raise ValueError("Treaty heading evidence changed")
    return dict(work="act_public_1975_114", schedule=pair["schedule"],
                basis="Sibling head1 titles identify the two languages. Neither heading has a language attribute.",
                headings=headings)


def build(corpus, out):
    docs = {}
    treaty = None
    names = {r["version_id"]: r for r in records(corpus) if r["xml_path"]}
    files = inputs(corpus)
    for path in files:
        root = ET.parse(path).getroot()
        if names[path.stem]["work_id"] == "act_public_1975_114":
            treaty = treaty_headings(root)
        result = analyse(root)
        if result:
            m = names[path.stem]
            docs[m["work_id"]] = dict(title=m["title"], file=path.relative_to(corpus).as_posix(), **result)
    totals = Counter(r["outcome"] for r in docs.values())
    classes = {k: dict(instruments=sum(k in d["classes"] for d in docs.values()),
                       differences=sum(d["classes"][k] for d in docs.values())) for k in CLASSES}
    data = dict(classes=classes, files=len(files), instruments=len(docs), outcomes=totals,
                explicit=sum(d["explicit"] for d in docs.values()),
                pairs=sum(len(d["pairs"]) for d in docs.values()), per_instrument=docs, treaty=treaty)
    dump(out / "parity.json", data, compact=True)
    print(NOTICE, len(docs), totals)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--out", type=Path, default=Path("results/astra"))
    args = ap.parse_args()
    build(args.corpus, args.out)
