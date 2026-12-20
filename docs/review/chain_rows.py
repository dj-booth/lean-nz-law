"""Write a report's amendment-chain findings as gzipped JSON lines.

The corpus report.json (10 MB) is not committed. Its amendment-chain rows
(AUDIT-5 item 6) are, so that an independent checker can reconcile with
them: one JSON object per line, sorted by instrument id, check, holder
path and note id, each with a `key` ("instrument id|check|holder
path|note id or amended provision", with "#2" for a second row of the
same provision path). The gzip header carries no name or
time, so the same rows give the same bytes. The chain-check summary (what
was checked and not checked) is in report-summary.json
(`amendment_chains.chain_checks`).

usage: chain_rows.py REPORT_JSON OUT_JSONL_GZ
"""
import gzip
import io
import json
import sys


def base_key(row: dict) -> str:
    return "|".join((row["instrument_id"], row["check"], row["holder_path"],
                     row.get("note_id") or row.get("amended_provision") or ""))


def main(source: str, out: str) -> int:
    report = json.load(open(source, encoding="utf-8"))
    # Two provisions can share a label path (an empty one, or a label used
    # twice): the key then ends "#2", "#3" in the report's (document) order.
    seen: dict[str, int] = {}
    keyed = []
    for row in report["amendment_chain_findings"]:
        base = base_key(row)
        seen[base] = seen.get(base, 0) + 1
        keyed.append((base if seen[base] == 1 else f"{base}#{seen[base]}", row))
    keyed.sort(key=lambda item: (item[1]["instrument_id"], item[1]["check"], item[1]["holder_path"], item[0]))
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, mtime=0) as handle:
        for key, row in keyed:
            handle.write((json.dumps({"key": key, **row}, ensure_ascii=False, sort_keys=True) + "\n")
                         .encode("utf-8"))
    rows = keyed
    with open(out, "wb") as handle:
        handle.write(buffer.getvalue())
    print(f"{len(rows)} rows written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
