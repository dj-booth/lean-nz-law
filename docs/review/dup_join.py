"""Compare two `dup_corpus.py` outputs row by row.

Rows are joined by file, context, language, label path and ids. Scope is
left out of the key, because a rule change can add or renumber scope steps.
Prints the row counts and kinds of each run (all read files, and
gate-admitted files only), then every change of kind with up to six
examples. Backs the whole-corpus counts in docs/PILOT-claude.md, "Astra's
request 3 (fcf050a)".

usage: dup_join.py <old.json> <new.json>
"""
import collections
import json
import sys


def load(path):
    data = json.load(open(path, encoding="utf-8"))
    rows = data["rows"] if isinstance(data, dict) else data
    out = collections.defaultdict(list)
    for row in rows:
        out[(row["file"], row.get("ctx"), row.get("lang"), row.get("path"), tuple(row["ids"]))].append(row)
    return rows, out


old_rows, old = load(sys.argv[1])
new_rows, new = load(sys.argv[2])
print("rows", len(old_rows), "->", len(new_rows))
for name, rows in (("old", old_rows), ("new", new_rows)):
    print(name, dict(collections.Counter(row["kind"] for row in rows)),
          "admitted:", dict(collections.Counter(row["kind"] for row in rows if row.get("admitted"))))
moves = collections.Counter()
examples = collections.defaultdict(list)
for key in sorted(set(old) | set(new), key=str):
    a, b = old.get(key, []), new.get(key, [])
    for i in range(max(len(a), len(b))):
        before = a[i]["kind"] if i < len(a) else "(none)"
        after = b[i]["kind"] if i < len(b) else "(none)"
        if before != after:
            moves[(before, after)] += 1
            if len(examples[(before, after)]) < 6:
                examples[(before, after)].append((key[0][:48], key[3], (a or b)[0].get("where")))
for move, count in moves.most_common():
    print(count, move)
    for example in examples[move]:
        print("    ", example)
