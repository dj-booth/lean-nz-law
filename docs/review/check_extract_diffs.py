#!/usr/bin/env python3
"""Check every difference two extracts disagree on against the raw XML
(queue 07 item 3).

  python3 docs/review/check_extract_diffs.py COMPARE_OUT XML_ROOT [-o OUT.json] [--samples N]

COMPARE_OUT is the output directory of docs/review/compare_extracts.py;
XML_ROOT a directory holding the corpus XML (searched recursively by file
name). For each file with differences, the XML is read again here with
ElementTree, independently of both parsers: the provision, reference and
language elements are enumerated as docs/EXTRACT-FORMAT.md defines them,
each difference row is matched to its element by ordinal (and the row's key
checked against the element), and the spec's value of the field is worked
out from the element and its ancestors:

- host: the blocks of the spec's Host list that enclose the element (the
  element itself included); host is true if there are none;
- path: the enclosing labels inside the nearest schedule, and the literal
  nesting (every enclosing label) beside it;
- site_id: the nearest enclosing element that is the root or of a target
  kind and has an id; and what the other side's site names, if anything;
- lang id: the element's own id, else its nearest ancestor's.

Each row gets a verdict: which side the spec agrees with. The output gives,
per class, the verdict counts, the reasons (which blocks, which site kinds)
and a few rows per reason (chosen by hash, so every run picks the same) with
their ancestor chains, for reading against the XML by hand.

Exit 0 when every row was matched to its element; 1 otherwise.

Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.extract_format import NOTICE, TARGET_KINDS, iter_lines  # noqa: E402

ATIDLM = "{http://www.arbortext.com/namespace/atidlm}"
ATICT = "{http://www.arbortext.com/namespace/atict}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
REFERENCE_KINDS = {"intref", "extref", "leg-title", "amending-provision", "term", "pageref"}
SHOWN = ("id", "href", "deletion-status", "quote", "in.amend", "skeleton", XML_LANG)


def kind_of(el: ET.Element) -> str:
    tag = el.tag
    if tag.startswith(ATIDLM):
        return "atidlm:" + tag[len(ATIDLM):]
    if tag.startswith(ATICT):
        return "atict:" + tag[len(ATICT):]
    return tag.split("}", 1)[-1]


def collapse(text: str) -> str:
    return " ".join(text.replace("﻿", "").split())


def label_of(el: ET.Element) -> str | None:
    for child in el:
        if kind_of(child) == "label":
            return collapse("".join(child.itertext()))
    return None


def host_blocks(el: ET.Element) -> list[str]:
    """The spec's host-excluding blocks this element is or is inside of,
    innermost first."""

    kind = kind_of(el)
    found = []
    if kind in ("amend", "amend.in") or el.get("in.amend") in ("1", "yes", "true"):
        found.append("amending text")
    if kind in ("quote", "quote.in") or (el.get("quote") not in (None, "0")):
        found.append("quoted text")
    if kind in ("schedule.amendments", "schedule.amendments.group1", "schedule.amendments.group2",
                "schedule.amendments.group3"):
        found.append("amendment schedule")
    if kind in ("notes", "history", "history-note", "editorial-note", "amends-note"):
        found.append("history")
    if kind in ("example", "footnote", "cf"):
        found.append(kind)
    if kind in ("reprint.note", "reprint.notes", "cover.reprint-note", "end.reprint-note"):
        found.append("reprint note")
    if kind in ("skeletons", "skeleton.act", "skeleton.reg"):
        found.append("outline of earlier law")
    if kind in ("cover", "explnote", "promulgation", "pcnote", "struckoutwords"):
        found.append(kind)
    if kind in ("conv.end", "signature-block"):
        found.append(f"non-operative: {kind}")
    if el.get("skeleton") == "yes":
        found.append("non-operative: skeleton=yes")
    return found


class Document:
    """One XML file, enumerated as the spec defines the extract's records."""

    def __init__(self, path: Path):
        self.root = ET.parse(path).getroot()
        self.parent = {child: node for node in self.root.iter() for child in node}
        self.provisions: list[ET.Element] = []
        self.refs: list[ET.Element] = []
        self.langs: list[ET.Element] = []
        self.by_id: dict[str, list[ET.Element]] = defaultdict(list)
        self._walk(self.root, inside_link=False)

    def _walk(self, el: ET.Element, inside_link: bool) -> None:
        # Pre-order, so the lists are in document order.
        kind = kind_of(el)
        if el.get("id"):
            self.by_id[el.get("id")].append(el)
        if kind == "prov" or (kind in ("subprov", "label-para") and label_of(el)):
            self.provisions.append(el)
        if (kind in REFERENCE_KINDS or kind == "atidlm:link"
                or (kind in ("resourcepair", "atidlm:resourcepair") and not inside_link)
                or (kind == "quote.in" and el.get("href") is not None)):
            self.refs.append(el)
        if el.get(XML_LANG) == "mi-NZ":
            self.langs.append(el)
        for child in el:
            self._walk(child, inside_link or kind == "atidlm:link")

    def ancestors(self, el: ET.Element) -> list[ET.Element]:
        """The element's ancestors, nearest first."""

        found = []
        node = self.parent.get(el)
        while node is not None:
            found.append(node)
            node = self.parent.get(node)
        return found

    def chain(self, el: ET.Element) -> list[str]:
        """The element and its ancestors, outermost first, with the attributes
        that decide host, status, language and identity."""

        rows = []
        for node in reversed([el] + self.ancestors(el)):
            shown = {key.replace(XML_LANG, "xml:lang"): node.get(key) for key in SHOWN if node.get(key) is not None}
            label = label_of(node) if kind_of(node) in ("prov", "subprov", "label-para", "schedule", "part") else None
            rows.append(f"{kind_of(node)}{'' if label is None else ' [' + label + ']'} {shown if shown else ''}".rstrip())
        return rows

    def spec_site(self, el: ET.Element) -> ET.Element | None:
        for node in self.ancestors(el):
            if (node is self.root or kind_of(node) in TARGET_KINDS) and node.get("id"):
                return node
        return None

    def nearest_target_kind(self, el: ET.Element) -> ET.Element | None:
        for node in self.ancestors(el):
            if node is self.root or kind_of(node) in TARGET_KINDS:
                return node
        return None

    def paths(self, el: ET.Element) -> tuple[list[str], list[str]]:
        """(the spec's path, the literal nesting of labels)."""

        literal, restarted, in_schedule = [], [], False
        for node in self.ancestors(el):
            kind = kind_of(node)
            if kind == "schedule":
                in_schedule = True
            if kind in ("prov", "subprov", "label-para") and label_of(node):
                literal.append(label_of(node))
                if not in_schedule:
                    restarted.append(label_of(node))
        own = [label_of(el)] if label_of(el) else []
        return list(reversed(restarted)) + own, list(reversed(literal)) + own


