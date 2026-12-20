"""Scale probe for a proposed encoding: two-level positions (review evidence).

Provisions are stored as a list of chunks, and each reference carries
(chunk index, offset) instead of one flat position. A lookup then walks at
most (number of chunks + chunk size) cells instead of `position` cells.
The check is otherwise the same: one lookup and one id comparison. The
file ends with `#print axioms tl_status`. Output goes to build/scale/
(gitignored).

This was the proposal. The generator now uses two-level hints, with a full
search when the hint misses (`NzLaw/Basic.lean`); `scale_lean.py` probes the
generator itself, and `docs/PILOT-claude.md` has the real-data numbers.

Usage (repo root):
  python3 docs/review/scale_twolevel.py N R [--chunk C] [--kernel] [--timeout S]

--kernel uses `decide +kernel` (no axioms; not native evaluation).
Large runs take minutes and several GB of memory (see the review).
Standard library only; no network.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.faults import CorpusIndex, lean_faults, resolve_instrument  # noqa: E402
from nzlaw.generate import PROV_LEAN, TARGET_LEAN, _pairs, lean_string  # noqa: E402
from scale_lean import run_lean, synthetic_instrument  # noqa: E402

PRELUDE = r"""
import NzLaw.Basic
set_option maxRecDepth 8192
set_option maxHeartbeats 0
open NzLaw

structure IntRef2 where
  site : String
  target : String
  chunk : Nat
  offset : Nat
  status : TargetStatus
  deriving DecidableEq, Repr

def resolveProv2 (provs : List (List Prov)) (c o : Nat) (target : String) : TargetStatus :=
  match provs[c]? with
  | none => .absent
  | some ch =>
    match ch[o]? with
    | none => .absent
    | some p => if p.id == target then provStatusOf p.status else .absent

def intStatusAgrees2 (provs : List (List Prov)) (refs : List IntRef2) : Bool :=
  refs.all fun r => resolveProv2 provs r.chunk r.offset r.target == r.status

def intDangling2 (provs : List (List Prov)) (refs : List IntRef2) : List (String × String) :=
  refs.filterMap fun r =>
    if resolveProv2 provs r.chunk r.offset r.target == .absent then some (r.site, r.target) else none
"""


def main() -> None:
    n = int(sys.argv[1])
    r = int(sys.argv[2])
    size = int(sys.argv[sys.argv.index("--chunk") + 1]) if "--chunk" in sys.argv else 250
    timeout = int(sys.argv[sys.argv.index("--timeout") + 1]) if "--timeout" in sys.argv else 600
    tactic = "decide +kernel" if "--kernel" in sys.argv else "decide"
    instrument = synthetic_instrument(n, r, False)
    resolved = resolve_instrument(instrument, CorpusIndex.build([instrument]))
    faults = lean_faults(resolved)
    provs = instrument["provisions"]
    nchunks = (len(provs) + size - 1) // size
    lines = [PRELUDE]
    names = []
    for k in range(nchunks):
        part = provs[k * size:(k + 1) * size]
        body = ",\n  ".join(
            f"Prov.mk {lean_string(p['ctx'])} [{', '.join(lean_string(x) for x in p['path'])}] {lean_string(p['label'])} {lean_string(p['id'])} {PROV_LEAN[p['status']]} {lean_string(p['lang'])}"
            for p in part
        )
        lines.append(f"def tlProvs_{k} : List Prov := [\n  {body}\n]")
        names.append(f"tlProvs_{k}")
    lines.append(f"def tlProvs : List (List Prov) := [{', '.join(names)}]")
    refs = []
    for x in resolved["int_refs"]:
        pos = x["position"]
        chunk, offset = (pos // size, pos % size) if pos < len(provs) else (nchunks, 0)
        refs.append(f"IntRef2.mk {lean_string(x['site'])} {lean_string(x['target'])} {chunk} {offset} {TARGET_LEAN[x['status']]}")
    rnames = []
    for k in range(0, len(refs), size):
        lines.append(f"def tlRefs_{k // size} : List IntRef2 := [\n  " + ",\n  ".join(refs[k:k + size]) + "\n]")
        rnames.append(f"tlRefs_{k // size}")
    lines.append(f"def tlRefs : List IntRef2 := {' ++ '.join(rnames) if rnames else '[]'}")
    lines.append(f"theorem tl_status : intStatusAgrees2 tlProvs tlRefs = true := by {tactic}")
    lines.append(f"theorem tl_dangling : intDangling2 tlProvs tlRefs = {_pairs(faults['int_dangling'])} := by {tactic}")
    lines.append("#print axioms tl_status")
    path = ROOT / "build" / "scale" / f"TwoLevel_{n}_{r}_{size}{'_k' if tactic != 'decide' else ''}.lean"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"file {path.relative_to(ROOT)}: {path.stat().st_size} bytes, provisions={n}, intrefs={r}, chunk={size}, tactic={tactic}")
    run_lean(path, timeout)


if __name__ == "__main__":
    main()
