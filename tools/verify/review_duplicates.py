"""Rejoin Claude's numbering findings to source XML. Structural checks only, never legal advice."""
import json
import re
from pathlib import Path
from typing import NamedTuple
from collections import Counter, defaultdict
from xml.etree import ElementTree as ET

from verify.corpus import NOTICE
from verify.links import walk
from verify.pilot_review import host, status, work


class Member(NamedTuple):
    node: ET.Element
    position: int
    label: str
    lang: str
    status: str
    ancestors: tuple


def raw_members(root):
    """Independent document-order join. Empty IDs may occur more than once."""
    serial = {n: i for i, n in enumerate(root.iter(), 1)}
    for node, stack, lang, _, deleted, _ in walk(root, {"prov", "subprov", "label-para"}):
        label = node.find("label")
        number = "" if label is None else " ".join("".join(label.itertext()).replace("\ufeff", "").split())
        if not number and not (node.tag == "prov" and node.get("id")):
            continue
        if host(stack + [node]):
            yield Member(node, serial[node], number, lang, status(deleted), tuple(n.tag for n in stack))


def join(root, document):
    members = list(raw_members(root))
    assert len(members) == document["provisions"], document["rows"][0]["instrument_title"]
    for row in document["rows"]:
        group = [members[i] for i in row["members"]]
        assert [m.node.get("id", "") for m in group] == row["ids"]
        assert [m.status for m in group] == row["statuses"]
        assert {m.lang for m in group} == {row["lang"]}
        assert all(not m.label or row["path"] == m.label or row["path"].endswith("/" + m.label)
                   for m in group)
        yield row, group


def classify(group):
    ancestry = {tag for m in group for tag in m.ancestors}
    if any(re.match(r"^(?:[*†‡]|[□•—–-]$)", m.label) for m in group):
        return "note-mark"
    for tag in ("form", "explnote", "schedule"):
        if tag in ancestry:
            return tag
    return "body" if all("body" in m.ancestors for m in group) else "other"


def reconcile(group, within):
    """Partition by the first criterion that puts a live group outside C4."""
    if any(m.node.tag != "prov" for m in group):
        return "includes subprov or label-para"
    if any(not m.label for m in group):
        return "unlabelled provision"
    if tuple(m.position for m in group) in within:
        return "C4 within language"
    if all(m.label == "Clause" for m in group):
        return "generic Clause heading"
    return "different numbering scope or alternatives"


def analyse(data, corpus, pilot, report, results):
    c4 = json.loads((results / "duplicates.json").read_bytes())
    sample = json.loads((results.parents[1] / "fixtures/astra/duplicate-checks.json").read_bytes())
    assert sample["notice"] == data["notice"] == NOTICE
    manual = {(work_id, start): (verdict, reason) for work_id, start, verdict, reason in sample["rows"]}
    within = defaultdict(set)
    for key, rows in c4["per_instrument"].items():
        for _, kind, _, _, by_lang in rows:
            if kind == "within_language":
                within[key].update(tuple(r[1] for r in values) for values in by_lang.values())
    pilot_names = {p.name for p in pilot.glob("*.xml")}
    kinds = Counter({key: 0 for key in ("live", "reused-after-repeal", "all-repealed", "parallel-text")})
    small = kinds.copy()
    sources, counts, bridge, checked = defaultdict(set), Counter(), Counter(), Counter()
    live, matched, pilot_rows = [], set(), []
    for name, document in sorted(data["affected"].items()):
        key = work(Path(name))
        root = ET.parse(corpus / name).getroot()
        for row, group in join(root, document):
            kind = row["kind"]
            kinds[kind] += 1
            if Path(name).name in pilot_names:
                small[kind] += 1
                pilot_rows.append({k: v for k, v in row.items() if k != "members"})
            if kind != "parallel-text":
                active = sum(m.status not in ("expired", "repealed") for m in group)
                assert kind == ("live" if active >= 2 else "reused-after-repeal" if active else "all-repealed")
            if kind != "live":
                continue
            cause = classify(group)
            sources[cause].add(name)
            counts[cause] += 1
            c4_reason = reconcile(group, within.get(key, ()))
            bridge[c4_reason] += 1
            positions = [m.position for m in group]
            if c4_reason == "C4 within language":
                matched.add((key, tuple(positions)))
            record = dict(file=name, positions=positions, path=row["path"], scope=row["scope"],
                          tags=sorted({m.node.tag for m in group}), cause=cause, c4=c4_reason)
            check = manual.pop((key, positions[0]), None)
            if check:
                decision, reason = check
                checked[decision] += 1
                record.update(assessment=decision, basis=reason, title=row["instrument_title"],
                              excerpts=[" ".join(" ".join(m.node.itertext()).split())[:125] for m in group[:2]])
            live.append(record)
    assert not manual and sum(checked.values()) == len(sample["rows"])
    assert matched == {(key, positions) for key, groups in within.items() for positions in groups}
    assert small == report["summary"]["duplicate_labels_by_kind"]
    def canonical(rows):
        return sorted(json.dumps(r, sort_keys=True) for r in rows)

    assert canonical(pilot_rows) == canonical(report["duplicate_labels"])
    return dict(files=data["files"], refused=data["refused"], pilot=small, corpus=kinds,
                causes=counts, files_by_cause={k: len(v) for k, v in sources.items()},
                c4_bridge=bridge, live_files=len({r["file"] for r in live}),
                assessments=checked, live=live)
