"""Census of Arbortext link metadata (``atidlm:link``) in the corpus.

usage: atidlm_census.py CORPUS_XML_DIR CORPUS_INDEX OUT_JSON

An ``atidlm:link`` is a link recorded by the Arbortext link manager. It has
no ``href``: its kind is the ``atidlm:markupType`` of its
``atidlm:resourcepair`` and its target the pair's ``atidlm:targetXmlId``.
For every link this script records:

* how many resource pairs it has, their markup types, and whether each
  pair's ``atidlm:sourceXmlId`` equals the link's own ``atidlm:xmlId``;
* whether an ``intref``, ``extref``, ``leg-title`` or
  ``amending-provision`` that encloses the link, sits inside it, or is a
  sibling in the same parent carries the target id as its ``href``
  (a link whose target no href carries is ``link-metadata-only``);
* the element the link sits in;
* where the target id is: in the citing file, in another corpus file
  (with the full-corpus id index), or nowhere.

Also counts the non-namespaced ``resourcepair``/``metadata`` elements and
the ``atidlm:delete``/``delete`` markers. Names, ids and counts only, no
text. Structural checks only, not legal advice.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw.corpus import CorpusIds  # noqa: E402

A = "{http://www.arbortext.com/namespace/atidlm}"
REF_TAGS = {"intref", "extref", "leg-title", "amending-provision"}


def main() -> None:
    corpus, index_path, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    index = CorpusIds.load(index_path)
    counts = collections.Counter()
    by_type = collections.Counter()
    parents = collections.Counter()
    where = collections.Counter()
    files_with = collections.Counter()
    examples = collections.defaultdict(list)
    for path in sorted(corpus.rglob("*.xml")):
        root = ET.parse(path).getroot()
        parent_of = {child: parent for parent in root.iter() for child in parent}
        own_ids = {el.get("id") for el in root.iter() if el.get("id")}
        found = False
        for el in root.iter():
            if el.tag in {A + "delete", "delete"}:
                counts[f"delete markers ({el.tag.replace(A, 'atidlm:')})"] += 1
            if el.tag == "resourcepair":
                counts["non-namespaced resourcepair"] += 1
                examples["non-namespaced resourcepair"].append(
                    [path.name, el.get(A + "markupType"), el.get(A + "targetXmlId")])
            if el.tag != A + "link":
                continue
            found = True
            counts["links"] += 1
            pairs = [pair for pair in el if pair.tag == A + "resourcepair"]
            types = sorted({pair.get(A + "markupType") or "" for pair in pairs})
            targets = sorted({pair.get(A + "targetXmlId") or "" for pair in pairs})
            counts[f"resource pairs: {len(pairs)}"] += 1
            source_ok = all((pair.get(A + "sourceXmlId") or "") == (el.get(A + "xmlId") or "") for pair in pairs)
            counts["source id = link id" if source_ok else "source id differs"] += 1
            parent = parent_of.get(el)
            parents[parent.tag if parent is not None else "(root)"] += 1
            if len(pairs) != 1 or len(types) != 1 or len(targets) != 1 or not targets[0]:
                counts["unclassifiable (not one pair with one type and one target)"] += 1
                examples["unclassifiable"].append([path.name, el.get(A + "xmlId"), len(pairs), types, targets])
                continue
            kind, target = types[0], targets[0]
            by_type[kind] += 1
            # href-bearing references around the link: ancestors, descendants, siblings.
            near = []
            node = parent
            while node is not None:
                if node.tag in REF_TAGS:
                    near.append(node)
                node = parent_of.get(node)
            near += [d for d in el.iter() if d.tag in REF_TAGS]
            if parent is not None:
                near += [s for s in parent if s.tag in REF_TAGS]
            carried = any((ref.get("href") or "") == target for ref in near)
            counts["target carried by a nearby href" if carried else "link-metadata-only"] += 1
            if target in own_ids:
                place = "in the citing file"
            elif target in index:
                place = "in another corpus file"
            else:
                place = "nowhere in the corpus"
            where[(kind, place)] += 1
            if place == "nowhere in the corpus" and len(examples[f"nowhere:{kind}"]) < 5:
                examples[f"nowhere:{kind}"].append([path.name, el.get(A + "xmlId"), target])
        if found:
            files_with["files with atidlm:link"] += 1
    payload = {
        "notice": "Structural checks only, not legal advice. Ids and counts, no text.",
        "counts": dict(counts),
        "files": dict(files_with),
        "by_markup_type": dict(by_type),
        "parents": dict(parents.most_common()),
        "target_location": {f"{kind}: {place}": n for (kind, place), n in sorted(where.items())},
        "examples": {key: value[:10] for key, value in examples.items()},
    }
    out.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=1)[:3000])


if __name__ == "__main__":
    main()
