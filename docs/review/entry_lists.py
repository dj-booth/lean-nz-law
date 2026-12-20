#!/usr/bin/env python3
"""Scratch: for each container (entry, form, schedule.misc, def-para...) inside
an element, show the label-para lists held by each of its child blocks, when
some label repeats across the blocks.

usage: entry_lists.py <xml> <element id>

Committed from work2/run4/entry_lists.py in queue 05 item 0, as it was run for AUDIT-3 item 4.
Hardcoded paths are now relative to this file or to the home directory.
It measured the code of that time and was not re-run at a later commit.
"""
import sys
import xml.etree.ElementTree as ET

path, ident = sys.argv[1], sys.argv[2]
root = ET.parse(path).getroot()
target = next(el for el in root.iter() if el.get("id") == ident)


def label_of(el):
    lab = el.find("label")
    return "".join(lab.itertext()).strip() if lab is not None else ""


def first_words(el, n=60):
    return " ".join("".join(el.itertext()).split())[:n]


def lists_below(el):
    """label-para lists in el's subtree, not descending into label-paras."""
    out = []
    for child in el:
        if child.tag == "label-para":
            continue
        labels = [label_of(g) for g in child if g.tag == "label-para"]
        if labels:
            out.append((child, labels))
        out.extend(lists_below(child))
    return out


count = 0
for el in target.iter():
    if el.tag == "label-para":
        continue
    blocks = [(c, [label_of(g) for g in c if g.tag == "label-para"]) for c in el]
    blocks = [(c, labels) for c, labels in blocks if labels]
    seen = {}
    repeat = False
    for c, labels in blocks:
        for lab in labels:
            if lab in seen:
                repeat = True
            seen[lab] = True
    if not repeat:
        continue
    count += 1
    print("==", el.tag, el.get("id") or "", "|", first_words(el, 70))
    for c, labels in blocks:
        txt = c.find("text")
        print("    ", c.tag, c.get("id") or "", ",".join(labels), "|", first_words(txt, 60) if txt is not None else "")
print("containers with a label repeated across child blocks:", count)
