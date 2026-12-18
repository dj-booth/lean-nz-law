#!/usr/bin/env python3
"""Cross-check the pinned v3 writer, projections, XML facts and two guarded readers."""
import argparse
from collections import Counter
from itertools import zip_longest
import json
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.archives import tree_hash
from verify.corpus import inputs
from verify.extract import DLM, is_reference, scope
from verify.extract_context import GROUPS, GROUP_EXCLUSIONS
from verify.extract_io import encode, digest
from verify.extract_report import INACTIVE
from verify.extract_v3 import ADDED, files, lines, records

COMMIT = "1cdeb579d9e96f4f6a2ab9ca7bb8cfae359df31a"
TREE = "e3937864214f52b59340dc53f0b5b318f74275cd"
NOTICE = "Structural checks of published text. Not legal advice. Not an official version."


def read(path):
    return json.loads(path.read_bytes())


def verify_tree(tree):
    if tree_hash(tree).hex() != TREE:
        raise ValueError("Expected the unmodified 1cdeb57 archive")


def project(row, version):
    if row["type"] == "header":
        return dict(row, version=version)
    remove = ADDED.get(row["type"], set())
    return {k: v for k, v in row.items() if k not in remove and (version == 2 or k != "non_operative")}


def projections(work):
    counts = Counter()
    streams = (records(work / "v3"), lines(work / "v2"), lines(work / "v1"))
    for i, (row, v2, v1) in enumerate(zip_longest(*streams), 1):
        if not row or encode(project(row, 2)) != v2 or encode(project(row, 1)) != v1:
            raise ValueError(f"Projection mismatch at line {i}")
        counts[row["type"]] += 1
    return dict(rows=counts, compared_lines_per_version=sum(counts.values()), different_lines=0)


def xml_facts(root):
    """Walk separately from both writers. Align by document order including excluded IDs."""
    ended = root.get("terminated") or root.get("date.terminated")
    status = "in-force"
    if ended and ended != "nulldate":
        status = "repealed"
    elif root.get("stage") in {"prospective-consolidation", "not-in-force"}:
        status = "not-in-force"
    ids, titles = [], []

    def visit(node, state, eligible, block, group, cited, linked):
        tag = node.tag
        if state not in INACTIVE:
            deletion = node.get("deletion-status", state)
            state = {"revoked": "repealed", "spent": "expired"}.get(deletion, deletion)
        eligible, block = scope(node, eligible, block)
        group = (group and tag not in GROUP_EXCLUSIONS and node.get("quote", "0").strip() in {"", "0"}
                 and node.get("in.amend", "").lower() not in {"1", "yes", "true"})
        if node.get("id"):
            area = "non-host" if not eligible else "non-operative" if block else "host"
            if tag in GROUPS:
                area = "host" if group else "non-host"
            ids.append((node.get("id"), state, area))
        if tag == "citation":
            cited = []
            if node.get("jurisdiction") in {None, "", "nz"} and len(list(node.iter(tag))) == 1:
                cited = list(dict.fromkeys(n.get("href", "") for n in node.iter("leg-title")))
        if is_reference(node, linked):
            titles.append(cited if tag == "extref" else [])
        for child in node:
            visit(child, state, eligible, block, group, cited, linked or tag == DLM + "link")

    visit(root, "live", True, None, True, [], False)
    return status, ids, titles


def additions(folder, corpus):
    paths = {p.name: p for p in inputs(corpus)}
    scopes, statuses, titles = Counter(), Counter(), Counter()
    for doc, rows in files(records(folder)):
        status, ids, refs = xml_facts(ET.parse(paths.pop(doc["file"])).getroot())
        actual_ids, actual_refs = [], []
        for row in rows:
            if row["type"] == "id":
                actual_ids.append((row["id"], row["status"], row["scope"]))
                scopes[row["scope"]] += 1
            elif row["type"] == "ref":
                actual_refs.append(row["citation_titles"])
                titles[len(row["citation_titles"])] += 1
        if status != doc["status"] or actual_ids != ids or actual_refs != refs:
            raise ValueError("Added facts differ from XML in " + doc["file"])
        statuses[status] += 1
    if paths:
        raise ValueError("Missing file records")
    return dict(file_status=statuses, id_scope=scopes, reference_title_lengths=titles, differences=0)


def witness(tree):
    """Two accepted inputs with identical v3 bodies but distinct duplicate counts."""
    code = """
import json
from extract import document_rows
from nzlaw.parse_xml import parse_instrument
from nzlaw.faults import duplicate_labels
bodies, counts = [], []
for split in ("", "</entry><entry>"):
    raw = ('<act id="DLM1"><body><entry><prov id="DLM2"><label>1</label></prov>' + split +
           '<prov id="DLM3"><label>1</label></prov></entry></body></act>')
    doc = parse_instrument(raw, 'sample.xml', 'pco')
    bodies.append(document_rows(doc, None))
    counts.append(len(duplicate_labels([doc])))
print(json.dumps([bodies[0] == bodies[1], counts]))
"""
    result = json.loads(subprocess.check_output([sys.executable, "-B", "-c", code], cwd=tree / "tools"))
    if result != [True, [1, 0]]:
        raise ValueError("Changed duplicate scope witness")
    return dict(equal_v3_rows=result[0], groups_one_cell=result[1][0], groups_two_cells=result[1][1])


