#!/usr/bin/env python3
"""Astra's independent v2 structural extract from an offline corpus snapshot."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nzlaw.amend import ANNUAL, text
from verify.census import KINDS
from verify.corpus import NOTICE, inputs, records
from verify.extract_io import Shards, digest
from verify.links import DELETED
from verify.recount import BLOCKS as CONTEXTS, LANG, REFS

DLM = "{http://www.arbortext.com/namespace/atidlm}"
TARGETS = set(KINDS) | {"head6"}
PROVISIONS = {"prov", "subprov", "label-para"}
NON_OPERATIVE = {"conv.end", "signature-block", "struckoutwords"}
BLOCKS = ((CONTEXTS - {"front"}) | {"pcnote", "skeleton.reg", "explnote", "promulgation"} |
          {f"schedule.amendments.group{i}" for i in range(1, 4)})
PAIRS = {"resourcepair", DLM + "resourcepair"}
REFERENCE = set(REFS) | {DLM + "link"}


def is_reference(node, in_link):
    return (node.tag in REFERENCE or (node.tag in PAIRS and not in_link)
            or (node.tag == "quote.in" and "href" in node.attrib))


def identifiers(note):
    found = []
    for year, number, qualifier, series, other_year, serial in ANNUAL.findall(text(note)):
        if series:
            found.append(f"{series} {other_year}/{serial.lstrip('0') or '0'}")
        else:
            suffix = f" ({qualifier})" if qualifier else ""
            found.append(f"Act {year} No {number.lstrip('0') or '0'}{suffix}")
    return found


def qname(tag):
    return tag.replace(DLM, "atidlm:").replace("{http://www.arbortext.com/namespace/atict}", "atict:")


def reference(node):
    if node.tag == DLM + "link":
        pairs = [n for n in node.iter() if n.tag in PAIRS]
        return pairs[0].get(DLM + "targetXmlId") if len(pairs) == 1 else None
    if node.tag in PAIRS:
        return node.get(DLM + "targetXmlId")
    return node.get("href")


def scope(node, eligible, block):
    """Ordinary exclusions dominate in either order. Keep the outer special block."""
    if (not eligible or node.tag in BLOCKS or node.get("quote", "").strip() not in ("", "0")
            or node.get("in.amend", "").lower() in {"1", "yes", "true"}):
        return False, None
    if block is None:
        if node.tag in NON_OPERATIVE:
            block = node.tag
        elif node.get("skeleton") == "yes":
            block = "skeleton=yes"
    return True, block


def category(row):
    return "host" if row["host"] else "non_operative" if row["non_operative"] else "nonhost"


def document(raw, filename, work, stats):
    """Keep all occurrences, including duplicate IDs and references without hrefs."""
    groups = defaultdict(list)

    def add(record, **fields):
        rows = groups[record]
        rows.append(dict(type=record, file=filename, ordinal=len(rows) + 1, **fields))

    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        add("file", work=work, root=None, root_id=None, root_lang=None, lang=None, accepted=False,
            reasons=["not-well-formed"])
        return groups

    add("file", work=work, root=qname(root.tag), root_id=root.get("id") or None, root_lang=root.get(LANG),
        lang=root.get(LANG, "en-NZ"), accepted=True, reasons=[])

    def visit(node, path, site, provision, eligible, lang, status, area, non_operative, ancestor_id, in_link):
        tag = node.tag
        ident = node.get("id") or None
        if tag == "schedule":
            path = []
        lang = node.get(LANG, lang)
        eligible, non_operative = scope(node, eligible, non_operative)
        host = eligible and non_operative is None
        deletion = node.get("deletion-status")
        if deletion and status not in DELETED:
            status = {"revoked": "repealed", "spent": "expired"}.get(deletion, deletion)
        if tag in ("explnote", "promulgation", "pursuant"):
            area = tag
        if ident:
            ancestor_id = ident
            target = node is root or tag in TARGETS
            if target:
                site = ident
            add("id", id=ident, kind=qname(tag), **{"class": "target" if target else "non-target"})
        if node.get(LANG) == "mi-NZ":
            add("lang", kind=qname(tag), id=ancestor_id, lang=lang)
        if tag in PROVISIONS:
            stats["elements"][tag] += 1
            child_label = node.find("label")
            label = text(child_label) if child_label is not None else None
            if tag == "prov":
                provision = ident
            if tag == "prov" or label:
                if label:
                    path = path + [label]
                add("provision", kind=tag, id=ident, label=label, path=path, host=host, non_operative=bool(non_operative),
                    status=status, lang=lang, **{"deletion-status": deletion})
                if non_operative:
                    stats["non-operative"][non_operative + ".provision"] += 1
        if is_reference(node, in_link):
            stats["elements"][qname(tag)] += 1
            add("ref", kind=qname(tag), ref_id=ident, href=reference(node) or None, host=host, non_operative=bool(non_operative),
                site_id=site, site_status=status)
            if non_operative:
                stats["non-operative"][non_operative + ".ref"] += 1
            if area:
                stats["ref_areas"][area + "." + category(groups["ref"][-1])] += 1
        elif "href" in node.attrib:
            stats["other_href"][qname(tag)] += 1
        if tag == "history-note":
            add("note", id=ident, provision_id=provision, identifiers=identifiers(node),
                titles=[text(n) for n in node.iter("amending-leg")],
                dates=[text(n) for n in node.iter("amendment-date")])
        for child in node:
            visit(child, path, site, provision, eligible, lang, status, area, non_operative,
                  ancestor_id, in_link or tag == DLM + "link")

    visit(root, [], None, None, True, "en-NZ", "live", None, None, None, False)
    return groups


def build(corpus, out, check=False, stream=None):
    versions = {r["version_id"]: (r["work_id"], r["sha256"]) for r in records(corpus) if r["xml_path"]}
    paths = sorted(inputs(corpus), key=lambda p: p.name)
    if {p.stem for p in paths} != versions.keys():
        raise ValueError("Corpus and manifest file sets disagree")
    header = dict(type="header", format="nzlaw-extract", version=2, parser="astra",
                  parser_revision="sha256:" + digest(Path(__file__).read_bytes()), corpus_files=len(paths))
    writer = Shards(out, check=check, stream=stream)
    writer.add(header)
    stats = defaultdict(Counter)
    unique = set()
    refused = []
    for path in paths:
        work, expected = versions[path.stem]
        raw = path.read_bytes()
        if digest(raw) != expected:
            raise ValueError("Manifest SHA-256 mismatch " + path.name)
        groups = document(raw, path.name, work, stats)
        file_row = groups["file"][0]
        stats["root_languages"][file_row["root_lang"] or "absent"] += 1
        stats["effective_languages"][file_row["lang"] or "absent"] += 1
        if not file_row["accepted"]:
            refused.append(groups["file"][0])
        if groups["lang"]:
            stats["files"]["direct_mi"] += 1
        if any(r["lang"] == "mi-NZ" for r in groups["provision"]):
            stats["files"]["mi_provision"] += 1
        if any(r["kind"] == "atidlm:link" for r in groups["ref"]):
            stats["files"]["atidlm"] += 1
        for record in sorted(groups):
            for row in groups[record]:
                writer.add(row)
                if record == "id":
                    unique.add(row["id"])
                    stats["id_kinds"][row["kind"]] += 1
                    stats["id_classes"][row["class"]] += 1
                if record in ("provision", "ref"):
                    scope = category(row)
                    stats[scope + "_" + record][row["kind"]] += 1
                    if record == "provision":
                        stats[scope + "_languages"][row["lang"]] += 1
                        if not row["label"]:
                            stats["empty_labels"][scope + "." + row["kind"]] += 1
                if record == "note":
                    stats["annotation"]["prov" if row["provision_id"] else "no_prov_id"] += 1
    summary = dict(header=header, accepted=len(paths) - len(refused), refused=refused,
                   distinct_ids=len(unique), **stats)
    writer.finish(summary)
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=Path("results/astra/extract"))
    ap.add_argument("--check", action="store_true", help="regenerate and compare without changing the release")
    ap.add_argument("--jsonl", type=argparse.FileType("xb"), help="also emit a fresh temporary JSONL stream")
    args = ap.parse_args()
    summary = build(args.corpus, args.out, args.check, args.jsonl)
    print(NOTICE, summary["accepted"], "accepted,", len(summary["refused"]), "refused")


if __name__ == "__main__":
    main()
