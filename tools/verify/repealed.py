"""Count inactive targets and inspect whole-work citation context. Structural checks only, not legal advice."""
import argparse
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.amend import text
from verify.chains import HEADS, context
from verify.corpus import NOTICE, compare_reports, dump, pages
from verify.links import DELETED, Index, enclosing, walk

SAVING = re.compile(r"\b(?:transition(?:al)?|savings?|saving of|grandfathering)\b", re.I)
# A filing, fee waiver, or application of sale proceeds is not an applicability cue.
APPLICATION = re.compile(
    r"^(?:interpretation and )?application$|\b(?:general application|applicability|non-application)\b|"
    r"\bapplication of (?:this |the |various )?(?:subparts?|parts?|acts?|sections?|regulations?|"
    r"enactments?|provisions?|consequential changes)\b|\bapplication of .+? Act \d{4}\b", re.I)
HISTORICAL = re.compile(r"\b(?:repeals?|revocations?|revoked|repealed|former|previous|continuation of|"
                        r"existing (?:rights|orders|proceedings|licences|permits))\b", re.I)
FLAT = {"crosshead", "subprov.crosshead", "label-para.crosshead", *(f"head{i}" for i in range(1, 7))}


def inactive(index, source, ref, stack):
    """Resolve by ID first. Only an absent external ID can use work metadata."""
    href = ref.get("href")
    if not href:
        return
    holders = index.ids.get(href, ())
    if ref.tag == "intref":
        holders = [t for t in holders if t.work == source]
    if holders:
        host = [t for t in holders if not t.embedded]
        if len(host) == 1 and host[0].deleted in DELETED:
            return "provision", host[0].deleted, host[0].work, host[0].tag
        return
    if ref.tag == "intref" or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", href):
        return
    owner, evidence = index.cited(stack)
    if owner and owner not in index.files and index.outside(owner) in DELETED:
        return "outside", index.outside(owner), owner, evidence


def headings(stack):
    """Find governing ancestor headings and nearby flat section headings."""
    for i in range(len(stack)-1, -1, -1):
        node = stack[i]
        if node.tag in HEADS:
            title = text(node) if node.tag.endswith("crosshead") else text(node.find("heading"))
            if title:
                yield node, title, "ancestor"
        if i and node.tag in {"prov", "subprov", "label-para", "part", "subpart", "item"}:
            parent = stack[i-1]
            if node.tag in {"part", "subpart"}:
                continue
            for prev in reversed(list(parent)[:list(parent).index(node)]):
                if prev.tag in {"part", "subpart", "schedule", "form"}:
                    break
                if prev.tag in FLAT:
                    title = text(prev) if prev.tag.endswith("crosshead") else text(prev.find("heading"))
                    if title and not prev.get("deletion-status"):
                        yield prev, title, "preceding"
                    break


def classify(stack):
    old, evidence = context(stack, "host")
    if evidence:
        return old, old, evidence, "baseline"
    headings_here = list(headings(stack))
    for category, pattern in [("transitional/savings", SAVING), ("application", APPLICATION),
                              ("repeal or historical", HISTORICAL)]:
        for node, title, basis in headings_here:
            if pattern.search(title):
                return old, category, [node.get("id"), title[:170]], basis + " " + node.tag
    nearest = headings_here[0] if headings_here else None
    return old, old, [nearest[0].get("id"), nearest[1][:170]] if nearest else None, "no cue"


def build(corpus, out):
    index = Index(corpus)
    totals, levels = Counter(), defaultdict(Counter)
    prior, after, inserted, method = Counter(), Counter(), Counter(), Counter()
    outside, provisions = [], []
    for source, path in index.files.items():
        root = ET.parse(path).getroot()
        ordinal = Counter()
        for ref, stack, _, _, site, block in walk(root, {"intref", "extref"}):
            ordinal[ref.tag] += 1
            if site or block:
                continue
            kind = ref.tag
            totals[kind] += 1
            result = inactive(index, source, ref, stack)
            if not result:
                continue
            level, status, owner, why = result
            levels[level + "." + kind][status] += 1
            if level == "provision":
                provisions.append([source, kind, ordinal[kind], ref.get("href"), owner, status, why])
                continue
            old, category, evidence, basis = classify(stack)
            insertion = enclosing(stack, "insertwords") is not None
            if status == "repealed":
                if insertion:
                    inserted[category] += 1
                else:
                    prior[old] += 1
                    after[category] += 1
                method[basis] += 1
            cite = enclosing(stack, "citation")
            outside.append(dict(source=source, ordinal=ordinal[kind], id=ref.get("id"),
                                href=ref.get("href"), work=owner, status=status, resolution=why,
                                insertion=insertion, baseline=old, context=category, evidence=evidence,
                                basis=basis, excerpt=(text(cite) or text(ref))[:210]))
    data = dict(files=len(index.files), host=totals, targets=levels, original=prior, expanded=after,
                restored_insertions=inserted, cue_sources=method,
                provision_columns=["source", "kind", "ordinal", "href", "work", "status", "target_tag"],
                provision_pages=pages(out, "repealed-provisions", provisions),
                outside_pages=pages(out, "repealed-works", outside))
    dump(out / "repealed.json", data)
    print(NOTICE, totals, dict(levels), prior, after, inserted)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "results/astra")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        with tempfile.TemporaryDirectory() as tmp:
            build(args.corpus, Path(tmp))
            compare_reports(Path(tmp), args.out, "repealed")
    else:
        build(args.corpus, args.out)


if __name__ == "__main__":
    main()
