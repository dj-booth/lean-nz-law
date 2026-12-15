"""Replay the post-audit queue in verified archives. Structural checks only, never legal advice."""
import argparse
import hashlib
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from mutation.review import measure
from verify.archives import PINS, extract, revision, tree_hash
from verify.corpus import NOTICE, dump, inputs
from verify.history_join import checked_index
from verify.links import walk
from verify.review import python, read
from verify.round5 import digest

REVS = ("1edf99b", "4e3f1b3", "9e566ed", "fdaadd5", "3a17c73", "6a4e16a",
        "280cdca", "6ad420b", "9f4b9ff", "79fb26a")
RESULTS = ROOT / "results/astra"


def replay(folder, corpus, pilot, archives, cache):
    extract(ROOT, folder, list(map(revision, REVS)), archives)
    base = folder / REVS[0]
    shared = ["tools/ingest.py", "tools/nzlaw/parse_xml.py", "tools/nzlaw/corpus.py", "tools/corpus_index.py"]
    for key in REVS:
        if any((folder / key / p).read_bytes() != (base / p).read_bytes() for p in shared):
            raise ValueError("Cannot share pilot or index across changed readers")
    cache = checked_index(base, corpus, cache)
    python(base, "tools/ingest.py", pilot, "--classification", "pco", "-o", "norm")
    norm = base / "norm"
    seen = {}
    for key in REVS:
        tree = folder / key
        tools_sha = tree_hash(tree / "tools").hex()
        same = seen.setdefault(tools_sha, key)
        tests = python(tree, "-m", "unittest", "discover", "-s", "tests")
        if not tests.strip().endswith("OK"):
            raise ValueError("Tests failed at " + key)
        count = int(re.search(r"Ran (\d+) tests", tests)[1])
        print(NOTICE, key, count, "tests passed", flush=True)
        if same == key:
            python(tree, "tools/report.py", norm, "--corpus-index", cache, "-o", "indexed")
            python(tree, "tools/generate.py", norm, "-o", "generated")
            # A generator-only change leaves the mutation CLI path untouched.
            if key != "fdaadd5":
                probes = measure(tree, pilot, tree, numbering=True)
                dump(tree / "probes.json", dict(probes=probes))
                print(key, "missed", [r["id"] for r in probes if r["missed"]], flush=True)
        dump(tree / "suite.json", dict(tests=count, tools=tools_sha, pipeline=same))


# Read only the files behind the 412 earlier live groups. Isolate the
# archived imports from Astra's modules and leave the gate run untouched.
GROUPS = """
import json, sys
from pathlib import Path
sys.path.insert(0, "tools")
from nzlaw.parse_xml import parse_instrument
from nzlaw.faults import duplicate_labels
previous = json.loads(Path(sys.argv[1]).read_bytes())["duplicates"]["live"]
for name in sorted({r["file"] for r in previous}):
    doc = parse_instrument((Path(sys.argv[2])/name).read_bytes(), name, "pco", vocabulary=False)
    rows = duplicate_labels([doc])
    members = {}
    for i, p in enumerate(doc["provisions"]):
        members.setdefault((p["ctx"], p["lang"], "/".join(p["scope"])), []).append(i)
    for row in rows:
        places = members[row["ctx"], row["lang"], row["scope"]]
        if row["ids"] != [doc["provisions"][i]["id"] for i in places]:
            raise ValueError("Changed group members")
        print(json.dumps([name, places, row["kind"]]))
"""


def numbering(tree, corpus):
    from verify.review_duplicates import raw_members
    previous = RESULTS / "review-claude-fcf050a.json"
    live = read(previous)["duplicates"]["live"]
    wanted = {(r["file"], tuple(r["positions"])): r for r in live}
    output = python(tree, "-c", GROUPS, previous, corpus)
    refused = {s.split()[0] for g in read(tree / "results/corpus/refusals.json")["signatures"]
               for s in g["file_and_nearest_id"]}
    counts, strict, checked, cases = Counter(), Counter(), defaultdict(Counter), []
    last = None
    for line in output.splitlines():
        name, places, kind = json.loads(line)
        if name != last:
            positions = [m.position for m in raw_members(ET.parse(corpus / name).getroot())]
            last = name
        row = wanted.pop((name, tuple(positions[i] for i in places)), None)
        if row is None:
            continue
        counts[kind] += 1
        if Path(name).name not in refused:
            strict[kind] += 1
        if "assessment" in row:
            checked[row["assessment"]][kind] += 1
            cases.append([Path(name).stem.split("_en_")[0], row["positions"][0], row["assessment"], kind])
    if wanted or len(cases) != 20 or checked["true duplicate"] != {"live": 6}:
        raise ValueError("Lost a numbering group")
    return dict(previous_live=counts, among_strict=strict, hand_checked=checked, examples=cases)


