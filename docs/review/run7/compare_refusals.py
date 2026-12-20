#!/usr/bin/env python3
"""Compare a fresh fail-closed ingest's refusal file with a committed results/corpus/refusals.json.

Committed from work2/run7/compare_refusals.py (queue 06 item 3); the code
is unchanged. It backs the queue-04 closing check (3a6ed75,
docs/PILOT-claude.md, row "2 Fail-closed full-corpus run"): the refusal
list at 42db77e matches results/corpus/refusals.json exactly, with 52
element and 44 attribute names and 384 signatures with the same files.

usage: compare_refusals.py <fresh <out>.refusals.json> <committed refusals.json>
Compares the summary, the per-element and per-attribute refused-file counts,
and the signatures (reason, elements, attributes) with their file lists
("file nearest-id").

Command used (04 run, repo at 42db77e; the first file came from
`python3 -B tools/ingest.py CORPUS_XML --recursive --classification pco
-o <scratch>/corpus-norm --quiet`, exit 2):
  python3 -I compare_refusals.py <scratch>/corpus-norm.refusals.json results/corpus/refusals.json
The committed file has changed since (82bed04 added a reasons list), so a
rerun compares with `git show 42db77e:results/corpus/refusals.json`.
Structural checks of published text, not legal advice.
"""
import collections
import json
import sys
from pathlib import Path

fresh = json.load(open(sys.argv[1]))
committed = json.load(open(sys.argv[2]))
print("fresh summary:", {k: v for k, v in fresh["summary"].items() if not isinstance(v, dict) or k == "refused_by_reason"})
print("committed summary:", committed["summary"])
by_element, by_attribute = collections.Counter(), collections.Counter()
signatures = collections.defaultdict(list)
for row in fresh["refusals"]:
    by_element.update(row["elements"])
    by_attribute.update(row["attributes"])
    key = (row["reason"], tuple(row["elements"]), tuple(row["attributes"]))
    signatures[key].append(f"{Path(row['file']).name} {row['id']}")
print("by element same:", dict(by_element) == committed["refused_files_by_element"],
      len(by_element), len(committed["refused_files_by_element"]))
print("by attribute same:", dict(by_attribute) == committed["refused_files_by_attribute"],
      len(by_attribute), len(committed["refused_files_by_attribute"]))
old = {(s["reason"], tuple(s["elements"]), tuple(s["attributes"])): sorted(s["file_and_nearest_id"])
       for s in committed["signatures"]}
new = {key: sorted(files) for key, files in signatures.items()}
print("signatures:", len(new), "fresh,", len(old), "committed; same keys:", set(new) == set(old))
differ = [key for key in set(new) | set(old) if new.get(key) != old.get(key)]
print("signatures whose file lists differ:", len(differ))
for key in differ[:5]:
    print("  ", key[0], key[1][:4], len(new.get(key, [])), len(old.get(key, [])))
