#!/usr/bin/env python3
"""Audit the B12 Lean source, local runner journals and PR corpus headlines offline."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from verify.archives import extract
from verify.b12 import TIP, read

FORBIDDEN = re.compile(r"\b(?:sorry|admit|native_decide|decide\s*\+\s*native)\b")
DATA_LITERAL = re.compile(r'\s*("(?:[^"\\]|\\.)*")\s*,?\s*')
CONSTRUCTOR = re.compile(r"^\s*(IntRef|ExtRef)\.mk ", re.M)
IMPORT = re.compile(r"^import (Gen\.[\w.]+)\s*$", re.M)
CONFIG = ("lean-toolchain", "lake-manifest.json", "lakefile.toml", "NzLaw/Basic.lean")


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def key(*values):
    return sha(json.dumps(values, ensure_ascii=False, sort_keys=True).encode())


def search(source, name):
    """Allow only a whole string entry in a generated data array, conservatively flag all else."""
    for match in FORBIDDEN.finditer(source):
        start = source.rfind("\n", 0, match.start()) + 1
        line = source[start:].split("\n", 1)[0]
        entry = DATA_LITERAL.fullmatch(line) if name.startswith("Gen/Data/") else None
        literal = entry[1] if entry else None
        yield dict(file=name, line=source.count("\n", 0, start) + 1, token=match[0], literal=literal)


def files(folder, pattern):
    return {p.relative_to(folder).as_posix() for p in folder.rglob(pattern)}


def journal(path, field):
    result = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            require(row[field] not in result, "Repeated journal entry " + row[field])
            result[row[field]] = row
    return result


def verify_inputs(run, separate):
    entries = journal(run / "manifest.jsonl", "json")
    standalone = {entry["root_id"] + ".json" for entry in entries.values()}
    require(set(entries) == files(run / "norm", "*.json") and len(standalone) == len(entries)
            and standalone == files(separate / "norm", "*.json"),
            "Normalized population differs")
    counts = Counter()
    for name, entry in entries.items():
        data = (run / "norm" / name).read_bytes()
        other = separate / "norm" / (entry["root_id"] + ".json")
        require(data == other.read_bytes() and sha(data) == entry["json_sha256"]
                and entry["corpus_manifest"] == "sha256 matches", "Manifest or normalized data differs " + name)
        doc = json.loads(data)
        host = Counter(x["kind"] for x in doc["refs"] if x["host"])
        links = host["atidlm:link"] + host["resourcepair"]
        counts["host_arbortext"] += links
        if links and not any(host[k] for k in ("intref", "extref", "leg-title")):
            counts["no_host_cross_reference"] += 1
            counts["arbortext_in_these_files"] += links
    first, second = [(folder / "ids.json.gz").read_bytes() for folder in (run, separate)]
    payload = gzip.decompress(first)
    require(payload == gzip.decompress(second), "Different ID index")
    return dict(equal_normalized=len(entries), compressed_index_identical=first == second,
                equal_except_gzip_time=first[:4] == second[:4] and first[8:] == second[8:],
                payload_sha256=sha(payload), **counts)


def verify_modules(tree, run, separate, claims):
    proj = run / "proj"
    proof = read(run / "run.json")["stages"]["prove"]
    toolchain = key([(k, sha((tree / k).read_bytes())) for k in CONFIG], proof["lean"])
    require(toolchain == proof["toolchain_key"] and
            all((proj / k).read_bytes() == (tree / k).read_bytes() for k in CONFIG), "Toolchain differs")
    ledger = journal(run / "proofs.jsonl", "path")
    expected, tallies = {}, {}
    for item in read(run / "modules.json"):
        ident, module = item["id"], item["module"]
        require(ident not in tallies, "Duplicate root")
        tallies[ident] = Counter(IntRef=item["int_refs"], ExtRef=item["ext_refs"])
        require("Gen/Data/" + module not in expected, "Duplicate module")
        expected["Gen/Data/" + module] = (ident, "data")
        expected["Gen/Check/" + module] = (ident, "check")
        for part in item["check_parts"]:
            expected[f"Gen/Check/{module}/{part}"] = (ident, "check-part")
    names = {name + ".lean" for name in expected}
    other = separate / "bench/proj"
    require(names == {"Gen/" + x for x in files(proj / "Gen", "*.lean")}, "Generated source set differs")
    require(names == {"Gen/" + x for x in files(other / "Gen", "*.lean")} and
            set(ledger) == set(expected), "Independent output or ledger has a different module set")
    hits, keys, digests, actual = [], {}, [], Counter()
    order = {"data": 0, "check-part": 1, "check": 2}
    for name, (ident, kind) in sorted(expected.items(), key=lambda item: order[item[1][1]]):
        entry = ledger[name]
        raw = (proj / (name + ".lean")).read_bytes()
        require(raw == (other / (name + ".lean")).read_bytes(), "Unequal Lean module " + name)
        source = raw.decode()
        hits.extend(search(source, name + ".lean"))
        counts = CONSTRUCTOR.findall(source)
        actual.update(counts)
        tallies[ident].subtract(counts)
        imports = sorted(x.replace(".", "/") for x in IMPORT.findall(source))
        digest = sha(raw)
        keys[name] = key(toolchain, digest, [(x, keys[x]) for x in imports])
        digests.append((name + ".lean", digest))
        require((entry["id"], entry["kind"], entry["bytes"], entry["key"]) ==
                (ident, kind, len(raw), keys[name]), "Module record differs " + name)
        require(entry["rc"] == 0 and not entry["killed"] and not entry["errors"], "Failed job " + name)
        require((proj / ".lake/build/lib/lean" / (name + ".olean")).stat().st_size > 0, "Empty build " + name)
    require(not any(any(c.values()) for c in tallies.values()) and actual == claims, "Constructor mismatch")
    digest = key(sorted(digests))
    require(digest == read(run / "run.json")["stages"]["generate"]["files_digest"], "Generation digest")
    return dict(modules=len(ledger), roots=len(tallies), files_digest=digest, hits=hits,
                counts=dict(Counter(x["kind"] for x in ledger.values())), claims=actual,
                rc_zero=len(keys), killed=0, peak_mib=max(x["peak_rss_mb"] for x in ledger.values()),
                limit_mib=proof["limit_mb"], lean=proof["lean"])


def number(text, phrase):
    match = re.search(re.escape(phrase) + r" ([0-9,]*[0-9])", text)
    require(match, "Missing headline " + phrase)
    return int(match[1].replace(",", ""))


def headlines(pr, summary, corpus, local):
    rows = {}
    fields = {"dangling references": "dangling_refs", "references to repealed provisions": "repealed_provision_refs",
              "to expired provisions": "expired_provision_refs", "reference element type mismatches": "type_mismatch_refs",
              "external references the corpus cannot check": "external_unverified_refs",
              "defined-term link faults": "defined_term_faults", "amendment-link faults": "amendment_faults",
              "amendment-chain findings": "amendment_chain_findings", "duplicate labels": "duplicate_labels",
              "references below section level": "subdivision_refs", "te reo parity findings": "te_reo_parity_findings"}
    for phrase, field in fields.items():
        value = number(pr, phrase)
        evidence = summary["evidence"]["te_reo_parity/findings" if field == "te_reo_parity_findings" else field]
        require(value == summary[field] == sum(evidence.values()), "Headline differs " + field)
        rows[field] = evidence
    require(f'({summary["duplicate_labels_by_kind"]["live"]} live)' in pr, "Live duplicates")
    split = summary["evidence"]["dangling_refs"]
    require(f'({split["proved"]} proved, {split["mechanical"]} mechanical' in pr, "Evidence split")
    for label, count in local["claims"].items():
        require(f"{count:,} `{label}`" in pr, "Claim count " + label)
    require(f'{corpus["files"]:,}-file corpus' in pr and f'{local["modules"]:,} modules' in pr
            and f'{local["peak_mib"]:,} MB' in pr and f'{local["limit_mib"] / 1024:g} GB' in pr, "Run figures")
    return rows


def pilot_counts(pr, report, join, pilot):
    """Check the current pilot column only. Historical baselines have different inputs."""
    summary = report["summary"]
    rows = {cells[1].strip(): cells[-2].strip() for line in pr.splitlines()
            if line.startswith("| ") and len(cells := line.split("|")) == 7}
    counts = {name: summary[key] for name, key in [
        ("Internal dangling references", "dangling_refs"), ("External references", "external_unverified_refs"),
        ("Duplicate labels", "duplicate_labels"), ("References to repealed provisions", "repealed_provision_refs")]}
    for name, value in counts.items():
        require(re.match(rf"^{value:,}(?=$|[ :]|, )", rows[name]), name)
    reasons = summary["external_unverified_by_reason"]
    require(sum(reasons.values()) == counts["External references"] and
            all(f"{n:,} " in rows["External references"] for n in reasons.values() if n), "Pilot external")
    require(summary["duplicate_labels_by_kind"]["live"] == 0 and
            summary["by_reference_kind"]["dangling_refs"] == {"internal": 1}, "Pilot scope")
    expired = summary["expired_provision_refs"]
    more = sum(x["times"] for x in join["only_ours"])
    require(join["pilot_rows"] == join["matched"] and
            join["matched"] + more == join["our_rows"] == expired + summary["repealed_provision_refs"] and
            f'{expired} expired (the {join["matched"]} plus {more} schedule-level sites)' in
            rows["References to repealed provisions"], "Pilot join")
    modules = pilot["lean_modules"]["rc_0"]
    checked = pilot["instruments"]["fully_checked"]
    require(rows["Lean"] == f'{checked} of {pilot["files"]} Acts, {modules} modules', "Pilot Lean")
    return dict(checked=checked, modules=modules, expired=expired, matched=join["matched"], extra=more,
                count=counts, unverified=reasons)


def historical_total(table, pr):
    """Sum pilot.patch's 25 original rows independently of the PR transcription."""
    lines = [line.split("|")[1:-1] for line in table.splitlines() if line.startswith("|")]
    require(len(lines) == 27 and "ext refs into pilot corpus" in lines[0][4], "Wrong pilot table")
    totals = Counter()
    for row in lines[2:]:
        _, host, internal, resolved, outside, dangling, repealed, duplicates = map(int, row[1:])
        require(host == internal + resolved + outside, "Pilot subtotal " + row[0].strip())
        totals.update(host=host, internal=internal, resolved=resolved, outside=outside,
                      dangling=dangling, repealed=repealed, duplicates=duplicates)
    match = re.search(r"([\d,]+) resolved by global id", pr)
    require(match, "Missing historical pilot figure")
    stated = int(match[1].replace(",", ""))
    return dict(totals=totals, pr_resolved=stated, excess=stated - totals["resolved"])


