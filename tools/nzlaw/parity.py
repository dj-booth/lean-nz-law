"""Independent comparisons of parallel XML structure. Never compare translations."""
from __future__ import annotations

import itertools
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter

LANG = "{http://www.w3.org/XML/1998/namespace}lang"
MI = "mi-NZ"
WORDS = set("te ngā nga ko o e ki kei ka he me i a mō mo mā ma nā na nō no hei kia "
            "tēnei tenei taua tēnā tētahi tetahi hoki kua ai aua ana ngāna rā anō nei".split())
ENGLISH = set("the of to and in is that shall must or for with by an on this are".split())
WORD = re.compile(r"[^\W\d_]+")
ORDINAL = {"first": "1", "second": "2", "third": "3",
           "tuatahi": "1", "tuarua": "2", "tuatoru": "3"}
STRUCTURE = {"preamble-block", "part", "subpart", "schedule", "prov", "subprov", "label-para",
             "crosshead", "label-para.crosshead", "head1", "head2", "head3", "head4", "head5"}
IGNORE = {"notes", "history", "history-note", "contents", "footnote", "editorial-note"}
KINDS = ("prov", "subprov", "label-para", "para")


def prose_mi(text):
    """High-specificity paragraph screen, including historical macron-free text."""
    if len(text) < 45:
        return False
    words = WORD.findall(unicodedata.normalize("NFC", text).casefold())
    if len(words) < 18:
        return False
    hits = [word for word in words if word in WORDS]
    return (len(set(hits)) >= 5 and len(hits) / len(words) >= 0.35
            and sum(word in ENGLISH for word in words) / len(words) <= 0.08
            and any(word in hits for word in ("te", "ngā", "nga", "ko")))


def value(node, key):
    child = node.find(key)
    return "" if child is None else " ".join("".join(child.itertext()).split())


def label(node):
    raw = unicodedata.normalize("NFC", value(node, "label"))
    raw = re.sub(r"^(?:te āpitihanga|schedule|te wāhanga|part)\s+", "", raw, flags=re.I)
    if node.tag in ("schedule", "part"):
        prefix = "āpitihanga" if node.tag == "schedule" else "wāhanga"
        raw = re.sub("^" + prefix + r"\s+", "", raw, flags=re.I)
    return ORDINAL.get(raw.lower().split()[-1], raw) if raw else ""


def shape(nodes):
    """Ordered records with parent paths. Count prose separately per numbered unit."""
    records = []
    counts = Counter()

    def walk(el, trail, record):
        if el.tag in IGNORE:
            return
        if el.tag in STRUCTURE:
            trail = trail + (el.tag + " " + label(el),)
            heading = bool(value(el, "heading"))
            if el.tag.endswith("crosshead"):
                heading = bool("".join(el.itertext()).strip())
            record = [trail, heading, 0]
            records.append(record)
        if el.tag == "para" and record is not None:
            record[2] += 1
        counts[el.tag] += 1
        for child in el:
            walk(child, trail, record)

    for node in nodes:
        walk(node, (), None)
    return records, [counts[k] for k in KINDS]


def compare(name, mi, en, result):
    left, mc = shape(mi)
    right, ec = shape(en)
    result["pairs"][name] = {"mi": mc, "en": ec,
                             "headings": [sum(x[1] for x in rows) for rows in (left, right)]}
    findings = result["findings"]
    def children(rows):
        groups = {}
        for path, _, _ in rows:
            groups.setdefault(path[:-1], []).append(path[-1])
        return groups

    first, second = children(left), children(right)
    for parent in dict.fromkeys([*first, *second]):
        a, b = first.get(parent, []), second.get(parent, [])
        if a != b:
            findings.append(f"{name} numbering/order or count at {'/'.join(parent) or 'root'} "
                            f"{len(a)}/{len(b)}")
    # Match by path plus occurrence, so one omission doesn't shift every later comparison.
    def index(rows):
        seen = Counter()
        for path, heading, paragraphs in rows:
            seen[path] += 1
            yield (path, seen[path]), (heading, paragraphs)

    by_path = dict(index(right))
    for key, (heading, paragraphs) in index(left):
        if key not in by_path:
            continue
        other_heading, other_count = by_path[key]
        site = name + " " + "/".join(k for k in key[0] if k != name)
        if heading != other_heading:
            findings.append(site + " heading present on one side")
        if paragraphs != other_count:
            findings.append(f"{site} para {paragraphs}/{other_count}")


def treaty(schedule, result):
    """Two language runs inside one convention. The headings are in English."""
    nodes = schedule.findall(".//conv.body/head1")
    english = [i for i, n in enumerate(nodes) if "in english" in value(n, "heading").lower()]
    maori = [i for i, n in enumerate(nodes) if re.search("in m[aā]ori", value(n, "heading"), re.I)]
    if not english and not maori:
        return
    if len(english) != 1 or len(maori) != 1:
        result["findings"].append("convention language heading missing or repeated")
        return
    start, mid = sorted((english[0], maori[0]))
    groups = {start: nodes[start:mid], mid: nodes[mid:]}
    en, mi = groups[english[0]], groups[maori[0]]
    name = "schedule " + label(schedule)
    result["layout"].append("convention " + ("en-mi" if start == english[0] else "mi-en"))
    compare(name + " articles", [x for x in mi if label(x)], [x for x in en if label(x)], result)
    # Signatures and closing matter use different containers. Compare the
    # opening paragraphs separately from the labelled articles.
    mc, ec = len(mi[0].findall("para")), len(en[0].findall("para"))
    if mc != ec:
        result["findings"].append(f"{name} opening para {mc}/{ec}")


