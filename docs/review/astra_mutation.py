"""Run Astra's mutation checks, read-only, against a checkout of this pipeline.

Astra's `tools/` folder is taken from Astra's git repository at a named
commit with `git archive`, into a temporary folder. Nothing in Astra's tree
is edited, and no copy of Astra's code is kept in this repository.

  runner  `tools/mutation/run.py`: M1 to M14, mutations of the Crimes Act
          with its control Acts. AUDIT-4 item 8 ran it as at 8600dd4.
  probes  `tools/mutation/review.py`, function `probes`: M15 to M34, small
          probe documents run through `tools/ingest.py` and
          `tools/report.py`. AUDIT-4 item 4 ran it as at 9a9b678; Astra's
          8600dd4 review used the same probe documents.
  numbering
          `tools/mutation/review.py`, function `numbering_probes`: M35 to
          M50, eight numbering-scope pairs (a boundary, then the same
          document without it), run the same way. Astra added them in
          e6e5922; the queue-04 addendum ran them as at 35b8fd4.

usage:
  astra_mutation.py runner <astra git dir> <commit> <pipeline repo> <out dir> [--xml <Crimes Act XML>]
  astra_mutation.py probes <astra git dir> <commit> <pipeline repo> <out.json>
  astra_mutation.py numbering <astra git dir> <commit> <pipeline repo> <out.json>

The runner reads the Crimes Act from $NZW_PILOT_DIR/xml (default
~/lean-nz-law-context/pilot/xml) unless --xml is given. Offline; temporary
folders only. Structural checks, not legal advice.
"""
import argparse
import importlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path


def astra_tools(git_dir, commit, folder):
    archive = subprocess.run(["git", "--git-dir", str(git_dir), "archive", commit, "tools"],
                             check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(folder, filter="data")
    return Path(folder) / "tools"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=("runner", "probes", "numbering"))
    parser.add_argument("astra_git", type=Path)
    parser.add_argument("commit")
    parser.add_argument("pipeline", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--xml", type=Path, help="runner only: the Crimes Act XML")
    args = parser.parse_args()
    pipeline, out = args.pipeline.resolve(), args.out.resolve()
    with tempfile.TemporaryDirectory() as folder:
        sys.path.insert(0, str(astra_tools(args.astra_git, args.commit, folder)))
        run = importlib.import_module("mutation.run")
        if args.mode == "runner":
            rows = run.run(args.xml or run.default_xml(), out, pipeline)
            for ident, description, injected, caught, missed, why in rows:
                print(f"{ident:4} injected {injected} caught {caught} missed {missed}: {description}; {why}")
            whole = sum(1 for row in rows if row[2] > 0 and row[4] == 0)
            print(f"{whole}/{len(rows)} mutations caught in full (out: {out / 'detection.json'})")
            return
        review = importlib.import_module("mutation.review")
        probes = review.numbering_probes if args.mode == "numbering" else review.probes
        with tempfile.TemporaryDirectory() as work:
            rows = probes(pipeline, Path(work))
    for ident, name, _, ok, _, note in rows:
        print(f"{ident:4} {'caught' if ok else 'MISSED':7} {name}: {note}")
    print(f"{sum(1 for row in rows if row[3])}/{len(rows)} caught")
    out.write_text(json.dumps([{"id": row[0], "probe": row[1], "caught": row[3], "observation": row[5]}
                               for row in rows], indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
