#!/usr/bin/env python3
"""Classify references to repealed, expired and revoked targets (backlog B4).

  python3 tools/inactive_refs.py REPORT_JSON --norm NORM_DIR --xml XML_DIR [--xml XML_DIR ...]
      [--manifest MANIFEST_JSONL] [--counts COUNTS_JSON] -o OUT_DIR [--excerpts]

REPORT_JSON is a report written by tools/report.py; NORM_DIR the normalized
JSON it was built from; XML_DIR the folders that hold the source XML (each
instrument's ``source_path`` is looked up by file name). The rows are:

- every row of the report's repealed and expired provision lists and of its
  repealed instrument list (the target is in a loaded instrument);
- with ``--manifest``, every external reference whose target id is nowhere
  in the corpus and whose instrument the manifest lists as repealed, revoked
  or expired. The instrument is named by the report's history link, else by
  the title in the citation: the text of a ``leg-title`` link, or the Act
  named in the words after an ``extref`` (``cited_act``), matched exactly
  (case, spacing and diacritics folded) against the manifest's titles; a
  title two works share names nothing.

Each row gets a class of ``nzlaw.inactive.CLASSES`` from the rules of
``nzlaw.inactive.RULES`` (evidence: mechanical). OUT_DIR receives
inactive.json (the summary), inactive-rows.jsonl (one row per line;
``--gzip-rows`` writes inactive-rows.jsonl.gz; with ``--excerpts`` each row
also carries a short excerpt of the published words around the link and the
headings above it) and inactive.md.

Structural checks of published text, not legal advice. Not an official
version of any legislation.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.cite import fold  # noqa: E402
from nzlaw.evidence import MECHANICAL  # noqa: E402
from nzlaw.inactive import (CLASSES, RULE_CLASS, RULES, LabelIndex, classify, context_of, local,  # noqa: E402
                            names_title, repealed_titles)

DISCLAIMER = "Structural checks of published text. Not legal advice. Not an official version of New Zealand legislation."
NOTICE = ("New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. "
          "Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.")
PROVISION_LISTS = (
    ("repealed_provision_refs", "repealed provision", "repealed"),
    ("expired_provision_refs", "expired provision", "expired"),
    ("repealed_instrument_refs", "repealed instrument (loaded)", "repealed"),
)
INSTRUMENT_LIST = "inactive instrument (manifest)"
INACTIVE_WORKS = {"repealed": "repealed", "revoked": "revoked", "expired": "expired"}
NOWHERE = "target id nowhere in the corpus"
YEAR_AT_END = re.compile(r"\b\d{4}(?:\s*\(No\s*\d+\))?$")


def read_manifest(path: Path) -> dict[str, list[dict]]:
    works: dict[str, list[dict]] = defaultdict(list)
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row.get("title"):
                works[fold(row["title"])].append({"work_id": row["work_id"], "title": row["title"],
                                                  "status": row.get("status")})
    return works


def with_year(name: str, rest: str) -> str:
    """The Act name of a citation with its year. ``cited_act`` stops a
    name at "(No 2)" when the year follows it ("Finance Act (No 2) 1941"
    gives "Finance Act (No 2)"); the year is taken from the words after."""

    if YEAR_AT_END.search(name):
        return name
    found = re.match(re.escape(name) + r"\s+(\d{4})\b", rest)
    return f"{name} {found.group(1)}" if found else name


def name_instrument(row: dict, ref: dict, works: dict[str, list[dict]]) -> tuple[str, dict | None]:
    """(how the row's instrument is named, the manifest work or None). A
    citation's Act name with no year names nothing: "the Finance Act (No
    2)" fits a yearly series, and the manifest's one title without a year
    would be a guess."""

    named = row.get("named_instrument") or {}
    if named.get("work_id"):
        return "history-link", {"work_id": named["work_id"], "title": named.get("title"), "status": named.get("status")}
    if ref["kind"] == "leg-title":
        how, title = "leg-title text", ref.get("text") or ""
    elif (ref.get("cited_act") or {}).get("kind") == "name":
        how, title = "citation words", with_year(ref["cited_act"]["name"], ref["cited_act"].get("rest") or "")
        if not re.search(r"\b\d{4}\b", title):
            return how + ": no year", None
    elif ref.get("cited_act"):
        return "no title (" + ref["cited_act"]["kind"] + ")", None
    else:
        return "no title", None
    found = works.get(fold(title), [])
    if not found:
        return how + ": no manifest work", None
    if len(found) > 1:
        return how + ": several manifest works", None
    return how, found[0]


def xml_files(roots: list[Path]) -> dict[str, Path]:
    files: dict[str, Path] = {}
    for root in roots:
        for path in sorted(root.rglob("*.xml")):
            files.setdefault(path.name, path)
    return files


def collect(report: dict, works: dict | None) -> tuple[list[dict], Counter]:
    """The rows to classify, before their context is read, and the naming
    tally of the unverified external references."""

    rows = []
    for key, name, status in PROVISION_LISTS:
        for row in report.get(key, []):
            rows.append({"list": name, "target_status": status, "row": row})
    naming: Counter = Counter()
    if works is not None:
        for row in report.get("external_unverified_refs", []):
            if row.get("reason") == NOWHERE:
                rows.append({"list": INSTRUMENT_LIST, "target_status": None, "row": row})
    return rows, naming


def run(report: dict, norm: Path, xml_roots: list[Path], works: dict | None, excerpts: bool) -> dict:
    items, naming = collect(report, works)
    files = xml_files(xml_roots)
    by_instrument: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        by_instrument[item["row"]["instrument_id"]].append(item)
    label_cache: dict[str, LabelIndex | None] = {}

    def labels(instrument_id: str) -> LabelIndex | None:
        if instrument_id not in label_cache:
            path = norm / f"{instrument_id}.json"
            if path.exists():
                with open(path, encoding="utf-8") as handle:
                    label_cache[instrument_id] = LabelIndex(json.load(handle))
            else:
                label_cache[instrument_id] = None
        return label_cache[instrument_id]

    out: list[dict] = []
    problems: list[str] = []
    named_status: Counter = Counter()
    for instrument_id in sorted(by_instrument):
        with open(norm / f"{instrument_id}.json", encoding="utf-8") as handle:
            instrument = json.load(handle)
        own = LabelIndex(instrument)
        label_cache.setdefault(instrument_id, own)
        wanted = []
        for item in by_instrument[instrument_id]:
            row = item["row"]
            ref = instrument["refs"][row["ref_index"]]
            if item["list"] == INSTRUMENT_LIST:
                how, work = name_instrument(row, ref, works)
                naming[how] += 1
                if work is None:
                    continue
                named_status[work["status"]] += 1
                if work["status"] not in INACTIVE_WORKS:
                    continue
                item = {**item, "target_status": INACTIVE_WORKS[work["status"]], "work": work, "named_by": how}
            wanted.append((item, ref))
        if not wanted:
            continue
        path = files.get(Path(instrument["source_path"]).name)
        if path is None:
            problems.append(f"{instrument_id}: no XML file {instrument['source_path']}")
            continue
        root = ET.parse(path).getroot()
        elements = list(root.iter())
        parents = {child: parent for parent in elements for child in parent}
        repeals = repealed_titles(root)
        citing_title = instrument.get("title") or ""
        for item, ref in wanted:
            row = item["row"]
            link = elements[ref["order"]]
            if local(link.tag) != ref["kind"] or (link.get("href") or "") != ref["href"]:
                problems.append(f"{instrument_id} ref {row['ref_index']}: element {ref['order']} is not the reference")
                continue
            context = context_of(link, parents)
            context.site = row["site"]
            target = None
            label_live = False
            repealed_here = False
            target_title = None
            if item["list"] == INSTRUMENT_LIST:
                target = {"work_id": item["work"]["work_id"], "title": item["work"]["title"],
                          "status": item["work"]["status"], "named_by": item["named_by"]}
                target_title = item["work"]["title"]
                repealed_here = names_title(repeals, target_title)
            else:
                holder_id = instrument_id
                if row["scope"] != "internal" and "#" in (row.get("lean_target") or ""):
                    holder_id = row["lean_target"].split("#", 1)[0]
                elif item["list"] == PROVISION_LISTS[2][1] and row.get("lean_target"):
                    holder_id = row["lean_target"]  # the repealed instrument itself
                index = labels(holder_id)
                record = index.target(row["target_id"]) if index else None
                if index:
                    target_title = index.title or None
                if record:
                    target = {"instrument_id": holder_id, "kind": record.get("kind"), "label": record.get("label"),
                              "heading": record.get("heading"), "status": record.get("status")}
                    label_live = index.label_live(row["target_id"])
                    repealed_here = index.repealed_by(row["target_id"], citing_title, holder_id == instrument_id)
                else:
                    target = {"instrument_id": holder_id}
                if item["list"] == PROVISION_LISTS[2][1] and target_title:
                    repealed_here = repealed_here or names_title(repeals, target_title)
            cls, rule, cue = classify(context, row.get("site_status") or "live", item["target_status"], label_live,
                                      target_title, citing_title, repealed_here)
            result = {
                "list": item["list"],
                "instrument_id": instrument_id,
                "instrument_title": row.get("instrument_title"),
                "site": row["site"],
                "site_status": row.get("site_status"),
                "scope": row["scope"],
                "ref_index": row["ref_index"],
                "target_id": row["target_id"],
                "target_status": item["target_status"],
                "target": target,
                "text": row.get("text"),
                "class": cls,
                "rule": rule,
                "cue": cue,
                "evidence": MECHANICAL,
                "finding_evidence": row.get("evidence"),
            }
            if row.get("lean_theorem"):
                result["lean_theorem"] = row["lean_theorem"]
            if excerpts:
                result["excerpt"] = context.excerpt
                result["headings"] = [" ".join(part for part in entry if part) for entry in context.headings]
            out.append(result)
    out.sort(key=lambda r: (r["list"], r["instrument_id"], r["ref_index"]))
    return {"rows": out, "naming": dict(naming.most_common()), "named_status": dict(named_status.most_common()),
            "problems": problems}


def summarize(rows: list[dict], naming: dict, named_status: dict, counts: dict | None) -> dict:
    def tally(key) -> dict:
        table: dict = defaultdict(Counter)
        for row in rows:
            table[key(row)][row["class"]] += 1
        return {name: {cls: table[name][cls] for cls in CLASSES} | {"total": sum(table[name].values())}
                for name in sorted(table)}

    by_instrument = Counter(row["instrument_title"] for row in rows)
    summary = {
        "rows": len(rows),
        "by_class": {cls: sum(row["class"] == cls for row in rows) for cls in CLASSES},
        "by_rule": {rule: sum(row["rule"] == rule for row in rows) for rule, _, _ in RULES},
        "by_list": tally(lambda row: row["list"]),
        "by_target_status": tally(lambda row: row["target_status"]),
        "by_scope": tally(lambda row: row["scope"]),
        "by_list_and_scope": tally(lambda row: f"{row['list']} / {row['scope']}"),
        "instruments": len(by_instrument),
        "top_instruments": tally(lambda row: row["instrument_title"]) if len(by_instrument) <= 30 else
        {title: n for title, n in by_instrument.most_common(15)},
        "unverified_naming": naming,
        "named_work_status": named_status,
    }
    if counts is not None:
        found: Counter = Counter()
        for act in counts.get("per_act", {}).values():
            for kind, results in act.get("results", {}).items():
                for result, number in results.items():
                    if result in {"repealed target", "expired target", "not-in-force target"}:
                        found[f"{kind}: {result}"] += number
        summary["counts_json_targets"] = dict(sorted(found.items()))
    return summary


def markdown(payload: dict) -> str:
    summary = payload["summary"]
    lines = [f"# References to repealed, expired and revoked targets: {payload['source']}", "",
             f"**{DISCLAIMER}**", "", NOTICE, "",
             "Each row's class comes from the first rule that fires (`tools/nzlaw/inactive.py`). The class is "
             "mechanical: the rules read words and headings. Whether a citation is really stale is a reading "
             "question; see docs/INACTIVE-REFS.md for the hand-checked sample.", "",
             "| Class | Meaning | Rows |", "|---|---|---:|"]
    for cls, meaning in CLASSES.items():
        lines.append(f"| ({cls}) | {meaning} | {summary['by_class'][cls]:,} |")
    lines += [f"| | total | {summary['rows']:,} |", "", "| Rule | Class | Rows | What fires it |", "|---|---|---:|---|"]
    for rule, cls, meaning in RULES:
        lines.append(f"| `{rule}` | ({cls}) | {summary['by_rule'][rule]:,} | {meaning} |")
    for title, key in (("By list and scope", "by_list_and_scope"), ("By target status", "by_target_status")):
        lines += ["", f"## {title}", "", "| | " + " | ".join(f"({c})" for c in CLASSES) + " | total |",
                  "|---|" + "---:|" * (len(CLASSES) + 1)]
        for name, row in summary[key].items():
            lines.append(f"| {name} | " + " | ".join(f"{row[c]:,}" for c in CLASSES) + f" | {row['total']:,} |")
    if summary.get("unverified_naming"):
        lines += ["", "## External references whose target id is nowhere in the corpus", "",
                  "How the instrument was named (history link, or the title in the citation matched against the "
                  "manifest), and the named works' manifest status:", "", "| Named by | References |", "|---|---:|"]
        lines += [f"| {how} | {n:,} |" for how, n in summary["unverified_naming"].items()]
        lines += ["", "| Manifest status of the named work | References |", "|---|---:|"]
        lines += [f"| {status} | {n:,} |" for status, n in summary["named_work_status"].items()]
    if summary.get("counts_json_targets"):
        lines += ["", "## Per-reference results in counts.json", "", "| Element: result | References |", "|---|---:|"]
        lines += [f"| {name} | {n:,} |" for name, n in summary["counts_json_targets"].items()]
    lines += ["", "Structural checks of published text, not legal advice.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("report", type=Path)
    parser.add_argument("--norm", type=Path, required=True)
    parser.add_argument("--xml", type=Path, action="append", required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--counts", type=Path)
    parser.add_argument("--excerpts", action="store_true")
    parser.add_argument("--gzip-rows", action="store_true")
    parser.add_argument("-o", "--out", type=Path, required=True)
    args = parser.parse_args(argv)
    with open(args.report, encoding="utf-8") as handle:
        report = json.load(handle)
    works = read_manifest(args.manifest) if args.manifest else None
    result = run(report, args.norm, args.xml, works, args.excerpts)
    del report
    counts = None
    if args.counts:
        with open(args.counts, encoding="utf-8") as handle:
            counts = json.load(handle)
    payload = {
        "kind": "inactive-references",
        "disclaimer": DISCLAIMER,
        "notice": NOTICE,
        "source": args.report.parent.name,
        "evidence": MECHANICAL,
        "classes": CLASSES,
        "rules": [{"rule": rule, "class": cls, "means": meaning} for rule, cls, meaning in RULES],
        "summary": summarize(result["rows"], result["naming"], result["named_status"], counts),
        "problems": result["problems"],
        "rows": result["rows"],
    }
    assert all(RULE_CLASS[row["rule"]] == row["class"] for row in result["rows"])
    args.out.mkdir(parents=True, exist_ok=True)
    rows = payload.pop("rows")
    payload["rows_file"] = "inactive-rows.jsonl" + (".gz" if args.gzip_rows else "")
    with open(args.out / "inactive.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    opener = (lambda path: gzip.open(path, "wt", encoding="utf-8", compresslevel=9)) if args.gzip_rows else \
        (lambda path: open(path, "w", encoding="utf-8"))
    with opener(args.out / payload["rows_file"]) as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    (args.out / "inactive.md").write_text(markdown(payload), encoding="utf-8")
    print(json.dumps({"rows": len(result["rows"]), "by_class": payload["summary"]["by_class"],
                      "problems": len(result["problems"])}, ensure_ascii=False))
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
