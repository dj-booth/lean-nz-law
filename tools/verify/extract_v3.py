#!/usr/bin/env python3
"""Independent single-pass v3 reference recount for the accepted PCO snapshot."""
import argparse
from collections import Counter, defaultdict
from itertools import groupby
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import peak_bytes
from verify.extract_compare import HEADER_FIELDS, ROW_FIELDS, V2_FIELDS
from verify.extract_io import unpack, validate_fields
from verify.extract_report import INACTIVE, KINDS, ordered, resolve

ADDED = {"file": {"status"}, "id": {"scope", "status"}, "ref": {"citation_titles"}}
STATES = INACTIVE | {"live", "not-in-force"}
NAMES = dict(dangling="dangling_refs", expired="expired_provision_refs",
             repealed="repealed_provision_refs", unverified="external_unverified_refs",
             type_mismatch="type_mismatch_refs", instrument="repealed_instrument_refs")
TERM = "defined_term_faults"
WEB = "web address, not a legislation id"
MISSING = "target id nowhere in the corpus"
MULTIPLE = "target id is a host target of several instruments"
UNLOADED = "target id in an unloaded corpus instrument"


def lines(folder):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    for i, page in enumerate(manifest["shards"]):
        if page["path"] != f"extract-{i:05}.jsonl.gz":
            raise ValueError("Unexpected shard name")
        yield from unpack(folder / page["path"], page).splitlines(keepends=True)


def records(folder):
    stream = lines(folder)
    header = json.loads(next(stream))
    validate_fields(header, HEADER_FIELDS, "header")
    if (header["type"], header["format"], header["version"]) != ("header", "nzlaw-extract", 3):
        raise ValueError("Expected a v3 extract")
    yield header
    for line in stream:
        row = json.loads(line)
        kind = row["type"]
        required = ROW_FIELDS[kind] | V2_FIELDS.get(kind, set()) | ADDED.get(kind, set())
        validate_fields(row, required, kind)
        if kind == "file":
            if row["accepted"] is not True or row["status"] not in {"in-force", "repealed", "not-in-force"}:
                raise ValueError("Expected an accepted file with status")
        if kind == "id":
            if (row["status"] not in STATES or row["class"] not in {"target", "non-target"}
                    or row["scope"] not in {"host", "non-host", "non-operative"}):
                raise ValueError("Invalid id facts")
        if kind == "ref":
            titles = row["citation_titles"]
            if (type(titles) is not list or any(type(t) is not str for t in titles)
                    or (titles and row["kind"] != "extref") or len(set(titles)) != len(titles)):
                raise ValueError("Invalid citation titles")
        yield row


def files(rows):
    header = next(rows)
    previous, count = "", 0
    for name, group in groupby(rows, lambda row: row["file"]):
        first = next(group)
        if first["type"] != "file" or first["ordinal"] != 1 or name <= previous:
            raise ValueError("Invalid file boundary")
        previous = name
        count += 1
        yield first, ordered(group, name)
    if count != header["corpus_files"]:
        raise ValueError("Wrong file count")


def table():
    return {**dict.fromkeys([*NAMES.values(), TERM, "references_with_findings"], 0),
            "external_unverified_by_reason": dict.fromkeys((WEB, MISSING, MULTIPLE, UNLOADED), 0),
            "by_reference_kind": {k: Counter() for k in NAMES.values()}}