def diff_rows(compare_out: Path):
    for line in iter_lines(compare_out / "rows" / "manifest.json"):
        yield line, json.loads(line)


def verdict(a, b, spec, names: dict[str, str]) -> str:
    if a == spec and b == spec:
        return "both agree with the spec"
    if a == spec:
        return f"{names['a']} agrees with the spec"
    if b == spec:
        return f"{names['b']} agrees with the spec"
    return "neither agrees with the spec"


def describe_site(doc: Document, el: ET.Element, value: str | None) -> str:
    """What a site id that is not the spec's names."""

    if value is None:
        near = doc.nearest_target_kind(el)
        if near is None:
            return "null; no enclosing target-kind element"
        text = f"null; nearest target-kind element is {kind_of(near)} " + ("with an id" if near.get("id")
                                                                           else "without an id")
        if near is doc.root:
            # Only the root encloses it: say where, two levels down.
            region = [kind_of(node) for node in reversed(doc.ancestors(el))][1:3]
            text += f", in {' > '.join(region)}"
        return text
    named = doc.by_id.get(value, [])
    if not named:
        return "names an id that is not in the file"
    kind = kind_of(named[0])
    where = "an ancestor" if any(node in doc.ancestors(el) for node in named) else "not an ancestor"
    target = kind in TARGET_KINDS or named[0] is doc.root
    return f"names {kind} ({where}){'' if target else ', not a target kind'}"


