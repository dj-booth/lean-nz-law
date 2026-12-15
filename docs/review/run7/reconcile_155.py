#!/usr/bin/env python3
"""Find which live duplicate rows made the withdrawn 155 "note-mark" figure, against Astra's 148.

Committed from work2/run7/reconcile_155.py (queue 06 item 3); the code is
unchanged. It backs the 15e0550 claim "on the same rows the rough rule
finds Astra's 148 plus 7 quoted or bracketed numbers: 148 + 7 = 155". The
same comparison is in docs/review/note_mark_155.py, committed in 15e0550,
which supersedes this script.

usage: reconcile_155.py <repo> <dup-corpus.json> [...]
For each scratch output of work2/run4/dup_corpus.py (c88297e-era code), count
live rows, apply dup_classes.py's rough regex and the repo's NOTE_MARK
(Astra's predicate) to the leaf label, and list the rows where they differ.

Command used (04 run), on three run-4 outputs of dup_corpus.py:
  python3 -I reconcile_155.py <repo> <run4>/dup-corpus.json <run4>/dup-corpus2.json <run4>/dup-corpus3.json
The 412-live rows of c88297e can be regenerated with
`docs/review/dup_corpus.py CORPUS_XML OUT.json --commit c88297e`.
"""
import collections
import json
import re
import sys
from pathlib import Path

repo = Path(sys.argv[1])
sys.path.insert(0, str(repo / "tools"))
from nzlaw.faults import is_note_mark  # noqa: E402

ROUGH = re.compile(r"[^0-9A-Za-z.\s]")

for name in sys.argv[2:]:
    data = json.load(open(name))
    rows = data["rows"]
    kinds = collections.Counter(row["kind"] for row in rows)
    live = [row for row in rows if row["kind"] == "live"]
    rough = [row for row in live if ROUGH.search(row["path"].split("/")[-1])]
    astra = [row for row in live if is_note_mark(row["path"].split("/")[-1])]
    print(f"== {name}: rows {len(rows)} {dict(kinds)}")
    print(f"   live {len(live)} in {len({r['file'] for r in live})} files")
    print(f"   rough regex {len(rough)} rows in {len({r['file'] for r in rough})} files;"
          f" Astra predicate {len(astra)} rows in {len({r['file'] for r in astra})} files")
    only_rough = [row for row in rough if row not in astra]
    only_astra = [row for row in astra if row not in rough]
    print(f"   only rough: {len(only_rough)}; only Astra: {len(only_astra)}")
    for row in only_rough + only_astra:
        side = "rough" if row in only_rough else "astra"
        print(f"     [{side}] {row['file']} ctx={row['ctx']} path={row['path']!r} ids={row['ids']}")
    labels = collections.Counter(row["path"].split("/")[-1] for row in only_rough)
    print("   leaf labels only rough:", dict(labels))
