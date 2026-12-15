"""Find Astra's 20 hand-checked duplicate groups among `dup_corpus.py` rows.

Astra's verdicts are read, read-only, from its branch with `git show`:
fixtures/astra/duplicate-checks.json, columns work, first_element,
assessment, basis. first_element is the 1-based position of the group's
first member in document order (`root.iter()`), as in Astra's
tools/verify/review_duplicates.py. For each verdict the element at that
position is looked up in the corpus XML. Every row of each given
`dup_corpus.py` output that is in that file, whose label path ends with the
element's label and whose ids include the element's id ("" when it has
none) is listed with its kind. A group counts as still live when one of its
rows is `live`.

Backs the duplicate restatement in docs/PILOT-claude.md, "Queue 05 item 3".

usage: dup_astra20.py CORPUS_XML DUP_JSON [DUP_JSON ...] [--ref REF]
"""
import collections
import glob
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET


def verdicts(ref):
    text = subprocess.run(["git", "show", ref + ":fixtures/astra/duplicate-checks.json"],
                          check=True, capture_output=True, text=True).stdout
    data = json.loads(text)
    return [dict(zip(data["columns"], row)) for row in data["rows"]]


def label_of(node):
    label = node.find("label")
    if label is None:
        return ""
    return " ".join("".join(label.itertext()).replace("﻿", "").split())


def rows_of(path):
    data = json.load(open(path, encoding="utf-8"))
    return data["rows"] if isinstance(data, dict) else data


def main(argv):
    ref = "origin/codex/astra-tooling"
    if "--ref" in argv:
        i = argv.index("--ref")
        ref = argv[i + 1]
        del argv[i:i + 2]
    corpus, outputs = argv[0], argv[1:]
    runs = [(os.path.basename(p), rows_of(p)) for p in outputs]
    tally = {name: collections.Counter() for name, _ in runs}
    for n, check in enumerate(verdicts(ref), 1):
        found = glob.glob(os.path.join(corpus, "*", check["work"] + "_*.xml"))
        assert len(found) == 1, (check["work"], found)
        name = os.path.basename(found[0])
        nodes = list(ET.parse(found[0]).getroot().iter())
        node = nodes[check["first_element"] - 1]
        label, node_id = label_of(node), node.get("id", "")
        print("%2d %-16s %s @%d <%s id=%r> label %r" % (
            n, check["assessment"], check["work"], check["first_element"], node.tag, node_id, label))
        print("   Astra: " + check["basis"])
        for run, rows in runs:
            hits = [r for r in rows if r["file"] == name and node_id in r["ids"]
                    and (r["path"] == label or r["path"].endswith("/" + label))]
            kinds = sorted({r["kind"] for r in hits})
            live = "live" in kinds
            tally[run][(check["assessment"], "still live" if live else "not live")] += 1
            print("   %-22s %s" % (run, ", ".join(
                "%s %s %s" % (r["kind"], r["path"], r["ids"]) for r in hits) or "(no row)"))
    print()
    for run, counts in tally.items():
        print(run)
        for key in sorted(counts):
            print("   %-16s %-10s %d" % (key[0], key[1], counts[key]))


if __name__ == "__main__":
    main(sys.argv[1:])
