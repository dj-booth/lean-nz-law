#!/usr/bin/env python3
"""Project normalized JSON into v1 fields for the historical adapter control.

Consumes output only. Never backfill missing fields from the other reader.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import NOTICE
from verify.extract_io import Shards

REVISION = "82bed040fb02b989d4c291f1ff788de32863bc65"


def order(nodes):
    for node in nodes:
        if node["kind"] == "prov" or (node["kind"] in ("subprov", "label-para") and node["label"]):
            yield node
        yield from order(node["children"])


def provisions(doc):
    """Interleave the two lists using normalized tree order. Verify each occurrence."""
    streams = {True: iter(doc["provisions"]), False: iter(doc["non_host_provisions"])}
    for node in order(doc["tree"]):
        row = next(streams[node["host"]], None)
        if row is None or any((node[k] or "") != (row[k] or "") for k in ("kind", "label", "id", "host")):
            raise ValueError("Normalized tree and provision order disagree in " + doc["source_path"])
        yield row
    if any(next(stream, None) is not None for stream in streams.values()):
        raise ValueError("Provision missing from normalized tree in " + doc["source_path"])


def history(doc, ordered, stats):
    """Match a unique link in both directions, without treating hrefs as titles."""
    links, cited = defaultdict(list), defaultdict(list)
    for ref in doc["refs"]:
        href = ref.get("href")
        if not href or "note_identifiers" not in ref:
            continue
        if "note_amending_legs" in ref:
            legs = ref["note_amending_legs"] or []
            if len(legs) == 1:
                links[href, legs[0]].append(ref["note_identifiers"])
        elif "note_cited_hrefs" in ref:
            # The new field contains other citations, not the history title.
            # Only the amending-provision href is shared with a history row.
            cited[href].append(ref["note_identifiers"])
    owners = Counter((h["amending_provision_href"], h["amending_leg"])
                     for p in ordered for h in p["history"])
    href_owners = Counter(h["amending_provision_href"] for p in ordered for h in p["history"])
    for p in ordered:
        for note in p["history"]:
            key = (note["amending_provision_href"], note["amending_leg"])
            if owners[key] == 1 and len(links[key]) == 1:
                identifiers = links[key][0]
                method = "unique_link"
            elif href_owners[key[0]] == 1 and len(cited[key[0]]) == 1:
                identifiers = cited[key[0]][0]
                method = "unique_href"
            elif note["year"] and note["number"]:
                identifiers = ["Act " + note["year"] + " No " + note["number"]]
                method = "year_number"
            else:
                identifiers = []
                method = "no_structured_identifier"
            stats["note_projection"][method] += 1
            yield dict(id=note["id"] or None, provision_id=p["id"] or None, identifiers=identifiers,
                       titles=[note["amending_leg"]] if note["amending_leg"] else [],
                       dates=[note["amendment_date"]] if note["amendment_date"] else [])


def project(doc, stats):
    for group, cls in (("targets", "target"), ("non_targets", "non-target")):
        for row in doc[group]:
            stats["id_classes"][cls] += 1
            yield "id", {"id": row["id"], "kind": row["kind"], "class": cls}
    ordered = list(provisions(doc))
    for row in history(doc, ordered, stats):
        yield "note", row
    spans = 0
    for p in ordered:
        scope = "host" if p["host"] else "nonhost"
        stats[scope + "_provision"][p["kind"]] += 1
        stats[scope + "_languages"][p["lang"]] += 1
        if p["host"]:
            spans += len(p["maori_spans"])
            stats["host_maori"]["provisions_with_spans"] += int(bool(p["maori_spans"]))
            if not p["label"]:
                stats["empty_labels"][p["kind"]] += 1
        yield "provision", dict(id=p["id"] or None, kind=p["kind"], label=p["label"], path=p["path"],
                                host=p["host"], status=p["status"], lang=p["lang"],
                                **{"deletion-status": p["deletion_status"]})
    # Spans contain text, not element identities. Do not synthesize lang records.
    stats["host_maori"]["spans"] += spans
    stats["host_maori"]["files_with_spans"] += int(bool(spans))
    for ref in doc["refs"]:
        stats["refs"][ref["kind"]] += 1
        stats["blocks"][ref["block"]] += 1
        if ref["kind"] == "atidlm:link":
            stats["atidlm"][ref["ref_kind"]] += 1
        yield "ref", dict(kind=ref["kind"], ref_id=ref["ref_id"] or None, href=ref["href"] or None,
                          host=ref["host"], site_id=ref["site_id"] or None, site_status=ref["site_status"])


def convert(directory, refusals, out, check=False, revision=None):
    index = {}
    newer = False
    report = json.loads(refusals.read_bytes())
    for path in directory.glob("*.json"):
        doc = json.loads(path.read_bytes())
        newer |= any("note_cited_hrefs" in ref for ref in doc["refs"])
        filename = doc["source_path"]
        if doc["schema_version"] != 1 or doc["classification"] != "pco" or filename in index:
            raise ValueError("Wrong schema, classification or duplicate source " + filename)
        index[filename] = path
    refused = {r["file"]: r["reasons"] for r in report["refusals"]}
    pop = report["summary"]
    if (not index or set(index) & refused.keys() or len(refused) != pop["refused"]
            or len(index) != pop["normalized"] or len(index) + len(refused) != pop["files_read"]):
        raise ValueError("Normalized population and refusals disagree")
    writer = Shards(out, check=check)
    revision = revision or ("unversioned:note_cited_hrefs" if newer else REVISION)
    header = dict(type="header", format="nzlaw-extract", version=1, parser="claude-normalized-adapter",
                  parser_revision=revision, corpus_files=pop["files_read"])
    writer.add(header)
    stats = defaultdict(Counter)
    for filename in sorted(index.keys() | refused.keys()):
        doc = json.loads(index[filename].read_bytes()) if filename in index else {}
        writer.add(dict(type="file", ordinal=1, file=filename, work=filename.partition("_en_")[0],
                        root=doc.get("kind"), root_id=doc.get("id"), root_lang=doc.get("lang"),
                        lang=doc.get("lang"), accepted=bool(doc), reasons=refused.get(filename, [])))
        if doc:
            counts = Counter()
            for kind, row in project(doc, stats):
                counts[kind] += 1
                writer.add(dict(type=kind, ordinal=counts[kind], file=filename, **row))
    writer.finish(dict(header=header, accepted=len(index), refused=refused, **stats))
    print(NOTICE, writer.counts)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("normalized", type=Path, help="PCO recursive ingest output (control pinned to 82bed04)")
    ap.add_argument("--refusals", type=Path)
    ap.add_argument("--revision", help="source ingest revision for another normalized export")
    ap.add_argument("-o", "--out", required=True, type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    convert(args.normalized, args.refusals or Path(str(args.normalized) + ".refusals.json"),
            args.out, args.check, args.revision)


if __name__ == "__main__":
    main()
