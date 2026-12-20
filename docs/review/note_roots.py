"""What a history note's structure says about its amending instrument.

For every history note in the corpus XML that holds an amending-provision
link (an `amending-provision` element, or an Arbortext link of that kind),
count the note's instrument identifiers ("(2019 No 4)", "(SL 2024/195)",
read by the parser's `note_identifiers`), and the hrefs inside the note
that are an instrument's root id (a corpus root, from the corpus index):

- `leg-title`: the href of a `leg-title` element;
- `citation`: the href of any other element inside a `citation`, or of a
  `citation` itself;
- `link`: the target of an Arbortext link of kind `leg-title`.

Prints the notes by identifier count and by the number of distinct root
instruments each source names, and, for notes with no identifier, the
outcome of the AUDIT-5 item 5 rule (name the one instrument the note's
leg-title or citation roots give).

usage: note_roots.py CORPUS_XML CORPUS_INDEX
"""
import collections
import glob
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw.corpus import CorpusIds, normal_work_id  # noqa: E402
from nzlaw.parse_xml import ATIDLM, LINK_TAG, note_identifiers  # noqa: E402

AMENDING = "amending-provision"


def links_in(note):
    """The note's amending-provision links: elements and Arbortext links."""
    found = 0
    for node in note.iter():
        if node.tag == AMENDING:
            found += 1
        elif node.tag == LINK_TAG:
            for pair in node:
                if pair.get(ATIDLM + "markupType") == AMENDING:
                    found += 1
    return found


def root_hrefs(note):
    """(source, href) for every href-bearing element the rule reads."""
    out = []
    citations = set()
    for node in note.iter("citation"):
        citations.update(node.iter())
        if node.get("href"):
            out.append(("citation", node.get("href")))
    for node in note.iter():
        if node.tag == AMENDING:
            continue
        if node.tag == "leg-title" and node.get("href"):
            out.append(("leg-title", node.get("href")))
        elif node in citations and node.tag != "citation" and node.get("href"):
            out.append(("citation", node.get("href")))
        elif node.tag == LINK_TAG:
            for pair in node:
                if pair.get(ATIDLM + "markupType") == "leg-title" and pair.get(ATIDLM + "targetXmlId"):
                    out.append(("link", pair.get(ATIDLM + "targetXmlId")))
    return out


def main(corpus, index_path):
    index = CorpusIds.load(Path(index_path))
    work_of_root = {root: normal_work_id(index.files[n]["work_id"]) for root, n in index.roots.items()}
    notes = collections.Counter()
    links = collections.Counter()
    sources = collections.Counter()
    rule = collections.Counter()
    for path in sorted(glob.glob(str(Path(corpus) / "*" / "*.xml"))):
        root = ET.parse(path).getroot()
        for note in root.iter("history-note"):
            count = links_in(note)
            if not count:
                continue
            identifiers = note_identifiers(" ".join("".join(note.itertext()).split()))
            ids = "0" if not identifiers else "1" if len(identifiers) == 1 else "2+"
            hrefs = root_hrefs(note)
            works = {}
            for source, href in hrefs:
                if href in work_of_root:
                    works.setdefault(source, set()).add(work_of_root[href])
            notes["notes, identifiers " + ids] += 1
            links["links, identifiers " + ids] += count
            for source in ("leg-title", "citation", "link"):
                n = len(works.get(source, ()))
                sources[(ids, source, "0" if not n else "1" if n == 1 else "2+")] += 1
            if ids == "0":
                named = works.get("leg-title", set()) | works.get("citation", set())
                outcome = ("named" if len(named) == 1 else "several roots: unnamed" if named
                           else "no root href: unnamed")
                rule[outcome] += count
                with_links = named | works.get("link", set())
                if len(with_links) == 1 and not named:
                    rule["unnamed, but one Arbortext leg-title link root"] += count
    for counter in (notes, links):
        for key in sorted(counter):
            print("%-28s %8d" % (key, counter[key]))
    print("notes by identifiers, source, distinct root instruments:")
    for key in sorted(sources):
        print("   identifiers %-3s %-10s roots %-3s %8d" % (*key, sources[key]))
    print("links in notes with no identifier, under the structural rule:")
    for key in sorted(rule):
        print("   %-48s %8d" % (key, rule[key]))


if __name__ == "__main__":
    main(*sys.argv[1:3])
