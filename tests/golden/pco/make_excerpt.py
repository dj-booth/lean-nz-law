#!/usr/bin/env python3
"""Prune the Crimes Act 1961 XML to the small regression excerpt next to this file.

Whole elements are removed; nothing is edited. Kept, in document order: the
root, the cover title, front, section 1 (its intrefs are the ones
audit/mutate2.py mutates), the first three definitions of section 2, every
section and Part that section 1 or Schedule 1AA cites (a cited section keeps
only its label and heading; a Part keeps its label, heading and cited
sections), Schedule 1AA, and the first skeleton Act of <end> trimmed to three
provisions (the non-host provisions mutate2.py's M9 retargets to).

A cited section directly under <body> is kept as well as one inside a Part:
Schedule 1AA's empowering provision cites section 4A (LMS170475), which sits
directly under <body>. Before the parser read references outside labelled
provisions (review N02, AUDIT-1 A6), that link was not a host reference, and
the earlier excerpt dropped section 4A (AUDIT-3 item 1a).

usage: make_excerpt.py <crimes.xml> <out.xml>
"""
import copy
import sys
import xml.etree.ElementTree as ET

REFERENCES = ("intref", "extref")


def label_and_heading(element: ET.Element) -> ET.Element:
    kept = ET.Element(element.tag, dict(element.attrib))
    for child in element:
        if child.tag in ("label", "heading"):
            kept.append(copy.deepcopy(child))
    return kept


def main(src: str, out: str) -> None:
    root = ET.parse(src).getroot()
    new = ET.Element(root.tag, dict(root.attrib))
    new.text = "\n"

    cover = root.find("cover")
    kept_cover = ET.SubElement(new, "cover", dict(cover.attrib))
    kept_cover.append(copy.deepcopy(cover.find("title")))
    new.append(copy.deepcopy(root.find("front")))

    body = root.find("body")
    section_1 = body.find("prov[@id='DLM327386']")
    section_2 = body.find("prov[@id='DLM327394']")
    schedule = root.find("schedule.group/schedule[@id='LMS170495']")
    cited = {el.get("href") for el in section_1.iter("intref")}
    cited |= {el.get("href") for el in schedule.iter("intref")}

    kept_body = ET.SubElement(new, "body", dict(body.attrib))
    for child in body:
        if child is section_1:
            kept_body.append(copy.deepcopy(child))
        elif child is section_2:
            pruned = copy.deepcopy(child)
            # keep the first three def-paras of section 2, drop the rest
            for container in pruned.iter():
                definitions = [item for item in list(container) if item.tag == "def-para"]
                for extra in definitions[3:]:
                    container.remove(extra)
            kept_body.append(pruned)
        elif child.tag == "prov" and child.get("id") in cited:
            kept_body.append(label_and_heading(child))
        elif child.tag == "part":
            provisions = [p for p in child.iter("prov") if p.get("id") in cited]
            if child.get("id") not in cited and not provisions:
                continue
            part = label_and_heading(child)
            for provision in provisions:
                part.append(label_and_heading(provision))
            kept_body.append(part)

    group = root.find("schedule.group")
    kept_group = ET.SubElement(new, "schedule.group", dict(group.attrib))
    kept_group.append(copy.deepcopy(schedule))

    end = root.find("end")
    kept_end = ET.SubElement(new, "end", dict(end.attrib))
    skeletons = end.find("skeletons")
    kept_skeletons = ET.SubElement(kept_end, "skeletons", dict(skeletons.attrib))
    first = copy.deepcopy(skeletons.find("skeleton.act"))
    kept = 0
    for container in list(first.iter()):
        for child in list(container):
            if child.tag in ("prov", "part", "crosshead"):
                if kept >= 3 or child.tag != "prov":
                    container.remove(child)
                else:
                    kept += 1
    kept_skeletons.append(first)

    ids = {el.get("id") for el in new.iter() if el.get("id")}
    missing = sorted(href for href in cited if href not in ids)
    if missing:
        raise SystemExit(f"cited targets missing from the excerpt: {missing}")

    ET.indent(new, space=" ")
    text = ET.tostring(new, encoding="unicode")
    header = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!-- Excerpt of the Crimes Act 1961 (1961 No 43), PCO XML version as at 23 September 2026, "
        "pruned for a regression test: whole elements were removed (the sections that section 1 and Schedule 1AA cite keep "
        "only their label and heading), nothing was edited. "
        "New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. "
        "Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version. -->\n"
    )
    with open(out, "w", encoding="utf-8") as handle:
        handle.write(header + text + "\n")
    print(out, len(header + text), "bytes; cited", sorted(cited))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
