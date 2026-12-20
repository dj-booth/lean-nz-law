"""Find ambiguous Schedule and Part numbers without repairing links. Structural checks only, not legal advice."""
import argparse
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.amend import text
from verify.corpus import NOTICE, compare_reports, dump, pages
from verify.duplicates import number
from verify.labels import HEADS, external_hint, internal_hint, request
from verify.links import DELETED, Index, enclosing, source_scope, walk

AMEND_GROUPS = {f"schedule.amendments.group{i}" for i in range(1, 4)}
CONTAINERS = {"schedule", "part"} | HEADS | AMEND_GROUPS
UNIT = re.compile(r"^(schedule|part)\s+(.+)$", re.I)
CITED = re.compile(r"\b(schedules?|sch|parts?|pt)\b\.?\s+([0-9]+[a-z]*(?:\.\d+)*|[a-z]{1,3})\b", re.I)
LABEL = re.compile(r"(?:[0-9]+[a-z]*(?:\.\d+)*|[a-z]{1,3})", re.I)


def container(n):
    raw = text(n.find("label"))
    if n.tag in {"part", "schedule"}:
        key = number(n)
        if key and key.casefold() not in {"schedule", "part"}:
            return n.tag, key.upper()
    elif n.tag in HEADS | AMEND_GROUPS:
        m = UNIT.fullmatch(raw)
        if m:
            return m[1].lower(), m[2].upper()
        if n.tag == "schedule.amendments.group1" and LABEL.fullmatch(raw):
            return "part", raw.upper()


def history(node):
    return [dict(id=n.get("id"), excerpt=text(n)[:250])
            for notes in node if notes.tag in {"notes", "history", "history-note"}
            for n in notes.iter("history-note")]


def collect(root, work):
    """Use the actual parent instance. Identically numbered schedules are distinct parents."""
    slots, identities, groups = defaultdict(list), {}, []
    serial = {node: i for i, node in enumerate(root.iter(), 1)}
    for node, stack, lang, _, deleted, block in walk(root, CONTAINERS):
        if block and not (node.tag in AMEND_GROUPS and block == "schedule.amendments"):
            continue
        key = container(node)
        if not key:
            continue
        parent = next((a for a in reversed(stack) if a in identities), None)
        kind, label = key
        identities[node] = key
        inherited = next((a for a in stack if a.get("deletion-status") in DELETED), None)
        item = dict(id=node.get("id"), tag=node.tag, position=serial[node], language=lang,
                    heading=text(node.find("heading"))[:180], status=deleted or "live",
                    own_status=node.get("deletion-status"), history=history(node))
        if inherited is not None:
            item["inherited_from"] = dict(id=inherited.get("id"), history=history(inherited))
        slots[parent, kind, label].append((node, item))
    for (parent, kind, label), items in slots.items():
        if len(items) < 2 or not any(item["status"] in DELETED for _, item in items):
            continue
        scope = dict(kind="work")
        if parent is not None:
            scope = dict(kind=identities[parent][0], label=identities[parent][1],
                         id=parent.get("id"), position=serial[parent])
        groups.append(dict(work=work, kind=kind, label=label, scope=scope,
                           candidates=[item for _, item in items]))
    return groups