def check_row(doc: Document, row: dict, names: dict[str, str]) -> tuple[dict, list[str]]:
    """The spec's reading of one difference row: verdict, reason, element."""

    cls, kind = row["class"], row["type"]
    elements = {"provision": doc.provisions, "ref": doc.refs, "lang": doc.langs}.get(kind)
    if elements is None:
        return {"matched": False, "reason": f"no XML check for type {kind}"}, []
    if cls.endswith(" missing") or cls.endswith(" extra"):
        side = "a" if cls.endswith(" missing") else "b"
        record = row[side]
        tries = [(side, record["ordinal"])]
        key = {field: record.get(field) for field in ("kind", "id", "ref_id", "href", "label") if field in record}
    else:
        # The two sides' ordinals differ after a row only one side writes
        # (SR 2016/225's quote.in); the element is the one whose kind, ids
        # and label match the row's key, by either side's ordinal.
        tries = [("a", row["a_ordinal"])] + ([("b", row["b_ordinal"])] if row["b_ordinal"] != row["a_ordinal"] else [])
        key = row.get("key") or {}
    el, side, mismatched = None, None, []
    for side, ordinal in tries:
        if not 1 <= ordinal <= len(elements):
            mismatched = [f"ordinal {ordinal} of {len(elements)} {kind} elements"]
            continue
        el = elements[ordinal - 1]
        found = {"kind": kind_of(el), "id": el.get("id") or None, "label": label_of(el),
                 "ref_id": el.get("id") or None,
                 "href": (el.get("href") if not kind_of(el).startswith("atidlm:") else None)}
        if kind == "lang":
            # The key holds A's id, which is the element's own or its nearest
            # ancestor's; whether that is right is the check below, not here.
            found["id"] = key.get("id")
        if kind_of(el) == "atidlm:link":
            pair = next((node for node in el.iter() if kind_of(node) in ("atidlm:resourcepair", "resourcepair")),
                        None)
            found["href"] = None if pair is None else pair.get(ATIDLM + "targetXmlId")
        elif kind_of(el) in ("atidlm:resourcepair", "resourcepair"):
            found["href"] = el.get(ATIDLM + "targetXmlId")
        mismatched = [field for field, value in key.items() if field in found and found[field] != value]
        if not mismatched:
            break
    if mismatched or el is None:
        return {"matched": False, "reason": f"no element matches the row's key ({mismatched})"}, (
            doc.chain(el) if el is not None else [])
    result: dict = {"matched": True, "element": kind_of(el), "ordinal_side": names.get(side, side)}
    field = row.get("field")
    if field == "host":
        blocks = [block for node in [el] + doc.ancestors(el) for block in host_blocks(node)]
        spec = not blocks
        other = [block for block in blocks if not block.startswith("non-operative")]
        result["reason"] = ("no excluding block" if not blocks
                            else "non-operative block only: " + ", ".join(sorted(set(blocks))) if not other
                            else "excluding blocks: " + ", ".join(sorted(set(blocks))))
        result["verdict"] = verdict(row["a"], row["b"], spec, names)
    elif field == "path":
        spec, literal = doc.paths(el)
        schedule = next((node for node in doc.ancestors(el) if kind_of(node) == "schedule"), None)
        result["reason"] = "; ".join(
            f"{names[side]} " + ("the spec's path (restarted at the schedule)" if row[side] == spec
                                 else "the literal nesting" if row[side] == literal else f"{row[side]}")
            for side in ("a", "b"))
        result["schedule"] = None if schedule is None else schedule.get("id")
        result["verdict"] = verdict(row["a"], row["b"], spec, names)
    elif field == "site_id":
        site = doc.spec_site(el)
        spec = None if site is None else site.get("id")
        result["reason"] = "; ".join(f"{names[side]} {describe_site(doc, el, row[side])}"
                                     for side in ("a", "b") if row[side] != spec)
        result["verdict"] = verdict(row["a"], row["b"], spec, names)
    elif field == "id" and kind == "lang":
        own = el.get("id") or None
        above = next((node.get("id") for node in doc.ancestors(el) if node.get("id")), None)
        spec = own or above
        result["reason"] = ("own id" if own else "no own id; " + "; ".join(
            f"{names[side]} " + ("the nearest ancestor's" if row[side] == above else "null" if row[side] is None
                                 else "another id") for side in ("a", "b")))
        result["verdict"] = verdict(row["a"], row["b"], spec, names)
    elif cls.endswith(" missing") or cls.endswith(" extra"):
        result["reason"] = f"{kind_of(el)} only in {names['a'] if cls.endswith(' missing') else names['b']}"
        blocks = [block for node in [el] + doc.ancestors(el) for block in host_blocks(node)]
        result["verdict"] = ("the spec lists this element as a reference" if kind == "ref"
                             else "the spec lists this element")
        result["blocks"] = sorted(set(blocks))
    else:
        result["reason"] = f"no XML rule for {cls}"
        result["verdict"] = "unchecked"
    return result, doc.chain(el)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("compare_out", type=Path)
    parser.add_argument("xml_root", type=Path)
    parser.add_argument("-o", "--out", type=Path)
    parser.add_argument("--samples", type=int, default=3, help="rows to show per class and reason")
    args = parser.parse_args(argv)
    xml = {path.name: path for path in args.xml_root.rglob("*.xml")}
    compared = json.loads((args.compare_out / "summary.json").read_text(encoding="utf-8"))
    names = {side: (compared[side].get("header") or {}).get("parser") or side.upper() for side in ("a", "b")}
    by_file: dict[str, list[tuple[bytes, dict]]] = defaultdict(list)
    for line, row in diff_rows(args.compare_out):
        by_file[row["file"]].append((line, row))
    verdicts: dict[str, Counter] = defaultdict(Counter)
    reasons: dict[str, Counter] = defaultdict(Counter)
    candidates: dict[tuple[str, str], list[tuple[str, dict]]] = defaultdict(list)
    unmatched = []
    for name in sorted(by_file):
        doc = Document(xml[name])
        for line, row in by_file[name]:
            result, chain = check_row(doc, row, names)
            cls = row["class"]
            if not result["matched"]:
                unmatched.append({"file": name, "class": cls, "row": row, "reason": result["reason"]})
                continue
            verdicts[cls][result["verdict"]] += 1
            reasons[cls][result["reason"]] += 1
            digest = hashlib.sha256(line).hexdigest()
            candidates[(cls, result["reason"])].append(
                (digest, {"file": name, "row": row, **result, "chain": chain}))
    samples: dict[str, list[dict]] = defaultdict(list)
    for (cls, reason), items in sorted(candidates.items()):
        for _, item in sorted(items, key=lambda pair: pair[0])[:args.samples]:
            samples[cls].append(item)
    summary = {
        "a": names["a"],
        "b": names["b"],
        "classes": {cls: {"rows": sum(verdicts[cls].values()), "verdicts": dict(verdicts[cls]),
                          "reasons": dict(reasons[cls].most_common())} for cls in sorted(verdicts)},
        "unmatched": {"count": len(unmatched), "first": unmatched[:20]},
        "samples": dict(samples),
        "notice": NOTICE,
    }
    text = json.dumps(summary, indent=1, ensure_ascii=False) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(json.dumps({cls: value["verdicts"] for cls, value in summary["classes"].items()}, indent=1))
    print(json.dumps({"unmatched": len(unmatched)}))
    return 1 if unmatched else 0


if __name__ == "__main__":
    raise SystemExit(main())
