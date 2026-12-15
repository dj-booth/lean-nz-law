"""Kernel-check the te reo parity claims, one Lean process at a time (AUDIT-5 item 7).

usage (repo root):
  python3 docs/review/tereo_lean.py RUNS_JSON CORPUS PARITY_JSON WORK_DIR OUT_JSON
                                    [--limit-mb 6144] [--timeout 1800]

1. Runs tools/tereo_parity.py's check with its Lean output in WORK_DIR/proj,
   so the modules are the tool's, file for file, and requires its result to
   equal PARITY_JSON (the committed results/corpus/tereo-parity.json), whose
   sha256 of every module the files must match.
2. Copies the Lake skeleton (bench_pilot's, plus NzLaw/TeReo.lean) into
   WORK_DIR/proj and builds NzLaw.TeReo with lake. Then compiles each
   Gen/TeReo module with the real `lean` binary and bench_pilot's runner: one
   process at a time, smallest first, killed past --limit-mb of resident
   memory or --timeout seconds.
3. Scans every generated file for sorry, axiom and native_decide, and counts
   the theorems.
4. Negative controls: the smallest module with an English label is compiled
   twice more, its first English label changed (label and number both; the
   number alone, so it no longer comes from its label). Both must fail with
   `decide` refuting the claim.

Writes OUT_JSON: per module rc, wall time, peak RSS, kernel time and
theorems, with totals and the controls. Standard library only. Structural checks only, never
legal advice.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tereo_parity  # noqa: E402
from bench_pilot import SKELETON, Lean  # noqa: E402

FORBIDDEN = re.compile(r"\b(sorry|axiom|native_decide)\b")
THEOREM = re.compile(r"^theorem \S+ : labelsMatch \S+ \S+ = true := by$", re.M)
FIRST_EN = re.compile(r'(def pair\d+_en_main0 : List Label :=\n  \[)⟨(\d+), ("[^"]*"), "([^"]*)", (true|false), "([^"]*)"⟩')


def negative_controls(lean: Lean, sources: list[Path], logs: Path) -> list[dict]:
    """Change the first English label of the smallest module two ways; both must fail."""

    path = next(p for p in sources if FIRST_EN.search(p.read_text(encoding="utf-8")))
    text = path.read_text(encoding="utf-8")
    cases = {
        "English number changed (label and number)": r'\1⟨\2, \3, "\4x", \5, "\6x"⟩',
        "English number not taken from its label": r'\1⟨\2, \3, "\4", \5, "\6x"⟩',
    }
    rows = []
    for case, replacement in cases.items():
        changed = FIRST_EN.sub(replacement, text, count=1).replace(f"Gen.TeReo.{path.stem}", "Gen.TeReo.Control")
        control = path.with_name("Control.lean")
        control.write_text(changed, encoding="utf-8")
        result = lean.run(control, None, logs / f"control-{len(rows)}.txt")
        control.unlink()
        rows.append({"module": f"Gen.TeReo.{path.stem}", "case": case, "rc": result["rc"],
                     "rejected": result["rc"] != 0 and any("decide" in e for e in result["errors"])})
        print(f"control {case}: rc={result['rc']}", flush=True)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    for name in ("runs", "corpus", "parity", "work", "out"):
        ap.add_argument(name, type=Path)
    ap.add_argument("--limit-mb", type=int, default=6144)
    ap.add_argument("--timeout", type=int, default=1800)
    args = ap.parse_args()
    work = args.work.resolve()
    proj = work / "proj"
    if proj.exists():
        shutil.rmtree(proj)
    (proj / "NzLaw").mkdir(parents=True)
    for name in SKELETON + ("NzLaw/TeReo.lean",):
        shutil.copy2(ROOT / name, proj / name)
    runs = json.loads(args.runs.read_text(encoding="utf-8"))
    result = tereo_parity.check(runs, args.corpus, proj)
    committed = json.loads(args.parity.read_text(encoding="utf-8"))
    if json.loads(json.dumps(result, ensure_ascii=False)) != committed:
        raise SystemExit("tools/tereo_parity.py no longer gives the committed parity JSON")
    sources = sorted((proj / "Gen" / "TeReo").glob("*.lean"), key=lambda p: p.stat().st_size)
    expected = {m["module"]: m for m in committed["lean_modules"]}
    if {f"Gen.TeReo.{p.stem}" for p in sources} != set(expected):
        raise SystemExit("the generated modules are not the ones the parity JSON lists")
    lean = Lean(proj, args.limit_mb, args.timeout)
    subprocess.run(["lake", "build", "NzLaw.TeReo"], cwd=proj, check=True, capture_output=True)
    version = subprocess.run([lean.lean, "--version"], capture_output=True, text=True).stdout.strip()
    logs = work / "logs"
    logs.mkdir(exist_ok=True)
    rows, forbidden = [], []
    for path in sources:
        text = path.read_text(encoding="utf-8")
        module = f"Gen.TeReo.{path.stem}"
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if sha != expected[module]["sha256"]:
            raise SystemExit(f"{module}: sha256 differs from the parity JSON")
        forbidden += [f"{module}: {m}" for m in FORBIDDEN.findall(text)]
        theorems = len(THEOREM.findall(text))
        result = lean.run(path, None, logs / f"{path.stem}.txt")
        rows.append({"module": module, "work_id": expected[module]["work_id"], "bytes": len(text.encode("utf-8")),
                     "theorems": theorems, "rc": result["rc"], "killed": result["killed"],
                     "wall_s": result["wall_s"], "peak_rss_mb": result["peak_rss_mb"],
                     "kernel_s": result["profile_s"].get("type checking"), "errors": result["errors"]})
        print(f"{module:52} theorems={theorems:3} rc={result['rc']} wall={result['wall_s']}s "
              f"rss={result['peak_rss_mb']}MB kernel={rows[-1]['kernel_s']}s", flush=True)
    ok = [r for r in rows if r["rc"] == 0 and not r["killed"]]
    controls = negative_controls(lean, sources, logs)
    summary = {
        "notice": "Structural checks only, never legal advice. Labels only, never text.",
        "lean": version,
        "limit_mb": args.limit_mb,
        "timeout_s": args.timeout,
        "modules": len(rows),
        "modules_rc_0": len(ok),
        "theorems": sum(r["theorems"] for r in rows),
        "theorems_checked": sum(r["theorems"] for r in ok),
        "theorems_in_parity_json": committed["summary"]["lean_claims"]["total"],
        "forbidden_words": forbidden,
        "peak_rss_mb_max": max(r["peak_rss_mb"] for r in rows),
        "wall_s_total": round(sum(r["wall_s"] for r in rows), 1),
        "kernel_s_total": round(sum(r["kernel_s"] or 0 for r in rows), 3),
        "negative_controls": controls,
        "per_module": rows,
    }
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(ok)}/{len(rows)} modules rc 0, {summary['theorems_checked']} theorems checked, "
          f"peak {summary['peak_rss_mb_max']} MB, {summary['wall_s_total']} s, forbidden {forbidden}, "
          f"controls rejected {sum(c['rejected'] for c in controls)}/{len(controls)}")


if __name__ == "__main__":
    main()
