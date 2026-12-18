#!/usr/bin/env python3
"""Resolve host Arbortext occurrences from raw pair metadata and independently checked v3 targets."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import inputs
from verify.extract import DLM, PAIRS, is_reference, qname, scope
from verify.extract_report import INACTIVE, KINDS, resolve
from verify.extract_v3 import NAMES, files, records
from verify.v3_check import COMMIT, NOTICE, read, verify_tree

LINK = DLM + "link"
LINKS = {"atidlm:link", "resourcepair", "atidlm:resourcepair"}


def metadata(root):
    """Join at the enclosing link. A standalone resourcepair has its own ordinal."""
    links = {}
    ordinary = []
    ordinal = 0

    def visit(node, eligible, block, linked):
        nonlocal ordinal
        eligible, block = scope(node, eligible, block)
        if is_reference(node, linked):
            ordinal += 1
            host = eligible and block is None
            if node.tag == LINK or node.tag in PAIRS:
                pairs = [n for n in node.iter() if n.tag in PAIRS]
                if len(pairs) != 1:
                    raise ValueError("Missing or multiple resource pairs")
                kind = pairs[0].get(DLM + "markupType")
                href = pairs[0].get(DLM + "targetXmlId")
                if kind not in KINDS and kind != "amending-provision" or not href:
                    raise ValueError("Unclassified resource pair")
                links[ordinal] = (qname(node.tag), host, href, kind)
            elif node.tag in KINDS and host:
                ordinary.append(ordinal)
        for child in node:
            visit(child, eligible, block, linked or node.tag == LINK)

    visit(root, True, None, False)
    return links, ordinary


def collect(folder, corpus):
    paths = {p.name: p for p in inputs(corpus)}
    holders, statuses, pending, total = {}, {}, {}, Counter()
    for file, rows in files(records(folder)):
        name, root = file["file"], file["root_id"]
        statuses[root] = file["status"]
        xml_links, ordinary = metadata(ET.parse(paths.pop(name)).getroot())
        links, cross = {}, []
        for row in rows:
            if row["type"] == "id":
                key = row["id"]
                cls = ("non-target" if row["class"] == "non-target" else
                       "non-host" if row["scope"] == "non-host" else "host")
                holders[key] = holders.get(key, ()) + ((root, cls, sys.intern(row["status"])),)
            if row["type"] == "ref":
                if row["kind"] in LINKS:
                    links[row["ordinal"]] = (row["kind"], row["host"], row["href"], row["site_status"])
                    total["all " + row["kind"]] += 1
                if row["kind"] in KINDS and row["host"]:
                    cross.append(row["ordinal"])
        if (ordinary != cross or links.keys() != xml_links.keys() or
                any(links[i][:3] != entry[:3] for i,entry in xml_links.items())):
            raise ValueError("XML and v3 disagree in " + name)
        for i, (tag, host, href, kind) in xml_links.items():
            if host:
                total["host " + tag] += 1
                pending.setdefault(root, []).append((kind, href, links[i][3], not ordinary))
    if paths:
        raise ValueError("Missing instruments")
    return holders, statuses, pending, total


def measure(holders, statuses, pending, subset):
    kinds, placement, live, findings = Counter(), Counter(), Counter(), Counter()
    instruments, missing, missing_internal = set(), set(), set()
    external_targets = Counter()
    skipped = clear = flagged = 0
    breakdown = {name: Counter() for name in NAMES.values()}
    owners = {}
    for source, refs in pending.items():
        for kind, href, site, only in refs:
            if subset and not only:
                continue
            instruments.add(source)
            kinds[kind] += 1
            copies = holders.get(href, ())
            own = [item for item in copies if item[0] == source]
            if not copies:
                place, holder = "nowhere in the corpus", "none"
            else:
                if own:
                    place = "own instrument only" if len(copies) == 1 else "own instrument and others"
                else:
                    place = "one other instrument" if len(copies) == 1 else "several other instruments"
                _, cls, state = (own or copies)[0]
                holder = f"{cls}, {state}"
            placement[f"{kind} | {place} | {holder}"] += 1
            if kind == "amending-provision":
                skipped += 1
                continue
            if copies:
                owners[href] = tuple((root, state, href == root) for root, cls, state in copies if cls == "host")
            role = KINDS[kind]
            outcomes = resolve(owners, source, role, href)
            if role != "internal" and len(owners.get(href, ())) == 1:
                owner = owners[href][0][0]
                external_targets[owner] += 1
                if statuses[owner] == "repealed":
                    outcomes += ("instrument",)
            if "unverified" in outcomes:
                missing.add(href)
            elif outcomes:
                flagged += 1
                if href not in holders and role == "internal":
                    missing_internal.add(href)
            else:
                clear += 1
            for outcome in outcomes:
                name = NAMES[outcome]
                findings[name] += 1
                breakdown[name][role] += 1
                if site not in INACTIVE:
                    live[name] += 1
    return dict(instruments=len(instruments), entries=sum(kinds.values()), by_kind=kinds,
                excluded_amendment_links=skipped, read=sum(kinds.values())-skipped, clear=clear,
                references_with_findings=flagged, counts={name: findings[name] for name in NAMES.values()},
                live_sites={name: live[name] for name in NAMES.values()}, by_reference_kind=breakdown,
                distinct_unverified_ids=len(missing), distinct_missing_internal_ids=len(missing_internal),
                external_links_to_unique_host=sum(external_targets.values()), external_instruments=len(external_targets),
                placement=placement)


def audit(tree, folder, corpus):
    verify_tree(tree)
    expected = read(tree / "results/review/arbor-links.json")
    holders, statuses, pending, total = collect(folder, corpus)
    result = dict(commit=COMMIT, notice=NOTICE, files=len(statuses), checked_against_xml=total)
    for subset, key in ((False, "all_instruments"), (True, "those_instruments_only")):
        actual = measure(holders, statuses, pending, subset)
        delta = expected["read_as_references"][key]
        holder_table = ("those_instruments_" if subset else "") + "by_kind_place_and_holder"
        if (actual["placement"] != expected[holder_table] or
                actual["by_reference_kind"] != delta["by_reference_kind"] or
                actual["references_with_findings"] != delta["references_with_findings"] or
                any(actual[k][name] != source[name] for k, source in (("counts",delta), ("live_sites",delta["live_sites"]))
                    for name in NAMES.values())):
            raise ValueError("Different placement or outcomes for " + key)
        result[key] = actual
    for k, group, field in (("host_links", "all_instruments", "entries"),
                            ("instruments_with_host_links", "all_instruments", "instruments"),
                            ("host_links_in_those_instruments", "those_instruments_only", "entries"),
                            ("instruments_whose_host_cross_references_are_all_links",
                             "those_instruments_only", "instruments")):
        if expected[k] != result[group][field]:
            raise ValueError("Population drift for " + k)
    result["headline_differences"] = 0
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("tree", "folder", "corpus"):
        parser.add_argument(name, type=Path)
    print(json.dumps(audit(**vars(parser.parse_args())), indent=2, sort_keys=True))
