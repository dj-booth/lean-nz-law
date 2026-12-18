"""Measure each full-corpus check in a fresh process. Structural checks only, never legal advice."""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import NOTICE, dump, inputs, peak_bytes, preflight, word_markers


WORKERS = ("recount", "parity", "amend", "census", "baseline", "duplicates", "parallels", "chains", "validate")


def check(name, corpus, files, pilot, out):
    if name == "census":
        from verify.census import build
        build(corpus, pilot, out.parent)
    elif name == "baseline":
        from verify.baseline import baseline
        baseline(corpus, out.parent)
    elif name == "validate":
        from verify.validate import validate
        validate(corpus, pilot, out.parent, scale_name=out.name)
    elif name in ("duplicates", "parallels", "chains"):
        from importlib import import_module
        import_module("verify." + name).build(corpus, out.parent)
    if name not in ("recount", "parity", "amend"):
        name = {"baseline": "dangling-baseline", "parallels": "parity", "validate": "census"}.get(name, name)
        report = json.loads((out.parent / (name + ".json")).read_bytes())
        return dict(totals=dict(files=report["files"]))
    if name == "recount":
        from verify.recount import recount
        result, mismatches = recount(files)
        return dict(totals=result["totals"], mismatches=mismatches)
    if name == "parity":
        from nzlaw.parity import scan
        totals = Counter()
        for path in files:
            r = scan(path)
            totals.update(files=1, explicit=r["explicit"], tagged_files=int(bool(r["explicit"])),
                          heuristic=r["heuristic"], pairs=len(r["pairs"]), findings=len(r["findings"]))
        return dict(totals=totals)
    from nzlaw.amend import run
    result = run(files, corpus / "manifest.jsonl")
    return dict(totals=result["totals"], review=Counter(r["reason"] for r in result["findings"]))


def measure(corpus, pilot, out, quiet=False):
    start = time.monotonic()
    files = inputs(corpus)
    data = preflight(corpus, files)
    data["checks"] = {}

    def record(name, row):
        elapsed = row.pop("elapsed_seconds")
        rss = row.pop("peak_rss_bytes")
        if not quiet:
            print(name, row["totals"]["files"], elapsed, rss, flush=True)
        if row["totals"]["files"] != len(files) or not 0 < rss < 4_000_000_000 or elapsed < 0:
            raise SystemExit(f"Coverage or memory limit failed for {name}")
        # Observations vary between machines and runs. Persist only stable fields.
        data["checks"][name] = row

    record("preflight", dict(totals=dict(files=len(files)),
                             elapsed_seconds=round(time.monotonic() - start, 3),
                             peak_rss_bytes=peak_bytes()))
    from xml.etree import ElementTree as ET
    markers = Counter()
    for path in sorted(pilot.rglob("*.xml")):
        word_markers(ET.parse(path).getroot(), markers)
    data["pilot_word_markers"] = markers
    dump(out, data)
    if data["errors"] or data["unexpected_or_changed"] or data["missing_downloads"]:
        raise SystemExit(f"Input checks failed. See {out}")
    for name in WORKERS:
        cmd = [sys.executable, __file__, str(corpus), "--pilot-xml", str(pilot),
               "--out", str(out), "--worker", name]
        worker = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE if quiet else None)
        if worker.returncode:
            if worker.stderr:
                sys.stderr.buffer.write(worker.stderr)
            raise SystemExit(f"{name} failed")
        record(name, json.loads(worker.stdout))
        dump(out, data)
    if data["checks"]["recount"]["mismatches"]:
        raise SystemExit("Lexical differences recorded")


def corpus_reports(directory):
    """Pinned reviews have their own reproduction command and input revision."""
    return {p.name for p in directory.glob("*.json")
            if not re.fullmatch(r"(?:review-claude|failclosed|memory)-[0-9a-f]{7,40}\.json", p.name)
            and not re.fullmatch(r"memory-[0-9a-f]{7}-linux\.json", p.name)
            and p.name not in {"alignment.json", "review-claude-1edf99b-addendum.json",
                               "b12-crosscheck.json", "second-reader-sample.json"}
            and not re.fullmatch(r"timeline(?:-(?:rows|dates|examples|missing)-[0-9]+)?\.json", p.name)
            and not re.fullmatch(r"reuse(?:-(?:containers|references)-[0-9]+)?\.json", p.name)
            and not re.fullmatch(r"repealed(?:-(?:provisions|works)-[0-9]+)?\.json", p.name)
            and not re.fullmatch(r"amend(?:-(?:links|defects)-[0-9]+)?\.json", p.name)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--pilot-xml", type=Path, help="defaults to pilot/xml beside the corpus")
    ap.add_argument("--out", type=Path, default=Path("results/astra/scale.json"))
    ap.add_argument("--worker", choices=WORKERS, help=argparse.SUPPRESS)
    ap.add_argument("--check", action="store_true", help="rebuild in temporary storage and compare")
    args = ap.parse_args()
    pilot = args.pilot_xml or args.corpus.parent / "pilot/xml"
    if args.worker:
        start = time.monotonic()
        with redirect_stdout(sys.stderr):
            result = check(args.worker, args.corpus, inputs(args.corpus), pilot, args.out)
        result.update(elapsed_seconds=round(time.monotonic() - start, 3), peak_rss_bytes=peak_bytes())
        print(json.dumps(result))
        return
    print(NOTICE, flush=True)
    if not args.check:
        measure(args.corpus, pilot, args.out)
        return
    with tempfile.TemporaryDirectory() as directory:
        fresh = Path(directory) / args.out.name
        measure(args.corpus, pilot, fresh, quiet=True)
        generated = corpus_reports(fresh.parent)
        saved = corpus_reports(args.out.parent)
        if generated != saved:
            raise SystemExit(f"Report set changed {sorted(generated ^ saved)}")
        for path in sorted(fresh.parent.glob("*.json")):
            if path.read_bytes() != (args.out.parent / path.name).read_bytes():
                raise SystemExit("Changed report " + path.name)
        print("All regenerated reports match. Live resource observations checked separately.")


if __name__ == "__main__":
    main()