LISTS = ("dangling_refs", "repealed_provision_refs", "expired_provision_refs",
         "repealed_instrument_refs", "type_mismatch_refs", "external_unverified_refs",
         "defined_term_faults", "amendment_faults")


def by_site(report):
    result = {}
    for live in (False, True):
        counts = {}
        sites = set()
        for name in LISTS:
            rows = [row for row in report[name] if not live or row["site_status"] not in {"expired", "repealed"}]
            counts[name] = len(rows)
            if name in LISTS[:5]:
                sites.update((r["instrument_id"], r["ref_index"]) for r in rows)
            if name == "external_unverified_refs":
                counts["unverified_by_scope"] = Counter(r["scope"] for r in rows)
                counts["unresolved_external"] = sum(bool(r.get("unresolved")) for r in rows)
        counts["references_with_findings"] = len(sites)
        summary = report["summary"].get("live_sites") if live else report["summary"]
        if summary and any(v != summary[k] for k, v in counts.items() if k != "unverified_by_scope"):
            raise ValueError("Site counts disagree")
        result["live" if live else "all"] = counts
    return result


def insertions(pilot, norm, report, tree):
    counts, live, finding = Counter(), Counter(), Counter()
    markers = nested = 0
    inserted = set()
    for path in sorted(pilot.glob("*.xml")):
        root = ET.parse(path).getroot()
        doc = read(norm / (root.get("id") + ".json"))
        i = 0
        for n, stack, _, _, deleted, _ in walk(root, {"insertwords", "intref", "extref", "leg-title",
                                                       "amending-provision", "pageref", "term"}):
            if n.tag == "insertwords":
                markers += 1
                nested += any(a.tag in {"amend", "amend.in", "quote", "quote.in", "schedule.amendments"} for a in stack)
                continue
            r = doc["refs"][i]
            if (n.tag, n.get("href", ""), n.get("id")) != (r["kind"], r["href"], r["ref_id"]):
                raise ValueError("Reference order changed")
            if r["host"] and any(a.tag == "insertwords" for a in stack):
                counts[n.tag] += 1
                inserted.add((doc["id"], i))
                if deleted not in {"repealed", "revoked", "expired", "spent"}:
                    live[n.tag] += 1
            i += 1
        if i != len(doc["refs"]):
            raise ValueError("Omitted XML reference")
    for name in LISTS:
        for row in report[name]:
            if (row["instrument_id"], row["ref_index"]) in inserted:
                finding[name + "/" + row["scope"]] += 1
    result = dict(insertwords_elements=markers, insertwords_inside_amend_or_quote=nested,
                  claude_host_refs_inside_insertwords=counts,
                  claude_host_refs_inside_insertwords_live_site=live,
                  claude_finding_rows_citing_from_insertwords=finding)
    reviewed = read(tree / "results/review/astra-8600dd4.json")
    if any(v != reviewed["pilot"][k] for k, v in result.items()):
        raise ValueError("Insertion review changed " + str(result))
    return dict(astra=reviewed["astra_commit"], astra_tree=reviewed["astra_tree"], **result)


def unparsed(report, corpus):
    files = {p.stem.split("_en_")[0]: p for p in inputs(corpus)}
    by_work = defaultdict(list)
    for row in report["external_unverified_refs"]:
        if row["scope"] == "external" and (row.get("holder_element") or {}).get("class") == "unparsed":
            by_work[row["holder_work_id"]].append(row)
    statuses, inactive = Counter(), []
    for work, rows in sorted(by_work.items()):
        root = ET.parse(files[work]).getroot()
        targets = {n.get("id"): deleted for n, _, _, _, deleted, _ in walk(root, ids=True)}
        for r in rows:
            status = targets[r["target_id"]] or "live"
            statuses[status] += 1
            if status != "live":
                inactive.append([r["instrument_id"], r["ref_index"], work, r["target_id"], status, r["holder_title"]])
    return dict(statuses=statuses, columns=["source", "ref_index", "holder", "target", "status", "title"],
                inactive=inactive)


def shared(report):
    rows = [r for r in report["shared_ids"] if not any(t["class"] == "host" for t in r["copies"])]
    return dict(total=len(report["shared_ids"]), no_host=len(rows),
                pairs=Counter(" ".join(sorted(r["instruments"])) for r in rows),
                kinds=Counter(r["copies"][0]["kind"] for r in rows),
                tables=[r["id"] for r in rows if r["copies"][0]["kind"] == "table"])


