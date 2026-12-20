"""Lean claim sets for the pilot under two corpus indexes (item 7 check).

Committed from work2/run5/claims_compare.py (queue 05 item 0). The only change is
that the repository's tools are imported relative to this file.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.faults import CorpusIndex, lean_ext_refs, resolve_instrument  # noqa: E402

norm = Path(sys.argv[1])
docs = [json.loads(p.read_text()) for p in sorted(norm.glob("*.json"))]
result = {}
for name in sys.argv[2:]:
    index = CorpusIndex.build(docs, CorpusIds.load(Path(name)))
    claims = set()
    ints = 0
    for doc in docs:
        resolved = resolve_instrument(doc, index)
        ints += len(resolved["int_refs"])
        for ref in lean_ext_refs(resolved):
            claims.add((doc["id"], ref["site"], ref["href"], ref.get("prov_status"), ref.get("instr_status")))
    result[name] = (ints, claims)
    print(Path(name).name, "int refs", ints, "ext claims", len(claims))
names = sys.argv[2:]
if len(names) == 2:
    a, b = result[names[0]][1], result[names[1]][1]
    print("ext claims only in first", len(a - b), "only in second", len(b - a))
