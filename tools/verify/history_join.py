"""Join the archived indexed pilot to XML history keys. Structural checks only, never legal advice."""
import gzip
import hashlib
import json
import tempfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from verify.archives import extract, revision
from verify.pilot_review import LEGACY_IDENTIFIER
from verify.review import ROOT, python, read

REV = revision("79fb26a")
DIGEST = "217e8e4165546d26af9d9eb79cfff653dbea01a7f64c317c5d8a98ac559ae49d"


def checked_index(tree, corpus, cache):
    if not cache:
        cache = tree.parent / "index.gz"
        python(tree, "tools/corpus_index.py", corpus.resolve() / "xml",
               "--manifest", corpus.resolve() / "manifest.jsonl", "-o", cache)
    with gzip.open(cache) as stream:
        data = json.load(stream)
    data.pop("source", None)
    digest = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if digest != DIGEST:
        raise ValueError("Changed corpus index")
    return cache.resolve()


def normal(work):
    group, number = work.rsplit("_", 1)
    return group + "_" + (number.lstrip("0") or "0")


def outcome(index, raw, href):
    names = LEGACY_IDENTIFIER.findall(raw)
    if len(names) != 1:
        return "without exactly one identifier"
    _, year, act, number = names[0]
    work = ("act_public_" + act if act else "secondary-legislation_pco-drafted_" + year) + "_" + number
    holders = {normal(t.work) for t in index.ids.get(href, ())}
    if not holders:
        return "nowhere"
    return "match" if normal(work) in holders else "mismatch"


def reconcile(tree, pilot, index, published):
    report = read(tree / "indexed/report.json")
    chains = report["amendment_chains"]
    flags = {(r["instrument_id"], r["ref_index"]): (kind, r)
             for kind, found in [("fault", report["amendment_faults"]), ("undetermined", chains["undetermined"])]
             for r in found}
    statuses, joins, exceptions = Counter(), [], []
    for path in sorted(pilot.glob("*.xml")):
        work = path.stem.split("_en_")[0]
        root = ET.parse(path).getroot()
        doc = read(tree / "norm" / (root.get("id") + ".json"))
        raw = [(n.get("id"), ref.get("href"), ref.get("id"))
               for n in root.iter("history-note") for ref in n.iter("amending-provision")]
        refs = [(i, r) for i, r in enumerate(doc["refs"]) if r["kind"] == "amending-provision"]
        if len(raw) != len(refs):
            raise ValueError("Amending reference population changed in " + work)
        # The independent audit counts the first link in each normalized provision note.
        first = {}
        for prov in doc["provisions"]:
            for history in prov["history"]:
                href = history.get("amending_provision_href")
                if href:
                    key = history["id"], href
                    if key in first:
                        raise ValueError("Duplicate provision note")
                    first[key] = outcome(index, history["raw"], href)
        for (note, href, ident), (i, ref) in zip(raw, refs):
            if (ident, href) != (ref["ref_id"], ref["href"]):
                raise ValueError("Pilot XML and normalized links out of order")
            if ref["block"] != "history":
                continue
            key = (work, note, href)
            if not published[key]:
                raise ValueError("No Astra occurrence for " + str(key))
            published[key] -= 1
            result = first.pop((note, href), None)
            if result:
                statuses[result] += 1
            issue = flags.pop((doc["id"], i), None)
            if issue:
                kind, row = issue
                if href != row["target_id"]:
                    raise ValueError("Ref index points to wrong href")
                exceptions.append(dict(work=work, note_id=note, href=href, ref_index=i, site=row["site"],
                                       claude=kind, provision_check=result, named=row["named_work_id"],
                                       holder=row.get("holder_work_id")))
            joins.append([*key, i, result])
        if first:
            raise ValueError("Unmatched provision notes")
    if flags or len(joins) != chains["links"]:
        raise ValueError("Pilot reconciliation incomplete")
    return dict(revision=REV, index_sha256=DIGEST, links=len(joins),
                join_sha256=hashlib.sha256(json.dumps(joins).encode()).hexdigest(),
                faults=chains["findings"], undetermined=len(chains["undetermined"]),
                provision_links=sum(statuses.values()), by_identifier=statuses, exceptions=exceptions)


def pilot_join(corpus, pilot, index, rows, archives, cache):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        trees = extract(ROOT, folder, [REV], archives)
        tree = folder / REV[:7]
        cache = checked_index(tree, corpus, cache)
        python(tree, "tools/ingest.py", pilot.resolve(), "--classification", "pco", "-o", "norm")
        python(tree, "tools/report.py", "norm", "--corpus-index", cache, "-o", "indexed")
        result = reconcile(tree, pilot, index, Counter(tuple(r[:3]) for r in rows))
        result["tree"] = trees[REV]
        return result