def mentioned(ref, stack):
    """Read the reference, its unit introducer and attached 'of Schedule' qualifiers."""
    query = request(ref, stack)
    words = query["text"]
    # Keep this reference's adjacent text separate from any sibling reference.
    if stack:
        siblings = list(stack[-1])
        i = siblings.index(ref)
        before = (siblings[i-1].tail if i else stack[-1].text) or ""
        prefix = re.search(r"\b(?:schedules?|sch|parts?|pt)\.?\s*$", before, re.I)
        if prefix:
            words = prefix[0] + words
        after = re.match(r"\s*(?:of|in)\s+(?:the\s+)?(?:schedules?|sch|parts?|pt)\.?\s+"
                         r"(?:\d+[a-zA-Z]*|[A-Z]{1,3})\b", ref.tail or "", re.I)
        if after:
            words += after[0]
    found = set()
    for match in CITED.finditer(words):
        kind = "part" if match[1].lower().startswith("p") else "schedule"
        found.add((kind, match[2].upper()))
        if match[1].lower().endswith("s"):
            tail = words[match.end():]
            while tail:
                item = re.match(r"\s*(?:,\s*(?:(?:and|or)\s+)?|(?:and|or|to)\s+)"
                                r"([0-9]+[a-zA-Z]*(?:\.\d+)*|[A-Z]{1,3})\b", tail)
                if not item:
                    break
                found.add((kind, item[1].upper()))
                tail = tail[item.end():]
    if query["unit"] in {"part", "schedule"} and query["label"]:
        found.add((query["unit"], query["label"]))
    if query["schedule"]:
        found.add(("schedule", query["schedule"]))
    return found


def matches(group, keys, stack, external):
    if (group["kind"], group["label"]) not in keys:
        return False
    parent = group["scope"]
    if group["kind"] == "part":
        sched = {label for kind, label in keys if kind == "schedule"}
        if sched:
            return parent["kind"] == "schedule" and parent["label"] in sched
        if parent["kind"] == "schedule":
            here = enclosing(stack, "schedule")
            return (not external and here is not None and here.get("id") == parent.get("id")
                    and number(here).upper() == parent["label"])
    return True


def findings(index, source, root, by_work):
    ordinals = Counter()
    for ref, stack, _, _, deleted, block in walk(root, {"extref", "intref"}):
        ordinals[ref.tag] += 1
        external = ref.tag == "extref"
        outcome, owner, basis = index.resolve(source, ref, stack)
        if not external:
            owner = source
        elif not owner and basis not in {"url", "multiple_targets"}:
            owner, basis = index.cited(stack)
        if owner not in by_work:
            continue
        keys = mentioned(ref, stack)
        for group_id, group in by_work[owner]:
            if not matches(group, keys, stack, external):
                continue
            mode = "ID present" if basis in {"id", "unique_nonembedded"} else "label only"
            detail = {}
            if mode == "label only" and outcome.startswith("truly_absent"):
                hint = (external_hint(index.files[owner], ref, stack) if external else
                        internal_hint(root, ref, stack))
                detail["label_matches"] = [m["id"] for m in hint["matches"]]
            yield dict(group=group_id, source=source, kind=ref.tag, ordinal=ordinals[ref.tag],
                       scope=source_scope(block, deleted), id=ref.get("id"), href=ref.get("href"),
                       text=text(ref)[:160], mode=mode, basis=basis, outcome=outcome,
                       label_status="ambiguous", **detail)


def build(corpus, out):
    index = Index(corpus)
    groups, by_work = [], defaultdict(list)
    for work, path in index.files.items():
        for group in collect(ET.parse(path).getroot(), work):
            groups.append(group)
            by_work[work].append((len(groups), group))
    rows = []
    for source, path in index.files.items():
        rows.extend(findings(index, source, ET.parse(path).getroot(), by_work))
    result = dict(files=len(index.files), works=len(by_work), groups=Counter(g["kind"] for g in groups),
                  candidates=sum(len(g["candidates"]) for g in groups),
                  comparisons=Counter(" / ".join([r["scope"], r["kind"], r["mode"]]) for r in rows),
                  containers=pages(out, "reuse-containers", (dict(group=i, **g) for i, g in enumerate(groups, 1))),
                  references=pages(out, "reuse-references", rows))
    dump(out / "reuse.json", result)
    print(NOTICE, result)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out", type=Path, default=ROOT / "results/astra")
    args = ap.parse_args()
    if args.check:
        with tempfile.TemporaryDirectory() as tmp:
            build(args.corpus, Path(tmp))
            compare_reports(Path(tmp), args.out, "reuse")
    else:
        build(args.corpus, args.out)


if __name__ == "__main__":
    main()
