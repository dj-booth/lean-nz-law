"""Check every normalized instrument in Lean, one process at a time (AUDIT-5 item 4).

usage (repo root):
  python3 docs/review/bench_corpus.py NORMALIZED_DIR WORK_DIR [--corpus-index INDEX]
                                      [--limit-mb 6144] [--timeout 1800]
                                      [--phase acts|secondary|all] [--generate-only]
                                      [--max-hours H] [--summary-only]

The corpus version of docs/review/bench_pilot.py, for thousands of
instruments.

1. Generate. Loading 8,889 instruments and resolving them all at once, as
   ``nzlaw.generate.generate`` does, needs more memory than a 6 GB budget.
   This step streams instead. It first loads every instrument's id, status,
   classification, targets and non-targets, which is all
   ``faults.CorpusIndex`` reads, and builds the index once (with the
   full-corpus id index, when given, as the report uses it). Then it loads
   each instrument in turn, resolves it, and writes its data and check
   modules with the generator's own functions (``emit_data``,
   ``emit_check_modules``, ``_header``). The output is the generator's, file
   for file; ``--check-against GEN_DIR`` compares it with a Gen directory
   made by ``generate`` (the pilot). A census row per instrument goes to
   WORK_DIR/census.jsonl.
2. Build, with the real ``lean`` binary and bench_pilot's ``Lean`` runner:
   one process at a time, killed past --limit-mb of resident memory (polled
   every 0.2 s) or --timeout seconds. Acts first: every data module an Act's
   check modules import (its own and its external targets'), then the Acts'
   check modules, the parts of a split module before the module itself. Then
   the secondary instruments: the remaining data modules, then their check
   modules. Smallest first within each group. A module whose import failed is
   not run; it is recorded with the reason ``import failed: <module>``.
   Every result is appended to WORK_DIR/build.jsonl as it finishes; a rerun
   skips modules already recorded, so the run resumes where it stopped.
   --max-hours stops cleanly after the module that crosses the limit.
3. Summary (WORK_DIR/summary.json): modules by kind and outcome, every
   failure with its reason, IntRef and ExtRef claim totals over instruments
   whose check modules all returned 0, the ten largest peak RSS, total wall
   time, where the run stopped, and a scan of every generated file for
   ``sorry``, ``axiom`` and ``native_decide``.

Standard library only. Never runs two Lean processes at once. Structural
checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bench_pilot import SKELETON, Lean  # noqa: E402
from nzlaw import generate as G  # noqa: E402
from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.faults import CorpusIndex, host_targets, lean_ext_refs, resolve_instrument  # noqa: E402

SLIM_KEYS = ("id", "kind", "title", "status", "classification", "targets", "non_targets")
FORBIDDEN = re.compile(r"\b(sorry|axiom|native_decide)\b")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def generate(norm: Path, proj: Path, corpus: CorpusIds | None, log=print) -> list[dict]:
    """Write Gen/Data, Gen/Check and NzLaw/Checked.lean as ``G.generate``
    would, one instrument in memory at a time; return the census rows."""

    paths = sorted(norm.glob("*.json"))
    slim = []
    for number, path in enumerate(paths):
        document = load(path)
        slim.append({key: document.get(key) for key in SLIM_KEYS})
        if number % 1000 == 0:
            log(f"slim {number}/{len(paths)}")
    G.check_unique_names(slim)
    index = CorpusIndex.build(slim, corpus)
    log(f"index built: {len(index.status)} instruments")
    gen, nz = proj / "Gen", proj / "NzLaw"
    if gen.exists():
        shutil.rmtree(gen)
    for directory in (gen / "Data", gen / "Check", nz):
        directory.mkdir(parents=True, exist_ok=True)
    rows = []
    check_modules = []
    for number, path in enumerate(paths):
        instrument = load(path)
        resolved = resolve_instrument(instrument, index)
        module = G.module_name(instrument["id"])
        data = gen / "Data" / f"{module}.lean"
        data.write_text(G._header([instrument]) + G.emit_data(instrument, G.PROV_CHUNK), encoding="utf-8")
        parts = []
        check_bytes = 0
        for lean_module, text in G.emit_check_modules(instrument, resolved, G.PROV_CHUNK, G.REF_CHUNK,
                                                      G.REF_CHUNKS_PER_MODULE):
            target = proj.joinpath(*lean_module.split(".")).with_suffix(".lean")
            target.parent.mkdir(parents=True, exist_ok=True)
            content = G._header([instrument]) + text
            target.write_text(content, encoding="utf-8")
            check_bytes += len(content.encode("utf-8"))
            if lean_module != G.check_module(instrument["id"]):
                parts.append(lean_module.rsplit(".", 1)[1])
        check_modules.append(G.check_module(instrument["id"]))
        exts = lean_ext_refs(resolved)
        rows.append({
            "id": instrument["id"],
            "kind": instrument["kind"],
            "title": instrument["title"],
            "module": module,
            "rows": len(host_targets(instrument)),
            "int_refs": len(resolved["int_refs"]),
            "ext_refs": len(exts),
            "imports": sorted({ref["instr_target"] for ref in exts} - {instrument["id"]}),
            "data_bytes": data.stat().st_size,
            "check_bytes": check_bytes,
            "check_parts": parts,
        })
        if number % 500 == 0:
            log(f"generated {number}/{len(paths)}")
    imports = "\n".join(f"import {module}" for module in sorted(check_modules))
    (nz / "Checked.lean").write_text(G._header(slim) + (imports + "\n" if imports else ""), encoding="utf-8")
    return rows


def compare_gen(mine: Path, theirs: Path) -> int:
    """Byte comparison of two Gen directories; prints and returns the count of differences."""

    a = {path.relative_to(mine).as_posix(): path.read_bytes() for path in mine.rglob("*.lean")}
    b = {path.relative_to(theirs).as_posix(): path.read_bytes() for path in theirs.rglob("*.lean")}
    bad = sorted(name for name in a.keys() | b.keys() if a.get(name) != b.get(name))
    print(f"Gen files: {len(a)} here, {len(b)} there, {len(bad)} differ or missing", flush=True)
    for name in bad[:20]:
        print("   ", name)
    return len(bad)


def jobs_for(rows: list[dict], phase: str) -> list[tuple[str, dict, str | None, str]]:
    """(kind, census row, part or None, module path below proj) in build order."""

    by_id = {row["id"]: row for row in rows}
    acts = [row for row in rows if row["kind"] == "act"]
    others = [row for row in rows if row["kind"] != "act"]

    def data_jobs(group):
        return [("data", row, None, f"Gen/Data/{row['module']}") for row in sorted(group, key=lambda r: r["data_bytes"])]

    def check_jobs(group):
        jobs = []
        for row in sorted(group, key=lambda r: r["check_bytes"]):
            jobs += [("check-part", row, part, f"Gen/Check/{row['module']}/{part}") for part in row["check_parts"]]
            jobs.append(("check", row, None, f"Gen/Check/{row['module']}"))
        return jobs

    act_data_ids = {row["id"] for row in acts} | {ident for row in acts for ident in row["imports"]}
    act_data = [by_id[ident] for ident in act_data_ids]
    rest_data = [row for row in rows if row["id"] not in act_data_ids]
    first = data_jobs(act_data) + check_jobs(acts)
    second = data_jobs(rest_data) + check_jobs(others)
    if phase == "acts":
        return first
    if phase == "secondary":
        return second
    return first + second


def build(rows: list[dict], work: Path, args) -> None:
    proj = work / "proj"
    lean = Lean(proj, args.limit_mb, args.timeout)
    out = proj / ".lake" / "build" / "lib" / "lean"
    logs = work / "logs"
    logs.mkdir(exist_ok=True)
    log_path = work / "build.jsonl"
    done = {}
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            done[row["path"]] = row
    for path in args.rerun:
        if done.pop(path, None) is None:
            raise SystemExit(f"--rerun {path}: not recorded in {log_path}")
    failed = {row["path"] for row in done.values() if row["rc"] != 0 or row.get("skipped")}
    started = time.time()
    jobs = jobs_for(rows, args.phase)
    for number, (kind, row, part, relative) in enumerate(jobs):
        if relative in done:
            continue
        if args.max_hours and time.time() - started > args.max_hours * 3600:
            print(f"stopped: --max-hours {args.max_hours} reached before job {number} of {len(jobs)} ({relative})",
                  flush=True)
            (work / "stopped.json").write_text(json.dumps({"next_job": number, "of": len(jobs), "path": relative,
                                                           "phase": args.phase}) + "\n", encoding="utf-8")
            return
        own_data = f"Gen/Data/{row['module']}"
        needed = [] if kind == "data" else [own_data] + [f"Gen/Data/{G.module_name(i)}" for i in row["imports"]]
        if kind == "check":
            needed += [f"Gen/Check/{row['module']}/{p}" for p in row["check_parts"]]
        broken = [path for path in needed if path in failed or path not in done]
        result = {"path": relative, "kind": kind, "module": row["module"], "part": part, "id": row["id"],
                  "instrument_kind": row["kind"], "title": row["title"], "int_refs": row["int_refs"],
                  "ext_refs": row["ext_refs"]}
        if broken:
            result.update(rc=None, skipped=f"import failed: {broken[0]}", wall_s=0, peak_rss_mb=0)
            failed.add(relative)
        else:
            label = relative.replace("/", "_")
            result.update(lean.run(proj / f"{relative}.lean", out / f"{relative}.olean", logs / f"{label}.txt"))
            if result["rc"] != 0:
                failed.add(relative)
            else:
                (logs / f"{label}.txt").unlink(missing_ok=True)
        done[relative] = result
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(result, ensure_ascii=False) + "\n")
        if number % 200 == 0 or result.get("rc") not in (0,) or result.get("peak_rss_mb", 0) > 2000:
            print(f"[{number}/{len(jobs)}] {kind:10} {row['title'][:40]:40} {part or '':6} rc={result.get('rc')} "
                  f"{result.get('killed') or result.get('skipped') or ''} wall={result.get('wall_s')}s "
                  f"rss={result.get('peak_rss_mb')}MB", flush=True)
    (work / "stopped.json").write_text(json.dumps({"next_job": None, "of": len(jobs), "phase": args.phase,
                                                   "complete": True}) + "\n", encoding="utf-8")


def summarize(rows: list[dict], work: Path) -> dict:
    recorded = [json.loads(line) for line in (work / "build.jsonl").read_text(encoding="utf-8").splitlines()]
    # A module built again (--rerun) is counted once, by its latest result.
    by_path = {row["path"]: row for row in recorded}
    results = list(by_path.values())
    outcome = {}
    for row in results:
        key = (row["kind"], row["instrument_kind"], "rc 0" if row.get("rc") == 0 else
               (row.get("skipped") and "skipped") or row.get("killed") or f"rc {row.get('rc')}")
        outcome[" | ".join(key)] = outcome.get(" | ".join(key), 0) + 1
    failures = [{key: row.get(key) for key in ("path", "title", "rc", "killed", "skipped", "errors", "peak_rss_mb")}
                for row in results if row.get("rc") != 0]
    claims = {"int": 0, "ext": 0, "instruments": 0}
    checked_by_kind = {}
    for row in rows:
        paths = [f"Gen/Check/{row['module']}/{p}" for p in row["check_parts"]] + [f"Gen/Check/{row['module']}"]
        if all(by_path.get(p, {}).get("rc") == 0 for p in paths):
            claims["int"] += row["int_refs"]
            claims["ext"] += row["ext_refs"]
            claims["instruments"] += 1
            checked_by_kind[row["kind"]] = checked_by_kind.get(row["kind"], 0) + 1
    phases, first_job = {}, 0
    for phase in ("acts", "secondary"):
        paths = [relative for _, _, _, relative in jobs_for(rows, phase)]
        phases[phase] = {
            "jobs": [first_job, first_job + len(paths) - 1] if paths else [],
            "data_modules": sum(1 for p in paths if p.startswith("Gen/Data/")),
            "data_modules_of_other_kinds": sum(1 for _, row, _, p in jobs_for(rows, phase)
                                               if p.startswith("Gen/Data/") and
                                               (row["kind"] == "act") != (phase == "acts")),
            "check_modules": sum(1 for p in paths if p.startswith("Gen/Check/")),
            "rc_0": sum(1 for p in paths if by_path.get(p, {}).get("rc") == 0),
            "wall_s": round(sum(by_path.get(p, {}).get("wall_s") or 0 for p in paths), 1),
        }
        first_job += len(paths)
    top = sorted(results, key=lambda r: -(r.get("peak_rss_mb") or 0))[:10]
    forbidden = []
    for path in (work / "proj" / "Gen").rglob("*.lean"):
        text = path.read_text(encoding="utf-8")
        # Ignore the words in comments (the header's disclaimer).
        code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("--"))
        if FORBIDDEN.search(code):
            forbidden.append(path.relative_to(work / "proj").as_posix())
    stopped = json.loads((work / "stopped.json").read_text(encoding="utf-8")) if (work / "stopped.json").exists() else None
    summary = {
        "notice": "Structural checks only, not legal advice.",
        "instruments": len(rows),
        "instruments_by_kind": {kind: sum(1 for r in rows if r["kind"] == kind) for kind in sorted({r["kind"] for r in rows})},
        "modules_generated": sum(2 + len(r["check_parts"]) for r in rows),
        "modules_recorded": len(results),
        "results_superseded_by_a_rerun": len(recorded) - len(results),
        "phases": phases,
        "outcomes": dict(sorted(outcome.items())),
        "failures": failures[:200],
        "failure_count": len(failures),
        "instruments_fully_checked": claims["instruments"],
        "instruments_fully_checked_by_kind": checked_by_kind,
        "claims_in_fully_checked_instruments": {"IntRef": claims["int"], "ExtRef": claims["ext"]},
        "claims_generated": {"IntRef": sum(r["int_refs"] for r in rows), "ExtRef": sum(r["ext_refs"] for r in rows)},
        "top_peak_rss_mb": [{key: r.get(key) for key in ("path", "title", "peak_rss_mb", "wall_s")} for r in top],
        "total_wall_s": round(sum(r.get("wall_s") or 0 for r in results), 1),
        "forbidden_words_files": forbidden,
        "stopped": stopped,
    }
    (work / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("norm", type=Path)
    ap.add_argument("work", type=Path)
    ap.add_argument("--corpus-index", type=Path)
    ap.add_argument("--limit-mb", type=int, default=6144)
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--phase", choices=("acts", "secondary", "all"), default="all")
    ap.add_argument("--generate-only", action="store_true")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--check-against", type=Path, help="a Gen directory made by nzlaw.generate.generate")
    ap.add_argument("--max-hours", type=float, default=0)
    ap.add_argument("--rerun", action="append", default=[], metavar="MODULE_PATH",
                    help="build this recorded module again (path below proj, e.g. Gen/Check/Lms1); repeatable")
    args = ap.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    proj = work / "proj"
    census = work / "census.jsonl"
    if args.summary_only:
        rows = [json.loads(line) for line in census.read_text(encoding="utf-8").splitlines()]
        print(json.dumps(summarize(rows, work), indent=1)[:4000])
        return
    if not census.exists():
        (proj / "NzLaw").mkdir(parents=True, exist_ok=True)
        for name in SKELETON:
            if (ROOT / name).exists():
                shutil.copy2(ROOT / name, proj / name)
        corpus = CorpusIds.load(args.corpus_index) if args.corpus_index else None
        rows = generate(args.norm.resolve(), proj, corpus, log=lambda line: print(line, flush=True))
        census.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
        print(f"census: {len(rows)} instruments, {sum(r['int_refs'] for r in rows)} IntRef and "
              f"{sum(r['ext_refs'] for r in rows)} ExtRef claims", flush=True)
    else:
        rows = [json.loads(line) for line in census.read_text(encoding="utf-8").splitlines()]
        print(f"census reused: {len(rows)} instruments", flush=True)
    if args.check_against:
        raise SystemExit(1 if compare_gen(proj / "Gen", args.check_against) else 0)
    if args.generate_only:
        return
    build(rows, work, args)
    summary = summarize(rows, work)
    print(json.dumps({key: summary[key] for key in ("outcomes", "failure_count", "instruments_fully_checked",
                                                    "claims_in_fully_checked_instruments", "total_wall_s",
                                                    "stopped")}, indent=1), flush=True)


if __name__ == "__main__":
    main()
