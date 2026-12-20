"""Pilot counts two ways, next to Astra's (AUDIT-4 item 7).

Review evidence for `docs/PILOT-claude.md`. Reads a `report.json` written
by `tools/report.py` (with `--corpus-index`) and prints every count over
all host sites and over live sites only: a reference whose citing site is
inside a repealed or expired provision or schedule is left out of the
second. With Astra's review JSON (`results/astra/review-claude-*.json` in
Astra's repository, its `totals`), Astra's own counts are printed beside
them.

Usage (repo root):
  python3 docs/review/counts_both_ways.py REPORT_JSON [ASTRA_REVIEW_JSON] [-o OUT_JSON]

Standard library only. Structural checks, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.faults import (  # noqa: E402
    HOST_CLASH,
    IN_UNLOADED_INSTRUMENT,
    NOWHERE,
    WEB_LINK,
    live_site,
)

# (label, Astra's key or None, how to count over rows) in table order.
REF_KINDS = ("intref", "extref", "leg-title", "pageref")


def counts(report: dict, keep) -> dict:
    """Every count over the rows ``keep`` accepts."""

    out: dict[str, int] = {}

    def rows(name: str, scope: str | None = None) -> list[dict]:
        return [row for row in report[name] if keep(row) and (scope is None or row["scope"] == scope)]

    out["dangling"] = len(rows("dangling_refs"))
    out["repealed"] = len(rows("repealed_provision_refs"))
    out["expired"] = len(rows("expired_provision_refs"))
    out["repealed_instrument"] = len(rows("repealed_instrument_refs"))
    out["mismatch"] = len(rows("type_mismatch_refs"))
    seen = {(row["instrument_id"], row["ref_index"])
            for name in ("dangling_refs", "repealed_provision_refs", "expired_provision_refs",
                         "repealed_instrument_refs", "type_mismatch_refs")
            for row in rows(name)}
    out["references_with_findings"] = len(seen)
    extref = rows("external_unverified_refs", "external")
    out["unverified"] = len(extref)
    out["unloaded"] = sum(row["reason"] == IN_UNLOADED_INSTRUMENT for row in extref)
    out["unloaded_repealed"] = sum(row["reason"] == IN_UNLOADED_INSTRUMENT
                                   and (row.get("holder_element") or {}).get("status") == "repealed" for row in extref)
    out["unloaded_expired"] = sum(row["reason"] == IN_UNLOADED_INSTRUMENT
                                  and (row.get("holder_element") or {}).get("status") == "expired" for row in extref)
    out["nowhere"] = sum(row["reason"] == NOWHERE for row in extref)
    out["named"] = sum(row["reason"] == NOWHERE and bool(row.get("named_instrument")) for row in extref)
    out["unresolved"] = sum(bool(row.get("unresolved")) for row in extref)
    out["web"] = sum(row["reason"] == WEB_LINK for row in extref)
    out["clash"] = sum(row["reason"] == HOST_CLASH for row in extref)
    out["unverified_act_citations"] = len(rows("external_unverified_refs", "act-citation"))
    out["defined_term_faults"] = len(rows("defined_term_faults"))
    out["amendment_faults"] = len(rows("amendment_faults"))
    return out


LABELS = {
    "intref": "host `intref`",
    "extref": "host `extref`",
    "leg-title": "host `leg-title` (Act citations)",
    "pageref": "host `pageref` (navigation)",
    "dangling": "dangling",
    "repealed": "repealed provision",
    "expired": "expired provision",
    "repealed_instrument": "repealed instrument",
    "mismatch": "type mismatch",
    "references_with_findings": "references on any finding list, once",
    "unverified": "unverified `extref`",
    "unloaded": "… in a corpus instrument not loaded",
    "unloaded_repealed": "… … whose element there is repealed",
    "unloaded_expired": "… … whose element there is expired",
    "nowhere": "… nowhere in the corpus",
    "named": "… … named by a history link",
    "unresolved": "… … unresolved",
    "web": "… web address",
    "clash": "… clash",
    "unverified_act_citations": "unverified Act citations",
    "defined_term_faults": "defined-term link faults",
    "amendment_faults": "amendment link faults",
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("report", type=Path)
    ap.add_argument("astra", type=Path, nargs="?")
    ap.add_argument("-o", "--out", type=Path)
    args = ap.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    by_kind = report["reference_counts"]["by_kind"]
    all_sites = {kind: by_kind.get(kind, {}).get("host", 0) for kind in REF_KINDS}
    live_sites = {kind: by_kind.get(kind, {}).get("host_live_site", 0) for kind in REF_KINDS}
    all_sites.update(counts(report, lambda row: True))
    live_sites.update(counts(report, live_site))
    astra = json.loads(args.astra.read_text(encoding="utf-8"))["totals"] if args.astra else {}
    print("| Count | Claude, all host sites | Claude, live sites only | Astra, all | Astra, live |")
    print("|---|---:|---:|---:|---:|")
    for key, label in LABELS.items():
        cells = [all_sites[key], live_sites[key], astra.get("astra_all", {}).get(key, "—"),
                 astra.get("astra", {}).get(key, "—")]
        print(f"| {label} | " + " | ".join(f"{cell:,}" if isinstance(cell, int) else cell for cell in cells) + " |")
    if args.out:
        args.out.write_text(json.dumps({"all_host_sites": all_sites, "live_sites_only": live_sites,
                                        "astra": astra.get("astra"), "astra_all": astra.get("astra_all")},
                                       indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
