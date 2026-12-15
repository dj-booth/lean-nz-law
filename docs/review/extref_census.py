"""Decompose the ExtRef claim count from the report summary and the normalized corpus.

Review evidence for queue 09 item 5 (`docs/PILOT-claude.md`, "The ExtRef
claims, reconciled"). A Lean `ExtRef` claim is a host `extref` or Act
citation (`leg-title`) whose target is in a loaded instrument. So the claims
are the host references of the two kinds, less the unverified ones (target
nowhere in the corpus, a web address, ...), less any whose href is empty.
This script reads the first counts from the report summary and counts the
empty hrefs in the normalized corpus, and prints the expected claim count,
to set beside the build's census.

usage (repo root), offline:
  python3 docs/review/extref_census.py NORM_DIR REPORT_SUMMARY.json

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path


def main() -> None:
    norm, summary_path = Path(sys.argv[1]), Path(sys.argv[2])
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    kinds = summary["reference_counts"]["by_kind"]
    host = {kind: kinds[kind]["host"] for kind in ("extref", "leg-title")}
    unverified = summary["summary"]["external_unverified_refs"]
    empty = collections.Counter()
    examples = []
    for path in sorted(norm.glob("*.json")):
        if path.name.endswith(".refusals.json"):
            continue
        instrument = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(instrument, dict) or "refs" not in instrument:
            continue
        for ref in instrument["refs"]:
            if ref.get("kind") in host and ref.get("host") and not (ref.get("href") or "").strip():
                empty[ref["kind"]] += 1
                examples.append((instrument["id"], instrument.get("title"), ref["kind"], ref.get("site"),
                                 (ref.get("text") or "")[:80]))
    claims = sum(host.values()) - unverified - sum(empty.values())
    print("host:", host)
    print("unverified:", unverified, summary["summary"].get("external_unverified_by_reason"))
    print("empty href:", dict(empty))
    for example in examples:
        print("  ", example)
    print("ExtRef claims expected:", claims)


if __name__ == "__main__":
    main()
