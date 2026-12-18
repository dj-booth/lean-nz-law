#!/usr/bin/env python3
"""Replay the B12 v2 comparison, streaming recount and Astra mutation suites offline."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from mutation import audit6, review
from verify.archives import PINS, extract, revision
from verify.corpus import NOTICE

TIP = revision("d8a75be")
RESULTS = ROOT / "results/astra"
SAVED = RESULTS / "b12-crosscheck.json"
FINDINGS = dict(dangling="dangling_refs", expired="expired_provision_refs",
                repealed="repealed_provision_refs", unverified="external_unverified_refs",
                type_mismatch="type_mismatch_refs")


def read(path):
    return json.loads(path.read_bytes())


def title_cases(tree, tmp):
    """Hold XML constant and vary the manifest evidence available to the title route."""
    note = ('<history-note id="DLM12"><amending-provision href="DLM99"/>'
            '<amending-leg>First Act</amending-leg></history-note>')
    host = review.instrument(1, review.provision(11, body=f"<notes><history>{note}</history></notes>"))
    other = '<act id="DLM2"><cover><title>First Act</title></cover><body/></act>'
    works = [dict(work_id=f"act_public_2000_{n}", title="First Act") for n in (1, 2)]
    outcomes = {}
    for key, rows in (("no_manifest", None), ("unique", works[:1]), ("shared", works)):
        report = review.scenario(tree, tmp, [host], [other], manifest=rows)
        outcomes[key] = report["amendment_chains"]["named_by"]
    return outcomes


def observed(recount, claude):
    """Compare each scope and reference kind before adding up totals."""
    host = recount["with_xml"]["host"]
    summary = claude["summary"]
    discrepancies = {}

    def compare(name, actual, expected):
        if actual != expected:
            discrepancies[name] = dict(astra=actual, claude=expected)

    compare("loaded", recount["rows"]["file"], claude["corpus"]["loaded"])
    for field, key in FINDINGS.items():
        compare(key, sum(host[field].values()), summary[key])
        compare(key + "_by_kind", host[field], summary["by_reference_kind"][key])
    labels = recount["duplicate_labels_with_xml"]["host"]
    compare("duplicate_labels", sum(labels.values()), summary["duplicate_labels"])
    compare("duplicate_labels_by_kind", labels, summary["duplicate_labels_by_kind"])
    refs = claude["reference_counts"]
    for scope, field, column, name in (
            ("host", "cross_references", "host", "host_cross_references"),
            ("host", "live_sites", "host_live_site", "host_cross_references_live_site"),
            ("non_operative", "cross_references", "non_operative", "non_operative_cross_references")):
        actual = recount["with_xml"][scope][field]
        compare(name, sum(actual.values()), refs[name])
        compare(name + "_by_kind", actual, {
            kind: refs["by_kind"][tag][column] for kind, tag in
            (("internal", "intref"), ("external", "extref"), ("act-citation", "leg-title"))})
    return dict(rows=recount["rows"], distinct_ids=recount["distinct_ids"],
                extract_alone=recount["extract"]["host"], with_xml=host,
                non_operative=recount["with_xml"]["non_operative"]["cross_references"],
                duplicate_labels=recount["duplicate_labels_with_xml"], discrepancies=discrepancies,
                peak_rss_below_bytes=2**30)


def summarize(tree, tmp, mutations, titles, scope):
    diff = read(tmp / "diff/diff-summary.json")
    recount = read(tmp / "recount.json")
    if recount != read(RESULTS / "brief11/extract-report-73b17bf.json"):
        raise ValueError("Changed streaming recount relative to 73b17bf")
    if [r["id"] for r in mutations] != [f"M{i}" for i in range(1, 51)]:
        raise ValueError("Incomplete mutations")
    return dict(notice=NOTICE, commit=TIP, tree=PINS[TIP],
                comparison={k: diff[k] for k in ("astra", "claude", "agreement", "both_matched_keys",
                                                "counts_all", "cause", "files_with_diffs")},
                recount=observed(recount, read(tree / "results/corpus/report-summary.json")),
                mutations=mutations, title_controls=titles, scope_control=scope)


def replay(corpus, pilot, tmp, astra=None, archives=None):
    extract(ROOT, tmp, [TIP], archives)
    tree = tmp / TIP[:7]
    norm, other = tmp / "norm", tmp / "claude"

    def run(base, script, *args):
        subprocess.run([sys.executable, "-B", base / "tools" / script, *args], cwd=base, check=True)

    if astra is None:
        astra = tmp / "astra.jsonl"
        run(ROOT, "verify/extract.py", corpus, "--check", "--jsonl", astra)
    run(tree, "ingest.py", corpus / "xml", "--recursive", "--classification", "pco", "--quiet", "-o", norm)
    run(tree, "extract.py", norm, "--manifest", corpus / "manifest.jsonl", "-o", other)
    run(tree, "extract_check.py", other, "--expect", tree / "results/extract/manifest.json")
    run(tree, "extract_check.py", astra)
    run(ROOT, "verify/extract_compare.py", other, astra, "--corpus", corpus, "-o", tmp / "diff")
    run(ROOT, "verify/extract_report.py", other, "--corpus", corpus, "--revision", TIP[:7],
        "-o", tmp / "recount.json")
    return summarize(tree, tmp, review.measure(tree, pilot, tmp, numbering=True),
                     title_cases(tree, tmp), audit6.scope_control(tree))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--pilot-xml", type=Path)
    parser.add_argument("--archives", type=Path)
    parser.add_argument("--astra", type=Path, help="reuse an already checked v2 JSONL")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    corpus = args.corpus.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        data = replay(corpus, (args.pilot_xml or corpus.parent / "pilot/xml").resolve(), Path(tmp),
                      args.astra.resolve() if args.astra else None, args.archives)
    if args.check:
        expected = read(SAVED)
        # Historical measurements and supplementary Lean runs have separate inputs.
        expected.pop("observations")
        if data != expected:
            raise SystemExit("Changed B12 cross-check")
    else:
        print(json.dumps(data, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