def recount(documents):
    # An empty owner tuple distinguishes an ineligible ID from an absent one.
    owners, roots, shared, pending = {}, {}, set(), []
    duplicate_ids = 0
    summary, live = table(), table()
    sites = {k: Counter() for k in NAMES.values()}
    other = dict.fromkeys([*NAMES.values(), TERM], 0)
    kinds = defaultdict(lambda: dict(all=0, host=0, host_live_site=0, non_operative=0))
    for file, rows in documents:
        root = file["root_id"]
        if not root or root in roots:
            raise ValueError("Missing or repeated root")
        roots[root] = file["status"]
        local, repeated = {}, set()
        for row in rows:
            if row["type"] == "id":
                key = row["id"]
                if key in local:
                    repeated.add(key)
                    if row["class"] != "target":
                        continue
                    if local[key]["class"] == "target":
                        raise ValueError("Repeated target in one document")
                local[key] = row
            elif row["type"] == "ref":
                tag, site, href = row["kind"], row["site_status"], row["href"]
                host = row["host"]
                counts = kinds[tag]
                counts["all"] += 1
                if host:
                    counts["host"] += 1
                    counts["host_live_site"] += site not in INACTIVE
                elif row["non_operative"]:
                    counts["non_operative"] += 1
                else:
                    continue
                if tag in KINDS:
                    titles = row["citation_titles"]
                    pending.append((root, host, KINDS[tag], site, href, titles[0] if len(titles) == 1 else None))
                elif tag == "term":
                    hit = local.get(href)
                    if (not hit or hit["scope"] == "non-host" or hit["status"] in INACTIVE
                            or hit["kind"] not in {"def-para", "def-term"}):
                        (summary if host else other)[TERM] += 1
                        if host and site not in INACTIVE:
                            live[TERM] += 1
        duplicate_ids += len(repeated)
        for key, row in local.items():
            if key in owners:
                shared.add(key)
            else:
                owners[key] = ()
            if row["class"] == "target" and row["scope"] != "non-host":
                owners[key] += ((root, sys.intern(row["status"]), root == key),)

    for root, host, kind, site, href, cited in pending:
        findings = resolve(owners, root, kind, href, cited in roots)
        if kind != "internal" and len(owners.get(href, ())) == 1 and "unverified" not in findings:
            if roots[owners[href][0][0]] == "repealed":
                findings += ("instrument",)
        for finding in findings:
            key = NAMES[finding]
            if not host:
                other[key] += 1
                continue
            sites[key][site] += 1
            for dest in ([summary] if site in INACTIVE else [summary, live]):
                dest[key] += 1
                dest["by_reference_kind"][key][kind] += 1
                if finding == "unverified":
                    reason = WEB if href.lower().startswith(("http://", "https://")) else (
                        MULTIPLE if href in owners else MISSING)
                    dest["external_unverified_by_reason"][reason] += 1
        if host and findings and "unverified" not in findings:
            summary["references_with_findings"] += 1
            live["references_with_findings"] += site not in INACTIVE

    summary.update(by_site_status=sites, live_sites=live,
                   host_id_clashes=sum(len(owners[key]) > 1 for key in shared))
    lengths = {k: summary[k] for k in [*NAMES.values(), TERM]}
    lengths.update(duplicate_ids=duplicate_ids, shared_ids=len(shared))
    refs = dict(by_kind=kinds)
    for name, column in (("host_cross_references", "host"), ("host_cross_references_live_site", "host_live_site"),
                         ("non_operative_cross_references", "non_operative")):
        refs[name] = sum(kinds[tag][column] for tag in kinds if tag in KINDS)
    return dict(summary=summary, list_lengths=lengths, reference_counts=refs,
                non_operative=dict(if_read_as_host=dict(checks=other)))


def guarded(folder, reader):
    """Install in a dedicated process, after imports. Reject any other Python open."""
    expected = [folder / "manifest.json", *sorted(folder.glob("extract-*.jsonl.gz"))]
    seen = []

    def audit(event, args):
        if event == "open":
            if len(seen) >= len(expected) or Path(args[0]) != expected[len(seen)] or args[1] != "r":
                raise ValueError("Unexpected read or write during recount")
            seen.append(args[0])

    sys.addaudithook(audit)
    data = reader(folder)
    if len(seen) != len(expected):
        raise ValueError("Incomplete stream")
    peak = peak_bytes()
    if not 0 < peak < 2**30:
        raise ValueError("Outside memory budget")
    return dict(counts=data, peak_rss_bytes=peak, manifest_reads=1, shard_reads=len(seen)-1, other_opens=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--claude", type=Path, help="run the pinned reader under the same guard")
    args = parser.parse_args()
    if args.claude:
        # The two trees have different nzlaw packages. Isolate the pinned one.
        for mod in list(sys.modules):
            if mod == "nzlaw" or mod.startswith("nzlaw."):
                del sys.modules[mod]
        sys.path.insert(0, str(args.claude / "tools"))
        from nzlaw.extract_recount import recount as reader
    else:
        def reader(folder):
            return recount(files(records(folder)))
    print(json.dumps(guarded(args.folder, reader), sort_keys=True, indent=2))
