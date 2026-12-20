"""Scale probe for the current generator (review evidence).

Emits one self-contained Lean file with a synthetic instrument of N
provisions, R internal references and E external references (into the
instrument itself), using the repository's own generator: the data module
and the check module of `tools/nzlaw/generate.py`, with their imports
stripped and concatenated. It then checks the file with `lake env lean`
and prints wall time and peak child RSS. The file goes to build/scale/
(gitignored).

Usage (repo root):
  python3 docs/review/scale_lean.py N R [--ext E] [--chunk C] [--ref-chunk C]
                                        [--odd-strings] [--timeout S]

--chunk sets target rows per chunk and --ref-chunk references per kernel
check (the generator's defaults otherwise). Every 50th reference is
dangling. The generator always sets `maxRecDepth` and, in check modules,
`maxHeartbeats 0`, so the old `--canada-options` flag is accepted and has
no effect. Real-data measurements: `docs/PILOT-claude.md`.
Standard library only; no network.
"""

from __future__ import annotations

import random
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.faults import CorpusIndex, lean_faults, resolve_instrument  # noqa: E402
from nzlaw.generate import PROV_CHUNK, REF_CHUNK, emit_check, emit_data  # noqa: E402

ODD_TITLE = (
    'Odd "quotes" \\ back\tslash \u0085NEL  LS  NBSP Māori Māori '
    '\u007fDEL {brace} s!"x" ퟿ end'
)


def synthetic_instrument(n: int, r: int, odd: bool, ext: int = 0) -> dict:
    provisions = []
    sec = 0
    i = 0
    while i < n:
        sec += 1
        label = str(sec)
        provisions.append(_prov(f"P{i}", [label], label))
        i += 1
        for sub in range(1, 4):
            if i >= n:
                break
            provisions.append(_prov(f"P{i}", [label, str(sub)], str(sub)))
            i += 1
            for para in "ab":
                if i >= n:
                    break
                provisions.append(_prov(f"P{i}", [label, str(sub), para], para))
                i += 1
    rng = random.Random(1)
    refs = []
    for k in range(r):
        target = f"P{rng.randrange(n)}" if k % 50 else f"MISSING{k}"
        refs.append({"kind": "intref", "href": target, "document": None, "text": "s", "site": "body:1", "site_id": "P0", "host": True, "block": "operative"})
    # External references from the instrument into itself: they resolve
    # against its own rows, like a reference into another loaded instrument.
    for k in range(ext):
        target = f"P{(k * 7919) % n}" if k % 50 else f"MISSING-EXT{k}"
        refs.append({"kind": "extref", "href": target, "document": "SCALE", "text": "s", "site": "body:2", "site_id": "P1", "host": True, "block": "operative"})
    return {
        "id": "SCALE",
        "title": ODD_TITLE if odd else "Scale Act",
        "kind": "act",
        "status": "in-force",
        "classification": "synthetic",
        "defs": ["dā", 'q"uote'] if odd else [],
        "provisions": provisions,
        "refs": refs,
    }


def _prov(pid: str, path: list[str], label: str) -> dict:
    return {"id": pid, "ctx": "body", "path": path, "label": label, "status": "live", "lang": "en-NZ"}


def strip_imports(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.startswith("import ") and not line.startswith("open NzLaw"))


def run_lean(path: Path, timeout: int) -> None:
    start = time.time()
    try:
        proc = subprocess.run(["lake", "env", "lean", str(path)], cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        code, output = proc.returncode, (proc.stdout + proc.stderr).strip()
    except subprocess.TimeoutExpired:
        code, output = "TIMEOUT", ""
    elapsed = time.time() - start
    rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    rss_mb = rss / (1024 * 1024) if sys.platform == "darwin" else rss / 1024
    print(f"exit={code} wall={elapsed:.1f}s peak_child_rss={rss_mb:.0f}MB")
    lines = output.splitlines()
    for line in lines[:12]:
        print("  |", line[:300])
    if len(lines) > 12:
        print(f"  | ... ({len(lines) - 12} more lines)")


def _flag(name: str, default: int) -> int:
    return int(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def main() -> None:
    n = int(sys.argv[1])
    r = int(sys.argv[2])
    odd = "--odd-strings" in sys.argv
    ext = _flag("--ext", 0)
    prov_chunk = _flag("--chunk", PROV_CHUNK)
    ref_chunk = _flag("--ref-chunk", REF_CHUNK)
    timeout = _flag("--timeout", 600)
    instrument = synthetic_instrument(n, r, odd, ext)
    resolved = resolve_instrument(instrument, CorpusIndex.build([instrument]))
    faults = lean_faults(resolved)
    body = [
        "import NzLaw.Basic",
        "open NzLaw",
        strip_imports(emit_data(instrument, prov_chunk)),
        strip_imports(emit_check(instrument, resolved, prov_chunk, ref_chunk)),
        "#print axioms scale_int_dangling",
    ]
    out = ROOT / "build" / "scale"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"Scale_{n}_{r}_{ext}_{prov_chunk}_{ref_chunk}{'_odd' if odd else ''}.lean"
    path.write_text("\n".join(body) + "\n", encoding="utf-8")
    print(
        f"file {path.relative_to(ROOT)}: {path.stat().st_size} bytes, provisions={n}, intrefs={r}, extrefs={ext}, "
        f"chunk={prov_chunk}, ref_chunk={ref_chunk}, int dangling={len(faults['int_dangling'])}, "
        f"ext dangling={len(faults['ext_dangling'])}"
    )
    run_lean(path, timeout)


if __name__ == "__main__":
    main()
