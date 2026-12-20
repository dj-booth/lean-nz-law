#!/usr/bin/env python3
"""Outer join two extracts of the same version. Missing means absent from Claude."""
import argparse
from collections import Counter, defaultdict
from itertools import groupby
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nzlaw.amend import text
from verify.corpus import NOTICE, inputs
from verify.extract import DLM, NON_OPERATIVE, PROVISIONS, is_reference, qname
from verify.extract_adapter import REVISION as ADAPTER_REVISION
from verify.extract_io import Shards, read_rows, validate_fields

ACCEPTANCE = "accepted-by-one-only"
LANGUAGE = "language record differs"
UNKNOWN = "unclassified"
GAP = "adapter-gap"
SCOPE = "scope-choice"
DISAGREEMENT = "true-disagreement"
CAUSES = (GAP, SCOPE, DISAGREEMENT)
FIELDS = {
    "file": {"file metadata differs": ("work", "root", "root_id", "root_lang", "lang", "reasons")},
    "id": {"id kind differs": ("kind",), "id class differs": ("class",)},
    "provision": {
        "provision identity differs": ("id", "kind"),
        "provision label differs": ("label", "path"),
        "provision status differs": ("status", "deletion-status"),
        "provision host differs": ("host",),
        "provision language differs": ("lang",),
    },
    "ref": {
        "ref href differs": ("href",), "ref kind differs": ("kind",),
        "ref host differs": ("host",), "ref id differs": ("ref_id",),
        "ref site differs": ("site_id", "site_status"),
    },
    "note": {
        "note identifiers differ": ("identifiers",), "note provision differs": ("provision_id",),
        "note titles differ": ("titles",), "note dates differ": ("dates",),
    },
    "lang": {LANGUAGE: ("id", "kind", "lang")},
}
CLASSES = ([ACCEPTANCE] + [kind + suffix for kind in ("id", "provision", "ref", "note")
                           for suffix in (" missing", " extra")] +
           [label for fields in FIELDS.values() for label in fields] + [UNKNOWN])

HEADER_FIELDS = {"type", "format", "version", "parser", "parser_revision", "corpus_files"}
ROW_FIELDS = {kind: {"type", "ordinal", "file"}.union(*fields.values()) for kind, fields in FIELDS.items()}
ROW_FIELDS["file"].add("accepted")
for record in ("id", "note"):
    ROW_FIELDS[record].add("id")


V2_FIELDS = {kind: {"non_operative"} for kind in ("provision", "ref")}


def classes(version):
    return CLASSES + ([kind + " non_operative differs" for kind in V2_FIELDS] if version == 2 else [])


def validated_rows(rows, source, version=1):
    # Validate before grouping or comparing. Both inputs can have the same typo.
    for line, row in enumerate(rows, 2):
        kind = row.get("type") if isinstance(row, dict) else None
        if not isinstance(kind, str) or kind not in ROW_FIELDS:
            raise ValueError(f"Unknown record type in {source} at line {line}")
        required = ROW_FIELDS[kind]
        scoped = version == 2 and kind in V2_FIELDS
        if scoped:
            required = required | V2_FIELDS[kind]
        validate_fields(row, required, f"{source} line {line} ({kind})")
        if scoped and (type(row["host"]) is not bool or type(row["non_operative"]) is not bool
                       or (row["host"] and row["non_operative"])):
            raise ValueError(f"Invalid host/non_operative flags in {source} at line {line}")
        yield row


def counts(version):
    return Counter(dict.fromkeys(classes(version), 0))


def cause_counts():
    return Counter(dict.fromkeys(CAUSES, 0))


def cause(label, fields, left, right, adapter, refused):
    """Only the reviewed normalized projection gets exceptions to a direct comparison."""
    if not adapter:
        return DISAGREEMENT
    if refused:
        # No normalized document was produced for the unread-href refusal.
        if label == ACCEPTANCE or (left is None and right is not None):
            return GAP
        return DISAGREEMENT
    if left is None and label in (LANGUAGE, "note missing"):
        return GAP
    if left is None or right is None:
        return DISAGREEMENT
    if fields == ["root_lang"] and left["root_lang"] == "en-NZ" and right["root_lang"] is None:
        return SCOPE
    if fields == ["path"]:
        short, full = left["path"], right["path"]
        if short and len(short) < len(full) and full[-len(short):] == short:
            return SCOPE
    # extract_review independently checks all such rows against XML ancestry.
    if fields == ["host"] and left["host"] is True and right["host"] is False:
        return SCOPE
    if fields in (["site_id"], ["provision_id"]):
        return GAP
    if fields == ["identifiers"] and not (Counter(left["identifiers"]) - Counter(right["identifiers"])):
        return GAP
    if fields in (["titles"], ["dates"]):
        field, = fields
        if left[field] == right[field][:len(left[field])]:
            return GAP
    return DISAGREEMENT


