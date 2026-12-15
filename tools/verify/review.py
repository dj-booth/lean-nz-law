"""Rebuild the pinned pilot cross-review offline. Structural checks only, never legal advice."""
import argparse
import gzip
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from mutation.review import measure
from verify.archives import PINS, extract
from verify.corpus import NOTICE
from verify.pilot_review import FINDINGS, REFS, review

BASE = "58412a15998cb9eca946eadc289c2e8481b429cd"
TIP = "bb6f038cbd392eca540aed9bcfd3fc77a1d593b0"
STEPS = ("5f12e50", "cce47e2", "286bae0", TIP[:7])
WIP, N02, STATUS, END = STEPS
REPORT = ROOT / f"results/astra/review-claude-{END}.json"
DOC = ROOT / f"docs/astra/REVIEW-CLAUDE-{END}.md"


def read(path):
    return json.loads(path.read_bytes())


def execute(cwd, *args, success=True):
    p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=600, check=success)
    return p.stdout.decode("utf-8")


def python(cwd, *args, **options):
    return execute(cwd, sys.executable, "-B", *args, **options)


def run_suite(d, wip=False):
    tests = python(d, "-m", "unittest", "discover", "-s", "tests", success=not wip)
    failures = re.findall(r"^(?:FAIL|ERROR): (\w+)", tests, re.M)
    result = dict(tests=int(re.search(r"Ran (\d+) tests", tests)[1]), failures=failures)
    if wip:
        assert len(failures) == 2
        return result
    assert tests.strip().endswith("OK")
    toolchain = (d / "lean-toolchain").read_text().strip().replace("/", "--").replace(":", "---")
    lake = Path.home() / ".elan/toolchains" / toolchain / "bin/lake"
    if not lake.is_file() or read(d / "lake-manifest.json")["packages"]:
        raise RuntimeError("Offline, dependency-free Lean toolchain required for build replay")
    execute(d, lake, "build")
    result["lake_build"] = "passed"
    return result


def replay(folder, corpus, pilot, archives=None):
    revisions = list(PINS)[:list(PINS).index(TIP) + 1]
    history = revisions[1:]
    assert revisions[0] == BASE and tuple(h[:7] for h in history) == STEPS
    trees = extract(ROOT, folder, revisions, archives)
    tip = folder / END
    index = folder / "ids.gz"
    python(tip, "tools/corpus_index.py", corpus / "xml", "--manifest", corpus / "manifest.jsonl", "-o", index)
    with gzip.open(index) as handle:
        packed = json.load(handle)
    refusal = [f for f in packed["files"] if not f["parsed"]]
    history_map = packed["history"]
    del packed
    by_revision = {}
    for rev in (BASE[:7], *STEPS):
        print("Checking", rev, flush=True)
        d = folder / rev
        python(d, "tools/ingest.py", pilot, "--classification", "pco", "-o", "norm")
        python(d, "tools/report.py", "norm", "-o", "report")
        if rev == BASE[:7]:
            continue
        by_revision[rev] = run_suite(d, wip=rev == WIP)
    python(tip, "tools/report.py", "norm", "-o", "indexed", "--corpus-index", index)
    for name, args in [("plain-gen", []), ("indexed-gen", ["--corpus-index", index])]:
        python(tip, "tools/generate.py", "norm", "-o", name, *args)
    crimes, = pilot.glob("act_public_1961_43_*.xml")
    python(folder / N02, "tests/golden/pco/make_excerpt.py", crimes, folder / "excerpt.xml")
    result = compare_versions(folder, pilot)
    result.update(history=history, tests=by_revision, refusals=refusal)
    print("Recounting raw XML", flush=True)
    independent = review(corpus, pilot, tip / "norm", read(tip / "indexed/report.json"), history_map)
    mutations = measure(tip, pilot, folder)
    return dict(notice=NOTICE, base=BASE, tip=TIP, trees=trees, replay=result, **independent, mutations=mutations)


