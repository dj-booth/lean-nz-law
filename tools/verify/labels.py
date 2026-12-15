"""Label evidence for missing links. A match never repairs the original href."""
import re
from xml.etree import ElementTree as ET

from nzlaw.amend import text
from verify.links import DELETED, enclosing, walk

HEADS = {f"head{i}" for i in range(1, 7)}
KINDS = {"section": "prov", "clause": "prov", "regulation": "prov", "form": "form",
         "schedule": "schedule", "part": "part", "article": "article", "convention": "conv", "subpart": "subpart"}
SHORT = {"r": "regulation", "cl": "clause", "s": "section", "sch": "schedule"}
UNIT = re.compile(r"^(sections?|clauses?|regulations?|forms?|schedules?|parts?|subparts?|articles?|"
                  r"convention|cl|r|s|sch)\b\.?\s*", re.I)
NUMBER = re.compile(r"^(\d+[A-Za-z]*(?:\.\d+)*)(?=\b|\()")


def parse(value):
    unit = UNIT.match(value)
    name = ""
    if unit:
        key = unit[1].lower()
        name = SHORT.get(key, key.rstrip("s"))
        value = value[unit.end():]
    number = NUMBER.match(value)
    return name, number[1].upper() if number else ""


def request(ref, stack):
    raw = text(ref)
    cite = enclosing(stack, "citation")
    phrase = text(cite) if cite is not None else raw
    unit, number = parse(raw)
    if not unit and number:
        unit = parse(phrase)[0]
    if not unit and number:
        # Separate citations may share the introducer, e.g. "Article 7 or 14".
        if cite is not None and len(stack) >= 2 and stack[-1] is cite:
            siblings = list(stack[-2])
            pos = siblings.index(cite)
            previous = siblings[pos-1] if pos else None
            if (previous is not None and previous.tag == "citation"
                    and (previous.tail or "").strip() in ("and", "or", ",")):
                unit = parse(text(previous))[0]
            elif pos == 0:
                unit = parse((stack[-2].text or "").strip())[0]
    schedule = re.search(r"\bschedule\s+(\d+[a-z]*)\b", phrase, re.I)
    return dict(text=raw, unit=unit, label=number,
                schedule=schedule[1].upper() if schedule else None)


def targets(root):
    for node, stack, _, _, deletion, block in walk(root, HEADS | set(KINDS.values()) | {"item"}):
        if block:
            continue
        raw = text(node.find("label"))
        unit, number = parse(raw)
        kind = node.tag
        if kind in HEADS:
            if unit not in ("article", "part", "clause", "schedule"):
                continue
            kind = KINDS[unit]
        schedule = enclosing(stack, "schedule")
        if kind == "item" and schedule is not None:
            kind = "prov"
        area = "body" if schedule is None else "schedule " + (parse(text(schedule.find("label")))[1] or "–")
        yield kind, number, dict(id=node.get("id"), tag=node.tag, scope=area,
                                 deleted=deletion in DELETED, deletion_status=deletion or None)


def match(query, candidates):
    unit, label = query["unit"], query["label"]
    matches, containers = [], {}
    for kind, number, target in candidates:
        if kind in ("schedule", "part", "subpart") and number:
            if (kind == "schedule" and number == query["schedule"]) or (
                    kind == unit and label == number and
                    (not query["schedule"] or target["scope"] == "schedule " + query["schedule"])):
                containers.setdefault((kind, number, target["scope"]), []).append(target)
        if kind != KINDS.get(unit) or label != number:
            continue
        if not number and unit not in ("schedule", "convention"):
            continue
        if unit != "schedule" and query["schedule"] and target["scope"] != "schedule " + query["schedule"]:
            continue
        if unit != "clause" and target["tag"] == "item":
            continue
        if unit in ("section", "regulation") and target["scope"] != "body":
            continue
        matches.append(target)
    result = dict(**query, matches=matches)
    reused = [dict(unit=k, label=n, scope=s, candidates=items)
              for (k, n, s), items in containers.items() if len(items) > 1]
    if matches and reused:
        result.update(status="ambiguous", label_reuse=reused)
    return result


def external_hint(path, ref, stack):
    return match(request(ref, stack), targets(ET.parse(path).getroot()))


def internal_hint(root, ref, stack):
    """Use local label evidence, retaining alternatives and mismatches of numbering scope."""
    query = request(ref, stack)
    hint = match(query, targets(root))
    cite = enclosing(stack, "citation")
    agreement = bool(re.search(r"\bof (?:the )?agreement\b", text(cite), re.I))
    convention = enclosing(stack, "conv") is not None
    for candidate in hint["matches"]:
        body = candidate["scope"] == "body"
        # An Act's body section and the clause of a scheduled agreement may
        # share a number. Neither that nor a nested schedule identifies intent.
        different = body and ((query["unit"] == "clause" and
                               (root.tag == "act" or agreement or convention)) or
                              (query["unit"] == "schedule" and convention))
        candidate["scope_differs"] = different
        if different:
            candidate["confidence"] = "probable"
    matches = hint["matches"]
    if hint.get("label_reuse"):
        status = "ambiguous"
    elif not matches:
        status = "no_match" if query["unit"] else "undetermined"
    elif all(t["scope_differs"] for t in matches):
        status = "probable"
    elif len(matches) > 1:
        status = "ambiguous"
    else:
        status = "label_match" if matches[0]["id"] else "label_without_id"
    return dict(hint, status=status)
