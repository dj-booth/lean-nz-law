"""Generate Lean from two normalized folders and compare every file, byte for
byte. Backs the "generated Lean is byte-identical" claims in
docs/PILOT-claude.md (for example, Astra's request 3: 57 files).

usage: gen_same.py <normalized dir A> <normalized dir B> <scratch out dir>
The scratch out dir is deleted and rewritten.
"""
import filecmp
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw import generate as G  # noqa: E402

a, b, out = (Path(arg) for arg in sys.argv[1:4])
if out.exists():
    shutil.rmtree(out)
written = {}
for name, source in (("a", a), ("b", b)):
    root = out / name
    (root / "NzLaw").mkdir(parents=True)
    G.generate(G.load_instruments(source), root)
    written[name] = sorted(path.relative_to(root) for path in root.rglob("*.lean"))
assert written["a"] == written["b"], "different file sets"
diff = [str(rel) for rel in written["a"] if not filecmp.cmp(out / "a" / rel, out / "b" / rel, shallow=False)]
print(len(written["a"]), "files;", len(diff), "differ", diff[:5])
