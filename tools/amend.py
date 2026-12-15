#!/usr/bin/env python3
"""Structural checks of published text, not legal advice."""
import argparse
import json
from contextlib import nullcontext
from pathlib import Path

from nzlaw.amend import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    paths = sorted(args.xml.rglob("*.xml")) if args.xml.is_dir() else [args.xml]
    if not paths:
        parser.error("no XML files")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    with ((args.out / "events.jsonl").open("w", encoding="utf-8") if args.out else nullcontext()) as rows:
        result = run(paths, args.manifest, rows)
    if args.out:
        (args.out / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2,
                                                          sort_keys=True) + "\n", encoding="utf-8")
    print(__doc__)
    for key, n in sorted(result["totals"].items()):
        print("mechanical", key, n, sep=" | ")
    for form, n in sorted(result["unusual"].items()):
        print("mechanical", "nonstandard date", form, n, sep=" | ")
    for act, counts in sorted(result["per_act"].items()):
        if counts["after as-at"]:
            print("mechanical", "after as-at", act, counts["after as-at"], sep=" | ")
    print("mechanical | review rows |", len(result["findings"]))
    if not args.out:
        for finding in result["findings"]:
            print(json.dumps(finding, ensure_ascii=False))


if __name__ == "__main__":
    main()
