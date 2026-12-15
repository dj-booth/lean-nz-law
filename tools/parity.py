#!/usr/bin/env python3
"""Scan local XML for parallel structure. Structural checks of published text, not legal advice."""
import argparse
import json
from pathlib import Path

from nzlaw.parity import scan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    files = [p for arg in args.inputs for p in (sorted(arg.rglob("*.xml")) if arg.is_dir() else [arg])]
    if not files:
        parser.error("no XML files")
    print("Act | detected | mi tags | heuristic blocks | layout | paired groups | differences")
    results = {}
    for path in files:
        data = scan(path)
        results[path.stem] = data
        method = "+".join(s for s, n in [("tag", data["explicit"]), ("words", data["heuristic"])] if n)
        print(path.stem.split("_en_")[0], "yes " + method if method else "no", data["explicit"],
              data["heuristic"], ", ".join(data["layout"]) or "-", len(data["pairs"]),
              len(data["findings"]) if data["pairs"] or data["findings"] else "-", sep=" | ")
        for finding in data["findings"]:
            print("  mechanical", finding)
    if args.json:
        args.json.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
