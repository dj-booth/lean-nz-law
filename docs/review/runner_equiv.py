#!/usr/bin/env python3
"""Is the corpus runner's output the separate tools' output (backlog B9)?

  python3 tools/corpus_run.py XML_DIR WORK_DIR --lean      (first)
  python3 docs/review/runner_equiv.py XML_DIR WORK_DIR SCRATCH_DIR

1. tools/ingest.py on the same XML into SCRATCH_DIR/norm: every normalized
   JSON byte for byte the runner's (the runner names a file by its version
   id, tools/ingest.py by its root id; matched by the id inside).
2. tools/corpus_index.py on the same XML: the id index's payload equal.
3. tools/generate.py --corpus-index on the runner's JSON and index: every
   Gen/*.lean module byte for byte the runner's.

Exit 0 when all three hold. Local files only.
Structural checks of published text, not legal advice. Not an official version.
"""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def payload(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return json.load(handle)


def main() -> int:
    xml, work, scratch = (Path(arg).resolve() for arg in sys.argv[1:4])
    scratch.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "tools/ingest.py", str(xml), "--recursive", "--classification", "pco", "--quiet",
                    "-o", str(scratch / "norm")], cwd=ROOT, check=True)
    ingest = {json.loads(path.read_text(encoding="utf-8"))["id"]: path.read_bytes()
              for path in (scratch / "norm").glob("*.json")}
    runner = {json.loads(path.read_text(encoding="utf-8"))["id"]: path.read_bytes()
              for path in (work / "norm").glob("*.json")}
    same = sum(ingest.get(ident) == data for ident, data in runner.items())
    json_ok = same == len(runner) == len(ingest)
    print(f"normalized JSON: runner {len(runner)}, tools/ingest.py {len(ingest)}, byte-identical {same}")

    subprocess.run([sys.executable, "tools/corpus_index.py", str(xml), "-o", str(scratch / "ids.json.gz")], cwd=ROOT,
                   check=True, capture_output=True)
    mine, theirs = payload(work / "ids.json.gz"), payload(scratch / "ids.json.gz")
    index_ok = mine == theirs
    print("id index payload equal:", index_ok, "| keys differing:",
          sorted(key for key in mine.keys() | theirs.keys() if mine.get(key) != theirs.get(key)))

    subprocess.run([sys.executable, "tools/generate.py", str(work / "norm"), "-o", str(scratch / "gen-out"),
                    "--corpus-index", str(work / "ids.json.gz")], cwd=ROOT, check=True, capture_output=True)
    mine = {path.relative_to(work / "proj" / "Gen").as_posix(): path.read_bytes()
            for path in (work / "proj" / "Gen").rglob("*.lean")}
    theirs = {path.relative_to(scratch / "gen-out" / "Gen").as_posix(): path.read_bytes()
              for path in (scratch / "gen-out" / "Gen").rglob("*.lean")}
    bad = sorted(name for name in mine.keys() | theirs.keys() if mine.get(name) != theirs.get(name))
    print(f"Lean modules: runner {len(mine)}, tools/generate.py {len(theirs)}, differing or missing {len(bad)}",
          bad[:5])
    return 0 if json_ok and index_ok and not bad and mine else 1


if __name__ == "__main__":
    raise SystemExit(main())
