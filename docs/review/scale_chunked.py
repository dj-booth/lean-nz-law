"""Scale probe: the current encoding, with every big list chunked (review evidence).

Every big list is emitted in chunks of C items (def x_k : List T := [...];
x := x_0 ++ x_1 ++ ...), as the Canadian generator does, plus
`set_option maxRecDepth 8192` and `set_option maxHeartbeats 0`. The
claims are the repository resolver's claims. Output goes to build/scale/
(gitignored).

Usage (repo root):
  python3 docs/review/scale_chunked.py N R [--ext E] [--chunk C] [--kernel] [--no-theorems] [--timeout S]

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

from nzlaw.faults import corpus_indexes, lean_faults, resolve_instrument  # noqa: E402
from nzlaw.generate import INSTR_LEAN, PROV_LEAN, TARGET_LEAN, _pairs, lean_string  # noqa: E402
from scale_lean import run_lean, synthetic_instrument  # noqa: E402


def chunked(name: str, typ: str, items: list[str], size: int) -> tuple[list[str], str]:
    if not items:
        return [], "[]"
    lines, names = [], []
    for k in range(0, len(items), size):
        nm = f"{name}_{k // size}"
        lines.append(f"def {nm} : List {typ} := [\n  " + ",\n  ".join(items[k:k + size]) + "\n]")
        names.append(nm)
    return lines, " ++ ".join(names)


def main() -> None:
    n = int(sys.argv[1])
    r = int(sys.argv[2])
    ext = int(sys.argv[sys.argv.index("--ext") + 1]) if "--ext" in sys.argv else 0
    size = int(sys.argv[sys.argv.index("--chunk") + 1]) if "--chunk" in sys.argv else 250
    timeout = int(sys.argv[sys.argv.index("--timeout") + 1]) if "--timeout" in sys.argv else 600
    tactic = "decide +kernel" if "--kernel" in sys.argv else "decide"
    instrument = synthetic_instrument(n, r, False)
    # external refs from the instrument to itself, to exercise corpusProvIndex lookups
    for k in range(ext):
        target = f"P{(k * 7919) % n}" if k % 50 else f"MISSING-EXT{k}"
        instrument["refs"].append({"kind": "extref", "href": target, "document": "SCALE", "text": "s", "site": "body:2", "site_id": "P1", "host": True, "block": "operative"})
    instr_rows, prov_rows = corpus_indexes([instrument])
    resolved = resolve_instrument(instrument, instr_rows, prov_rows)
    faults = lean_faults(resolved)
    provs = [
        f"Prov.mk {lean_string(p['ctx'])} [{', '.join(lean_string(x) for x in p['path'])}] {lean_string(p['label'])} {lean_string(p['id'])} {PROV_LEAN[p['status']]} {lean_string(p['lang'])}"
        for p in instrument["provisions"]
    ]
    ints = [f"IntRef.mk {lean_string(x['site'])} {lean_string(x['target'])} {x['position']} {TARGET_LEAN[x['status']]}" for x in resolved["int_refs"]]
    exts = [
        f"ExtRef.mk {lean_string(x['site'])} {lean_string(x['instr_target'])} {x['instr_pos']} {lean_string(x['prov_target'])} {x['prov_pos']} {TARGET_LEAN[x['instr_status']]} {TARGET_LEAN[x['prov_status']]}"
        for x in resolved["ext_refs"]
    ]
    rows = [f"ProvRow.mk {lean_string(x['instr_id'])} {lean_string(x['key'])} {PROV_LEAN[x['status']]}" for x in prov_rows]
    irows = [f"InstrRow.mk {lean_string(x['id'])} {INSTR_LEAN[x['status']]}" for x in instr_rows]
    out = ["import NzLaw.Basic", "set_option maxRecDepth 8192", "set_option maxHeartbeats 0", "open NzLaw", ""]
    l1, provs_expr = chunked("scaleProvs", "Prov", provs, size)
    l2, ints_expr = chunked("scaleInts", "IntRef", ints, size)
    l3, exts_expr = chunked("scaleExts", "ExtRef", exts, size)
    l4, rows_expr = chunked("scaleRows", "ProvRow", rows, size)
    out += l1 + l2 + l3 + l4
    out.append(f"def scaleInstrRows : List InstrRow := [{', '.join(irows)}]")
    out.append(f"def scaleProvRows : List ProvRow := {rows_expr}")
    out.append(
        "def scale : Instr := { id := \"SCALE\", title := \"Scale Act\", kind := \"act\", status := InstrStatus.inForce, "
        f"provs := {provs_expr}, defs := [], intRefs := {ints_expr}, extRefs := {exts_expr} }}"
    )
    out.append(f"theorem scale_int_status : intStatusAgrees scale = true := by {tactic}")
    out.append(f"theorem scale_int_dangling : intDangling scale = {_pairs(faults['int_dangling'])} := by {tactic}")
    if ext:
        out.append(f"theorem scale_ext_status : extStatusAgrees scaleInstrRows scaleProvRows scale = true := by {tactic}")
        out.append(f"theorem scale_ext_dangling_prov : extDanglingProv scaleProvRows scale = {_pairs(faults['ext_dangling_prov'])} := by {tactic}")
    if "--no-theorems" in sys.argv:
        out = [line for line in out if not line.startswith("theorem ")]
    suffix = ("_k" if tactic != "decide" else "") + ("_nothm" if "--no-theorems" in sys.argv else "")
    path = ROOT / "build" / "scale" / f"Chunked_{n}_{r}_{ext}_{size}{suffix}.lean"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"file {path.relative_to(ROOT)}: {path.stat().st_size} bytes, provisions={n}, intrefs={r}, extrefs={ext}, chunk={size}, tactic={tactic}")
    run_lean(path, timeout)


if __name__ == "__main__":
    main()
