"""Brief 2 item 1: pilot.patch, rule by rule, measured on the 25 pilot Acts.

usage (repo root): python3 docs/review/pilot_patch_audit.py PILOT_XML NORM REPORT_JSON OUT_JSON

PILOT_XML is the 25 pilot Acts, NORM their normalized JSON from this tree
(`tools/ingest.py PILOT_XML --classification pco -o NORM`), REPORT_JSON this
tree's report on NORM (with the corpus index). Reads the raw XML with
ElementTree, independently of the parser, for the rules that exclude text:

- the non-host tags pilot.patch added (cf, skeletons, skeleton.act,
  reprint.note, reprint.notes, cover.reprint-note, end.reprint-note): every
  element, its parent tags, the references inside it, how its text begins,
  and whether any operative container (prov.body, subprov, para, text in a
  prov) is among its ancestors;
- ids on subprov and label-para (pilot.patch drops id-less rows from the
  index);
- references with an empty href.

And from NORM and REPORT_JSON: references by block, the duplicate rows
pilot.patch's "skip non-live" and "skip label-para" rules would hide, and
the external references pilot.patch would have put in its silent
"outside" list. Writes OUT_JSON and prints the table. Offline, standard
library only. Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import collections
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

PATCH_NON_HOST = ("cf", "skeletons", "skeleton.act", "reprint.note", "reprint.notes",
                  "cover.reprint-note", "end.reprint-note")
REF_TAGS = ("intref", "extref", "leg-title")
# Containers of operative text inside a provision.
OPERATIVE = {"prov.body", "subprov", "label-para", "para", "def-para"}
# The orchestrator's non-host blocks (audit/mutate.py), less the patch's own
# tags: an element under one of these is quoted, amending or note text already.
AUDIT_NON_HOST = {"amend", "amend.in", "quote", "quote.in", "schedule.amendments", "history", "history-note",
                  "editorial-note", "amends-note", "notes", "example", "footnote", "cover", "front"}


def opening_class(text: str) -> str:
    """How a note's text begins: a year ("2004 No 35 s NC 8"), "SR", or its first word."""

    if re.match(r"\d{4}\b", text):
        return "a year"
    if text.startswith("SR "):
        return "SR"
    return text.split()[0] if text else "(empty)"


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def words(element: ET.Element, limit: int = 6) -> str:
    text = " ".join("".join(element.itertext()).split())
    return " ".join(text.split()[:limit])


def scan_xml(folder: Path) -> dict:
    out = {tag: {"elements": 0, "files": set(), "parents": collections.Counter(),
                 "refs": collections.Counter(), "opening": collections.Counter(),
                 "under_operative_container": 0, "under_other_non_host_block": 0,
                 "inside_host_operative_text": 0, "samples": []} for tag in PATCH_NON_HOST}
    ids = collections.Counter()
    empty_href = collections.Counter()
    for path in sorted(folder.glob("*.xml")):
        root = ET.parse(path).getroot()
        parent = {child: node for node in root.iter() for child in node}
        for element in root.iter():
            tag = local(element.tag)
            if tag in ("subprov", "label-para"):
                ids[(tag, bool(element.get("id")))] += 1
            if tag in REF_TAGS and not (element.get("href") or "").strip():
                empty_href[tag] += 1
            if tag not in out:
                continue
            row = out[tag]
            # Count each element once: skip one nested in another of the
            # same list (reprint.note inside reprint.notes).
            chain, node = [], element
            while node in parent:
                node = parent[node]
                chain.append(local(node.tag))
            if any(name in PATCH_NON_HOST for name in chain):
                continue
            row["elements"] += 1
            row["files"].add(path.name)
            row["parents"][chain[0] if chain else "(root)"] += 1
            operative = any(name in OPERATIVE for name in chain)
            other = any(name in AUDIT_NON_HOST or name.startswith("schedule.amendments") for name in chain)
            row["under_operative_container"] += operative
            row["under_other_non_host_block"] += other
            row["inside_host_operative_text"] += operative and not other
            for ref in element.iter():
                if local(ref.tag) in REF_TAGS:
                    row["refs"][local(ref.tag)] += 1
            row["opening"][opening_class(words(element, 3))] += 1
            if len(row["samples"]) < 3:
                row["samples"].append({"file": path.name, "id": element.get("id"), "text": words(element, 12)})
    for row in out.values():
        row["files"] = len(row["files"])
        row["parents"] = dict(row["parents"].most_common())
        row["refs"] = dict(row["refs"])
        row["opening"] = dict(row["opening"].most_common(8))
    return {"non_host_tags": out,
            "ids_on_subprov_and_label_para": {f"{tag} {'with' if has else 'without'} id": n
                                              for (tag, has), n in sorted(ids.items())},
            "empty_hrefs": dict(empty_href)}


