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
from verify.labels import external_hint, internal_hint
from verify.links import END_MATTER, Index, source_scope, walk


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
    def sample_key(row):
        # Preserve the published sample when annotating an existing external hint.
        if "label_reuse" in row.get("label_hint", {}):
            row = dict(row, label_hint={k: v for k, v in row["label_hint"].items()
                                        if k not in ("label_reuse", "status")})
        return hashlib.sha256(json.dumps(row, sort_keys=True).encode()).digest()

    for candidates in groups.values():
        candidates.sort(key=sample_key)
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


def owner_bucket(outcome, evidence):
    if evidence in ("cited_root", "loaded_title_only", "url"):
        return evidence
    if outcome.startswith("outside."):
        return evidence + " -> " + outcome
    return "no_owner"


def hand_check(rows, corpus, size=10):
    """Take up to size host occurrences per stratum, cycling over owners and statuses."""
    groups = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row["outcome"].startswith("outside."):
            stratum, key = "outside", row["outcome"]
        elif row["owner"]:
            stratum, key = "loaded_owner", row["owner"]
        elif row["evidence"] != "url":
            stratum, key = "no_owner", row["file"]
        else:
            continue
        groups[stratum][key].append(row)
    sample = []
    for stratum, buckets in sorted(groups.items()):
        for bucket in buckets.values():
            bucket.sort(key=lambda r: hashlib.sha256(f'{r["file"]}:{r["ordinal"]}'.encode()).digest())
        count = 0
        while buckets and count < size:
            for key in sorted(buckets, key=lambda k: hashlib.sha256(k.encode()).digest()):
                row = buckets[key].pop()
                sample.append(dict(stratum=stratum, **row, excerpt=excerpt(corpus / row["file"], row)))
                count += 1
                if not buckets[key]:
                    del buckets[key]
                if count == size:
                    break
    return sample


def baseline(corpus, out, detail=None):
    index = Index(corpus)
    totals, results, reasons, kinds = Counter(), defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    outside, absent, mismatch, sites = Counter(), [], Counter(), Counter()
    absent_id, preferred = defaultdict(Counter), defaultdict(Counter)
    moved = defaultdict(Counter)
    per_work, missing_host = [], []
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
            missing = tag == "extref" and bool(ref.get("href")) and ref.get("href") not in index.ids
            if block in END_MATTER and not deleted:
                moved[tag][outcome] += 1
                if missing:
                    moved["absent_from_corpus"][owner_bucket(outcome, why)] += 1
            if missing:
                absent_id[key][owner_bucket(outcome, why)] += 1
            if why == "unique_nonembedded":
                preferred[key][outcome] += 1
            if why in ("id", "unique_nonembedded"):
                candidates = index.ids[ref.get("href")]
                target = next(t for t in candidates if t.work == owner and (why == "id" or not t.embedded))
                kinds[key][target.tag] += 1
                if tag == "extref" and owner == source:
                    mismatch[key] += 1
            elif why == "other_work":
                mismatch[key] += 1
            if outcome.startswith("outside.") and owner:
                outside[key, owner, outcome, why] += 1
            dangling = outcome in ("truly_absent", "truly_absent.loaded_owner")
            if detail or dangling or (missing and scope == "host"):
                site = ("table" if any(x.tag == "entry" for x in stack) else
                        "schedule" if any(x.tag == "schedule" for x in stack) else
                        "provision" if any(x.tag == "prov" for x in stack) else "other")
                row = dict(file=path.relative_to(corpus).as_posix(), kind=tag, ordinal=ordinal[tag],
                           id=ref.get("id"), href=ref.get("href"), scope=scope, site=site,
                           owner=owner, evidence=why)
                if tag == "extref":
                    row["absent_from_corpus"] = missing
                    if dangling:
                        row["label_hint"] = external_hint(index.files[owner], ref, stack)
                elif dangling:
                    row["renumbering_hint"] = internal_hint(root, ref, stack)
                if dangling:
                    absent.append(row)
                if missing and scope == "host":
                    missing_host.append(dict(outcome=outcome, **row))
                if detail:
                    print(json.dumps(dict(notice=NOTICE, outcome=outcome, **row)), file=detail)
        per_work.append([source, [[k, o, n] for (k, o), n in sorted(by_work.items())]])
    sample = stratified(absent, corpus)
    dump(out / "absent-sample.json", dict(population="host truly_absent", rows=sample))
    dump(out / "extref-sample.json", dict(population="host extref absent_from_corpus",
                                         rows=hand_check(missing_host, corpus)))
    if sum(totals.values()) != sum(sites.values()):
        raise ValueError("unaccounted reference")
    data = dict(files=len(index.files), totals=totals, results=results, evidence=reasons, sites=sites,
                absent_from_corpus={k: dict(total=sum(v.values()), by_owner=v)
                                    for k, v in absent_id.items()},
                moved_from_host=moved, preferred_nonembedded=preferred, resolved_tags=kinds,
                direction_mismatches=mismatch, sample_size=len(sample),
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
