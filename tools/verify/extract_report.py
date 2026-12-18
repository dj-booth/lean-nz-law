#!/usr/bin/env python3
"""Stream a canonical v2 extract and recount structural findings. Never legal advice.

The reader checks the 1 GiB peak RSS limit after the run. It imposes no cap during processing.
"""
import argparse
from collections import Counter, defaultdict
from itertools import groupby
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import NOTICE, inputs, peak_bytes
from verify.extract import category
from verify.extract_compare import HEADER_FIELDS, validated_rows
from verify.extract_context import Context
from verify.extract_io import read_rows, validate_fields

KINDS = {"intref": "internal", "extref": "external", "leg-title": "act-citation"}
INACTIVE = {"repealed", "expired"}
PCO = re.compile(r"(?:DLM|LMS)[1-9][0-9]*")
METRICS = ("cross_references", "live_sites", "dangling", "expired", "repealed",
           "unverified", "type_mismatch")
DEFAULT_REVISION = "6094348"
MATCH_SECTION_STATUS = {DEFAULT_REVISION: False, "73b17bf": True, "d8a75be": True}


def documents(source):
    """Check the version, file boundaries and ordinal sequence without buffering a file."""
    rows = read_rows(source)
    header = next(rows, {})
    validate_fields(header, HEADER_FIELDS, "header")
    if (type(header["version"]) is not int or
            (header["type"], header["format"], header["version"]) != ("header", "nzlaw-extract", 2)):
        raise ValueError("Expected a v2 canonical extract")
    count, previous = 0, ""
    for name, group in groupby(validated_rows(rows, source, 2), lambda r: r["file"]):
        first = next(group)
        if (name <= previous or first["type"] != "file" or type(first["ordinal"]) is not int
                or first["ordinal"] != 1 or first["accepted"] is not True):
            raise ValueError("Expected ordered, accepted files at " + name)
        count += 1
        previous = name
        yield first, ordered(group, name)
    if count != header["corpus_files"]:
        raise ValueError("Wrong number of files")


def ordered(rows, name):
    previous, position = "file", 1
    for row in rows:
        kind = row["type"]
        position = position + 1 if kind == previous else 1
        if (kind == "file" or kind < previous or type(row["ordinal"]) is not int
                or row["ordinal"] != position):
            raise ValueError("Invalid ordinal or record order in " + name)
        previous = kind
        yield row


def resolve(index, source, kind, href, cited=None):
    """Distinguish non-target copies, absent IDs and multiple eligible owners."""
    if not href:
        return ("dangling",)
    internal = kind == "internal"
    if not internal and href.lower().startswith(("http://", "https://")):
        return ("unverified",)
    if href not in index:
        if internal or cited or not PCO.fullmatch(href):
            return ("dangling",)
        return ("unverified",)
    owners = index[href]
    if not owners:
        return ("dangling",)
    if internal:
        hit = next((t for t in owners if t[0] == source), None)
        if not hit:
            return ("dangling",)
    elif len(owners) > 1:
        return ("unverified",)
    else:
        hit = owners[0]
    owner, status, root = hit
    findings = []
    if (kind == "external" and owner == source) or (kind == "act-citation" and not root):
        findings.append("type_mismatch")
    if status in INACTIVE:
        findings.append(status)
    return tuple(findings)


def record(summary, kind, site, findings):
    summary["cross_references"][kind] += 1
    if site not in INACTIVE:
        summary["live_sites"][kind] += 1
    for finding in findings:
        summary[finding][kind] += 1


def add_targets(index, targets, source, root):
    for ident, status in targets.items():
        if status == "excluded":
            continue
        hit = (source, status, ident == root)
        index[ident] = (*index[ident], hit)