def analyse(root):
    tags = Counter()
    hits = []

    def visit(node, lang="", place=""):
        direct = node.get(LANG)
        if direct == MI:
            tags[node.tag] += 1
        lang = direct or lang
        if node.tag in ("prov", "schedule", "preamble"):
            place = (place + "/" if place else "") + node.tag + " " + label(node)
        if node.tag in ("text", "sig.para") and lang != MI:
            if prose_mi(" ".join(node.itertext())):
                hits.append(place.strip() or "other")
        for c in node:
            visit(c, lang, place)

    visit(root)
    result = dict(tags=dict(tags), explicit=sum(tags.values()), hits=dict(Counter(hits)),
                  heuristic=len(hits), layout=[], pairs={}, findings=[], schedule_tags={})
    if not tags and not hits:
        return result

    def parallel(name, nodes):
        sides = [n.get(LANG, root.get(LANG, "en-NZ")) == MI for n in nodes]
        if not any(sides):
            return
        runs = ["mi" if k else "en" for k, _ in itertools.groupby(sides)]
        layout = "-".join(runs) if len(runs) <= 4 else f"{len(runs)} runs"
        result["layout"].append(name + " " + layout)
        mi = [n for n, side in zip(nodes, sides) if side]
        en = [n for n, side in zip(nodes, sides) if not side]
        if name == "body":
            compare(name, mi, en, result)
            return
        if [label(n) for n in mi] != [label(n) for n in en]:
            result["findings"].append("schedule numbering/order or count")
        for m, e in zip(mi, en):
            key = "schedule " + label(m)
            compare(key, [m], [e], result)
            result["schedule_tags"][key] = dict(Counter(
                p.get(LANG, "unmarked") for p in m.iter("prov")))

    body = root.find("body")
    if body is not None:
        parallel("body", [n for n in body if n.tag in STRUCTURE])
    blocks = root.findall(".//preamble/preamble-block")
    if len(blocks) == 2 and "preamble" in hits:
        flags = [any(prose_mi(" ".join(t.itertext())) for t in b.iter("text")) for b in blocks]
        if flags.count(True) == 1:
            result["layout"].append("preamble " + ("mi-en" if flags[0] else "en-mi"))
            compare("preamble", [blocks[flags.index(True)]], [blocks[flags.index(False)]], result)
    schedules = root.findall(".//schedule")
    parallel("schedules", schedules)
    for schedule in schedules:
        treaty(schedule, result)
    if not result["pairs"]:
        result["layout"].append("local passages only")
    return result


def scan(path):
    return analyse(ET.parse(path).getroot())


def ordered_structure(nodes):
    """Preorder structural labels with depth. Preserve repetitions and source order."""
    counts, labels = Counter(), []
    def descend(node, level):
        if node.tag in IGNORE:
            return
        if node.tag in STRUCTURE | {"head6", "form", "item", "entry", "def-para",
                                   "schedule.amendments.group1", "schedule.amendments.group2",
                                   "schedule.amendments.group3", "explnote.subhead2", "para"}:
            counts[node.tag] += 1
            if label(node):
                labels.append([level, node.tag, label(node)])
                level += 1
        for child in node:
            descend(child, level)
    for n in nodes:
        descend(n, 0)
    return dict(counts=counts, labels=labels)


def alignment(mi, en):
    left, right = ordered_structure(mi), ordered_structure(en)
    a, b = left["labels"], right["labels"]
    order = ("same" if a == b else "reordered" if sorted(a) == sorted(b) else "different labels")
    return dict(mi=left, en=right, order=order, same_counts=left["counts"] == right["counts"])


def untagged_runs(root):
    """Look for paired language headings in convention text and two-part preambles."""
    for s in root.iter("schedule"):
        for body in s.iter("conv.body"):
            groups = body.findall("head1")
            starts = [(i, m[1].casefold() == "english") for i, n in enumerate(groups)
                      if (m := re.search(r"\bin (english|m[aā]ori)\b", value(n, "heading"), re.I))]
            if len(starts) != 2 or starts[0][1] == starts[1][1]:
                continue
            (first, lang), (second, _) = starts
            sides = {lang: groups[first:second], not lang: groups[second:]}
            if any(n.get(LANG) == MI for group in groups for n in group.iter()):
                continue
            mi, en = sides[False], sides[True]
            articles = [[n for n in side if label(n)] for side in (mi, en)]
            yield dict(site=s.get("id"), schedule=label(s), basis="convention language headings",
                       opening_paragraphs=[len(n[0].findall("para")) for n in (mi, en)],
                       original_labels=[[value(n, "label") for n in side] for side in articles],
                       starts=[n[0].get("id") for n in (mi, en)], **alignment(*articles))
    for pre in root.iter("preamble"):
        blocks = pre.findall("preamble-block")
        if len(blocks) != 2 or any(n.get(LANG) == MI for n in pre.iter()):
            continue
        signs = [any(prose_mi(" ".join(t.itertext())) for t in b.iter("text")) for b in blocks]
        if sum(signs) == 1:
            mi, en = [blocks[signs.index(k)] for k in (True, False)]
            yield dict(site=pre.get("id"), basis="paired preamble and prose screen",
                       starts=[mi.get("id"), en.get("id")], **alignment([mi], [en]))