def nonoperative_sites(path):
    """Locate only the four reviewed host exclusions by document ordinal and identity."""
    order, sites = Counter(), {}

    def visit(node, context, in_link):
        if not context:
            if node.tag in NON_OPERATIVE:
                context = node.tag
            elif node.get("skeleton") == "yes":
                context = "skeleton=yes"
        kind = None
        if is_reference(node, in_link):
            kind = "ref"
        elif node.tag in PROVISIONS and (node.tag == "prov" or text(node.find("label"))):
            kind = "provision"
        if kind:
            order[kind] += 1
            if context:
                sites[kind, order[kind], qname(node.tag), node.get("id") or None] = context
        for child in node:
            visit(child, context, in_link or node.tag == DLM + "link")

    visit(ET.parse(path).getroot(), None, False)
    return sites


def core_difference(kind, fields):
    if kind == "id":
        return True
    if kind in ("provision", "ref"):
        return not fields or bool(set(fields) - {"path", "host", "site_id"})
    return False


def files(rows, header):
    """Check order, file population and unique per-type ordinals before joining."""
    previous = ""
    seen = 0
    for name, group in groupby(rows, lambda r: r["file"]):
        if not name or name <= previous:
            raise ValueError("Unsorted or repeated file " + name)
        indexed = {}
        occurrences = Counter()
        prior = ("", 0)
        for row in group:
            kind = row["type"]
            order = kind, row["ordinal"]
            if kind not in FIELDS or order <= prior or type(order[1]) is not int or order[1] <= 0:
                raise ValueError("Unknown or unordered record in " + name)
            prior = order
            key = row["ordinal"]
            if kind in ("id", "note"):
                ident = row["id"]
                occurrences[kind, ident] += 1
                key = (ident, occurrences[kind, ident])
            elif kind == "file":
                key = 1
                if (kind, key) in indexed or type(row["accepted"]) is not bool:
                    raise ValueError("Duplicate or invalid file row " + name)
            indexed[kind, key] = row
        if ("file", 1) not in indexed:
            raise ValueError("No file row for " + name)
        previous = name
        seen += 1
        yield name, indexed
    if header["corpus_files"] != seen:
        raise ValueError("Header file count differs from input")


def open_extract(source):
    rows = read_rows(source)
    header = next(rows, {})
    validate_fields(header, HEADER_FIELDS, f"{source} line 1 (header)")
    if (header["type"] != "header" or header["format"] != "nzlaw-extract"
            or type(header["version"]) is not int or header["version"] not in (1, 2)):
        raise ValueError("Expected nzlaw-extract v1 or v2 header")
    return header, files(validated_rows(rows, source, header["version"]), header)


def join(left, right):
    a, b = next(left, None), next(right, None)
    while a or b:
        if not b or (a and a[0] < b[0]):
            yield a[0], a[1], {}
            a = next(left, None)
        elif not a or b[0] < a[0]:
            yield b[0], {}, b[1]
            b = next(right, None)
        else:
            yield a[0], a[1], b[1]
            a, b = next(left, None), next(right, None)


def differences(kind, left, right):
    if left is None or right is None:
        if kind == "lang":
            yield LANGUAGE, []
        elif kind == "file":
            yield (ACCEPTANCE if (left or right)["accepted"] else "file metadata differs"), []
        else:
            yield kind + (" missing" if left is None else " extra"), []
        return
    if kind == "file" and left["accepted"] != right["accepted"]:
        yield ACCEPTANCE, ["accepted"]
        return
    # ID and note ordinals are provenance. Normalization splits these into lists.
    keys = (left.keys() | right.keys()) - {"file", "ordinal", "type"}
    changed = {k for k in keys if k not in left or k not in right or left[k] != right[k]}
    for label, fields in FIELDS[kind].items():
        affected = changed.intersection(fields)
        if affected:
            yield label, sorted(affected)
            changed -= affected
    if "non_operative" in changed and kind in V2_FIELDS:
        yield kind + " non_operative differs", ["non_operative"]
        changed.remove("non_operative")
    if changed:
        yield UNKNOWN, sorted(changed)


def baseline(path):
    before = json.loads(path.read_bytes())
    names = {item.split()[0] for group in before["signatures"] for item in group["file_and_nearest_id"]}
    if len(names) != before["summary"]["refused"]:
        raise ValueError("Incomplete earlier refusal list")
    return names


