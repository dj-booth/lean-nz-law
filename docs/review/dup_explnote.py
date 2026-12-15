"""Check why duplicate rows of one `dup_corpus.py` run are gone from a later run.

For every row of OLD whose key (file, context, language, label path, ids) is
not in NEW, the corpus XML is read and the row's last label is counted
twice: among labels inside an explanatory note (`explnote`), and among
labels outside one. A row whose label occurs in the explanatory note is one
the AUDIT-5 item 2 rule ends: the note is now non-host and numbers on its
own. Also prints where the label's other occurrences are (pursuant
paragraph, body, schedule).

Backs the duplicate restatement in docs/PILOT-claude.md, "Queue 05 item 3".

usage: dup_explnote.py CORPUS_XML OLD.json NEW.json
"""
import collections
import glob
import json
import os
import sys
import xml.etree.ElementTree as ET


def rows_of(path):
    data = json.load(open(path, encoding="utf-8"))
    return data["rows"] if isinstance(data, dict) else data


def key(row):
    return (row["file"], row.get("ctx"), row.get("lang"), row.get("path"), tuple(row["ids"]))


def label_text(node):
    return " ".join("".join(node.itertext()).replace("﻿", "").split())


def places(path):
    """label text -> Counter of where each label element sits."""
    root = ET.parse(path).getroot()
    found = collections.defaultdict(collections.Counter)

    def visit(node, where):
        if node.tag == "explnote":
            where = "explnote"
        elif node.tag == "pursuant" and where == "other":
            where = "pursuant"
        elif node.tag == "body" and where == "other":
            where = "body"
        elif node.tag == "schedule" and where == "other":
            where = "schedule"
        for child in node:
            if child.tag == "label":
                found[label_text(child)][where] += 1
            visit(child, where)

    visit(root, "other")
    return found


def main(corpus, old_path, new_path):
    new = {key(row) for row in rows_of(new_path)}
    gone = [row for row in rows_of(old_path) if key(row) not in new]
    tally = collections.Counter()
    cache = {}
    for row in gone:
        name = row["file"]
        if name not in cache:
            (path,) = glob.glob(os.path.join(corpus, "*", name))
            cache[name] = places(path)
        label = row["path"].split("/")[-1]
        where = cache[name].get(label, collections.Counter())
        in_note = where["explnote"] > 0
        tally["rows gone"] += 1
        tally["label in the explanatory note" if in_note else "label not in the explanatory note"] += 1
        print("%-64s %-6s %-5s ids %-28s %s" % (name, row["kind"], label, ",".join(i or "-" for i in row["ids"]),
                                               dict(where)))
    print(dict(tally))


if __name__ == "__main__":
    main(*sys.argv[1:4])
