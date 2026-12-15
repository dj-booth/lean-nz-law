"""Survey the markup the parser's vocabulary gate refuses, name by name.

usage: vocab_survey.py CORPUS_XML_DIR OUT_JSON [--vocabulary current|audit4]

``current`` (the default) is the vocabulary of the tree this script runs
from (``parse_xml.KNOWN_ELEMENTS`` and ``KNOWN_ATTRIBUTES``). ``audit4`` is
the vocabulary before AUDIT-5 item 2: the current one less the decided
names (``DECIDED_ELEMENTS``, ``DECIDED_ATTRIBUTES``). It reproduces the
AUDIT-4 baseline (7,609 refused files; 115,112 citation hrefs under unseen
markup).

For every element and attribute name outside the vocabulary, over every
XML file under CORPUS_XML_DIR:

* files and occurrences;
* for an element: its parents and its children (the most common of each),
  and the labelled provisions (``prov``, ``subprov``, ``label-para``), ids
  and references in or under it;
* for an attribute: the elements that carry it, its most common values
  (attribute values such as dates and flags, never text), and the
  references under the elements that carry it.

A reference is an ``intref``, ``extref`` or ``leg-title`` with a non-empty
``href`` (a citation href), or an ``amending-provision``, ``term``,
``pageref`` or ``atidlm:link`` element, counted by kind; only citation
hrefs enter ``citation_hrefs``. A reference is *under unseen markup*
when it, or an ancestor below the root, has an unseen name or carries an
unseen attribute: the rule of ``parse_xml.unvetted_ids``, which leaves the
root's own name and attributes out. Astra's
``coverage.below_root.citation_hrefs`` counts the same thing (115,112 at
79fb26a). Per-name counts include the root's names (refs under
``regulation`` are every reference of a regulation).

Names and counts only: no text of the legislation is written. Attribute
values are kept only for attributes whose values are codes, dates or flags;
the values of editor and link-manager attributes (user names, file paths,
target names, ids) are replaced by a count of distinct values. Structural
checks only, not legal advice.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw import parse_xml as P  # noqa: E402

CITATIONS = ("intref", "extref", "leg-title")
# atidlm:link is counted as a kind of its own (a link with no href).
OTHER_REFS = ("amending-provision", "term", "pageref", "atidlm:link")
# Attributes whose values are never written: personal names and user ids
# (editor metadata), file paths, and link-manager names, keys and ids.
REDACTED = {"fullname", "user", "color", "description", "instructing.office"} | {
    "atidlm:" + name for name in ("key", "name", "value", "seqNum", "sourceXmlId", "targetKey", "targetXmlId",
                                  "targetName", "sourceName", "targetLocator", "sourceLocator", "xmlId",
                                  "parentFolderId")
}


def vocabulary(which: str) -> tuple[frozenset, frozenset]:
    """The (elements, attributes) known under ``which``."""

    if which == "current":
        return P.KNOWN_ELEMENTS, P.KNOWN_ATTRIBUTES
    if which == "audit4":
        return P.KNOWN_ELEMENTS - set(P.DECIDED_ELEMENTS), P.KNOWN_ATTRIBUTES - set(P.DECIDED_ATTRIBUTES)
    raise SystemExit(f"unknown vocabulary {which!r}")


def survey(files: list[Path], known_el=None, known_attr=None) -> dict:
    known_el = P.KNOWN_ELEMENTS if known_el is None else known_el
    known_attr = P.KNOWN_ATTRIBUTES if known_attr is None else known_attr
    name = P.readable_name
    elements: dict[str, dict] = {}
    attributes: dict[str, dict] = {}
    totals = collections.Counter()

    def el_entry(key):
        return elements.setdefault(key, {"files": 0, "occurrences": 0, "parents": collections.Counter(),
                                         "children": collections.Counter(), "ids": 0, "labelled": 0,
                                         "refs": collections.Counter()})

    def attr_entry(key):
        return attributes.setdefault(key, {"files": 0, "occurrences": 0, "on": collections.Counter(),
                                           "values": collections.Counter(), "refs": collections.Counter()})

    for number, path in enumerate(files):
        root = ET.parse(path).getroot()
        refused = any(el.tag not in known_el or any(a not in known_attr for a in el.attrib) for el in root.iter())
        seen_el, seen_attr = set(), set()
        stack = [(root, None, (), (), False)]
        while stack:
            el, parent, chain_el, chain_attr, outside = stack.pop()
            tag = name(el.tag)
            own_el = (tag,) if el.tag not in known_el else ()
            own_attr = tuple(name(a) for a in el.attrib if a not in known_attr)
            chain_el, chain_attr = chain_el + own_el, chain_attr + own_attr
            if el is not root:
                outside = outside or bool(own_el) or bool(own_attr)
            if own_el:
                entry = el_entry(tag)
                entry["occurrences"] += 1
                if tag not in seen_el:
                    entry["files"] += 1
                    seen_el.add(tag)
                entry["parents"][name(parent.tag) if parent is not None else "(root)"] += 1
                for child in el:
                    entry["children"][name(child.tag)] += 1
            for attr in own_attr:
                entry = attr_entry(attr)
                entry["occurrences"] += 1
                if attr not in seen_attr:
                    entry["files"] += 1
                    seen_attr.add(attr)
                entry["on"][tag] += 1
            for attr in el.attrib:
                if attr not in known_attr:
                    attr_entry(name(attr))["values"][(el.get(attr) or "")[:40]] += 1
            kind = tag if (tag in CITATIONS and el.get("href")) or tag in OTHER_REFS else None
            if kind:
                totals[f"{kind}:all"] += 1
                totals[f"{kind}:in refused files"] += refused
                totals[f"{kind}:under unseen markup"] += outside
                for key in set(chain_el):
                    el_entry(key)["refs"][kind] += 1
                for key in set(chain_attr):
                    attr_entry(key)["refs"][kind] += 1
            if el.get("id") and el is not root:
                for key in set(chain_el):
                    el_entry(key)["ids"] += 1
                totals["ids under unseen markup"] += outside
            if tag in P.LABELLED:
                for key in set(chain_el):
                    el_entry(key)["labelled"] += 1
            for child in reversed(list(el)):
                stack.append((child, el, chain_el, chain_attr, outside))
        totals["files"] += 1
        totals["refused files"] += refused
        if number % 1000 == 0:
            print(f"{number} files", file=sys.stderr, flush=True)

    def compact(entry, redact=False):
        out = {}
        for key, value in entry.items():
            if key == "values" and redact:
                out["distinct_values"] = len(value)
            elif isinstance(value, collections.Counter):
                out[key] = dict(value.most_common(8))
            else:
                out[key] = value
        return out

    citation = {scope: sum(totals[f"{kind}:{scope}"] for kind in CITATIONS)
                for scope in ("all", "in refused files", "under unseen markup")}
    return {
        "notice": "Structural checks only, not legal advice. Names and counts, no text.",
        "files": totals["files"],
        "refused_files": totals["refused files"],
        "citation_hrefs": citation,
        "ids_under_unseen_markup": totals["ids under unseen markup"],
        "references_by_kind": {key: value for key, value in sorted(totals.items()) if ":" in key},
        "elements": {key: compact(value) for key, value in sorted(elements.items(), key=lambda kv: -kv[1]["files"])},
        "attributes": {key: compact(value, redact=key in REDACTED)
                       for key, value in sorted(attributes.items(), key=lambda kv: -kv[1]["files"])},
    }


def main() -> None:
    corpus, out = Path(sys.argv[1]), Path(sys.argv[2])
    which = sys.argv[sys.argv.index("--vocabulary") + 1] if "--vocabulary" in sys.argv else "current"
    known_el, known_attr = vocabulary(which)
    payload = survey(sorted(corpus.rglob("*.xml")), known_el, known_attr)
    payload = {"vocabulary": which, **payload}
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("vocabulary", "files", "refused_files", "citation_hrefs",
                                              "ids_under_unseen_markup")}))


if __name__ == "__main__":
    main()