def compare(claude, astra, out, previous=None, check=False, stream=None, corpus=None):
    ch, left = open_extract(claude)
    ah, right = open_extract(astra)
    version = ch["version"]
    if version != ah["version"]:
        raise ValueError("Cannot compare different extract versions")
    old = baseline(previous) if previous else None
    paths = {p.name: p for p in inputs(corpus)} if corpus else {}
    contexts = defaultdict(Counter)
    writer = Shards(out, "diff", check, stream)
    populations, cohorts = Counter(), {}
    totals, both = counts(version), counts(version)
    by_cause, shared_causes = cause_counts(), cause_counts()
    class_causes = defaultdict(cause_counts)
    agreement = Counter(dict.fromkeys(
        ("jointly_accepted", "core", "representation", "host_path_or_site_differ", "other_only"), 0))
    adapter = version == 1 and ch["parser"] == "claude-normalized-adapter" and ch["parser_revision"] == ADAPTER_REVISION
    rows = {side: Counter() for side in ("claude", "astra")}
    kinds, fields_changed = defaultdict(Counter), defaultdict(Counter)
    files_with_diffs, compared = Counter(), Counter()
    affected_files = Counter()
    refused = defaultdict(list)
    for name, a, b in join(left, right):
        sites = None
        seen = set()
        ca = a.get(("file", 1), {}).get("accepted", False)
        aa = b.get(("file", 1), {}).get("accepted", False)
        common = ca and aa
        rejected = a.get(("file", 1), {}).get("reasons", [])
        gated = (not ca and aa and len(rejected) == 1 and isinstance(rejected[0], dict)
                 and rejected[0].get("reason") == "unread-href")
        core_changed = host_path_site = False
        cohort = "both" if common else "claude-only" if ca else "astra-only" if aa else "neither"
        if old is not None:
            if common:
                cohort = "newly-admitted" if name in old else "previously-admitted"
            old.discard(name)
        populations[cohort] += 1
        cohorts.setdefault(cohort, counts(version))
        for side, group in (("claude", a), ("astra", b)):
            rows[side].update(kind for kind, _ in group)
            if ("file", 1) in group and not group["file", 1]["accepted"]:
                refused[side].append(group["file", 1])
        # Iterate in input order, including right-only keys exactly once.
        for kind, key in list(a) + [k for k in b if k not in a]:
            one, two = a.get((kind, key)), b.get((kind, key))
            if common and one is not None and two is not None:
                compared[kind] += 1
            if one == two:
                continue
            for label, fields in differences(kind, one, two):
                reason = cause(label, fields, one, two, adapter and (common or gated), gated)
                # Never infer scope from the direction of a direct host flip alone.
                if (version == 1 and corpus and common and fields == ["host"] and one["host"] is True
                        and two["host"] is False):
                    if sites is None:
                        sites = nonoperative_sites(paths[name])
                    id_key = "ref_id" if kind == "ref" else "id"
                    context = sites.get((kind, key, two["kind"], two[id_key]))
                    if context and one["kind"] == two["kind"] and one[id_key] == two[id_key]:
                        reason = SCOPE
                        contexts[context][kind] += 1
                    else:
                        reason = DISAGREEMENT
                by_cause[reason] += 1
                class_causes[label][reason] += 1
                seen.add(label)
                totals[label] += 1
                cohorts[cohort][label] += 1
                if common:
                    both[label] += 1
                    shared_causes[reason] += 1
                    core_changed |= core_difference(kind, fields)
                    host_path_site |= bool({"host", "path", "site_id"}.intersection(fields))
                fields_changed[label].update(fields)
                if kind in ("id", "provision", "ref", "lang"):
                    kinds[label][(two or one)["kind"]] += 1
                writer.add(dict(type=kind, file=name, key=key, cohort=cohort, both_accepted=common,
                                fields=fields, cause=reason, claude=one, astra=two, **{"class": label}))
        if common:
            agreement["jointly_accepted"] += 1
            agreement["core"] += int(not core_changed)
            agreement["representation"] += int(not seen)
            agreement["host_path_or_site_differ"] += int(host_path_site)
            agreement["other_only"] += int(bool(seen) and not host_path_site)
        affected_files.update(seen)
        if seen:
            files_with_diffs[cohort] += 1
    if old:
        raise ValueError("Files missing from both inputs relative to earlier refusal list")
    summary = dict(claude=ch, astra=ah, inputs=rows, populations=populations,
                   agreement=agreement, cause=by_cause, cause_both_accepted=shared_causes,
                   cause_by_class=class_causes,
                   counts_all=totals, counts_both_accepted=both, counts_by_cohort=cohorts,
                   affected_files=affected_files, files_with_diffs=files_with_diffs,
                   both_matched_keys=compared, fields_changed=fields_changed,
                   by_kind=kinds, refused=refused,
                   direction="Missing from Claude / extra in Claude. Each class counts once per key.")
    if contexts:
        summary["non-operative"] = contexts
    writer.finish(summary)
    if totals[UNKNOWN]:
        raise ValueError("Unclassified differences recorded")
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("claude_extract", type=Path)
    ap.add_argument("astra_extract", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=Path("results/astra/extract-direct-v2"))
    ap.add_argument("--previous-refusals", type=Path, help="1b280c2 results/corpus/refusals.json")
    ap.add_argument("--corpus", type=Path, help="verify non-operative ancestry for host differences")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--jsonl", type=argparse.FileType("xb"), help="also emit a fresh temporary JSONL stream")
    args = ap.parse_args()
    result = compare(args.claude_extract, args.astra_extract, args.out, args.previous_refusals, args.check,
                     args.jsonl, args.corpus)
    print(NOTICE, result["populations"], result["counts_all"], result["cause"])


if __name__ == "__main__":
    main()
