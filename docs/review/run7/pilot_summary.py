#!/usr/bin/env python3
"""Print the pilot report's summary figures that the queue-04 closing check quotes.

Committed from work2/run7/pilot_summary.py (queue 06 item 3); the code is
unchanged. It backs "Pilot at 42db77e" in docs/PILOT-claude.md (3a6ed75):
duplicate labels 72 = 0 live + 61 reused + 11 all repealed; dangling 1,
repealed 276, expired 7, type mismatch 8, unverified 7,471, amendment
faults 7, defined-term faults 63, host id clashes 0.

usage: pilot_summary.py <report.json>

Command used (04 run, repo at 42db77e), on the report of
`tools/ingest.py PILOT_XML -o <s>/norm --classification pco`, then
`tools/corpus_index.py CORPUS_XML --manifest MANIFEST -o <s>/corpus-ids.json.gz`,
then `tools/report.py <s>/norm -o <s>/rep --corpus-index <s>/corpus-ids.json.gz`:
  python3 -I pilot_summary.py <s>/rep/report.json
"""
import json
import sys

report = json.load(open(sys.argv[1]))
summary = report["summary"]
keys = [
    "duplicate_labels", "duplicate_labels_by_kind", "dangling_refs", "repealed_provision_refs",
    "expired_provision_refs", "type_mismatch_refs", "external_unverified_refs", "unverified_by_reason",
    "amendment_faults", "amendment_undetermined", "defined_term_faults", "shared_ids", "host_id_clashes",
]
for key in keys:
    if key in summary:
        print(f"{key}: {json.dumps(summary[key], ensure_ascii=False)}")
print("other summary keys:", sorted(k for k in summary if k not in keys))
lean = report.get("lean") or {}
print("lean keys:", sorted(lean)[:20] if isinstance(lean, dict) else type(lean))
