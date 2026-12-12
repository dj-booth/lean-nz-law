#!/usr/bin/env python3
"""Write a defect report (JSON and Markdown) for normalized instruments."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.report import write_report_dir  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory of instrument JSON")
    parser.add_argument("-o", "--out", type=Path, required=True, help="directory for the report")
    args = parser.parse_args(argv)
    json_path, md_path = write_report_dir(args.source, args.out)
    print(json_path)
    print(md_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
