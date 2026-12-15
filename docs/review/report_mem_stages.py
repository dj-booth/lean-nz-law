#!/usr/bin/env python3
"""Peak memory of the report's first stages, with every instrument held at once.

Loads the corpus id index, then every normalized instrument into one list
(as tools/report.py did before queue 09 item 4), then builds the
``CorpusIndex``, and prints the process's peak resident memory after each
stage (``ru_maxrss``: bytes on macOS, kilobytes on Linux). With ``slim``,
each instrument is first slimmed by ``nzlaw.instruments.for_report``.

usage: report_mem_stages.py NORM IDS.json.gz full|slim
"""

from __future__ import annotations

import json
import resource
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.faults import CorpusIndex  # noqa: E402
from nzlaw.instruments import for_report  # noqa: E402


def peak_mib() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 2**20 if sys.platform == "darwin" else peak / 2**10


def main(argv: list[str]) -> int:
    norm, ids, mode = Path(argv[0]), Path(argv[1]), argv[2]
    start = time.time()

    def say(stage: str) -> None:
        print(f"{stage}: peak {peak_mib():,.0f} MiB, {time.time() - start:.0f} s", flush=True)

    corpus = CorpusIds.load(ids)
    say("corpus id index")
    instruments = []
    for path in sorted(norm.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        instruments.append(for_report(document) if mode == "slim" else document)
    instruments.sort(key=lambda item: item["id"])
    say(f"{len(instruments)} instruments ({mode})")
    CorpusIndex.build(instruments, corpus)
    say("CorpusIndex")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
