#!/usr/bin/env python3
"""Peak memory of the report's first stages, and the cost of the store.

``full`` and ``slim``: load the corpus id index, then every normalized
instrument into one list (as tools/report.py did before queue 09 item 4),
then build the ``CorpusIndex``, and print the process's peak resident
memory after each stage (``ru_maxrss``: bytes on macOS, kilobytes on
Linux). With ``slim``, each instrument is first slimmed by
``nzlaw.instruments.for_report``.

``store``: build the ``InstrumentStore`` tools/report.py uses, print the
size of its compressed instruments and the time of one pass over them,
then build the report (without corpus index or parity) and print how many
times it read the store.

usage: report_mem_stages.py NORM IDS.json.gz full|slim|store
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
from nzlaw.instruments import InstrumentStore, for_report  # noqa: E402
from nzlaw.report import build_report  # noqa: E402


def peak_mib() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 2**20 if sys.platform == "darwin" else peak / 2**10


class CountingStore(InstrumentStore):
    """A store that counts the passes made over it."""

    passes = 0

    def __iter__(self):
        CountingStore.passes += 1
        return super().__iter__()


def store_costs(norm: Path) -> None:
    start = time.time()
    store = CountingStore.load(norm)
    size = sum(len(blob) for blob in store._blobs)
    print(f"store: {len(store)} instruments, {size / 2**20:,.0f} MiB compressed, built in "
          f"{time.time() - start:.0f} s, peak {peak_mib():,.0f} MiB", flush=True)
    start = time.time()
    references = sum(len(item["refs"]) for item in store)
    print(f"one pass: {time.time() - start:.1f} s ({references:,} references)", flush=True)
    CountingStore.passes = 0
    build_report(store)
    print(f"build_report read the store {CountingStore.passes} times", flush=True)


def main(argv: list[str]) -> int:
    norm, ids, mode = Path(argv[0]), Path(argv[1]), argv[2]
    if mode == "store":
        store_costs(norm)
        return 0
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