def check_counts(actual, report):
    """Require every recount field, including the exact keys of the breakdowns."""
    for section, value in actual.items():
        if section == "list_lengths" and section not in report:
            expected = {k: len(report[k]) for k in value}
        elif section == "reference_counts":
            expected = {k: report[section][k] for k in value}
            expected["by_kind"] = {
                tag: {k: row[k] for k in ("all", "host", "host_live_site", "non_operative")}
                for tag, row in expected["by_kind"].items()}
        elif section == "summary":
            expected = {k: report[section][k] for k in value}
            expected["live_sites"] = {k: expected["live_sites"][k] for k in value["live_sites"]}
            # Below-section designations have a separate population outside the recount.
            for table in (expected, expected["live_sites"]):
                for key in ("by_reference_kind", "by_site_status"):
                    if key in table:
                        table[key] = {k: v for k, v in table[key].items() if k != "subdivision_refs"}
        elif section == "non_operative":
            if "non_operative" not in report and "list_lengths" in report:
                continue
            checks = report[section]["if_read_as_host"]["checks"]
            expected = dict(if_read_as_host=dict(checks={k: checks[k] for k in value["if_read_as_host"]["checks"]}))
        else:
            expected = {k: report[section][k] for k in value}
        if expected != value:
            raise ValueError("Recount differs in " + section)


def compare(work, report):
    tree = work / "claude"
    verify_tree(tree)
    baseline = read(tree / "results/corpus/report-summary.json")
    original = read(tree / "results/extract/recount.json")
    observations = {}
    for name, args in (("astra", []), ("claude", ["--claude", tree])):
        cmd = [sys.executable, "-B", Path(__file__).with_name("extract_v3.py"), work / "v3", *args]
        run = json.loads(subprocess.check_output(cmd))
        data = run.pop("counts")
        observations[name] = run
        if name == "astra":
            counts = data
        elif data != original or counts != {k: data[k] for k in ("summary", "list_lengths",
                                                               "reference_counts", "non_operative")}:
            raise ValueError("Readers or committed recount disagree")
    full = read(report)
    labels = read(work / "xml-recount.json")["duplicate_labels_with_xml"]["host"]
    for reference in (baseline, full):
        check_counts(counts, reference)
        summary = reference["summary"]
        if labels != summary["duplicate_labels_by_kind"] or sum(labels.values()) != summary["duplicate_labels"]:
            raise ValueError("Duplicate group totals differ")
    if Counter(row["kind"] for row in full["duplicate_labels"]) != labels:
        raise ValueError("Duplicate list differs")
    diff = read(work / "diff/diff-summary.json")
    projection = read(work / "projection.json")
    if (any(diff["counts_all"].values()) or diff["files_with_diffs"] or
            dict(diff["both_matched_keys"], header=1) != projection["rows"]):
        raise ValueError("Astra v2 comparison differs")
    manifests = {}
    for version in (1, 2, 3):
        manifest = read(work / f"v{version}/manifest.json")
        if manifest["version"] != version or manifest["rows_by_type"] != projection["rows"]:
            raise ValueError("Unexpected manifest")
        if version > 1:
            expected = tree / "results/extract" / ("manifest.json" if version == 3 else "manifest-v2.json")
            if read(expected) != manifest:
                raise ValueError("Changed manifest")
        manifests[version] = len(manifest["shards"])
    return dict(notice=NOTICE, commit=COMMIT, tree=TREE, full_report_sha256=digest(report.read_bytes()),
                projections=projection, shards=manifests, parser_revision=manifest["parser_revision"],
                xml_fields=read(work / "additions.json"),
                astra_v2=dict(matched=diff["both_matched_keys"], differences=sum(diff["counts_all"].values()),
                              agreement=diff["agreement"]),
                v3_only=dict(readers=observations, counts=counts, differences=0, duplicate_labels=None),
                duplicates_with_xml=dict(total=sum(labels.values()), by_kind=labels, differences=0,
                                         counterexample=witness(tree)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("task", choices=["projection", "additions", "compare"])
    parser.add_argument("source", type=Path, nargs="?", help="corpus for additions, full report for compare")
    args = parser.parse_args()
    if args.task == "projection":
        result = projections(args.work)
    elif args.task == "additions":
        result = additions(args.work / "v3", args.source)
    else:
        result = compare(args.work, args.source)
    print(json.dumps(result, indent=2, sort_keys=True))
