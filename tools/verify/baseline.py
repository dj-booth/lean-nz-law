"""Scope-aware ID resolution. Structural checks only, never legal advice."""
import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from contextlib import nullcontext
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.parsers import expat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import NOTICE, dump, pages
from verify.links import Index, source_scope, walk


def excerpt(path, row):
    """Take three bounded, contiguous windows around the actual start tag in minified XML."""
    raw = path.read_bytes()
    parser = expat.ParserCreate()
    position = []
    ordinal = 0

    def start(name, attrs):
        nonlocal ordinal
        if name == row["kind"]:
            ordinal += 1
            if ordinal == row["ordinal"]:
                if attrs.get("href") != row["href"] or attrs.get("id") != row["id"]:
                    raise ValueError("reference changed " + str(path))
                position.append(parser.CurrentByteIndex)

    parser.StartElementHandler = start
    parser.Parse(raw, True)
    i, = position
    j = raw.index(b">", i) + 1
    return [b.decode("utf8", "ignore").replace("\r", " ").replace("\n", " ")
            for b in (raw[max(0, i-90):i], raw[i:j], raw[j:j+90])]


def stratified(rows, corpus, size=50):
    groups = defaultdict(list)
    for row in rows:
        if row["scope"] == "host":
            groups[row["kind"], row["file"].split("/")[1], row["site"]].append(row)
    for candidates in groups.values():
        candidates.sort(key=lambda r: hashlib.sha256(json.dumps(r, sort_keys=True).encode()).digest())
    sample = []
    while groups and len(sample) < size:
        for key in sorted(groups):
            row = groups[key].pop()
            sample.append(dict(row, reference_id=row["id"], id=row["href"],
                               excerpt=excerpt(corpus / row["file"], row)))
            if not groups[key]:
                del groups[key]
            if len(sample) == size:
                break
    return sample


def baseline(corpus, out, detail=None):
    index = Index(corpus)
    totals, results, reasons, kinds = Counter(), defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    outside, absent, mismatch, sites = Counter(), [], Counter(), Counter()
    per_work = []
    for source, path in index.files.items():
        root = ET.parse(path).getroot()
        ordinal, by_work = Counter(), Counter()
        for ref, stack, _, _, deleted, block in walk(root, {"intref", "extref"}):
            tag = ref.tag
            ordinal[tag] += 1
            scope = source_scope(block, deleted)
            key = scope + "." + tag
            outcome, owner, why = index.resolve(source, ref, stack)
            totals[key] += 1
            results[key][outcome] += 1
            reasons[key][why] += 1
            by_work[key, outcome] += 1
            sites[block or scope] += 1
            if why == "id":
                candidates = index.ids[ref.get("href")]
                target = next(t for t in candidates if t.work == owner)
                kinds[key][target.tag] += 1
                if tag == "extref" and owner == source:
                    mismatch[key] += 1
            elif why == "other_work":
                mismatch[key] += 1
            if outcome.startswith("outside.") and owner:
                outside[key, owner, outcome, why] += 1
            if detail or outcome == "truly_absent":
                site = ("table" if any(x.tag == "entry" for x in stack) else
                        "schedule" if any(x.tag == "schedule" for x in stack) else
                        "provision" if any(x.tag == "prov" for x in stack) else "other")
                row = dict(file=path.relative_to(corpus).as_posix(), kind=tag, ordinal=ordinal[tag],
                           id=ref.get("id"), href=ref.get("href"), scope=scope, site=site,
                           owner=owner, evidence=why)
                if outcome == "truly_absent":
                    absent.append(row)
                if detail:
                    print(json.dumps(dict(notice=NOTICE, outcome=outcome, **row)), file=detail)
        per_work.append([source, [[k, o, n] for (k, o), n in sorted(by_work.items())]])
    sample = stratified(absent, corpus)
    dump(out / "absent-sample.json", dict(population="host truly_absent", rows=sample))
    if sum(totals.values()) != sum(sites.values()):
        raise ValueError("unaccounted reference")
    data = dict(files=len(index.files), totals=totals, results=results, evidence=reasons, sites=sites,
                resolved_tags=kinds, direction_mismatches=mismatch, sample_size=len(sample),
                absent_pages=pages(out, "absent", absent),
                instrument_pages=pages(out, "resolution", per_work),
                outside_pages=pages(out, "outside", (
                    [k, w, outcome, why, *index.metadata[w], n]
                    for (k, w, outcome, why), n in sorted(outside.items()))))
    dump(out / "dangling-baseline.json", data)
    print(NOTICE, dict(totals), "sample", len(sample))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--out", type=Path, default=Path("results/astra"))
    ap.add_argument("--details", type=Path, help="optional local JSONL outside the checkout")
    args = ap.parse_args()
    with (args.details.open("w", encoding="utf-8") if args.details else nullcontext()) as stream:
        baseline(args.corpus, args.out, stream)