def scan_norm(norm: Path, report: dict) -> dict:
    blocks = collections.Counter()
    # What the patch's non-host tags could hide: their internal references,
    # resolved against every id of the same instrument (any element).
    hidden = collections.defaultdict(collections.Counter)
    for path in sorted(norm.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        ids = {row["id"]: row for row in document["targets"]}
        other = {row["id"] for row in document["non_targets"]}
        for ref in document["refs"]:
            if ref["kind"] in REF_TAGS:
                blocks[f"{ref['block']} ({'host' if ref['host'] else 'not host'})"] += 1
            if ref["kind"] == "intref" and ref["block"] in ("compare-note", "reprint-note", "skeleton"):
                row = ids.get(ref["href"])
                if row is not None:
                    outcome = f"target {row['status']}"
                elif ref["href"] in other:
                    outcome = "id of a non-target element"
                else:
                    outcome = "no element of the instrument has the id"
                hidden[ref["block"]][outcome] += 1
    duplicates = collections.Counter(row["kind"] for row in report["duplicate_labels"])
    unverified = collections.Counter(row["scope"] for row in report["external_unverified_refs"])
    reasons = collections.Counter(row["reason"].split(",")[0].split(":")[0]
                                  for row in report["external_unverified_refs"])
    dangling_ext = [row for row in report["dangling_refs"] if row["scope"] != "internal"]
    return {"refs_by_block": dict(blocks.most_common()),
            "intrefs_in_patch_non_host_blocks": {block: dict(counts.most_common())
                                                for block, counts in sorted(hidden.items())},
            "duplicate_rows_by_kind": dict(duplicates),
            "unverified_by_kind": dict(unverified),
            "unverified_by_reason": dict(reasons.most_common()),
            "external_dangling": len(dangling_ext)}


def main() -> int:
    xml, norm, report_path, out = map(Path, sys.argv[1:5])
    report = json.loads(report_path.read_text(encoding="utf-8"))
    result = {"notice": "Structural checks of published text, not legal advice.",
              "xml": scan_xml(xml), "norm": scan_norm(norm, report)}
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("| pilot.patch non-host tag | elements | files | refs (intref/extref/leg-title) | "
          "under an operative container | of which in another non-host block | in host operative text | begins with |")
    print("|---|---:|---:|---|---:|---:|---:|---|")
    for tag, row in result["xml"]["non_host_tags"].items():
        refs = "/".join(str(row["refs"].get(kind, 0)) for kind in REF_TAGS)
        print(f"| `{tag}` | {row['elements']} | {row['files']} | {refs} | {row['under_operative_container']} | "
              f"{row['under_operative_container'] - row['inside_host_operative_text']} | "
              f"{row['inside_host_operative_text']} | "
              f"{', '.join(f'{k} {v}' for k, v in row['opening'].items())} |")
    print(json.dumps(result["xml"]["ids_on_subprov_and_label_para"]), json.dumps(result["xml"]["empty_hrefs"]))
    print(json.dumps(result["norm"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
