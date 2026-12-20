"""Set Astra's streaming recount from the extract beside the report's headline numbers (queue 10 item 3).

Astra's tools/verify/extract_report.py (Astra 10, e076791; the 73b17bf rule
in Astra 11) recounts the report's reference findings and duplicate labels
from the canonical extract, one file at a time, under 1 GiB: from the
extract alone, and with a pass over the XML for the target facts the
extract does not carry. This script reads one such recount (a JSON written
by that tool, such as results/astra/brief11/extract-report-73b17bf.json)
and Claude's report summary (results/corpus/report-summary.json), and
prints each headline number by reference kind: the report's, the extract
alone, and with the XML. It exits 0 when every number with the XML equals
the report's, 1 otherwise. It runs nothing of Astra's and reads local files
only. Structural checks only, not legal advice.

usage: astra_recount_compare.py RECOUNT_JSON REPORT_SUMMARY_JSON
"""
import json
import sys
from pathlib import Path

KINDS = (("internal", "intref"), ("external", "extref"), ("act-citation", "leg-title"))
# (row label, Astra metric, how to read the report summary's number for a kind)
METRICS = (
    ("host cross-references", "cross_references", lambda s, kind, ref: s["reference_counts"]["by_kind"][ref]["host"]),
    ("  at live sites", "live_sites",
     lambda s, kind, ref: s["reference_counts"]["by_kind"][ref]["host_live_site"]),
    ("dangling", "dangling", lambda s, kind, ref: s["summary"]["by_reference_kind"]["dangling_refs"].get(kind, 0)),
    ("expired target", "expired",
     lambda s, kind, ref: s["summary"]["by_reference_kind"]["expired_provision_refs"].get(kind, 0)),
    ("repealed target", "repealed",
     lambda s, kind, ref: s["summary"]["by_reference_kind"]["repealed_provision_refs"].get(kind, 0)),
    ("unverified external", "unverified",
     lambda s, kind, ref: s["summary"]["by_reference_kind"]["external_unverified_refs"].get(kind, 0)),
    ("type mismatch", "type_mismatch",
     lambda s, kind, ref: s["summary"]["by_reference_kind"]["type_mismatch_refs"].get(kind, 0)),
)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    recount = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    summary = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    alone, with_xml = recount["extract"]["host"], recount.get("with_xml", {}).get("host")
    lines = ["| Number | Report | Extract alone | With XML |", "|---|---:|---:|---:|"]
    unequal = 0
    for label, metric, read in METRICS:
        report = sum(read(summary, kind, ref) for kind, ref in KINDS)
        first = sum(alone.get(metric, {}).values())
        second = sum(with_xml.get(metric, {}).values()) if with_xml else None
        for kind, ref in KINDS:
            if with_xml is not None and with_xml.get(metric, {}).get(kind, 0) != read(summary, kind, ref):
                unequal += 1
        lines.append(f"| {label} | {report:,} | {first:,} | {'' if second is None else format(second, ',')} |")
    operative = recount.get("with_xml", recount["extract"])["non_operative"]["cross_references"]
    report_nonop = summary["reference_counts"]["non_operative_cross_references"]
    lines.append(f"| non-operative cross-references | {report_nonop:,} | "
                 f"{sum(recount['extract']['non_operative']['cross_references'].values()):,} | "
                 f"{sum(operative.values()):,} |")
    unequal += sum(operative.values()) != report_nonop
    duplicates = recount.get("duplicate_labels_with_xml", {}).get("host")
    if duplicates is not None:
        mine = summary["summary"]["duplicate_labels_by_kind"]
        for kind in sorted(set(mine) | set(duplicates)):
            lines.append(f"| duplicate labels, {kind} | {mine.get(kind, 0):,} | not counted | {duplicates.get(kind, 0):,} |")
            unequal += mine.get(kind, 0) != duplicates.get(kind, 0)
    print("\n".join(lines))
    if with_xml is None:
        print("\nthis recount has no pass over the XML: nothing to compare with the report")
        return 1
    print(f"\nnumbers with the XML that differ from the report, counted by reference kind: {unequal}")
    return 0 if unequal == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