def retention(tree, report):
    """Join on every original report field, including the evidence label."""
    omitted = []
    for draw in (1, 2):
        rows = read(tree / f"results/review/findings-sample-{draw}.json")["rows"]
        for pos, row in enumerate(rows, 1):
            group = report
            for field in row["list"].split("."):
                group = group[field]
            if row["row"] not in group:
                omitted.append([draw, pos])
    return omitted


def audit(tree, scratch, pilot_table):
    saved = tree / "results/corpus"
    summary, runner = read(saved / "report-summary.json"), read(saved / "corpus-run.json")
    run, separate = scratch / "b9d", scratch / "b9d-equiv"
    local = read(scratch / "corpus-rep-b8/report.json")
    require(local["summary"] == summary["summary"] and local["reference_counts"] == summary["reference_counts"]
            and local["coverage"]["summary"] == summary["coverage"]["summary"],
            "B8 data differs")
    corpus = runner["corpus"]
    require(read(run / "run.json")["code"] == corpus["code"], "Runner attribution differs")
    modules = verify_modules(tree, run, separate, corpus["instruments"]["claims_in_fully_checked"])
    inputs = verify_inputs(run, separate)
    require(inputs["equal_normalized"] == modules["roots"] == corpus["files"] == corpus["normalized"]
            and modules["modules"] == corpus["lean_modules"]["rc_0"]
            and modules["peak_mib"] == corpus["lean_modules"]["peak_rss_mb"]["max"], "Corpus totals differ")
    pr = (tree / "docs/PR-DESCRIPTION.md").read_text()
    section = pr.split("## Headline numbers")[1].split("##")[0]
    evidence = headlines(section.split("Python tests |")[1], summary["summary"], corpus, modules)
    pilot = pilot_counts(section, read(scratch / "b12-pilot-rep/report.json"),
                         read(tree / "results/review/pilot247-join.json"), runner["pilot"])
    pilot["patch"] = historical_total(pilot_table.read_text(encoding="utf-8"), section)
    clocks = runner["invocations_logged"]
    cold = round(sum(clocks[k]["wall_s"] for k in ("A", "B", "C1")), 1)
    disk = corpus["disk"]["work_folder_total_bytes"]
    warm = clocks["D"]["wall_s"]
    require(f"{cold / 60:.0f} minutes and {disk / 1e9:.2f} GB" in pr and f"warm run {warm} s" in pr, "Run costs")
    repository = sorted(["NzLaw.lean"] + [str(p.relative_to(tree)) for name in ("NzLaw", "Gen")
                                          for p in (tree / name).rglob("*.lean")])
    repo_hits = [m for p in repository for m in search((tree / p).read_text(), p)]
    require(all(x["literal"] for x in repo_hits + modules["hits"]), "Unquoted forbidden token")
    missing = [r["target_id"] for r in local["external_unverified_refs"]
               if r["reason"] == "target id nowhere in the corpus"]
    return dict(notice="Structural checks of published text. Not legal advice. Not an official version.",
                commit=TIP, runner_commit=corpus["code"]["commit"], repository=repository, repo_hits=repo_hits,
                corpus=modules, equivalence=inputs, evidence=evidence, cold_seconds=cold, warm_seconds=warm,
                pilot=pilot, sample_rows_missing_from_final=retention(tree, local),
                work_bytes=disk, missing_external_occurrences=len(missing), distinct_missing_external_ids=len(set(missing)))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("scratch", type=Path, help="parent of b9d, b9d-equiv, corpus-rep-b8 and b12-pilot-rep")
    ap.add_argument("--pilot-table", type=Path, required=True, help="original pilot/pilot_table.md")
    ap.add_argument("--archives", type=Path)
    ap.add_argument("--expect", type=Path)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        extract(ROOT, Path(tmp), [TIP], args.archives)
        data = audit(Path(tmp) / TIP[:7], args.scratch, args.pilot_table)
    if args.expect:
        require(read(args.expect) == data, "Proof audit changed")
    else:
        print(json.dumps(data, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
