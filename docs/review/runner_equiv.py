#!/usr/bin/env python3
"""Is the corpus runner's output the separate tools' output (backlog B9)?

  python3 tools/corpus_run.py XML_DIR WORK_DIR --lean      (first)
  python3 docs/review/runner_equiv.py XML_DIR WORK_DIR SCRATCH_DIR
      [--manifest MANIFEST] [--stream] [--json OUT]

1. tools/ingest.py on the same XML into SCRATCH_DIR/norm: every normalized
   JSON byte for byte the runner's (the runner names a file by its version
   id, tools/ingest.py by its root id; matched through the runner's
   manifest.jsonl, whose recorded sha256 is checked against the file too).
2. tools/corpus_index.py on the same XML (with --manifest when the runner
   had one): the id index's content equal (the decompressed bytes; if they
   differ, the parsed payloads are compared key by key).
3. tools/generate.py --corpus-index on the runner's JSON and index: every
   Gen/*.lean module byte for byte the runner's. ``--stream`` generates with
   docs/review/bench_corpus.py --generate-only instead (the generator's own
   functions, one instrument in memory at a time), for a corpus too large to
   load at once, as tools/generate.py does.

Files are compared by sha256, one at a time, so the full corpus fits in a
small memory. Exit 0 when all three hold. Local files only.
Structural checks of published text, not legal advice. Not an official version.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def gunzip_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with gzip.open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def lean_hashes(gen: Path) -> dict[str, str]:
    return {path.relative_to(gen).as_posix(): sha256_file(path) for path in sorted(gen.rglob("*.lean"))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("xml", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--manifest", type=Path, help="the corpus manifest.jsonl the runner was given")
    parser.add_argument("--stream", action="store_true", help="generate with bench_corpus.py --generate-only")
    parser.add_argument("--json", type=Path, help="write the result here")
    args = parser.parse_args()
    xml, work, scratch = args.xml.resolve(), args.work.resolve(), args.scratch.resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    result: dict = {"kind": "runner-equivalence", "xml": xml.name, "stream": args.stream,
                    "code": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                           text=True).stdout.strip(),
                    "runner_code": json.loads((work / "run.json").read_text(encoding="utf-8"))["code"],
                    "seconds": {}}

    # 1. Normalized JSON.
    started = time.time()
    ingest = subprocess.run([sys.executable, "tools/ingest.py", str(xml), "--recursive", "--classification", "pco",
                             "--quiet", "-o", str(scratch / "norm")], cwd=ROOT)
    if ingest.returncode not in (0, 2):  # 2: a file was refused; the runner refuses it too
        raise SystemExit(f"tools/ingest.py exit {ingest.returncode}")
    result["seconds"]["ingest"] = round(time.time() - started, 1)
    result["tools_ingest_exit"] = ingest.returncode
    rows = [json.loads(line) for line in (work / "manifest.jsonl").read_text(encoding="utf-8").splitlines()]
    normalized = [row for row in rows if row["status"] == "normalized"]
    recorded_ok = same = 0
    differing = []
    for row in normalized:
        mine = sha256_file(work / "norm" / row["json"])
        recorded_ok += mine == row["json_sha256"]
        theirs_path = scratch / "norm" / f"{row['root_id']}.json"
        if theirs_path.is_file() and sha256_file(theirs_path) == mine:
            same += 1
        else:
            differing.append(row["version_id"])
    ingest_files = len(list((scratch / "norm").glob("*.json")))
    json_ok = same == len(normalized) == ingest_files == recorded_ok
    result["normalized_json"] = {"runner": len(normalized), "tools_ingest": ingest_files, "byte_identical": same,
                                 "runner_sha256_as_recorded": recorded_ok, "differing": differing[:20]}
    print(f"normalized JSON: runner {len(normalized)}, tools/ingest.py {ingest_files}, byte-identical {same}, "
          f"runner sha256 as recorded {recorded_ok}")

    # 2. The id index.
    started = time.time()
    command = [sys.executable, "tools/corpus_index.py", str(xml), "-o", str(scratch / "ids.json.gz")]
    if args.manifest:
        command += ["--manifest", str(args.manifest.resolve())]
    subprocess.run(command, cwd=ROOT, check=True, capture_output=True)
    result["seconds"]["index"] = round(time.time() - started, 1)
    mine_sha, theirs_sha = gunzip_sha256(work / "ids.json.gz"), gunzip_sha256(scratch / "ids.json.gz")
    differing_keys: list[str] = []
    if mine_sha != theirs_sha:
        with gzip.open(work / "ids.json.gz", "rt", encoding="utf-8") as handle:
            mine = json.load(handle)
        with gzip.open(scratch / "ids.json.gz", "rt", encoding="utf-8") as handle:
            theirs = json.load(handle)
        differing_keys = sorted(key for key in mine.keys() | theirs.keys() if mine.get(key) != theirs.get(key))
        del mine, theirs
    index_ok = mine_sha == theirs_sha or not differing_keys
    result["id_index"] = {"content_sha256_runner": mine_sha, "content_sha256_tool": theirs_sha,
                          "content_equal": mine_sha == theirs_sha, "payload_keys_differing": differing_keys}
    print("id index content equal:", mine_sha == theirs_sha, "| payload keys differing:", differing_keys)

    # 3. The Lean modules.
    started = time.time()
    if args.stream:
        subprocess.run([sys.executable, "docs/review/bench_corpus.py", str(work / "norm"), str(scratch / "bench"),
                        "--corpus-index", str(work / "ids.json.gz"), "--generate-only"], cwd=ROOT, check=True,
                       capture_output=True)
        theirs_gen = scratch / "bench" / "proj" / "Gen"
        generator = "docs/review/bench_corpus.py --generate-only"
    else:
        subprocess.run([sys.executable, "tools/generate.py", str(work / "norm"), "-o", str(scratch / "gen-out"),
                        "--corpus-index", str(work / "ids.json.gz")], cwd=ROOT, check=True, capture_output=True)
        theirs_gen = scratch / "gen-out" / "Gen"
        generator = "tools/generate.py"
    result["seconds"]["generate"] = round(time.time() - started, 1)
    mine, theirs = lean_hashes(work / "proj" / "Gen"), lean_hashes(theirs_gen)
    bad = sorted(name for name in mine.keys() | theirs.keys() if mine.get(name) != theirs.get(name))
    result["lean_modules"] = {"generator": generator, "runner": len(mine), "tool": len(theirs),
                              "differing_or_missing": len(bad), "first_differing": bad[:20]}
    print(f"Lean modules: runner {len(mine)}, {generator} {len(theirs)}, differing or missing {len(bad)}", bad[:5])
    result["all_equal"] = bool(json_ok and index_ok and not bad and mine)
    result["note"] = ("Structural checks of published text, not legal advice. Not an official version. "
                      "Local files only.")
    if args.json:
        args.json.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if result["all_equal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
