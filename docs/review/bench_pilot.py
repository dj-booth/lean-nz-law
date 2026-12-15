"""Measure the generated Lean modules on real Acts, one process at a time.

Review evidence for AUDIT-2 item 2 (Lean scaling). The numbers in
`docs/PILOT-claude.md` and `results/pilot/lean-build.json` come from this
script.

Usage (repo root):
  python3 docs/review/bench_pilot.py XML_DIR WORK_DIR [--limit-mb 6144]
                                     [--timeout 1800] [--prov-chunk N]
                                     [--ref-chunk N] [--chunks-per-module N]
                                     [--no-search-cost]

1. Ingests the PCO XML in XML_DIR (files only; no network) into
   WORK_DIR/norm, copies the Lake project skeleton into WORK_DIR/proj and
   generates Gen/Data, Gen/Check and NzLaw/Checked.lean there.
2. Census: per instrument, target rows, references, and how many
   references miss their hint (only those run the kernel's full search),
   plus a check that every present target's hint lands on its row.
3. Compiles every data module, then every check module, smallest first,
   with the real `lean` binary (not lake or the elan proxy), one at a time.
   A split check module (AUDIT-4 item 3) is built part by part, then the
   module that imports the parts; each is its own process and its own row.
   Peak RSS is the process's ru_maxrss (os.wait4). A run is killed when its
   resident set passes --limit-mb (polled every 0.2 s) or the timeout.
4. Search cost: one-lookup Lean files, hint hit against full search, on the
   largest instrument and on every instrument with a hint miss.

Writes WORK_DIR/census.json, WORK_DIR/build.jsonl and
WORK_DIR/search-cost.json. Never runs two Lean processes at once. Standard
library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw import generate as G  # noqa: E402
from nzlaw.faults import host_targets, lean_ext_refs  # noqa: E402

SKELETON = ("lakefile.toml", "lean-toolchain", "lake-manifest.json", "NzLaw.lean", "NzLaw/Basic.lean")


def setup(xml: Path, work: Path, prov_chunk: int, ref_chunk: int, per_module: int) -> list[dict]:
    norm, proj = work / "norm", work / "proj"
    if norm.exists():
        shutil.rmtree(norm)
    subprocess.run([sys.executable, "tools/ingest.py", str(xml), "-o", str(norm), "--classification", "pco"],
                   cwd=ROOT, check=True, capture_output=True)
    (proj / "NzLaw").mkdir(parents=True, exist_ok=True)
    for name in SKELETON:
        if (ROOT / name).exists():
            shutil.copy2(ROOT / name, proj / name)
    documents = G.load_instruments(norm)
    G.generate(documents, proj, prov_chunk, ref_chunk, per_module=per_module)
    return census(documents, proj, prov_chunk, ref_chunk)


def census(documents: list[dict], proj: Path, prov_chunk: int, ref_chunk: int) -> list[dict]:
    by_id = {d["id"]: d for d in documents}
    rows_of = {d["id"]: host_targets(d) for d in documents}

    def at_hint(rows: list[dict], position: int):
        chunk, offset = G.hint(position, prov_chunk)
        parts = G.chunks(rows, prov_chunk)
        return parts[chunk][offset] if chunk < len(parts) and offset < len(parts[chunk]) else None

    out = []
    for instrument, resolved in G.prepare(documents):
        rows = rows_of[instrument["id"]]
        int_refs, exts = resolved["int_refs"], lean_ext_refs(resolved)
        misses, wrong, scanned = [], 0, 0
        for ref in int_refs:
            row = at_hint(rows, ref["position"])
            if ref["target"] and not (row and row["id"] == ref["target"]):
                misses.append(["int", ref["site"], ref["target"], instrument["id"], len(rows)])
                scanned += len(rows)
                wrong += ref["status"] != "absent"
        for ref in exts:
            target_rows = rows_of[ref["instr_target"]]
            row = at_hint(target_rows, ref["position"])
            if ref["href"] and not (row and row["id"] == ref["href"]):
                misses.append(["ext", ref["site"], ref["href"], ref["instr_target"], len(target_rows)])
                scanned += len(target_rows)
                wrong += ref["prov_status"] != "absent"
        module = G.module_name(instrument["id"])
        parts = sorted((proj / "Gen" / "Check" / module).glob("Part*.lean"), key=lambda path: int(path.stem[4:]))
        out.append({
            "id": instrument["id"],
            "title": instrument["title"],
            "module": module,
            "rows": len(rows),
            "prov_chunks": len(G.chunks(rows, prov_chunk)),
            "int_refs": len(int_refs),
            "ext_refs": len(exts),
            "ref_chunks": len(G.chunks(int_refs, ref_chunk)) + len(G.chunks(exts, ref_chunk)),
            "imports": sorted({r["instr_target"] for r in exts} - {instrument["id"]}),
            "hint_misses": misses,
            "present_targets_missing_their_hint": wrong,
            "rows_scanned_by_misses": scanned,
            "data_bytes": (proj / "Gen" / "Data" / f"{module}.lean").stat().st_size,
            "check_bytes": (proj / "Gen" / "Check" / f"{module}.lean").stat().st_size
            + sum(path.stat().st_size for path in parts),
            "check_parts": [path.stem for path in parts],
        })
        assert by_id[instrument["id"]] is instrument
    return out


class Lean:
    def __init__(self, proj: Path, limit_mb: int, timeout: int):
        self.proj, self.limit_mb, self.timeout = proj, limit_mb, timeout
        self.env = dict(os.environ)
        self.env["LEAN_PATH"] = subprocess.run(["lake", "env", "printenv", "LEAN_PATH"], cwd=proj, check=True,
                                               capture_output=True, text=True).stdout.strip()
        prefix = subprocess.run(["lean", "--print-prefix"], cwd=proj, check=True, capture_output=True,
                                text=True).stdout.strip()
        self.lean = str(Path(prefix) / "bin" / "lean")
        subprocess.run(["lake", "build", "NzLaw.Basic"], cwd=proj, check=True, capture_output=True)

    def run(self, src: Path, olean: Path | None, log: Path) -> dict:
        cmd = [self.lean, f"--root={self.proj}", "--profile"]
        if olean is not None:
            olean.parent.mkdir(parents=True, exist_ok=True)
            cmd += ["-o", str(olean), "-i", str(olean.with_suffix(".ilean"))]
        cmd.append(str(src))
        peak_polled, killed = 0, None
        start = time.time()
        with open(log, "w", encoding="utf-8") as handle:
            proc = subprocess.Popen(cmd, cwd=self.proj, env=self.env, stdout=handle, stderr=subprocess.STDOUT)
            done = threading.Event()

            def guard() -> None:
                nonlocal peak_polled, killed
                while not done.is_set():
                    out = subprocess.run(["ps", "-o", "rss=", "-p", str(proc.pid)], capture_output=True,
                                         text=True).stdout.strip()
                    kb = int(out) if out.isdigit() else 0
                    peak_polled = max(peak_polled, kb)
                    if kb > self.limit_mb * 1024 or time.time() - start > self.timeout:
                        killed = "memory-guard" if kb > self.limit_mb * 1024 else "timeout"
                        proc.send_signal(signal.SIGKILL)
                        return
                    time.sleep(0.2)

            thread = threading.Thread(target=guard, daemon=True)
            thread.start()
            _, status, usage = os.wait4(proc.pid, 0)
            done.set()
            thread.join()
        text = log.read_text(encoding="utf-8", errors="replace")
        scale = 1 if sys.platform == "darwin" else 1024  # ru_maxrss: bytes on macOS, KiB on Linux
        return {
            "rc": os.waitstatus_to_exitcode(status),
            "killed": killed,
            "wall_s": round(time.time() - start, 1),
            "peak_rss_mb": round(usage.ru_maxrss * scale / (1024 * 1024)),
            "peak_polled_mb": round(peak_polled / 1024),
            "cpu_s": round(usage.ru_utime + usage.ru_stime, 1),
            "profile_s": profile_totals(text),
            "errors": [line for line in text.splitlines() if "error" in line][:5],
        }


def profile_totals(text: str) -> dict:
    totals, inside = {}, False
    for line in text.splitlines():
        if line.startswith("cumulative profiling times"):
            inside = True
        elif inside:
            match = re.match(r"\s+(.+?) ([0-9.]+)(ms|s)$", line)
            if match:
                totals[match.group(1)] = round(float(match.group(2)) / (1000.0 if match.group(3) == "ms" else 1.0), 3)
    return totals


def search_cost(lean: Lean, rows: list[dict], work: Path, prov_chunk: int, documents: dict) -> list[dict]:
    """One lookup per file: a hint hit on the last row, and a full search."""

    out_dir = work / "search-cost"
    out_dir.mkdir(exist_ok=True)
    largest = max(rows, key=lambda c: c["rows"])
    picks = [largest] + [c for c in rows if c["hint_misses"] and c is not largest]
    cases = []
    for c in picks:
        name = G.def_name(c["module"])
        targets = host_targets(documents[c["id"]])
        last = targets[-1]
        chunk, offset = G.hint(len(targets) - 1, prov_chunk)
        status = {"live": "live", "repealed": "repealed", "expired": "expired",
                  "not-in-force": "notInForce"}[last["status"]]
        cases.append((c, "hint hit, last row", chunk, offset, last["id"], status))
        end_chunk, end_offset = G.hint(len(targets), prov_chunk)
        # A PCO-shaped absent id that shares its prefix with the rows, so each
        # comparison costs what a real miss costs (an id that differs in its
        # first character is about twice as cheap to rule out).
        ids = {t["id"] for t in targets}
        probe = next(f"{last['id']}{n}" for n in range(10) if f"{last['id']}{n}" not in ids)
        cases.append((c, f"full search, {len(targets)} rows", end_chunk, end_offset, probe, "absent"))
        for kind, site, target, holder, _ in c["hint_misses"]:
            if holder == c["id"]:
                cases.append((c, f"actual miss at {site}", end_chunk, end_offset, target, "absent"))
    results = []
    for number, (c, note, chunk, offset, target, status) in enumerate(cases):
        src = out_dir / f"Case{number}.lean"
        src.write_text(
            f"import Gen.Data.{c['module']}\nopen NzLaw\nset_option maxRecDepth 1000000\n"
            f"theorem t : resolveProv {G.def_name(c['module'])}.provs {chunk} {offset} {G.lean_string(target)}"
            f" = TargetStatus.{status} := by\n  decide +kernel\n",
            encoding="utf-8",
        )
        kernel = []
        for _ in range(3):
            result = lean.run(src, None, out_dir / f"Case{number}.txt")
            if result["rc"] != 0:
                kernel = []
                break
            kernel.append(result["profile_s"].get("type checking", 0.0))
        results.append({"title": c["title"], "case": note, "target": target,
                        "kernel_ms_median": round(statistics.median(kernel) * 1000, 1) if kernel else None})
        print(f"search  {c['title'][:34]:34} {note:34} kernel {results[-1]['kernel_ms_median']} ms", flush=True)
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("xml", type=Path)
    ap.add_argument("work", type=Path)
    ap.add_argument("--limit-mb", type=int, default=6144)
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--prov-chunk", type=int, default=G.PROV_CHUNK)
    ap.add_argument("--ref-chunk", type=int, default=G.REF_CHUNK)
    ap.add_argument("--chunks-per-module", type=int, default=G.REF_CHUNKS_PER_MODULE,
                    help="reference chunks per check module before it is split into parts")
    ap.add_argument("--no-search-cost", action="store_true")
    ap.add_argument("--search-cost-only", action="store_true",
                    help="reuse WORK_DIR from an earlier run; only measure the lookups")
    args = ap.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    if args.search_cost_only:
        rows = json.loads((work / "census.json").read_text(encoding="utf-8"))
        lean = Lean(work / "proj", args.limit_mb, args.timeout)
        documents = {d["id"]: d for d in G.load_instruments(work / "norm")}
        cost = search_cost(lean, rows, work, args.prov_chunk, documents)
        (work / "search-cost.json").write_text(json.dumps(cost, indent=1, ensure_ascii=False), encoding="utf-8")
        return
    rows = setup(args.xml.resolve(), work, args.prov_chunk, args.ref_chunk, args.chunks_per_module)
    (work / "census.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    misses = sum(len(c["hint_misses"]) for c in rows)
    wrong = sum(c["present_targets_missing_their_hint"] for c in rows)
    print(f"census: {len(rows)} instruments, {sum(c['rows'] for c in rows)} target rows, "
          f"{sum(c['int_refs'] for c in rows)} internal and {sum(c['ext_refs'] for c in rows)} external kernel "
          f"claims, {misses} hint misses (full searches), {wrong} present targets missing their hint", flush=True)

    proj = work / "proj"
    lean = Lean(proj, args.limit_mb, args.timeout)
    build = proj / ".lake" / "build" / "lib" / "lean"
    logs = work / "logs"
    logs.mkdir(exist_ok=True)
    log_path = work / "build.jsonl"
    log_path.write_text("", encoding="utf-8")
    # (kind, census row, part name or None, module path below proj without ".lean")
    jobs = [("data", c, None, f"Gen/Data/{c['module']}") for c in sorted(rows, key=lambda c: c["data_bytes"])]
    for c in sorted(rows, key=lambda c: c["check_bytes"]):
        jobs += [("check-part", c, part, f"Gen/Check/{c['module']}/{part}") for part in c["check_parts"]]
        jobs.append(("check", c, None, f"Gen/Check/{c['module']}"))
    for kind, c, part, relative in jobs:
        label = f"{c['module']}.{part}" if part else c["module"]
        result = lean.run(proj / f"{relative}.lean", build / f"{relative}.olean", logs / f"{kind}-{label}.txt")
        result.update({"kind": kind, "module": c["module"], "part": part, "title": c["title"], "rows": c["rows"],
                       "int_refs": c["int_refs"], "ext_refs": c["ext_refs"]})
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(result, ensure_ascii=False) + "\n")
        print(f"{kind:10} {c['title'][:34]:34} {part or '':6} rc={result['rc']} {result['killed'] or ''} "
              f"wall={result['wall_s']}s rss={result['peak_rss_mb']}MB "
              f"kernel={result['profile_s'].get('type checking')}s", flush=True)
    if not args.no_search_cost:
        documents = {d["id"]: d for d in G.load_instruments(work / "norm")}
        cost = search_cost(lean, rows, work, args.prov_chunk, documents)
        (work / "search-cost.json").write_text(json.dumps(cost, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