def bench(tree):
    results = read(tree / "results/pilot/lean-build-fdaadd5.json")
    rows = [p for a in results["acts"] for p in [a["data"], a["check"], *a.get("check_parts", [])]]
    if any(r["rc"] for r in rows):
        raise ValueError("Reported Lean failure")
    return dict(acts=len(results["acts"]), modules=len(rows), peak_mib=max(r["peak_rss_mb"] for r in rows),
                internal=sum(a["internal_claims"] for a in results["acts"]),
                external=sum(a["external_claims"] for a in results["acts"]))


def result_path(key):
    suffix = "-addendum" if key == "1edf99b" else ""
    return RESULTS / f"review-claude-{key}{suffix}.json"


def collect(folder, corpus, pilot, check=False):
    from verify.memory import pilot_signature
    norm = folder / REVS[0] / "norm"
    normalized = digest(norm, "*.json")
    if normalized != read(RESULTS / "review-claude-1edf99b.json")["normalized"]:
        raise ValueError("Pilot normalization changed")
    reference = read(RESULTS / "memory-79fb26a.json")
    control, previous = None, None
    for key in REVS:
        tree = folder / key
        suite = read(tree / "suite.json")
        pipeline = folder / suite["pipeline"]
        report = read(pipeline / "indexed/report.json")
        generated = pipeline / "generated"
        claims, _ = pilot_signature(generated, reference["acts"])
        if any(v != reference["pilot"][k] for k, v in claims.items()):
            raise ValueError("Changed Lean claims in " + key)
        probe_source = pipeline
        if pipeline.name == "fdaadd5":
            probe_source = folder / "4e3f1b3"
            for rel in ("tools/nzlaw/faults.py", "tools/nzlaw/report.py", "tools/report.py"):
                if (pipeline / rel).read_bytes() != (probe_source / rel).read_bytes():
                    raise ValueError("Probe dependencies differ")
        rows = read(probe_source / "probes.json")["probes"]
        if [r["id"] for r in rows] != [f"M{i}" for i in range(1, 51)]:
            raise ValueError("Missing probes")
        missed = [r["id"] for r in rows if r["missed"]]
        membership = {k: sorted((r["instrument_id"], r["ref_index"], r["target_id"]) for r in report[k])
                      for k in LISTS}
        if control is None:
            control = membership
        if membership != control:
            raise ValueError("Pilot finding membership changed")
        data = dict(revision=revision(key), tree=PINS[revision(key)], previous=previous, tests=suite["tests"],
                    tools_tree=suite["tools"], pipeline=suite["pipeline"], normalized=normalized,
                    generated=digest(generated, "*.lean"), claims=claims,
                    indexed_membership_sha256=hashlib.sha256(json.dumps(membership).encode()).hexdigest(),
                    counts=by_site(report), pilot_duplicate_kinds=report["summary"]["duplicate_labels_by_kind"],
                    probe_revision=probe_source.name, missed=missed,
                    main_caught=sum(r["missed"] == 0 for r in rows[:34]),
                    numbering_caught=sum(r["missed"] == 0 for r in rows[34:]))
        if key == probe_source.name:
            data["probes"] = rows
        if key in ("1edf99b", "4e3f1b3", "79fb26a"):
            data["numbering"] = numbering(tree, corpus)
        if key == "9e566ed":
            data["insertions"] = insertions(pilot, norm, report, tree)
        if key == "3a17c73":
            data["bench"] = bench(tree)
        if key == "280cdca":
            data["shared"] = shared(report)
        if key == "6ad420b":
            python(tree, "docs/review/counts_both_ways.py", pipeline / "indexed/report.json",
                   RESULTS / "review-claude-fcf050a.json", "-o", "both.json")
            data["both"] = read(tree / "both.json")
        if key == "9f4b9ff":
            data["unparsed"] = unparsed(report, corpus)
        target = result_path(key)
        dump(folder / target.name, data)
        raw = (folder / target.name).read_bytes()
        if check:
            if target.read_bytes() != raw:
                raise ValueError("Changed " + target.name)
        else:
            target.write_bytes(raw)
        previous = data["revision"]
        print(NOTICE, key, "verified", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("pilot", type=Path)
    ap.add_argument("--archives", type=Path)
    ap.add_argument("--index", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        corpus, pilot = args.corpus.resolve(), args.pilot.resolve()
        replay(folder, corpus, pilot, args.archives, args.index)
        collect(folder, corpus, pilot, args.check)


if __name__ == "__main__":
    main()
