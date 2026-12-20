"""Backlog B7: a seeded, stratified sample of report findings, and its precision.

The brief: "Draw a stratified sample of 50 findings across finding types
(dangling, repealed/expired targets, duplicates, amendment-chain, parity,
defined-term links, element type mismatch) and Acts, with a fixed random
seed recorded. For each: instrument, site, target, the XML excerpt
location, your verdict (true structural finding / false positive /
deliberate) and a one-line reason. Report precision per type."

Types, each one report list (the corpus report.json):

  dangling          dangling_refs
  repealed-target   repealed_provision_refs
  expired-target    expired_provision_refs
  duplicate-label   duplicate_labels
  shared-id         shared_ids
  amendment-chain   amendment_chain_findings
  amendment-link    amendment_faults
  parity            te_reo_parity.findings
  defined-term      defined_term_faults
  type-mismatch     type_mismatch_refs
  subdivision       subdivision_refs (designations below section level)

draw: each type's rows are sorted by key and shuffled with the seed; rows
are taken in that order, skipping any instrument already in the sample (in
any type), until the type's quota is met. So an instrument is sampled once
where the rows allow it, and an instrument with more rows is more likely
to be drawn. A type whose rows run out of new instruments takes its other
rows in the same order (``fresh_instrument`` false). ``--exclude-sample``
leaves out every instrument of an earlier sample, and never takes one of
its rows; only a type that still falls short then takes rows of those
instruments that the earlier sample did not take
(``earlier_sample_instrument`` true; all 63 corpus defined-term rows are in
the Income Tax Act 2007).

score: verdicts are "true" (a true structural finding), "deliberate" (the
structural fact holds, and the text makes it so on purpose) or
"false-positive" (the structural fact does not hold). Precision counts
true and deliberate findings as correct, since the checks report structure;
the true share is given too. Wilson 95% intervals, and a precision
weighted by each type's share of the findings.

table: one markdown row per finding (instrument, site, target, the XML
file and the ids to look up in it, verdict, reason), for the write-up.

usage:
  findings_sample.py draw REPORT_JSON --norm DIR [--seed S] [--quota TYPE=N,...] [--exclude-sample S ...] -o OUT
  findings_sample.py score SAMPLE_JSON VERDICTS_JSON -o OUT
  findings_sample.py table SAMPLE_JSON VERDICTS_JSON

Offline. Structural checks of published text, not legal advice. Not an
official version.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from collections import Counter
from pathlib import Path

TYPES = {
    "dangling": "dangling_refs",
    "repealed-target": "repealed_provision_refs",
    "expired-target": "expired_provision_refs",
    "duplicate-label": "duplicate_labels",
    "shared-id": "shared_ids",
    "amendment-chain": "amendment_chain_findings",
    "amendment-link": "amendment_faults",
    "parity": "te_reo_parity.findings",
    "defined-term": "defined_term_faults",
    "type-mismatch": "type_mismatch_refs",
    "subdivision": "subdivision_refs",
}
DEFAULT_QUOTA = ("dangling=6,repealed-target=5,expired-target=3,duplicate-label=4,shared-id=3,amendment-chain=6,"
                 "amendment-link=4,parity=4,defined-term=5,type-mismatch=5,subdivision=5")
SEED = 20261218
VERDICTS = ("true", "deliberate", "false-positive")
DISCLAIMER = "Structural checks of published text. Not legal advice. Not an official version of New Zealand legislation."


def rows_of(report: dict, name: str) -> list[dict]:
    value = report
    for part in name.split("."):
        value = value[part]
    return value


def instrument_of(kind: str, row: dict) -> str:
    if kind == "shared-id":
        return row["instruments"][0]
    if kind == "parity":
        return row["root_id"]
    return row["instrument_id"]


def key(kind: str, row: dict) -> str:
    if kind == "shared-id":
        return f"{kind}#{row['id']}"
    if kind == "duplicate-label":
        return f"{kind}#{row['instrument_id']}#{row['ctx']}#{row['path']}#{','.join(row['ids'])}"
    if kind == "amendment-chain":
        parts = [row["check"], row.get("holder_id"), row["holder_path"], row.get("note_id"),
                 row.get("compared_date"), row.get("event"), row.get("named_path")]
        return f"{kind}#{row['instrument_id']}#" + "#".join("" if part is None else str(part) for part in parts)
    if kind == "parity":
        return f"{kind}#{row['root_id']}#{row['pair']}#{row['category']}#{row['basis']}#{row['site']}#{row.get('path')}"
    if kind == "subdivision":
        return f"{kind}#{row['instrument_id']}#{row['ref_index']}#{row['designation']}#{row['item']}"
    return f"{kind}#{row['instrument_id']}#{row['ref_index']}"


def where(kind: str, row: dict) -> dict:
    """The ids to look up in the XML for this row."""

    if kind == "shared-id":
        return {"id": row["id"], "instruments": row["instruments"]}
    if kind == "duplicate-label":
        return {"ids": row["ids"], "path": row["path"], "ctx": row["ctx"]}
    if kind == "amendment-chain":
        return {"holder_id": row.get("holder_id"), "note_id": row.get("note_id"), "holder_path": row["holder_path"]}
    if kind == "parity":
        return {"site": row["site"], "path": row.get("path"), "pair": row["pair"], "category": row["category"]}
    return {"site": row.get("site"), "target_id": row.get("target_id"), "ref_index": row.get("ref_index")}


def wilson(correct: int, total: int, z: float = 1.96) -> list[float] | None:
    if not total:
        return None
    p = correct / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return [round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)]


def source(norm: Path, instrument: str) -> tuple[str | None, str | None]:
    """The instrument's XML file name and title, from its normalized JSON."""

    path = norm / f"{instrument}.json"
    if not path.exists():
        return None, None
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    return data.get("source_path"), data.get("title")


