#!/usr/bin/env python3
"""Scratch: show the children of list-holding blocks around duplicated labels.

usage: sibling_runs.py <xml> <element id>
For every element inside <element id> whose direct label-para children
repeat a label, print the sequence of its children: tag, id, label or
defined term, and the first words of text.

Committed from work2/run4/sibling_runs.py in queue 05 item 0, as it was run for AUDIT-3 item 4.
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


for el in target.iter():
    labels = [label_of(c) for c in el if c.tag == "label-para"]
    if len(labels) == len(set(labels)):
        continue
    print("==", el.tag, el.get("id"), "children:", len(el))
    for child in el:
        if child.tag == "label-para":
            print("   label-para", "[" + label_of(child) + "]", first_words(child, 50))
        elif child.tag == "def-para":
            term = child.find(".//def-term")
            print("   def-para", child.get("id"), "term:", first_words(term, 40) if term is not None else "?")
        else:
            print("  ", child.tag, child.get("id") or "", first_words(child, 50))
