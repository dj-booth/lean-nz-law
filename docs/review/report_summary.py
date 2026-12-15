"""Cut a corpus report.json down to its summary, for committing.

The full report lists every row (10 MB for the 8,889-file corpus) and is not
committed. This keeps the notices, the corpus index counts, the summary,
the reference counts, the amendment-link counts (the undetermined list
becomes its length), the length of every list, and each reference list's
rows counted by scope, reason and citing-site status.

usage: report_summary.py REPORT_JSON OUT_JSON
"""
import collections
import json
import sys

LISTS = ("dangling_refs", "repealed_provision_refs", "expired_provision_refs", "repealed_instrument_refs",
         "type_mismatch_refs", "external_unverified_refs", "defined_term_faults", "amendment_faults")


def main(source, out):
    report = json.load(open(source, encoding="utf-8"))
    chains = {key: (len(value) if isinstance(value, list) else value)
              for key, value in report["amendment_chains"].items()}
    by_reason = {}
    for name in LISTS:
        counts = collections.Counter((row.get("scope"), row.get("reason"), row.get("site_status", "live"))
                                     for row in report.get(name, []))
        nested = {}
        for (scope, reason, site), n in sorted(counts.items(), key=lambda kv: (str(kv[0][0]), -kv[1], str(kv[0]))):
            nested.setdefault(str(scope), {}).setdefault(str(reason), {})[site] = n
        by_reason[name] = nested
    summary = {
        "notice": report["notice"],
        "disclaimer": report["disclaimer"],
        "kind": report["kind"],
        "classification": report["classification"],
        "schema_version": report["schema_version"],
        "corpus": report["corpus"],
        "list_lengths": {key: len(value) for key, value in report.items() if isinstance(value, list)},
        "summary": report["summary"],
        "reference_counts": report["reference_counts"],
        "amendment_chains": chains,
        "rows_by_scope_reason_and_site": by_reason,
        "te_reo_parity": report.get("te_reo_parity"),
    }
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=1, ensure_ascii=False, sort_keys=False)
        handle.write("\n")


if __name__ == "__main__":
    main(*sys.argv[1:3])
