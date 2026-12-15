#!/usr/bin/env python3
"""Outer join two draft v1 extracts. Missing means absent from Claude."""
import argparse
from collections import Counter, defaultdict
from itertools import groupby
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import NOTICE
from verify.extract_io import Shards, read_rows

ACCEPTANCE = "accepted-by-one-only"
LANGUAGE = "language record differs"
UNKNOWN = "unclassified"
FIELDS = {
    "file": {"file metadata differs": ("work", "root", "root_id", "root_lang", "reasons")},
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


def counts():
    return Counter(dict.fromkeys(CLASSES, 0))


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
    if (header.get("type"), header.get("format"), header.get("version")) != ("header", "nzlaw-extract", 1):
        raise ValueError("Expected nzlaw-extract v1 header")
    return header, files(rows, header)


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
    if changed:
        yield UNKNOWN, sorted(changed)


def baseline(path):
    before = json.loads(path.read_bytes())
    names = {item.split()[0] for group in before["signatures"] for item in group["file_and_nearest_id"]}
    if len(names) != before["summary"]["refused"]:
        raise ValueError("Incomplete earlier refusal list")
    return names


def compare(claude, astra, out, previous=None, check=False, stream=None):
    ch, left = open_extract(claude)
    ah, right = open_extract(astra)
    old = baseline(previous) if previous else None
    writer = Shards(out, "diff", check, stream)
    populations, cohorts = Counter(), defaultdict(counts)
    totals, both = counts(), counts()
    rows = {side: Counter() for side in ("claude", "astra")}
    kinds, fields_changed = defaultdict(Counter), defaultdict(Counter)
    files_with_diffs, compared = Counter(), Counter()
    affected_files = Counter()
    refused = defaultdict(list)
    for name, a, b in join(left, right):
        seen = set()
        ca = a.get(("file", 1), {}).get("accepted", False)
        aa = b.get(("file", 1), {}).get("accepted", False)
        common = ca and aa
        cohort = "both" if common else "claude-only" if ca else "astra-only" if aa else "neither"
        if old is not None:
            if common:
                cohort = "newly-admitted" if name in old else "previously-admitted"
            old.discard(name)
        populations[cohort] += 1
        cohorts.setdefault(cohort, counts())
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
                seen.add(label)
                totals[label] += 1
                cohorts[cohort][label] += 1
                if common:
                    both[label] += 1
                fields_changed[label].update(fields)
                if kind in ("id", "provision", "ref", "lang"):
                    kinds[label][(two or one)["kind"]] += 1
                writer.add(dict(type=kind, file=name, key=key, cohort=cohort, both_accepted=common,
                                fields=fields, claude=one, astra=two, **{"class": label}))
        affected_files.update(seen)
        if seen:
            files_with_diffs[cohort] += 1
    if old:
        raise ValueError("Files missing from both inputs relative to earlier refusal list")
    summary = dict(claude=ch, astra=ah, inputs=rows, populations=populations,
                   counts_all=totals, counts_both_accepted=both, counts_by_cohort=cohorts,
                   affected_files=affected_files, files_with_diffs=files_with_diffs,
                   both_matched_keys=compared, fields_changed=fields_changed,
                   by_kind=kinds, refused=refused,
                   direction="Missing from Claude / extra in Claude. Each class counts once per key.")
    writer.finish(summary)
    if totals[UNKNOWN]:
        raise ValueError("Unclassified differences recorded")
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("claude_extract", type=Path)
    ap.add_argument("astra_extract", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=Path("results/astra/extract-diff"))
    ap.add_argument("--previous-refusals", type=Path, help="1b280c2 results/corpus/refusals.json")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--jsonl", type=argparse.FileType("xb"), help="also emit a fresh temporary JSONL stream")
    args = ap.parse_args()
    result = compare(args.claude_extract, args.astra_extract, args.out, args.previous_refusals, args.check,
                     args.jsonl)
    print(NOTICE, result["populations"], result["counts_all"])


if __name__ == "__main__":
    main()