def draw(report: dict, quota: dict[str, int], seed: int, excluded: set[str], norm: Path,
         excluded_keys: frozenset[str] = frozenset()) -> dict:
    rng = random.Random(seed)
    used: set[str] = set()
    taken = []
    sizes = {}
    for kind, name in TYPES.items():
        rows = rows_of(report, name)
        sizes[kind] = len(rows)
        pool = sorted(rows, key=lambda row: key(kind, row))
        rng.shuffle(pool)
        picked = 0
        chosen: set[int] = set()
        # First pass: instruments in no sample yet. Second pass, only if the
        # quota is still short: the type's other rows in the same order (all
        # 63 corpus defined-term rows are in one instrument). Third pass,
        # only if it is still short: rows of an earlier sample's instruments
        # that no earlier sample took. No row of an earlier sample is taken.
        for stage in ("fresh", "repeat", "earlier"):
            for number, row in enumerate(pool):
                if picked == quota.get(kind, 0):
                    break
                instrument = instrument_of(kind, row)
                if number in chosen or key(kind, row) in excluded_keys:
                    continue
                if (stage != "earlier" and instrument in excluded) or (stage == "fresh" and instrument in used):
                    continue
                chosen.add(number)
                used.add(instrument)
                picked += 1
                xml, title = source(norm, instrument)
                taken.append({"key": key(kind, row), "type": kind, "list": name, "instrument_id": instrument,
                              "instrument_title": row.get("instrument_title") or row.get("title") or title,
                              "xml": xml, "where": where(kind, row), "row": row,
                              "fresh_instrument": stage == "fresh",
                              "earlier_sample_instrument": instrument in excluded})
    return {"notice": DISCLAIMER, "seed": seed, "quota": quota, "list_sizes": sizes,
            "excluded_instruments": len(excluded), "excluded_rows": len(excluded_keys), "rows": taken}


def score(sample: dict, verdicts: dict) -> dict:
    missing = [row["key"] for row in sample["rows"] if row["key"] not in verdicts]
    if missing:
        raise SystemExit(f"no verdict for {len(missing)} rows, first {missing[0]}")
    bad = {item["verdict"] for item in verdicts.values()} - set(VERDICTS)
    if bad:
        raise SystemExit(f"unknown verdicts {sorted(bad)}")
    by_type: dict[str, Counter] = {kind: Counter() for kind in TYPES}
    rows = []
    for row in sample["rows"]:
        verdict = verdicts[row["key"]]
        by_type[row["type"]][verdict["verdict"]] += 1
        rows.append({"key": row["key"], "type": row["type"], "instrument_title": row["instrument_title"],
                     "where": row["where"], "verdict": verdict["verdict"], "reason": verdict["reason"]})
    types = {}
    total = Counter()
    weighted = 0.0
    weight = 0
    for kind, tally in by_type.items():
        n = sum(tally.values())
        if not n:
            continue
        correct = tally["true"] + tally["deliberate"]
        total.update(tally)
        types[kind] = {"sampled": n, "true": tally["true"], "deliberate": tally["deliberate"],
                       "false_positive": tally["false-positive"], "precision": round(correct / n, 3),
                       "wilson95": wilson(correct, n), "true_share": round(tally["true"] / n, 3),
                       "list_size": sample["list_sizes"][kind], "below_90": correct / n < 0.9}
        weighted += sample["list_sizes"][kind] * correct / n
        weight += sample["list_sizes"][kind]
    n = sum(total.values())
    correct = total["true"] + total["deliberate"]
    return {"notice": DISCLAIMER, "seed": sample["seed"], "sampled": n,
            "overall": {"true": total["true"], "deliberate": total["deliberate"],
                        "false_positive": total["false-positive"], "precision": round(correct / n, 3),
                        "wilson95": wilson(correct, n),
                        "weighted_by_list_size": round(weighted / weight, 3) if weight else None},
            "types": types, "rows": rows}


