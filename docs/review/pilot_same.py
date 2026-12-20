"""Check that the pilot is unchanged: normalized JSON and generated Lean.

usage: pilot_same.py PILOT_XML_DIR BASELINE_WORK NEW_WORK

Ingests PILOT_XML_DIR with this tree's parser into NEW_WORK/norm, generates
Gen/ into NEW_WORK/proj exactly as docs/review/bench_pilot.py does (no
corpus index), and compares, byte for byte, every file under norm/ and
proj/Gen/ (plus proj/NzLaw/Checked.lean) with BASELINE_WORK, a
bench_pilot.py work directory made at an earlier commit. Prints the
differing or missing files and exits 1 if there are any.

Structural checks only, not legal advice.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw import generate as G  # noqa: E402


def files_under(base: Path) -> dict[str, bytes]:
    found = {}
    for sub in ("norm", "proj/Gen"):
        for path in sorted((base / sub).rglob("*")):
            if path.is_file():
                found[path.relative_to(base).as_posix()] = path.read_bytes()
    checked = base / "proj" / "NzLaw" / "Checked.lean"
    if checked.exists():
        found["proj/NzLaw/Checked.lean"] = checked.read_bytes()
    return found


def main() -> int:
    xml, baseline, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    norm, proj = work / "norm", work / "proj"
    subprocess.run([sys.executable, "tools/ingest.py", str(xml), "-o", str(norm), "--classification", "pco"],
                   cwd=ROOT, check=True, capture_output=True)
    (proj / "NzLaw").mkdir(parents=True, exist_ok=True)
    documents = G.load_instruments(norm)
    G.generate(documents, proj, G.PROV_CHUNK, G.REF_CHUNK, per_module=G.REF_CHUNKS_PER_MODULE)
    old, new = files_under(baseline), files_under(work)
    differ = sorted(name for name in old.keys() & new.keys() if old[name] != new[name])
    only_old = sorted(old.keys() - new.keys())
    only_new = sorted(new.keys() - old.keys())
    print(f"baseline files {len(old)}, new files {len(new)}, identical {len(old.keys() & new.keys()) - len(differ)}")
    for label, names in (("differ", differ), ("only in baseline", only_old), ("only in new", only_new)):
        print(f"{label}: {len(names)}")
        for name in names[:20]:
            print("   ", name)
    return 1 if differ or only_old or only_new else 0


if __name__ == "__main__":
    raise SystemExit(main())
