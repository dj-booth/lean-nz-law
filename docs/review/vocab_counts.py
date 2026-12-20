"""Count what the decided vocabulary reads, over the normalized corpus.

usage: vocab_counts.py NORMALIZED_DIR CORPUS_INDEX OUT_JSON [CORPUS_XML_DIR]

AUDIT-5 item 2. Over every normalized instrument (tools/ingest.py output)
and the full-corpus id index (tools/corpus_index.py):

* instruments by root kind and status;
* references by kind, host or not, and by block for non-host text (an
  explanatory note's references are counted on their own, as the brief asks);
* host references whose site is a regulation's enacting words
  (``body#pursuant``) by kind;
* ``link-metadata-only`` references (Arbortext links with no href) by the
  kind they stand for, host or not, block, and where their target id is:
  a host target of the citing instrument, another id of the citing
  instrument, an id of another corpus file (by the holder's class), or no
  corpus file at all.

With CORPUS_XML_DIR, a check by reference id: every reference element
(``intref``, ``extref``, ``leg-title``, ``amending-provision``) with an id
under a ``pursuant`` outside the skeletons, and under an ``explnote``, is
looked up in the normalized instrument (``ref_id``) and its host flag
counted, by element. A regulation's enacting words should give host
references only, except the history notes some of them carry (their
``amending-provision`` links are non-host); an explanatory note non-host
ones only. Also counts the empty labels marked ``auto.number="yes"`` by
what they label and whether it stands alone (a section's only
subprovision is printed without a number).

Ids and counts only, no text. Structural checks only, not legal advice.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw.corpus import CorpusIds  # noqa: E402

LINK = "link-metadata-only"
REF_TAGS = {"intref", "extref", "leg-title", "amending-provision"}


def check_by_id(norm: Path, corpus: Path) -> dict:
    """Host flags of the references under pursuant (outside skeletons) and
    under explnote, matched to the normalized instrument by ref_id."""

    from xml.etree import ElementTree as ET

    xml_of = {path.name: path for path in corpus.rglob("*.xml")}
    counts = collections.Counter()
    for path in sorted(norm.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        source = xml_of.get(Path(document["source_path"]).name)
        if source is None or document["kind"] != "regulation":
            continue
        host_of = {}
        for ref in document["refs"]:
            if ref.get("ref_id"):
                host_of.setdefault(ref["ref_id"], ref["host"])
        root = ET.parse(source).getroot()
        stack = [(root, None)]
        while stack:
            el, under = stack.pop()
            if el.tag in {"skeletons", "skeleton.reg"}:
                continue
            if el.tag in {"pursuant", "explnote"}:
                under = el.tag
            if under and el.tag in REF_TAGS:
                ident = el.get("id")
                if not ident:
                    counts[(under, el.tag, "no id")] += 1
                elif ident not in host_of:
                    counts[(under, el.tag, "id not found")] += 1
                else:
                    counts[(under, el.tag, "host" if host_of[ident] else "non-host")] += 1
            stack.extend((child, under) for child in el)
    return {" | ".join(key): value for key, value in sorted(counts.items())}


def empty_auto_numbered_labels(corpus: Path) -> dict:
    """Empty ``label`` elements marked ``auto.number="yes"``, by the element
    they label and whether it has same-kind siblings: an empty label is read
    as no label, so it matters whether the number would have been printed."""

    from xml.etree import ElementTree as ET

    counts = collections.Counter()
    for path in sorted(corpus.rglob("*.xml")):
        root = ET.parse(path).getroot()
        parent_of = {child: parent for parent in root.iter() for child in parent}
        for label in root.iter("label"):
            if label.get("auto.number") != "yes" or "".join(label.itertext()).strip():
                continue
            owner = parent_of[label]
            siblings = [el for el in parent_of.get(owner, []) if el.tag == owner.tag]
            counts[(owner.tag, "only one of its kind there" if len(siblings) == 1 else "with siblings")] += 1
    return {" | ".join(key): value for key, value in sorted(counts.items())}


def main() -> None:
    norm, index_path, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    index = CorpusIds.load(index_path)
    roots = collections.Counter()
    refs = collections.Counter()
    non_host_blocks = collections.Counter()
    pursuant = collections.Counter()
    links = collections.Counter()
    link_where = collections.Counter()
    link_files = set()
    examples = collections.defaultdict(list)
    for number, path in enumerate(sorted(norm.glob("*.json"))):
        document = json.loads(path.read_text(encoding="utf-8"))
        roots[(document["kind"], document["status"])] += 1
        host_ids = {target["id"]: target["status"] for target in document["targets"]
                    if target.get("host", True) and target["id"]}
        own_ids = {target["id"] for target in document["targets"]} | {item["id"] for item in document["non_targets"]}
        for ref in document["refs"]:
            kind = ref["kind"]
            refs[(kind, "host" if ref["host"] else "non-host")] += 1
            if not ref["host"]:
                non_host_blocks[(ref["block"], kind)] += 1
            elif ref["site"].endswith("#pursuant"):
                pursuant[kind] += 1
            if ref.get("ref_kind") != LINK:
                continue
            link_files.add(document["id"])
            target = ref["href"]
            links[(ref["link_kind"], "host" if ref["host"] else "non-host", ref["block"])] += 1
            if target in host_ids:
                place = f"host target of the citing instrument ({host_ids[target]})"
            elif target in own_ids:
                place = "other id of the citing instrument"
            elif target in index:
                classes = sorted({holder["class"] for holder in index.holders(target)})
                place = "id of another corpus file (" + "/".join(classes) + ")"
            else:
                place = "in no corpus file"
            link_where[(ref["link_kind"], place)] += 1
            if place == "in no corpus file" and ref["link_kind"] == "intref" and len(examples["intref"]) < 10:
                examples["intref"].append([path.name, ref.get("link_id"), target])
        if number % 1000 == 0:
            print(f"{number} instruments", file=sys.stderr, flush=True)

    def table(counter):
        return {" | ".join(key) if isinstance(key, tuple) else key: value
                for key, value in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))}

    by_id_check = check_by_id(norm, Path(sys.argv[4])) if len(sys.argv) > 4 else None
    auto_numbered = empty_auto_numbered_labels(Path(sys.argv[4])) if len(sys.argv) > 4 else None

    payload = {
        "notice": "Structural checks only, not legal advice. Ids and counts, no text.",
        "instruments": sum(roots.values()),
        "roots": table(roots),
        "refs_by_kind_and_host": table(refs),
        "non_host_refs_by_block_and_kind": table(non_host_blocks),
        "host_refs_in_pursuant_by_kind": table(pursuant),
        "link_metadata_only": {
            "links": sum(links.values()),
            "instruments": len(link_files),
            "by_kind_host_block": table(links),
            "target": table(link_where),
            "intref_targets_in_no_corpus_file": examples["intref"],
        },
        "host_flag_by_ref_id": by_id_check,
        "empty_auto_numbered_labels": auto_numbered,
    }
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=1)[:6000])


if __name__ == "__main__":
    main()
