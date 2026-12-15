"""Measure each full-corpus check in a fresh process. Structural checks only, never legal advice."""
import argparse
import json
import platform
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import NOTICE, dump, inputs, peak_bytes, preflight


def check(name, corpus, files):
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


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--out", type=Path, default=Path("results/astra/scale.json"))
    ap.add_argument("--worker", choices=("recount", "parity", "amend"))
    args = ap.parse_args()
    start = time.monotonic()
    files = inputs(args.corpus)
    if args.worker:
        result = check(args.worker, args.corpus, files)
        result.update(elapsed_seconds=round(time.monotonic() - start, 3), peak_rss_bytes=peak_bytes())
        print(json.dumps(result))
        return
    data = preflight(args.corpus, files)
    data.update(python=platform.python_version(), system=platform.system(), checks={})
    dump(args.out, data)
    print(NOTICE, flush=True)
    if data["errors"] or data["unexpected_or_changed"] or data["missing_downloads"]:
        raise SystemExit(f"Input checks failed. See {args.out}")
    for name in ("recount", "parity", "amend"):
        cmd = [sys.executable, __file__, str(args.corpus), "--worker", name]
        row = json.loads(subprocess.check_output(cmd))
        data["checks"][name] = row
        dump(args.out, data)
        print(name, row["totals"]["files"], row["elapsed_seconds"], row["peak_rss_bytes"], flush=True)
        if row["totals"]["files"] != len(files) or row["peak_rss_bytes"] >= 4_000_000_000:
            raise SystemExit(f"Coverage or memory limit failed for {name}")
    if data["checks"]["recount"]["mismatches"]:
        raise SystemExit("Lexical differences recorded")


if __name__ == "__main__":
    main()