def site_of(kind: str, data: dict) -> str:
    if kind == "duplicate-label":
        return f"{data['ctx']}:{data['path']}"
    if kind == "shared-id":
        return "-"
    if kind == "amendment-chain":
        return f"{data['holder_path']} ({data['check']})"
    if kind == "parity":
        return f"{data['site']} (pair {data['pair']})"
    return data.get("site") or "-"


def target_of(kind: str, data: dict) -> str:
    if kind == "duplicate-label":
        return f"{len(data['ids'])} copies of {data['path']} ({data['kind']})"
    if kind == "shared-id":
        return data["id"]
    if kind == "amendment-chain":
        return f"note {data['note_id']}" if data.get("note_id") else "no note"
    if kind == "parity":
        return f"{data['category']} ({data['basis']})"
    text = " ".join((data.get("text") or "").split())
    return f"{data.get('target_id')} '{text}'" if text else str(data.get("target_id"))


def location_of(kind: str, row: dict) -> str:
    """The XML file, and the ids to look up in it."""

    data, at = row["row"], row["where"]
    if kind == "duplicate-label":
        ids = [ident for ident in data["ids"] if ident]
        found = f"ids {', '.join(ids)}" if ids else "copies have no id"
    elif kind == "shared-id":
        found = f"id in {', '.join(data['instruments'])}"
    elif kind == "amendment-chain":
        found = ", ".join(part for part in (f"holder {at['holder_id']}" if at.get("holder_id") else "",
                                            f"note {at['note_id']}" if at.get("note_id") else "") if part)
        found = found or f"the holder has no id: {at['holder_path']}"
    elif kind == "parity":
        found = f"prov {at['site']}"
    else:
        found = f"ref {at.get('ref_index')} at {at.get('site')}"
    return f"`{row['xml']}` ({found})"


def table(sample: dict, verdicts: dict) -> str:
    """One markdown row per sampled finding: instrument, site, target, the
    XML location, the verdict and its reason."""

    lines = ["| # | Type | Instrument | Site | Target | XML location | Verdict | Reason |",
             "|---:|---|---|---|---|---|---|---|"]
    for number, row in enumerate(sample["rows"], 1):
        verdict = verdicts[row["key"]]
        cells = [str(number), row["type"], row["instrument_title"] or row["instrument_id"],
                 site_of(row["type"], row["row"]), target_of(row["type"], row["row"]),
                 location_of(row["type"], row), verdict["verdict"], verdict["reason"]]
        lines.append("| " + " | ".join(cell.replace("|", "\\|") for cell in cells) + " |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("draw")
    one.add_argument("report", type=Path)
    one.add_argument("--norm", type=Path, required=True)
    one.add_argument("--seed", type=int, default=SEED)
    one.add_argument("--quota", default=DEFAULT_QUOTA)
    one.add_argument("--exclude-sample", type=Path, action="append", default=[])
    one.add_argument("-o", "--out", type=Path, required=True)
    two = sub.add_parser("score")
    two.add_argument("sample", type=Path)
    two.add_argument("verdicts", type=Path)
    two.add_argument("-o", "--out", type=Path, required=True)
    three = sub.add_parser("table")
    three.add_argument("sample", type=Path)
    three.add_argument("verdicts", type=Path)
    args = parser.parse_args(argv)
    if args.command == "table":
        print(table(json.loads(args.sample.read_text(encoding="utf-8")),
                    json.loads(args.verdicts.read_text(encoding="utf-8"))), end="")
        return 0
    if args.command == "draw":
        report = json.loads(args.report.read_text(encoding="utf-8"))
        quota = {name: int(count) for name, count in (part.split("=") for part in args.quota.split(","))}
        unknown = set(quota) - set(TYPES)
        if unknown:
            raise SystemExit(f"unknown types {sorted(unknown)}")
        excluded, excluded_keys = set(), set()
        for path in args.exclude_sample:
            earlier = json.loads(path.read_text(encoding="utf-8"))["rows"]
            excluded.update(row["instrument_id"] for row in earlier)
            excluded_keys.update(row["key"] for row in earlier)
        out = draw(report, quota, args.seed, excluded, args.norm, frozenset(excluded_keys))
        print(json.dumps({"rows": len(out["rows"]), "by_type": Counter(row["type"] for row in out["rows"])}))
    else:
        out = score(json.loads(args.sample.read_text(encoding="utf-8")),
                    json.loads(args.verdicts.read_text(encoding="utf-8")))
        print(json.dumps({"overall": out["overall"], "types": {kind: [item["sampled"], item["precision"]]
                                                                 for kind, item in out["types"].items()}}))
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
