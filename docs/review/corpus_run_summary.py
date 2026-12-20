#!/usr/bin/env python3
"""Summarize a corpus runner work folder for the repository (backlog B9).

  python3 docs/review/corpus_run_summary.py WORK_DIR OUT_JSON
      [--pilot PILOT_WORK_DIR] [--before results/corpus/lean-build-summary.json]
      [--ledger BUILD_JSONL] [--logged NAME=LOG ...] [--pilot-logged NAME=LOG ...]

Reads what tools/corpus_run.py leaves in WORK_DIR (run.json, runs.jsonl,
proofs.jsonl, modules.json, manifest.jsonl, the folders) and writes a
summary with no corpus text in it:

* each invocation of the runner (runs.jsonl): what each stage did, how long
  it took, and where a batch stopped;
* the Lean modules: how many of each kind, return codes, modules killed by
  the memory guard or the timeout, and peak resident memory and wall time
  per module (largest, percentiles, how many above half the limit);
* the claims generated (IntRef, ExtRef), compared with an earlier full
  build (``--before``, docs/review/bench_corpus.py's summary);
* disk use of each part of the work folder;
* ``--logged NAME=LOG``: wall time and peak RSS of a whole invocation as
  docs/review/run_logged.py wrote them (the runner and its children);
* ``--pilot``: the same figures for a runner folder of the 25 pilot Acts,
  a linear extrapolation from it to this folder's corpus (by XML bytes and
  by file count), and the ratio of measured to predicted;
* ``--ledger``: an earlier build's ledger (bench_corpus.py's build.jsonl)
  of the same module paths, joined module by module: how many match, both
  wall-time totals, and how far apart each module's peak RSS and wall time
  are (the same sources built twice measure the measurement).

Structural checks of published text, not legal advice. Not an official version.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NOTE = ("Structural checks of published text, not legal advice. Not an official version of New Zealand legislation. "
        "Written by docs/review/corpus_run_summary.py from a tools/corpus_run.py work folder; no corpus text.")


def jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def folder_bytes(path: Path, pattern: str = "*") -> dict:
    files = [item for item in path.rglob(pattern) if item.is_file()] if path.exists() else []
    return {"files": len(files), "bytes": sum(item.stat().st_size for item in files)}


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, round(fraction * (len(ordered) - 1))))]


def spread(values: list[float]) -> dict:
    return {"n": len(values), "sum": round(sum(values), 1), "min": min(values, default=None),
            "max": max(values, default=None), "p50": percentile(values, 0.5), "p90": percentile(values, 0.9),
            "p99": percentile(values, 0.99)}


def logged(path: Path) -> dict:
    """The last ``[run_logged] rc=.. wall_s=.. peak_rss_mb=..`` line of a log."""

    found = re.findall(r"\[run_logged\] rc=(\S+) wall_s=([\d.]+) peak_rss_mb=(\d+)", path.read_text(encoding="utf-8"))
    if not found:
        raise SystemExit(f"no run_logged line in {path}")
    rc, wall, peak = found[-1]
    return {"rc": int(rc) if rc.lstrip("-").isdigit() else rc, "wall_s": float(wall), "peak_rss_mb": int(peak)}


def summarize(work: Path) -> dict:
    run = json.loads((work / "run.json").read_text(encoding="utf-8"))
    runs = jsonl(work / "runs.jsonl") or [run]
    proofs = jsonl(work / "proofs.jsonl")
    modules = json.loads((work / "modules.json").read_text(encoding="utf-8")) if (work / "modules.json").is_file() \
        else []
    files = jsonl(work / "manifest.jsonl")
    limit = (run["stages"].get("prove") or {}).get("limit_mb")

    invocations = []
    for number, item in enumerate(runs):
        stages = item.get("stages", {})
        row = {"invocation": number, "finished": item.get("finished"), "commit": item["code"]["commit"],
               "tools_dirty": item["code"]["tools_dirty"]}
        if "ingest" in stages:
            row["ingest"] = {key: stages["ingest"].get(key) for key in ("seconds", "parsed", "cached", "refused",
                                                                         "removed_json", "stopped_before")}
        if "index" in stages:
            row["index"] = {key: stages["index"].get(key) for key in ("seconds", "rebuilt")}
        if "generate" in stages:
            row["generate"] = {key: stages["generate"].get(key) for key in ("seconds", "regenerated", "written",
                                                                             "unchanged", "removed", "modules")}
        if "prove" in stages:
            row["prove"] = {key: stages["prove"].get(key) for key in ("seconds", "modules", "proved_now", "cached",
                                                                       "not_proved", "rc_0", "max_peak_rss_mb",
                                                                       "stopped")}
        invocations.append(row)

    by_kind: dict[str, list[dict]] = {}
    for record in proofs:
        by_kind.setdefault(record.get("kind") or "unknown", []).append(record)
    lean = {
        "modules_recorded": len(proofs),
        "rc_0": sum(record.get("rc") == 0 for record in proofs),
        "rc_other": sorted({str(record.get("rc")) for record in proofs if record.get("rc") != 0}),
        "killed": [{"path": record["path"], "killed": record["killed"]} for record in proofs if record.get("killed")],
        "by_kind": {kind: {"modules": len(records), "rc_0": sum(record.get("rc") == 0 for record in records),
                           "peak_rss_mb": spread([record["peak_rss_mb"] for record in records]),
                           "wall_s": spread([record["wall_s"] for record in records])}
                    for kind, records in sorted(by_kind.items())},
        "peak_rss_mb": spread([record["peak_rss_mb"] for record in proofs]),
        "wall_s": spread([record["wall_s"] for record in proofs]),
        "cpu_s_sum": round(sum(record.get("cpu_s") or 0 for record in proofs), 1),
        "limit_mb": limit,
        "above_half_the_limit": sum(record["peak_rss_mb"] > (limit or 0) / 2 for record in proofs) if limit else None,
        "largest_peak_rss": [{"path": record["path"], "title": record["title"], "peak_rss_mb": record["peak_rss_mb"],
                              "wall_s": record["wall_s"], "bytes": record["bytes"]}
                             for record in sorted(proofs, key=lambda r: (-r["peak_rss_mb"], r["path"]))[:10]],
        "longest_wall": [{"path": record["path"], "title": record["title"], "wall_s": record["wall_s"],
                          "peak_rss_mb": record["peak_rss_mb"]}
                         for record in sorted(proofs, key=lambda r: (-r["wall_s"], r["path"]))[:10]],
    }
    instruments = {"instruments": len(modules),
                   "by_kind": {kind: sum(row["kind"] == kind for row in modules)
                               for kind in sorted({row["kind"] for row in modules})},
                   "split_into_parts": sum(bool(row["check_parts"]) for row in modules),
                   "check_parts": sum(len(row["check_parts"]) for row in modules),
                   "IntRef": sum(row["int_refs"] for row in modules),
                   "ExtRef": sum(row["ext_refs"] for row in modules),
                   "importing_other_instruments": sum(bool(row["imports"]) for row in modules)}
    proved_ok = {record["path"] for record in proofs if record.get("rc") == 0}
    fully = [row for row in modules
             if f"Gen/Data/{row['module']}" in proved_ok and f"Gen/Check/{row['module']}" in proved_ok
             and all(f"Gen/Check/{row['module']}/{part}" in proved_ok for part in row["check_parts"])]
    instruments["fully_checked"] = len(fully)
    instruments["claims_in_fully_checked"] = {"IntRef": sum(row["int_refs"] for row in fully),
                                              "ExtRef": sum(row["ext_refs"] for row in fully)}
    disk = {
        "xml": {"files": len(files), "bytes": sum(row["bytes"] for row in files)},
        "normalized_json": folder_bytes(work / "norm", "*.json"),
        "id_index": folder_bytes(work, "ids.json.gz"),
        "lean_sources": folder_bytes(work / "proj" / "Gen", "*.lean"),
        "olean": folder_bytes(work / "proj" / ".lake", "*.olean"),
        "ilean": folder_bytes(work / "proj" / ".lake", "*.ilean"),
        "journals_and_manifests": {"files": 0, "bytes": 0},
        "failure_logs": folder_bytes(work / "logs"),
    }
    for name in ("ingest.jsonl", "proofs.jsonl", "manifest.jsonl", "modules.json", "run.json", "runs.jsonl",
                 "shared-ids.json", "norm.refusals.json"):
        if (work / name).is_file():
            disk["journals_and_manifests"]["files"] += 1
            disk["journals_and_manifests"]["bytes"] += (work / name).stat().st_size
    disk["work_folder_total_bytes"] = sum(part["bytes"] for name, part in disk.items() if name != "xml")
    gen_out = work / "proj" / ".lake" / "build" / "lib" / "lean" / "Gen"
    oleans = [path.stat().st_size for path in gen_out.rglob("*.olean")] if gen_out.is_dir() else []
    disk["smallest_module_olean_bytes"] = min(oleans, default=None)
    # A data module is imported by the check module of every instrument that
    # cites it: a change to its rows proves all of those again.
    wall = {record["path"]: record["wall_s"] for record in proofs}
    importers: dict[str, list[dict]] = {}
    for row in modules:
        for ident in row["imports"]:
            importers.setdefault(ident, []).append(row)
    by_id = {row["id"]: row for row in modules}
    instruments["most_imported"] = [
        {"id": ident, "title": by_id[ident]["title"] if ident in by_id else None, "imported_by": len(rows),
         "importers_check_wall_s": round(sum(wall.get(f"Gen/Check/{row['module']}", 0)
                                             + sum(wall.get(f"Gen/Check/{row['module']}/{part}", 0)
                                                   for part in row["check_parts"]) for row in rows), 1)}
        for ident, rows in sorted(importers.items(), key=lambda item: (-len(item[1]), item[0]))[:5]]
    stages = run["stages"]
    return {
        "code": run["code"], "keys": run["keys"], "python": run.get("python"), "platform": run.get("platform"),
        "lean": (stages.get("prove") or {}).get("lean"),
        "files": stages["ingest"]["files"], "normalized": stages["ingest"]["normalized"],
        "refused": stages["ingest"]["refused"], "refused_by_reason": stages["ingest"]["refused_by_reason"],
        "root_elements": stages["ingest"]["root_elements"],
        "corpus_manifest": stages["ingest"].get("corpus_manifest"),
        "out_of_scope": stages["ingest"].get("out_of_scope"),
        "index": {key: stages["index"].get(key) for key in ("stats", "uniqueness", "bytes")},
        "invocations": invocations,
        "instruments": instruments,
        "lean_modules": lean,
        "disk": disk,
    }


def cold_seconds(summary: dict) -> dict:
    """Seconds of each stage summed over the invocations that did the work
    (a cached stage's time is the cost of finding it unchanged, left out)."""

    totals = {"ingest": 0.0, "index": 0.0, "generate": 0.0, "prove": 0.0}
    for row in summary["invocations"]:
        if row.get("ingest", {}).get("parsed"):
            totals["ingest"] += row["ingest"]["seconds"]
        if row.get("index", {}).get("rebuilt"):
            totals["index"] += row["index"]["seconds"]
        if row.get("generate", {}).get("regenerated"):
            totals["generate"] += row["generate"]["seconds"]
        if row.get("prove", {}).get("proved_now"):
            totals["prove"] += row["prove"]["seconds"]
    return {name: round(value, 1) for name, value in totals.items()}


def extrapolate(pilot: dict, corpus: dict) -> dict:
    """Linear predictions of the corpus figures from the pilot's, by XML
    bytes and by file count, beside the measured figures."""

    measures = {
        "ingest_s": lambda s: s["cold_seconds"]["ingest"],
        "index_s": lambda s: s["cold_seconds"]["index"],
        "generate_s": lambda s: s["cold_seconds"]["generate"],
        "prove_s": lambda s: s["cold_seconds"]["prove"],
        "lean_wall_s_sum": lambda s: s["lean_modules"]["wall_s"]["sum"],
        "lean_modules": lambda s: s["lean_modules"]["modules_recorded"],
        "normalized_json_bytes": lambda s: s["disk"]["normalized_json"]["bytes"],
        "id_index_bytes": lambda s: s["disk"]["id_index"]["bytes"],
        "lean_source_bytes": lambda s: s["disk"]["lean_sources"]["bytes"],
        "olean_bytes": lambda s: s["disk"]["olean"]["bytes"],
        "work_folder_bytes": lambda s: s["disk"]["work_folder_total_bytes"],
    }
    by_bytes = corpus["disk"]["xml"]["bytes"] / pilot["disk"]["xml"]["bytes"]
    by_files = corpus["files"] / pilot["files"]
    rows = {}
    for name, get in measures.items():
        measured_pilot, measured = get(pilot), get(corpus)
        rows[name] = {
            "pilot": measured_pilot,
            "predicted_by_xml_bytes": round(measured_pilot * by_bytes, 1),
            "predicted_by_file_count": round(measured_pilot * by_files, 1),
            "measured": measured,
            "measured_over_bytes_prediction": round(measured / (measured_pilot * by_bytes), 2)
            if measured_pilot else None,
            "measured_over_files_prediction": round(measured / (measured_pilot * by_files), 2)
            if measured_pilot else None,
        }
    # Two-term rule from the pilot alone: two modules a file (a data and a
    # check module), each at the pilot's smallest, plus the rest of the
    # pilot's figure scaled by XML bytes.
    modules = 2 * corpus["files"]
    fixed_s = pilot["lean_modules"]["wall_s"]["min"]
    fixed_b = pilot["disk"]["smallest_module_olean_bytes"]
    two_term = {}
    if fixed_s is not None and fixed_b is not None:
        olean_pilot = pilot["disk"]["olean"]["bytes"]
        rules = {
            "lean_wall_s_sum": (fixed_s, pilot["lean_modules"]["wall_s"]["sum"], pilot["lean_modules"]["modules_recorded"],
                                corpus["lean_modules"]["wall_s"]["sum"]),
            "olean_bytes": (fixed_b, olean_pilot, pilot["lean_modules"]["modules_recorded"],
                            corpus["disk"]["olean"]["bytes"]),
        }
        for name, (fixed, total, count, measured) in rules.items():
            predicted = fixed * modules + (total - fixed * count) * by_bytes
            two_term[name] = {"fixed_per_module": fixed, "modules_assumed": modules, "predicted": round(predicted, 1),
                              "measured": measured, "measured_over_predicted": round(measured / predicted, 2)}
    return {
        "two_term_rule": two_term,
        "scale_by_xml_bytes": round(by_bytes, 2),
        "scale_by_file_count": round(by_files, 2),
        "assumptions": [
            "each figure grows in proportion to the XML bytes (or to the file count) from the 25 pilot Acts",
            "one process at a time on one machine, as measured; no parallel Lean",
            "the pilot Acts are the corpus's largest and most cited, so per-byte rates from them may differ "
            "from the many small secondary instruments; the measured column shows by how much",
        ],
        "figures": rows,
    }


def compare_ledger(work: Path, ledger: Path) -> dict:
    """This run's proof journal against an earlier build's ledger of the
    same module paths."""

    mine = {record["path"]: record for record in jsonl(work / "proofs.jsonl")}
    theirs = {record["path"]: record for record in jsonl(ledger)}
    both = sorted(mine.keys() & theirs.keys())
    rss = [mine[path]["peak_rss_mb"] - theirs[path]["peak_rss_mb"] for path in both]
    wall = [mine[path]["wall_s"] - theirs[path]["wall_s"] for path in both]
    ratio = [mine[path]["wall_s"] / theirs[path]["wall_s"] for path in both if theirs[path]["wall_s"] >= 1.0]
    split = {}
    for name, keep in (("under_1_s_here", lambda path: mine[path]["wall_s"] < 1.0),
                       ("1_s_or_more_here", lambda path: mine[path]["wall_s"] >= 1.0)):
        paths = [path for path in both if keep(path)]
        split[name] = {"modules": len(paths), "wall_s_here": round(sum(mine[path]["wall_s"] for path in paths), 1),
                       "wall_s_there": round(sum(theirs[path]["wall_s"] for path in paths), 1)}
    return {
        "wall_s_by_this_runs_module_time": split,
        "modules_here": len(mine), "modules_there": len(theirs), "paths_in_both": len(both),
        "rc_0_in_both": sum(mine[path].get("rc") == 0 and theirs[path].get("rc") == 0 for path in both),
        "wall_s_sum": {"here": round(sum(mine[path]["wall_s"] for path in both), 1),
                       "there": round(sum(theirs[path]["wall_s"] for path in both), 1)},
        "peak_rss_mb_max": {"here": max(mine[path]["peak_rss_mb"] for path in both),
                            "there": max(theirs[path]["peak_rss_mb"] for path in both)},
        "peak_rss_mb_difference": {"min": min(rss), "p50": percentile(rss, 0.5), "max": max(rss),
                                   "abs_over_50_mb": sum(abs(value) > 50 for value in rss)},
        "wall_s_difference": {"min": round(min(wall), 1), "p50": percentile(wall, 0.5), "max": round(max(wall), 1)},
        "wall_ratio_here_over_there_modules_of_1_s_or_more": {"n": len(ratio), "p50": percentile(ratio, 0.5),
                                                              "min": round(min(ratio), 2) if ratio else None,
                                                              "max": round(max(ratio), 2) if ratio else None},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("work", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--pilot", type=Path, help="a runner work folder of the 25 pilot Acts")
    parser.add_argument("--before", type=Path, help="an earlier full build's summary (bench_corpus.py)")
    parser.add_argument("--ledger", type=Path, help="that build's ledger (build.jsonl), joined module by module")
    parser.add_argument("--logged", action="append", default=[], metavar="NAME=LOG")
    parser.add_argument("--pilot-logged", action="append", default=[], metavar="NAME=LOG",
                        help="the same, for the --pilot folder's invocations")
    args = parser.parse_args()
    summary = summarize(args.work)
    summary["cold_seconds"] = cold_seconds(summary)
    result = {"kind": "corpus-run-summary", "note": NOTE,
              "written_at_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                                  text=True).stdout.strip(),
              "corpus": summary}
    if args.logged:
        result["invocations_logged"] = {name: logged(Path(path))
                                        for name, path in (item.split("=", 1) for item in args.logged)}
    if args.before:
        before = json.loads(args.before.read_text(encoding="utf-8"))
        result["compared_with_before"] = {
            "before": str(args.before),
            "modules": [before.get("modules_generated"), summary["lean_modules"]["modules_recorded"]],
            "instruments_fully_checked": [before.get("instruments_fully_checked"),
                                          summary["instruments"]["fully_checked"]],
            "claims_IntRef": [before["claims_generated"]["IntRef"], summary["instruments"]["IntRef"]],
            "claims_ExtRef": [before["claims_generated"]["ExtRef"], summary["instruments"]["ExtRef"]],
            "lean_wall_s": [before.get("total_wall_s"), summary["lean_modules"]["wall_s"]["sum"]],
            "largest_peak_rss_mb": [before["top_peak_rss_mb"][0]["peak_rss_mb"],
                                    summary["lean_modules"]["peak_rss_mb"]["max"]],
            "same_claims": (before["claims_generated"] == {"IntRef": summary["instruments"]["IntRef"],
                                                          "ExtRef": summary["instruments"]["ExtRef"]}),
        }
    if args.ledger:
        result["compared_with_ledger"] = compare_ledger(args.work, args.ledger)
    if args.pilot:
        pilot = summarize(args.pilot)
        pilot["cold_seconds"] = cold_seconds(pilot)
        result["pilot"] = pilot
        if args.pilot_logged:
            result["pilot_invocations_logged"] = {name: logged(Path(path)) for name, path in
                                                  (item.split("=", 1) for item in args.pilot_logged)}
        result["extrapolation_from_pilot"] = extrapolate(pilot, summary)
    args.out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    lean = summary["lean_modules"]
    print(f"files {summary['files']}, normalized {summary['normalized']}, refused {summary['refused']}; "
          f"modules {lean['modules_recorded']}, rc 0 {lean['rc_0']}, killed {len(lean['killed'])}; "
          f"max peak {lean['peak_rss_mb']['max']} MB; Lean wall {lean['wall_s']['sum']} s; "
          f"fully checked {summary['instruments']['fully_checked']} of {summary['instruments']['instruments']}; "
          f"cold seconds {summary['cold_seconds']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