def compare_versions(folder, pilot):
    """Check commit claims from regenerated CLI outputs, using stable occurrence keys."""
    def saved(rev):
        return read(folder / rev / "report/report.json")

    def projection(rows):
        return {(r["instrument_id"], r["ref_index"]): r["target_id"] for r in rows}

    before = saved(BASE[:7])
    tip = folder / END
    result = read(tip / "indexed/report.json")
    reports = {rev: saved(rev) for rev in (BASE[:7], *STEPS)}
    stages = {}
    for rev, report in reports.items():
        hosts, counts = Counter(), Counter()
        for p in sorted((folder / rev / "norm").glob("*.json")):
            stream = read(p)["refs"]
            hosts.update(r["kind"] for r in stream if r["host"])
            counts.update(r["kind"] for r in stream)
            original = read(folder / BASE[:7] / "norm" / p.name)["refs"]
            assert len(stream) == len(original)
            for old, new in zip(original, stream):
                assert not old["host"] or new["host"]
                assert (old["kind"], old["href"]) == (new["kind"], new["href"])
        if rev in (N02, STATUS, END):
            for kind, entry in report["reference_counts"]["by_kind"].items():
                assert (entry["host"], entry["all"]) == (hosts[kind], counts[kind])
        stages[rev] = dict(host={k: hosts[k] for k in REFS}, all=counts,
                           lists={k: len(report[k]) for k in (*FINDINGS.values(), "duplicate_labels", "duplicate_ids")})
        if rev != BASE[:7]:
            for k in FINDINGS.values():
                assert projection(report[k]) == projection(result[k])
    for key in FINDINGS.values():
        for row in result[key]:
            assert row["site_status"]
        for rev in (STATUS, END):
            assert all("site_status" in row for row in reports[rev][key])
    changes = {k: sum(a != b for a, b in zip(result[k], reports[END][k]))
               for k in (*FINDINGS.values(), "repealed_instrument_refs", "duplicate_labels", "duplicate_ids")}
    assert all(len(result[k]) == len(reports[END][k]) for k in changes)
    by_site = result["summary"]["by_site_status"]
    for key in by_site:
        assert Counter(r["site_status"] for r in result[key]) == by_site[key]
    assert (folder / "excerpt.xml").read_bytes() == (tip / "tests/golden/pco/crimes-act-1961-excerpt.xml").read_bytes()
    excerpt = ET.parse(folder / "excerpt.xml")
    assert excerpt.find("body/prov[@id='LMS170475']") is not None
    assert excerpt.find(".//empowering-prov//intref[@href='LMS170475']") is not None

    def lean_files(name):
        return {p.relative_to(tip / name).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted((tip / name).rglob("*.lean"))}
    lean = lean_files("indexed-gen")
    assert lean and lean == lean_files("plain-gen")
    refs = Counter()
    for path in sorted((tip / "indexed-gen/Gen/Check").glob("*.lean")):
        refs.update(re.findall(r"^  (IntRef|ExtRef)\.mk ", path.read_text(), re.M))
    counts = result["reference_counts"]["by_kind"]
    assert refs["IntRef"] == counts["intref"]["host"]
    assert refs["ExtRef"] == counts["extref"]["host"] - len(result["external_unverified_refs"])
    rows = result["repealed_provision_refs"]
    old = projection(before["repealed_provision_refs"])
    assert old.items() <= projection(rows).items()
    new = [r for r in rows if (r["instrument_id"], r["ref_index"]) not in old]
    titles = {ET.parse(p).getroot().get("id"): p for p in pilot.glob("*.xml")}
    checked = []
    for ident, path in sorted(titles.items()):
        matches = [row for row in new if row["instrument_id"] == ident]
        if not matches:
            continue
        root = ET.parse(path).getroot()
        ordered = [n for n in root.iter() if n.tag in REFS]
        ids = {n.get("id"): n for n in root.iter() if n.get("id")}
        for row in matches:
            href, i = row["target_id"], row["ref_index"]
            assert ordered[i].get("href") == href
            target = ids[href]
            checked.append(dict(file=path.name, ref_index=i, href=href, site=row["site"],
                                source_status=row["site_status"], target_label=target.findtext("label"),
                                own_deletion=target.get("deletion-status")))
    hand = re.findall(r"→ ((?:DLM|LMS)\d+)", (tip / "docs/PILOT-claude.md").read_text().split(
        "### Hand check: 10 of the 35")[1].split("### pageref")[0])
    selected = [r for r in checked if r["href"] in hand and not (
        r["href"] == "DLM1520164" and r["site"] == "sch1#head1")]
    assert len(hand) == 10 and Counter(hand) == Counter(r["href"] for r in selected if r["own_deletion"] == "repealed")
    assert Counter(r["source_status"] for r in selected) == {"live": 7, "repealed": 3}
    return dict(stages=stages, newly_repealed=checked, new_source_status=Counter(r["site_status"] for r in new),
                new_containers=Counter(r["site"].split("#")[-1] for r in new),
                lean_files=len(lean), identical_generation=True, claims=refs, excerpt_identical=True,
                index_changed_rows=changes, hand_check_indices=[r["ref_index"] for r in selected],
                indexed_summary=result["summary"], indexed_corpus=result["corpus"],
                holder_classes=Counter(" ".join(r["holder_element"][k] for k in ("class", "kind", "status"))
                                       for r in result["external_unverified_refs"] if "holder_element" in r))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Use ordinary Python so that all validation assertions run.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("pilot_xml", type=Path)
    parser.add_argument("--revision", choices=[END, "fcf050a"], default=END,
                        help="pinned review to rebuild")
    parser.add_argument("--archives", type=Path, help="directory of verified full-commit trees or legacy short trees with .tree files")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.revision == END:
        rebuild = replay
    else:
        from verify.round4 import replay as rebuild
        REPORT = ROOT / f"results/astra/review-claude-{args.revision}.json"
        DOC = ROOT / f"docs/astra/REVIEW-CLAUDE-{args.revision}.md"
    with tempfile.TemporaryDirectory() as tmp:
        data = rebuild(Path(tmp), args.corpus.resolve(), args.pilot_xml.resolve(), args.archives)
    from verify.review_tables import render
    payload = (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    assert len(payload) < 1_000_000
    marker = "<!-- generated tables -->"
    intro, sep, _ = DOC.read_text().partition(marker)
    assert sep
    document = (intro + marker + "\n\n" + render(json.loads(payload))).encode()
    for path, expected in [(REPORT, payload), (DOC, document)]:
        if args.check:
            if path.read_bytes() != expected:
                raise SystemExit("Changed review file " + path.name)
        else:
            path.write_bytes(expected)
    print(NOTICE, "Verified" if args.check else "Wrote", REPORT.name, DOC.name)
