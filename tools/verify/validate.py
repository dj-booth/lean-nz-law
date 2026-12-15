"""Cross-check the saved reports against source bytes. Structural checks only, never legal advice."""
import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.parsers import expat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.baseline import excerpt
from verify.census import KINDS, summary
from verify.corpus import NOTICE, inputs, records


def equal(actual, expected, where):
    if actual != expected:
        raise ValueError(f"{where}: {str(actual)[:350]} != {str(expected)[:350]}")


def validate(corpus, pilot, directory, scale_name="scale.json"):
    def read(name):
        data = json.loads((directory / name).read_bytes())
        equal(data.pop("notice"), NOTICE, name)
        return data

    def rows(names):
        for name in names:
            yield from read(name)["rows"]

    scale = read(scale_name)
    census, anchors = read("census.json"), read("target-ids.json")
    markup, links = read("markup.json"), read("dangling-baseline.json")
    duplicates, parity, chains = map(read, ("duplicates.json", "parity.json", "chains.json"))
    files = inputs(corpus)
    manifest = {r["work_id"]: r for r in records(corpus)}
    versions = {r["version_id"]: r for r in manifest.values() if r["xml_path"]}
    equal(len(manifest), scale["manifest_works"], "manifest")
    equal(set(versions), {p.stem for p in files}, "versions")
    for report in (scale, census, links, duplicates, parity, chains):
        equal(report["files"], len(files), "coverage")
    for run in scale["checks"].values():
        equal(run["totals"]["files"], len(files), "worker coverage")
    equal(scale["checks"]["recount"]["mismatches"], [], "lexical pass")
    for table in (census, anchors):
        equal(len(table["columns"]), len(set(table["columns"])), "column uniqueness")
        equal(list(map(sum, zip(*table["per_instrument"].values()))),
              [table["totals"][k] for k in table["columns"]], "column totals")

    by_work = {}
    classified = defaultdict(Counter)
    for work, outcomes in rows(links["instrument_pages"]):
        local = Counter()
        for key, outcome, n in outcomes:
            classified[key][outcome] += n
            local[key.split(".")[1]] += n
        by_work[work] = local
    equal(dict(classified), links["results"], "resolution pages")
    for k, total in links["totals"].items():
        equal(sum(links["results"][k].values()), total, k)
        equal(sum(links["evidence"][k].values()), total, k)
    absent = list(rows(links["absent_pages"]))
    equal(len(absent), sum(n for v in links["results"].values() for k, n in v.items() if k.startswith("truly_absent")), "absences")
    missing = {r["href"] for r in absent}
    sample = list(rows(["absent-sample.json"]))
    equal(len(sample), min(50, sum(r["scope"] == "host" for r in absent)), "sample")
    equal(len({(r["file"], r["kind"], r["ordinal"]) for r in sample}), len(sample), "distinct rows")
    for r in sample:
        lines = r.pop("excerpt")
        equal(r["id"], r["href"], r["file"])
        r["id"] = r.pop("reference_id")
        equal(r in absent and r["scope"] == "host", True, "sample population")
        equal(lines, excerpt(corpus / r["file"], r), r["file"])

    ext = list(rows(["extref-sample.json"]))
    equal(len({(r["file"], r["ordinal"]) for r in ext}), len(ext), "distinct extrefs")
    population = links["absent_from_corpus"].get("host.extref", {}).get("by_owner", {})
    sizes = {"loaded_owner": population.get("cited_root", 0) + population.get("loaded_title_only", 0),
             "no_owner": population.get("no_owner", 0),
             "outside": sum(v for k, v in population.items() if " -> outside." in k)}
    equal(Counter(r["stratum"] for r in ext), {k: min(v, 10) for k, v in sizes.items() if v}, "strata")
    for r in ext:
        equal((r["scope"], r["kind"], r["absent_from_corpus"]), ("host", "extref", True), "hand-check")
        equal(r["excerpt"], excerpt(corpus / r["file"], r), r["file"])
        if r["stratum"] == "loaded_owner":
            equal(bool(manifest[r["owner"]]["xml_path"]), True, r["owner"])
        elif r["stratum"] == "outside":
            equal(r["outcome"].startswith("outside."), True, r["file"])
        else:
            equal((r["outcome"], r["owner"]), ("undetermined", None), r["file"])
        missing.add(r["href"])
    for key, counts in links["absent_from_corpus"].items():
        equal(sum(counts["by_owner"].values()), counts["total"], key)
        evidence = links["evidence"][key]
        resolved = sum(evidence.get(k, 0) for k in ("id", "unique_nonembedded", "multiple_targets", "missing_href"))
        equal(links["totals"][key] - resolved, counts["total"], key)
    hrefs, ids = Counter(), set()
    candidates = defaultdict(set)
    for r in absent:
        field = "label_hint" if r["kind"] == "extref" else "renumbering_hint"
        for t in r[field]["matches"]:
            if t["id"]:
                candidates[r["owner"]].add((t["tag"], t["id"]))
    base, actual = defaultdict(set), defaultdict(Counter)
    seen, pairs, pilot_tags, pilot_pairs = Counter(), set(), set(), set()

    def scan_base(tag, attrs):
        pilot_tags.add(tag)
        for name, val in attrs.items():
            base[name].add(val)
            pilot_pairs.add((tag, name))

    def scan(tag, attrs):
        seen[tag] += 1
        counts[tag] += 1
        if "id" in attrs:
            counts["ids"] += 1
            tagged[tag] += 1
            ids.add(attrs["id"])
            if work in candidates:
                candidates[work].discard((tag, attrs["id"]))
            if attrs["id"] in missing:
                raise ValueError(f"claimed absent id present in {path}")
        if tag == "extref" and attrs.get("href"):
            hrefs[attrs["href"]] += 1
        if tag == "leg-title" and "href" in attrs:
            counts["leg-title@href"] += 1
        for key, value in attrs.items():
            pairs.add((tag, key))
            if value not in base.get(key, ()):
                actual[key][value] += 1
            if key in ("xml:lang", "deletion-status", "quote", "in.amend"):
                counts[key + "=" + value] += 1

    pilot_files = sorted(pilot.rglob("*.xml"))
    equal(len(pilot_files), markup["pilot_files"], "pilot")
    for path in pilot_files:
        parser = expat.ParserCreate()
        parser.StartElementHandler = scan_base
        parser.Parse(path.read_bytes(), True)
    for path in files:
        m = versions[path.stem]
        work = m["work_id"]
        counts, tagged = Counter(), Counter()
        raw = path.read_bytes()
        equal(hashlib.sha256(raw).hexdigest(), m["sha256"], work)
        parser = expat.ParserCreate()
        parser.StartElementHandler = scan
        parser.Parse(raw, True)
        equal([counts[k] for k in census["columns"]], census["per_instrument"][work], work)
        equal([tagged[k] for k in KINDS], anchors["per_instrument"][work], work)
        for kind in ("intref", "extref"):
            equal(by_work[work][kind], counts[kind], (work, kind))
        equal(parity["per_instrument"].get(work, {}).get("explicit", 0), counts["xml:lang=mi-NZ"], work)
    equal(sum(map(len, candidates.values())), 0, "missing candidate in claimed owner")
    equal(sum(n for href, n in hrefs.items() if href not in ids),
          sum(c["total"] for c in links["absent_from_corpus"].values()), "corpus-wide absence")
    equal(dict(seen), markup["elements"], "elements")
    equal(sorted(set(seen) - pilot_tags), markup["new_elements"], "new elements")
    equal(sorted(set(actual) - set(base)), markup["new_attributes"], "new attributes")
    equal(sorted(pairs - pilot_pairs), list(map(tuple, markup["new_element_attributes"])), "pairs")
    equal({k: len(v) for k, v in actual.items()}, markup["distinct_new_values"], "value cardinalities")
    for key, vals in markup["new_values"].items():
        equal(sorted(actual.pop(key)), vals, key)
    for key, data in markup["large_values"].items():
        equal(summary(actual.pop(key)), data, key)
    equal(len(actual), 0, "missing attributes")
    equal(duplicates["totals"]["ids"], census["totals"]["ids"], "duplicate ID coverage")
    equal(sum(v for k, v in duplicates["totals"].items() if k.endswith((".labelled", ".unlabelled"))),
          seen["prov"], "provision coverage")
    equal(sum(len(v["pairs"]) for v in parity["per_instrument"].values()), parity["pairs"], "pairs")
    for category, counts in parity["classes"].items():
        per_work = [sum(d["category"] == category for pair in record["pairs"]
                        for d in pair["differences"]) for record in parity["per_instrument"].values()]
        equal(counts, dict(instruments=sum(bool(v) for v in per_work), differences=sum(per_work)), category)
    for key, total in chains["totals"].items():
        equal(sum(chains["status"][key].values()), total, key)
    equal(chains["history"]["notes"], seen["history-note"], "history notes")
    equal(chains["history"]["names"], seen["amending-leg"], "history names")
    inactive = defaultdict(Counter)
    for source, owner, status, kind, why, context, n, example in rows(chains["inactive_pages"]):
        equal(manifest[source]["status"], "in_force", source)
        equal(manifest[owner]["status"], status, owner)
        inactive[status + "." + kind][context] += n
    for k, values in chains["inactive_context"].items():
        for category, n in values.items():
            equal(inactive[k].pop(category, 0), n, (k, category))
    equal(sum(sum(c.values()) for c in inactive.values()), 0, "unreported inactive")
    reasons = Counter()
    for name, annual, owner, reason, sites in rows(chains["history_pages"]):
        reasons[reason] += len(sites)
    equal(reasons, chains["unmatched_title"]["by_evidence"], "unmatched names")
    print(NOTICE, len(files), "files checked against reports")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("pilot_xml", type=Path)
    ap.add_argument("--results", type=Path, default=Path("results/astra"))
    args = ap.parse_args()
    validate(args.corpus, args.pilot_xml, args.results)
