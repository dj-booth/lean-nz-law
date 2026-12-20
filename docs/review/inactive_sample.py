#!/usr/bin/env python3
"""Draw, and score, the hand-checked samples of B4's classes (backlog B4).

  python3 docs/review/inactive_sample.py draw ROWS_JSONL --pilot-norm DIR -o SAMPLE_JSON
      [--exclude-sample SAMPLE_JSON ...] [--seed N] [--quota a=16,b=14,c=8,d=4,e=8]
  python3 docs/review/inactive_sample.py score SAMPLE_JSON VERDICTS_JSON -o OUT_JSON [--rows ROWS_JSONL]

``draw``: ROWS_JSONL is the inactive-rows.jsonl written by
tools/inactive_refs.py with --excerpts on the corpus report. The sample is
stratified by class, with a fixed seed: within each class the rows are put
in a fixed order, shuffled with the seed, and taken in turn, skipping a row
whose citing instrument is already in the sample, so the sample spreads
across instruments. Rows of the 25 pilot instruments (the instrument ids in
--pilot-norm), of the instruments seen while the rules were written
(DEVELOPMENT, below) and of the instruments of every --exclude-sample are
left out, so the sample measures the rules on text they were not written
from.

``score``: VERDICTS_JSON maps each sample row's key to {"reading": class,
"reason": ..., "fits": [classes], "judgment": true}. "fits" lists every
class that fits when more than one does (a transitional provision whose
words also acknowledge the repeal fits (b) and (c)); without it only the
reading fits. A row is correct when the rules' class fits. "judgment" marks
a reading a reviewer could make the other way. OUT_JSON gets each row's
verdict, the precision per class and overall with Wilson 95% intervals, the
precision of the coarse question (stale, deliberate or acknowledged, citing
site inactive, unclear) and the confusion table. With --rows, each row also
gets the class later rules give it (``class_now``), to show what a change of
rules did to a sample that was scored before it.

The verdicts are reading-based; the classes are mechanical. Structural
checks of published text, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from collections import Counter
from pathlib import Path

CLASSES = ("a", "b", "c", "d", "e")
# The coarse question: is the citation stale, kept on purpose (deliberate or
# acknowledged), in a citing site that is itself inactive, or unclear?
COARSE = {"a": "stale", "b": "deliberate", "c": "deliberate", "d": "site inactive", "e": "unclear"}
DEFAULT_QUOTA = "a=16,b=14,c=8,d=4,e=8"
SEED = 20261215
DISCLAIMER = "Structural checks of published text. Not legal advice. Not an official version of New Zealand legislation."
# Citing instruments of the four development samples read while the rules
# were written (seeds 1001 to 1004 of the scratch script, 85 rows), by the
# first 40 characters of their titles as printed. All their rows are left
# out of the evaluation samples.
DEVELOPMENT = (
    "Taxation (Annual Rates for 2021–22, GST,", "Taxation (Annual Rates for 2024–25, Emer",
    "Te Uri o Hau Claims Settlement Act 2002", "Human Rights Review Tribunal Amendment R",
    "Department of Child, Youth and Family Se", "Anti-Money Laundering and Countering Fin",
    "Severe Weather Emergency Recovery (Auckl", "Crimes (Interception Warrants) Regulatio",
    "Exclusive Economic Zone and Continental ", "Teaching Council Amendment Rules 2023",
    "Taxation (Annual Rates, Foreign Superann", "Animal Products Regulations 2021", "Local Legislation Act 1953",
    "Dairy Industry Restructuring Amendment A", "Criminal Procedure (Transfer of Informat",
    "Taxation (Annual Rates for 2017–18, Empl", "United Nations Sanctions (Democratic Peo",
    "Mental Health (Compulsory Assessment and", "Fisheries (Central Area Commercial Fishi",
    "Maritime Transport (MARPOL Annex VI) Ame", "Financial Service Providers (Fees) Regul",
    "Family Proceedings Rules 1981", "Employment Relations Amendment Act 2018", "Diplomatic Privileges (IMCO) Order 1960",
    "Taxation (International Taxation, Life I", "Child Support Amendment Act 2021",
    "Oranga Tamariki (National Care Standards", "Westland National Park Bylaws 1981",
    "Climate Change (Synthetic Greenhouse Gas", "Summary Proceedings Amendment Act (No 2)",
    "Taxation Review Authorities Regulations ", "Co-operative Companies (Forms) Regulatio", "Building Act 2004",
    "Industrial and Provident Societies Regul", "Severe Weather Emergency Recovery (Clima",
    "Ngāti Rāhiri Tumutumu Claims Settlement ", "Queen Elizabeth II Memorial Day Act 2022",
    "Local Government Act 2002", "Criminal Records (Expungement of Convict", "Family Court Rules 2002",
    "Maori Purposes Act 1954", "Mutual Assistance in Criminal Matters Ac", "Diplomatic Privileges (WMO) Order 1959",
    "Telecommunications (New Regulatory Frame", "Accident Compensation Act 2001", "Local Legislation Act 1938",
    "Environmental Protection Authority Act 2", "Local Government Act 1974", "Government Superannuation Fund Act 1956",
    "Tax Administration Act 1994", "Resource Management Act 1991", "Agricultural Compounds and Veterinary Me",
    "Family Proceedings Act 1980", "Disabled Persons Community Welfare Act 1", "Major Events Management Act 2007",
    "KiwiSaver Act 2006", "Fisheries (Challenger Area Commercial Fi", "Commerce Act 1986", "Charities Act 2005",
    "Ngāti Mutunga Claims Settlement Act 2006", "Pitcairn Trials Act 2002", "Imports and Exports (Asbestos-containing",
    "Ngāti Kuri Claims Settlement Act 2015", "Land Transport (Infringement and Reminde",
    "Contract and Commercial Law Act 2017", "Social Security Act 2018", "Land Transport Act 1998",
    "Veterans' Support Regulations 2014", "Carter Observatory Act Repeal Act 2010",
    "Health and Safety at Work (Hazardous Sub", "Comprehensive and Progressive Agreement ",
    "Members of Parliament (Accommodation Ser", "Arms Act 2026", "Heretaunga Tamatea Claims Settlement Act",
)
FIELDS = ("list", "instrument_id", "instrument_title", "site", "site_status", "scope", "target_id", "target_status",
          "target", "text", "class", "rule", "cue", "excerpt", "headings", "evidence")


def key(row: dict) -> str:
    return f"{row['instrument_id']}#{row['ref_index']}#{row['list']}"


def wilson(correct: int, total: int, z: float = 1.96) -> list[float] | None:
    if not total:
        return None
    p = correct / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return [round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)]


def read_rows(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def draw(rows: list[dict], excluded_ids: set[str], quota: dict[str, int], seed: int) -> list[dict]:
    rng = random.Random(seed)
    taken: list[dict] = []
    used: set[str] = set()
    for cls in CLASSES:
        pool = sorted((row for row in rows if row["class"] == cls and row["instrument_id"] not in excluded_ids
                       and not (row.get("instrument_title") or "").startswith(DEVELOPMENT)), key=key)
        rng.shuffle(pool)
        picked = 0
        for row in pool:
            if picked == quota.get(cls, 0):
                break
            if row["instrument_id"] in used:
                continue
            used.add(row["instrument_id"])
            taken.append(row)
            picked += 1
    return taken


def precision_of(rows: list[dict], group, groups) -> dict:
    tally: dict[str, Counter] = {name: Counter() for name in groups}
    for row in rows:
        tally[group(row)][row["verdict"]] += 1
    out = {}
    for name in groups:
        total = sum(tally[name].values())
        out[name] = {"sampled": total, "correct": tally[name]["correct"],
                     "precision": round(tally[name]["correct"] / total, 3) if total else None,
                     "wilson95": wilson(tally[name]["correct"], total)}
    return out


def score(sample: dict, verdicts: dict, later: dict[str, dict] | None) -> dict:
    rows = sample["rows"]
    missing = [row["key"] for row in rows if row["key"] not in verdicts]
    if missing:
        raise SystemExit(f"no verdict for {len(missing)} rows, e.g. {missing[:3]}")
    for row in rows:
        verdict = verdicts[row["key"]]
        fits = verdict.get("fits") or [verdict["reading"]]
        if verdict["reading"] not in fits or not set(fits) <= set(CLASSES):
            raise SystemExit(f"{row['key']}: reading must be one of fits, fits must be classes")
        row["reading"] = verdict["reading"]
        row["fits"] = fits
        row["reason"] = verdict["reason"]
        row["judgment"] = bool(verdict.get("judgment"))
        row["verdict"] = "correct" if row["class"] in fits else "wrong"
        row["coarse_verdict"] = "correct" if COARSE[row["class"]] in {COARSE[f] for f in fits} else "wrong"
        row["verdict_evidence"] = "reading-based"
        if later is not None:
            now = later.get(row["key"])
            row["class_now"] = now["class"] if now else None
            row["rule_now"] = now["rule"] if now else None
    precision = precision_of(rows, lambda row: row["class"], CLASSES)
    correct = sum(row["verdict"] == "correct" for row in rows)
    precision["overall"] = {"sampled": len(rows), "correct": correct, "precision": round(correct / len(rows), 3),
                            "wilson95": wilson(correct, len(rows))}
    coarse_groups = tuple(dict.fromkeys(COARSE.values()))
    coarse = {}
    for name in coarse_groups:
        members = [row for row in rows if COARSE[row["class"]] == name]
        right = sum(row["coarse_verdict"] == "correct" for row in members)
        coarse[name] = {"sampled": len(members), "correct": right,
                        "precision": round(right / len(members), 3) if members else None,
                        "wilson95": wilson(right, len(members))}
    right = sum(row["coarse_verdict"] == "correct" for row in rows)
    coarse["overall"] = {"sampled": len(rows), "correct": right, "precision": round(right / len(rows), 3),
                         "wilson95": wilson(right, len(rows))}
    payload = dict(sample)
    payload["rows"] = rows
    payload["precision"] = precision
    # The sample is stratified, so its overall precision weighs each class by
    # its quota; weighing each class's precision by its share of the
    # population estimates the precision over all rows.
    population = sample.get("population") or {}
    weighed = [(population.get(cls, 0), precision[cls]["precision"]) for cls in CLASSES
               if precision[cls]["precision"] is not None]
    total = sum(n for n, _ in weighed)
    payload["population_weighted_precision"] = {
        "estimate": round(sum(n * p for n, p in weighed) / total, 3) if total else None,
        "population": population,
        "note": "each class's sample precision weighed by its share of the rows the sample was drawn from",
    }
    payload["coarse_precision"] = coarse
    payload["confusion"] = dict(sorted(Counter(
        f"{row['class']}->{row['class'] if row['verdict'] == 'correct' else row['reading']}" for row in rows).items()))
    payload["judgment_calls"] = dict(Counter(row["class"] for row in rows if row["judgment"]))
    if later is not None:
        payload["now"] = {
            "rows_file_classes": dict(sorted(Counter(row["class_now"] or "absent" for row in rows).items())),
            "agree_with_reading": sum(1 for row in rows if row["class_now"] in row["fits"]),
            "unchanged": sum(1 for row in rows if row["class_now"] == row["class"]),
            "note": "rows whose class the later rules changed were read before the change; their agreement is "
                    "not an unbiased measure of the later rules",
        }
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("draw")
    one.add_argument("rows", type=Path)
    one.add_argument("--pilot-norm", type=Path, required=True)
    one.add_argument("--exclude-sample", type=Path, action="append", default=[])
    one.add_argument("--seed", type=int, default=SEED)
    one.add_argument("--quota", default=DEFAULT_QUOTA)
    one.add_argument("-o", "--out", type=Path, required=True)
    two = sub.add_parser("score")
    two.add_argument("sample", type=Path)
    two.add_argument("verdicts", type=Path)
    two.add_argument("--rows", type=Path)
    two.add_argument("-o", "--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "draw":
        quota = {part.split("=")[0]: int(part.split("=")[1]) for part in args.quota.split(",")}
        rows = read_rows(args.rows)
        pilot_ids = {path.stem for path in args.pilot_norm.glob("*.json")}
        earlier: set[str] = set()
        for path in args.exclude_sample:
            with open(path, encoding="utf-8") as handle:
                earlier |= {row["instrument_id"] for row in json.load(handle)["rows"]}
        excluded = pilot_ids | earlier
        sample = draw(rows, excluded, quota, args.seed)
        payload = {
            "kind": "inactive-references-sample",
            "disclaimer": DISCLAIMER,
            "seed": args.seed,
            "quota": quota,
            "population": dict(sorted(Counter(row["class"] for row in rows).items())),
            "excluded": {"pilot_instruments": len(pilot_ids), "development_title_prefixes": len(DEVELOPMENT),
                         "earlier_sample_instruments": len(earlier),
                         "rows_left_out": sum(1 for row in rows if row["instrument_id"] in excluded
                                              or (row.get("instrument_title") or "").startswith(DEVELOPMENT))},
            "rows": [{"key": key(row), **{name: row.get(name) for name in FIELDS}} for row in sample],
        }
    else:
        with open(args.sample, encoding="utf-8") as handle:
            sample = json.load(handle)
        with open(args.verdicts, encoding="utf-8") as handle:
            verdicts = json.load(handle)
        later = {key(row): row for row in read_rows(args.rows)} if args.rows else None
        payload = score(sample, verdicts, later)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    rows = payload["rows"]
    print(json.dumps({"rows": len(rows), "by_class": dict(Counter(row["class"] for row in rows)),
                      "instruments": len({row["instrument_id"] for row in rows}),
                      "precision": payload.get("precision", {}).get("overall"),
                      "coarse": payload.get("coarse_precision", {}).get("overall")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
