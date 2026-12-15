"""List a report's shared ids that have no host copy anywhere, grouped by the
instruments that carry them, with the class and kind of every copy. Backs the
"31 with no host copy anywhere" row in docs/PILOT-claude.md (AUDIT-4 item 5).

usage: nohost_shared.py <report.json> <corpus index .json.gz>
"""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw.corpus import CorpusIds  # noqa: E402

report = json.load(open(sys.argv[1], encoding="utf-8"))
corpus = CorpusIds.load(sys.argv[2])
titles = {entry["root_id"]: (entry["title"], entry["work_id"]) for entry in corpus.files}
rows = report["shared_ids"]
host = [row for row in rows if any(copy["class"] == "host" for copy in row["copies"])]
nohost = [row for row in rows if not any(copy["class"] == "host" for copy in row["copies"])]
print(f"shared ids: {len(rows)}; with a host copy {len(host)}; with none {len(nohost)}")
groups = collections.Counter(tuple(sorted(set(row["instruments"]))) for row in nohost)
for instruments, count in groups.most_common():
    print(count, [(ident, *titles.get(ident, ("?", "?"))) for ident in instruments])
    for row in nohost:
        if tuple(sorted(set(row["instruments"]))) == instruments and count < 3:
            print("   ", row["id"], [(copy["instrument"], copy["class"], copy["kind"]) for copy in row["copies"]],
                  row["decision"])
print(collections.Counter((copy["class"], copy["kind"]) for row in nohost for copy in row["copies"]))