def recount(source, corpus=None, *, revision=DEFAULT_REVISION):
    """Store compact owners and spill cross-references until forward targets are known."""
    if revision not in MATCH_SECTION_STATUS:
        raise ValueError("Unknown duplicate rule revision " + revision)
    index, roots, names = {}, set(), []
    paths = {p.name: p for p in inputs(corpus)} if corpus else None
    # XML changes only sparse facts absent from v2. Do not use it in the extract-only tally.
    overrides, duplicates = {}, defaultdict(Counter)
    counts = Counter(header=1)
    with tempfile.TemporaryFile() as spool:
        for number, (file, rows) in enumerate(documents(source)):
            filename = file["file"]
            names.append(filename)
            counts["file"] += 1
            roots.add(file["root_id"])
            local = {}
            if paths is not None:
                if filename not in paths:
                    raise ValueError("Missing XML input " + filename)
                context = Context(paths.pop(filename), match_section_status=MATCH_SECTION_STATUS[revision])
            for row in rows:
                tag = row["type"]
                counts[tag] += 1
                if tag == "id":
                    ident = row["id"]
                    index.setdefault(ident, ())
                    if row["class"] == "target":
                        if ident in local:
                            raise ValueError("Ambiguous target identity in " + filename)
                        local[ident] = "unknown"
                elif tag == "provision":
                    if row["id"]:
                        if row["id"] not in local:
                            raise ValueError("Missing provision target in " + filename)
                        local[row["id"]] = row["status"] if row["host"] or row["non_operative"] else "excluded"
                    if paths is not None:
                        context.provision(row)
                elif tag == "ref":
                    title = context.reference(row) if paths is not None else None
                    if row["kind"] in KINDS:
                        data = [number, row["ordinal"], category(row), KINDS[row["kind"]],
                                row["site_status"], row["href"], title]
                        spool.write((json.dumps(data, separators=(",", ":")) + "\n").encode())
            add_targets(index, local, number, file["root_id"])
            if paths is not None:
                context.finish(local, duplicates)
                for ident, status in context.corrections.items():
                    overrides[number, ident] = status
                del context
        if paths:
            raise ValueError("Extract omits XML files")
        fixed = index.copy() if corpus else None
        for (owner, ident), status in overrides.items():
            fixed[ident] = tuple((i, status if i == owner else old, root)
                                 for i, old, root in fixed[ident] if i != owner or status != "excluded")
        spool.seek(0)
        scopes = ("host", "non_operative", "nonhost")

        def empty():
            return {key: {m: Counter() for m in METRICS} for key in scopes}

        raw, supplemented = empty(), empty()
        changes, examples = Counter(), defaultdict(list)
        unknown = Counter()
        for line in spool:
            owner, ordinal, scope, kind, site, href, title = json.loads(line)
            before = resolve(index, owner, kind, href)
            record(raw[scope], kind, site, before)
            if any(status == "unknown" and (kind != "internal" or owner == i)
                   for i, status, _ in index.get(href, ())):
                unknown[scope] += 1
            if fixed is not None:
                after = resolve(fixed, owner, kind, href, title and title in roots)
                record(supplemented[scope], kind, site, after)
                if before != after:
                    key = f'{scope} {kind} {"+".join(before) or "clear"} to {"+".join(after) or "clear"}'
                    changes[key] += 1
                    if len(examples[key]) < 10:
                        examples[key].append(dict(file=names[owner], ref=ordinal, href=href, cited=title,
                                                  targets=[names[i] for i, _, _ in index.get(href, ())]))
    report = dict(notice=NOTICE, rows=counts, distinct_ids=len(index), extract=raw,
                  references_to_targets_without_scope_or_status=unknown)
    if fixed is not None:
        report.update(with_xml=supplemented, duplicate_labels_with_xml=duplicates,
                      changed=changes, examples=examples)
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path, help="manifest, shard directory or JSONL[.gz]")
    ap.add_argument("--corpus", type=Path, help="also resolve missing fields separately from the source XML")
    ap.add_argument("--revision", choices=MATCH_SECTION_STATUS, default=DEFAULT_REVISION,
                    help="duplicate rule with --corpus (default %(default)s). "
                         "73b17bf and d8a75be also require matching section container status")
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--expect", type=Path, help="compare the full deterministic result with a saved run")
    args = ap.parse_args()
    report = recount(args.source, args.corpus, revision=args.revision)
    if args.expect and json.loads(args.expect.read_bytes()) != report:
        raise SystemExit("Changed extract report")
    payload = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.out:
        args.out.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)
    peak = peak_bytes()
    print("Peak RSS in bytes", peak, file=sys.stderr)
    if peak >= 2**30:
        raise SystemExit("Report reached the 1 GiB memory limit")


if __name__ == "__main__":
    main()
