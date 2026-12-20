#!/usr/bin/env python3
"""Compare the public static build with its pinned sources and the offline manifest."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import html
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import records
from verify.v3_check import COMMIT, NOTICE, digest, read, verify_tree

PCO = re.compile(r"https://www\.legislation\.govt\.nz/(act|secondary-legislation)/[a-z-]+/"
                 r"\d{4}/[0-9A-Za-z]+/en/latest/(?:#[A-Za-z0-9][A-Za-z0-9_.-]*)?")
SITE = re.compile(r"https://dj-booth\.github\.io/lean-nz-law/(?:[a-z-]+\.html)?")
REPO = re.compile(r"https://github\.com/dj-booth/lean-nz-law(?:/blob/main/[A-Za-z0-9_./-]+)?")
MARKUP = re.compile(r"<(?:\?xml|!DOCTYPE\s+(?!html)|!\[CDATA\[|/?(?:act|regulation|prov|subprov|body\.prov|"
                    r"label-para|def-para|amend|intref|extref|atidlm:|history-note|leg-title)\b)|\bxmlns[:=]", re.I)
SENSITIVE = re.compile(r"-----BEGIN [A-Z ]+-----|(?:password|passwd|secret|token|api[_-]?key)\s*[:=]|"
                       r"authorization\s*:\s*bearer|[?&](?:key|signature)=|github_[a-z]+_|gh[pousr]_\w{20,}|"
                       r"AKIA[A-Z0-9]{16}|sk-[\w-]{24,}|AIza[\w-]{30,}|xox[abprs]-|/Users/|/home/|/private/tmp/", re.I)


def require(value, label):
    if not value:
        raise ValueError(label)


def visible(markup):
    return " ".join(html.unescape(re.sub("<[^>]+>", " ", markup)).split())


def screen(text, data=False):
    decoded = html.unescape(text.replace("\\u003c", "<").replace("\\u003C", "<"))
    require(not MARKUP.search(decoded) and not (data and re.search(r"<[!?/A-Za-z]", decoded)), "XML or raw tags")
    require(not SENSITIVE.search(decoded), "Possible credential or private path")


def pages(site):
    documents = {}
    outputs = [p for p in site.rglob("*") if p.is_file()]
    for p in outputs:
        text = p.read_text(encoding="utf-8-sig")
        screen(text, p.parent == site / "data")
        if p.suffix == ".html":
            lead = re.findall(r'<p class="banner-lead">(.*?)</p>', text)
            attribution = re.findall(r'<p class="banner-notice">(.*?)</p>', text)
            require(lead == [NOTICE] and len(attribution) == 1 and
                    "section 27 of the Copyright Act 1994" in attribution[0] and
                    "legislation.govt.nz" in attribution[0], "Missing visible notice " + p.name)
            require(not re.search(r"noindex|nofollow|<meta[^>]+name=[\"']robots", text, re.I),
                    "Indexing blocked " + p.name)
            for url in re.findall(r'(?:href|src)="([^"]+)"', text):
                base = url.split("#")[0]
                require(PCO.fullmatch(url) or REPO.fullmatch(url) or SITE.fullmatch(url) or not base or
                        (not re.search(r"[:\\]|\.\.|^/", base) and (site / base).is_file()), "Invalid page link")
            documents[p.stem] = text
    require(set(documents) == {"index", "explorer", "non-operative", "amendment-chains",
                               "te-reo", "methodology", "data", "guide"}, "Unexpected pages")
    return documents, dict(outputs=len(outputs), bytes=sum(p.stat().st_size for p in outputs),
                           visible_notices=sorted(documents), markup_or_credential_flags=0)


def tables(page):
    return [[[visible(value) for value in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
             for row in re.findall(r"<tr>(.*?)</tr>", body, re.S)]
            for body in re.findall(r"<tbody>(.*?)</tbody>", page, re.S)]


def as_csv(value):
    if isinstance(value, bool):
        return "yes" if value else "no"
    return "" if value is None else str(value)


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def paired(folder, stem):
    with (folder / (stem + ".jsonl")).open(encoding="utf-8") as src:
        rows = list(map(json.loads, src))
    csv_data = csv_rows(folder / (stem + ".csv"))
    require(len(rows) == len(csv_data) and all({k: as_csv(v) for k, v in r.items()} == c
            for r, c in zip(rows, csv_data)), "CSV differs from JSONL in " + stem)
    return rows


def instruments(items, manifest, findings, unverified):
    inside = {r["work_id"]: r["id"] for r in items if r["in_corpus"] == "yes"}
    outside = {r["work_id"] for r in items if r["in_corpus"] == "no"}
    expected = {k for k, r in manifest.items() if r["xml_path"]}
    require(inside.keys() == expected and len(items) == len(inside) + len(outside), "Instrument coverage")
    for r in items:
        url = r["url"]
        require(PCO.fullmatch(url) and url == manifest[r["work_id"]]["formats"]["html"], "PCO URL mismatch")
    sums = {}
    for key, rows in (("findings", findings), ("not_findings", unverified)):
        by_work = Counter(r["work_id"] for r in rows)
        require(all(int(r[key]) == by_work[r["work_id"]] for r in items), "Per-work counts differ")
        sums[key] = sum(int(r[key]) for r in items)
    return dict(rows=len(items), distinct_works=len(inside.keys() | outside), corpus=len(inside),
                outside_flags=len(outside), outside_only=len(outside - inside.keys()),
                also_in_corpus={k: inside[k] for k in sorted(inside.keys() & outside)}, column_sums=sums)


def links(rows, manifest, astra):
    """Verify the exact page for each citing work and test fragments against the independent ID rows."""
    counts = Counter()
    needed = defaultdict(set)
    by_url = {r["formats"].get("html"): k for k, r in manifest.items() if r["xml_path"]}
    for row in rows:
        page = manifest[row["work_id"]]["formats"]["html"]
        anchor = row["anchor"]
        require(row["link"] == page + ("#" + anchor if anchor and anchor != row["instrument_id"] else ""),
                "Wrong source link")
        for field, value in (("link", anchor), ("target_link", row.get("target"))):
            url = row.get(field)
            if not url:
                continue
            require(PCO.fullmatch(url), "Malformed PCO link")
            counts[field] += 1
            base, _, fragment = url.partition("#")
            if fragment:
                require(fragment == value, "Wrong fragment")
                if base in by_url:
                    needed[by_url[base]].add(fragment)
                else:
                    counts["outside_corpus_fragments"] += 1
    counts["distinct_in_corpus_fragments"] = sum(map(len, needed.values()))
    with astra.open("rb") as stream:
        for line in stream:
            row = json.loads(line)
            if row["type"] == "file":
                pending = needed.get(row["work"])
            elif row["type"] == "id" and pending:
                pending.discard(row["id"])
    return dict(counts, absent_from_current_xml={k: sorted(v) for k, v in needed.items() if v})


def categories(entries, core, rows, documents, data):
    by_code = defaultdict(list)
    for r in rows:
        by_code[r["category"]].append(r)
    cards = dict(re.findall(r'id="category-([^"]+)">(.*?)</article>', documents["index"], re.S))
    summary = core["summary"]
    data_rows = tables(documents["data"])[1]
    csv_summary = csv_rows(data / "summary.csv")
    require(len(cards) == len(entries) == len(by_code) == len(data_rows) == len(csv_summary), "Category coverage")
    result = {}
    for item, line, c in zip(entries, data_rows, csv_summary):
        key, code = item["key"], item["code"]
        bucket = by_code[code]
        metric = "te_reo_parity_findings" if key == "te_reo_parity" else key
        evidence = summary["evidence"]["te_reo_parity/findings" if key == "te_reo_parity" else key]
        n = summary[metric]
        live = summary["live_sites"].get(key)
        denom = summary["denominators"][metric]
        works = len({r["work_id"] for r in bucket})
        require(n == item["rows"] == len(bucket) and works == item["instruments"] and
                live == item["live_sites"] and (live is None or live == sum(r["site_status"] == "live" for r in bucket))
                and item["denominator"] == denom and item["evidence"] == evidence ==
                Counter(r["evidence"] for r in bucket), "Row totals differ for " + code)
        require(item["finding"] == (code != "unverified") and all(
            r["is_finding"] == item["finding"] for r in bucket), "Population drift")
        nums = [n, evidence.get("proved", 0), evidence.get("mechanical", 0), live, works]
        require(line == [item["label"]] + [f"{x:,}" if x is not None else "" for x in nums], "HTML data counts")
        require(c["category"] == code and
                [c[k] for k in ("rows", "proved", "mechanical", "live_sites", "instruments", "out_of",
                                "out_of_live_sites")] == list(map(as_csv, nums + [denom["all"], denom["live_sites"]])),
                "CSV summary counts")
        card = cards[code]
        require(f'class="count">{n:,}<' in card and all(f"{k.title()} {v:,}<" in card for k,v in evidence.items())
                and f"in {works:,} instrument" in card and f'out of {denom["all"]:,} ' in card and
                (live is None or f"{live:,} at live sites" in card), "Overview card drift for " + code)
        result[code] = dict(rows=n, evidence=evidence, live_sites=live, instruments=works, denominator=denom["all"])
    return result


def nonoperative(rows, summary, original, docs):
    require(all(value == original[k] for k, value in summary.items() if k != "instruments_with_provisions"),
            "Non-operative input differs")
    by_root = defaultdict(Counter)
    for r in rows:
        by_root[r["instrument_id"]][r["row"]] += 1
    files = {}
    for kind in ("provision", "reference"):
        group = [r for r in rows if r["row"] == kind]
        files[kind] = sum(c[kind] > 0 for c in by_root.values())
        require(len(group) == summary[kind+"s"] and
                Counter(r["element"] for r in group) == Counter(summary[kind+"s_by_kind"]) and
                Counter(r["block"] for r in group) == Counter(summary[kind+"s_by_block"]), "Non-operative rows")
    page = docs["non-operative"]
    require(files["provision"] == summary["instruments_with_provisions"] and len(by_root) == summary["instruments"]
            and len(tables(page)[3]) == len(by_root), "Non-operative instruments")
    for n in [files["provision"], files["reference"], len(by_root)]:
        require(f"in {n} instruments" in page, "Non-operative scope")
    require("counts above leave them out" in docs["index"] and "Rows in non-operative text are not here" in
            docs["explorer"] and "non-operative.html" in docs["explorer"], "Population separation")
    return dict(rows=len(rows), files=len(by_root), provisions=summary["provisions"], references=summary["references"],
                files_with_provisions=files["provision"], files_with_references=files["reference"],
                reference_only_files=len(by_root)-files["provision"])


def methodology(page, results):
    """The review numbers come from the review and Astra outputs beside corpus/."""
    review = results / "review"
    samples, chain, subdivision = tables(page)
    pooled = 0
    for i, line in enumerate(samples, 1):
        scored = read(review / f"findings-sample-{i}-scored.json")
        good, deliberate, bad = (scored["overall"][k] for k in ("true", "deliberate", "false_positive"))
        require(line[1:] == [str(scored["seed"]), str(good), str(deliberate), str(bad),
                             f"{good+deliberate} of {good+deliberate+bad}"], "Review sample")
        pooled += good + deliberate
    text = visible(page)
    require(len(samples) == 2 and f"{pooled} of {pooled} right" in text, "Pooled samples")
    for name, rows, fields in (("chain", chain, ("applied", "caught", "exact")),
                               ("subdiv", subdivision, ("applied", "caught"))):
        source = read(review / (name+"-mutation.json"))["table"]
        require({r[0]: list(map(int, r[2:])) for r in rows} ==
                {k: [v[f] for f in fields] for k,v in source.items()}, "Mutation totals")
    forged = Counter(c["result"] for r in read(review / "forged-claims.json")["runs"] for c in r["cases"])
    require(f'{forged["rejected"]} false claims' in text and f'{forged["accepted"]} control runs' in text,
            "Forgery totals")
    path = results / "astra/extract-direct-v2"
    diff = read(path / "diff-summary.json")
    size = sum(diff["both_matched_keys"].values())
    controls = read(path / "control.json")["cause"]["true-disagreement"]
    require(f"{size:,} rows" in text and f'{sum(diff["counts_all"].values())} differences' in text and
            f"{controls} isolated changes" in text, "Independent readers")
    return dict(sample_rows_after_fixes=pooled, forged=forged, compared_rows=size, controls=controls)


def headlines(docs, info, core, base, data, counts):
    lean = read(base / "lean-build-summary.json")
    run = read(base / "corpus-run.json")["invocations_logged"]["C1"]
    te = read(base / "tereo-parity.json")
    t = te["summary"]
    checks = core["amendment_chains"]["chain_checks"]
    deletions = checks["checks"]["deletions"]
    deleted = deletions["deleted_provisions"] - deletions["not_checked_inside_a_deleted_part_or_schedule"]
    claims = lean["claims_in_fully_checked_instruments"]
    modules = lean["modules_generated"]
    require(info["lean"]["claims"] == claims and info["lean"]["modules"] == modules and
            info["lean"]["failures"] == lean["failure_count"] and info["lean"]["largest_process_mb"] ==
            run["peak_rss_mb"] and info["lean"]["cold_proof_seconds"] == run["wall_s"], "Lean totals")
    metrics = {"index": [modules, claims["IntRef"], claims["ExtRef"]],
               "te-reo": [t["instruments"], t["pairs"], t["lean_claims"]["total"], len(te["findings"])],
               "amendment-chains": [checks["findings"], counts["chain"]["instruments"], checks["notes"]],
               "non-operative": [info["non_operative"]["provisions"] + info["non_operative"]["references"],
                                 info["non_operative"]["provisions"], info["non_operative"]["references"]]}
    for name, expected in metrics.items():
        require(re.findall(r'<dd class="stat-number">([^<]+)', docs[name]) == [f"{v:,}" for v in expected], name)
    loaded = core["corpus"]["loaded"]
    acts, regs = (lean["instruments_by_kind"][k] for k in ["act", "regulation"])
    for name in ("index", "methodology"):
        text = visible(docs[name])
        for number in (loaded, acts, regs, modules, *claims.values(), checks["notes"],
                       core["reference_counts"]["host_cross_references"]):
            require(f"{number:,}" in text, "Missing count on " + name)
        require(f'{lean["failure_count"]} failures' in text, "Build failures")
    require(f'{run["peak_rss_mb"]:,} MB' in visible(docs["methodology"]), "Peak memory")
    require(f"{deleted:,} deleted host provisions" in visible(docs["amendment-chains"]), "Deleted provisions")
    require(info["amendment_chain_findings_by_check"] == checks["findings_by_check"] and
            [int(line[-1]) for line in tables(docs["amendment-chains"])[0]] ==
            sorted(checks["findings_by_check"].values(), reverse=True), "Chain checks")
    require(info["duplicate_labels_by_kind"] == core["summary"]["duplicate_labels_by_kind"] and
            f'{info["duplicate_labels_by_kind"]["live"]} with two or more live copies' in docs["index"], "Live groups")
    te_page = visible(docs["te-reo"])
    settlements = sum("Claims Settlement" in r["title"] for r in te["per_instrument"])
    require(f"{settlements} of them claims settlement" in te_page and f'in {t["lean_modules"]} modules' in te_page
            and f'{len(t["undetermined_instruments"])} instruments are undetermined' in te_page, "Te reo metrics")
    classes = defaultdict(list)
    for row in te["findings"]:
        classes[row["category"].replace("_", " ").capitalize()].append(row["work_id"])
    require({name: [len(v), len(set(v))] for name, v in classes.items()} ==
            {k: [int(a), int(b)] for k,a,b in tables(docs["te-reo"])[0]}, "Te reo classes")
    downloads = tables(docs["data"])[0]
    require({entry[0] for entry in downloads} == {p.name for p in data.iterdir() if p.suffix != ".js"},
            "Incomplete downloads")
    for filename, _, n, size, sha in downloads:
        require(Path(filename).name == filename, "Download name")
        content = (data / filename).read_bytes()
        total = len(csv_rows(data / filename)) if filename.endswith(".csv") else (
            len(info["categories"]) if filename == "summary.json" else content.count(b"\n"))
        require([n, size, sha] == [f"{total:,}", f"{len(content):,}", digest(content)], "Download metadata")
    return dict(instruments=loaded, acts=acts, secondary=regs, lean_modules=modules, claims=claims,
                history_notes=checks["notes"], deleted_checked=deleted, te_reo_pairs=t["pairs"],
                te_reo_lean_claims=t["lean_claims"]["total"], chain_checks=checks["findings_by_check"],
                methodology=methodology(docs["methodology"], base.parent))


def audit(work, corpus, report):
    tree, site = work / "claude", work / "site"
    verify_tree(tree)
    base, data = tree / "results/corpus", site / "data"
    core, info = read(base / "report-summary.json"), read(data / "summary.json")
    require(info["build"]["commit"] == COMMIT[:7] and digest(report.read_bytes()) == info["build"]["report_sha256"],
            "Wrong archive or report")
    docs, checks = pages(site)
    findings, other, nonop = (paired(data, name) for name in
                              ("findings", "unverified-external-refs", "non-operative"))
    require(all(r["is_finding"] for r in findings) and not any(r["is_finding"] for r in other)
            and len(findings) == info["findings"] and len(other) == info["not_findings"], "Incorrect split")
    require(f"{len(findings):,} rows in ten categories" in docs["index"] and
            f"{len(findings):,} findings in ten categories, and {len(other):,} external" in docs["explorer"],
            "Headline drift")
    rows = findings + other
    by_code = {item["code"]: item["key"] for item in info["categories"]}
    with gzip.open(base / "explorer/rows.jsonl.gz") as src:
        before = Counter((r["list"], r["n"], r["instrument"], r["evidence"], r["anchor"] or "",
                          r["target"] or "") for r in map(json.loads, src))
    require(before == Counter((by_code[r["category"]], r["report_row"], r["instrument_id"], r["evidence"],
                               r["anchor"], r["target"]) for r in rows), "Row identities")
    counts = categories(info["categories"], core, rows, docs, data)
    metrics = headlines(docs, info, core, base, data, counts)
    scope = nonoperative(nonop, info["non_operative"], read(report)["non_operative"], docs)
    manifest = {r["work_id"]: r for r in records(corpus)}
    works = instruments(csv_rows(data / "instruments.csv"), manifest, findings, other)
    urls = links(rows + nonop, manifest, work / "astra.jsonl")
    js = read(work / "js.json")
    require(js["categories"] == {k: v["rows"] for k, v in counts.items()} and
            js["evidence"] == Counter(r["evidence"] for r in findings) and
            js["links"] == len(rows) + urls["target_link"], "Runtime counts")
    return dict(notice=NOTICE, commit=COMMIT, checks=checks, categories=counts, headlines=metrics,
                findings=len(findings), unverified=len(other), non_operative=scope,
                instruments_csv=works, urls=urls, javascript=js)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "corpus", "report"):
        parser.add_argument(name, type=Path)
    print(json.dumps(audit(**vars(parser.parse_args())), sort_keys=True, indent=2))
