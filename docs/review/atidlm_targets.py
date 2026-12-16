"""Where the corpus's host Arbortext links point (backlog B8; a measurement, not findings).

An ``atidlm:link`` stands where an ``intref``, ``extref``, ``leg-title`` or
``amending-provision`` would; its kind is its resource pair's markupType and
its target the pair's targetXmlId (docs/DESIGN.md, "Arbortext links"). No
check reads these links, and the report's coverage warnings count them: in
1,912 instruments they are the only host references that stand for a
cross-reference. This looks up every host link's target in the full-corpus
id index: held by the citing instrument, by one other, by several, or by
none, and what the holding element is there (host, non-host or non-target;
its status). It does not make them findings.

Mechanical, not a Lean claim. Structural checks of published text, not legal
advice. Not an official version.

usage: atidlm_targets.py NORM IDS OUT_JSON
  NORM: tools/ingest.py output (the full records: link_kind is dropped by the report's slimmed copy)
  IDS: tools/corpus_index.py output
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw import DISCLAIMER  # noqa: E402
from nzlaw.corpus import CorpusIds  # noqa: E402

LINK_KINDS = ("atidlm:link", "resourcepair")


def place(me: str, target: str, holders: list[dict]) -> str:
    if not target:
        return "no target id"
    if not holders:
        return "nowhere in the corpus"
    mine = [holder for holder in holders if holder["instrument"] == me]
    others = {holder["instrument"] for holder in holders if holder["instrument"] != me}
    if mine:
        return "own instrument and others" if others else "own instrument only"
    return "one other instrument" if len(others) == 1 else "several other instruments"


def measure(norm: Path, corpus: CorpusIds) -> dict:
    by_place = collections.Counter()
    by_holder = collections.Counter()
    examples = collections.defaultdict(list)
    instruments = set()
    for path in sorted(norm.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        me = document["id"]
        for ref in document["refs"]:
            if not (ref["host"] and ref["kind"] in LINK_KINDS):
                continue
            instruments.add(me)
            target = ref.get("href") or ""
            holders = corpus.holders(target) if target else []
            where = place(me, target, holders)
            first = ([holder for holder in holders if holder["instrument"] == me] or holders or [None])[0]
            holder = f"{first['class']}, {first['status']}" if first else "none"
            kind = ref.get("link_kind") or "unknown"
            by_place[(kind, where)] += 1
            by_holder[(kind, where, holder)] += 1
            if len(examples[(kind, where)]) < 3:
                examples[(kind, where)].append({"instrument_id": me, "site": ref["site"], "target_id": target,
                                                "text": (ref.get("text") or "")[:60], "holder": holder})
    return {
        "kind": "arbortext-link-targets",
        "disclaimer": DISCLAIMER,
        "note": ("Where each host Arbortext link's target id is in the full-corpus id index, by the reference "
                 "kind the link stands for. A measurement of what no check reads, not findings and not a Lean "
                 "claim. 'own instrument' is the citing instrument; the holder is the element's class (host, "
                 "non-host, non-target) and status in the first holding file."),
        "instruments_with_host_links": len(instruments),
        "host_links": sum(by_place.values()),
        "by_kind_and_place": {f"{kind} | {where}": number for (kind, where), number in sorted(by_place.items())},
        "by_kind_place_and_holder": {f"{kind} | {where} | {holder}": number
                                     for (kind, where, holder), number in sorted(by_holder.items())},
        "examples": {f"{kind} | {where}": rows for (kind, where), rows in sorted(examples.items())},
    }


def main(argv: list[str]) -> int:
    norm, ids, out = (Path(item) for item in argv)
    result = measure(norm, CorpusIds.load(ids))
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("instruments_with_host_links", "host_links",
                                                    "by_kind_and_place")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
