#!/usr/bin/env python3
"""Reconcile the dated identifier findings at 6094348 with Astra's XML link evidence."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.amend import annual_key, chain_bindings, folded, link_evidence, note_dates, parse_day, text
from verify.amendments import work_keys
from verify.archives import revision
from verify.corpus import NOTICE, dump
from verify.extract import identifiers
from verify.links import Index

RESULTS = ROOT / "results/astra"


def read(path):
    return json.loads(path.read_bytes())


def selection(binding):
    claude = {r["note_id"]: r for r in binding["identifier_mismatch"]}
    audit = {r["note_id"]: r["after"] for r in binding["audit_rows"]}
    defects = {}
    for page in read(RESULTS / "amend.json")["defect_pages"]:
        for row in read(RESULTS / page)["rows"]:
            if row["reason"] == "work conflict" and (not row["holders"] or row["note"] in claude):
                if row["note"] in defects:
                    raise ValueError("Repeated conflict locator")
                defects[row["note"]] = row
    wanted = claude.keys() | defects.keys()
    works = defaultdict(set)
    for page in sorted(RESULTS.glob("timeline-rows-*.json")):
        for work, note, *_ in read(page)["rows"]:
            if note in wanted:
                works[work].add(note)
    if sum(map(len, works.values())) != len(wanted):
        raise ValueError("Ambiguous or missing note ID")
    return claude, audit, defects, works


def outcome(note, defect, claim, in_history, loaded):
    if claim:
        if defect:
            return "with holder" if defect["holders"] else "shared no-holder mismatch"
        return "number alone" if claim["amending_leg"] else "no tagged name or link"
    if defect["class"] == "format variant":
        return "format variant"
    if not in_history:
        return "outside host provision histories"
    if not note_dates(note):
        return "no day"
    codes = identifiers(note)
    if not codes:
        return "no identifier"
    if len(codes) > 1:
        return "several identifiers"
    if not loaded:
        return "identifier outside corpus"
    raise ValueError("Unexplained no-holder difference " + note.get("id"))


def compare(corpus, binding, norm):
    claude, audit, defects, works = selection(binding)
    index = Index(corpus)
    keys = work_keys(index)
    rows = []
    for work in sorted(works):
        root = ET.parse(index.files[work]).getroot()
        doc = read(norm / (root.get("id") + ".json"))
        if doc["source_path"] != index.files[work].name:
            raise ValueError("Wrong normalized input")
        history = {n["id"] for p in doc["provisions"] for n in p["history"]}
        for note in root.iter("history-note"):
            ident = note.get("id")
            if ident not in works[work]:
                continue
            defect, claim = defects.get(ident), claude.get(ident)
            names = list(note.iter("amending-leg"))
            links = list(note.iter("amending-provision"))
            pairs = chain_bindings(names, links) or [(None, None)]
            if defect:
                pairs = [(n, r) for n, r in pairs if text(n) == defect["name"] and
                         (r.get("href") if r is not None else None) == defect["href"]]
            (name, ref), = pairs
            href = ref.get("href") if ref is not None else None
            holders = sorted({t.work for t in index.ids.get(href, ())})
            numbered = sorted(keys.get(annual_key(name), ()))
            loaded = sorted(w for w in numbered if w in index.files)
            decision, target = link_evidence(index, keys, name, ref)
            if bool(defect) != (decision == "conflict") or (defect and holders != defect["holders"]):
                raise ValueError("Changed Astra evidence " + ident)
            if claim:
                if (claim["note_identifier"] not in identifiers(note) or ident not in history
                        or claim["amending_leg"] != (text(name) or None)
                        or (claim["link_holder_work_id"] and claim["link_holder_work_id"] not in holders)):
                    raise ValueError("Claude claim does not join " + ident)
            reason = outcome(note, defect, claim, ident in history, loaded)
            rows.append(dict(source=work, note=ident, reason=reason, decision=decision, bound=target,
                             identifiers=identifiers(note), title=text(name) or None, href=href, holders=holders,
                             numbered=numbered, loaded=loaded, dates=note_dates(note), assent_change=audit.get(ident),
                             title_hits=sorted(index.titles.get(folded(text(name)), ())) if text(name) else [],
                             claude=claim and claim["against"], identifier_title=claim and claim["identifier_title"]))
    if Counter(r["note"] for r in rows) != Counter(claude.keys() | defects.keys()):
        raise ValueError("Source population mismatch")
    dates = [r for r in read(RESULTS / "amend.json")["date_forms"] if "(applying " in r["text"]]
    for row in dates:
        day, mode = parse_day(row["text"])
        if (str(day), mode) != (row["day"], row["mode"]):
            raise ValueError("Date inventory changed")
    return dict(revision=revision("6094348"), totals=Counter(r["reason"] for r in rows),
                assent_removed=Counter(r["reason"] for r in rows if r["assent_change"]),
                dates=dates, rows=rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("chain_binding", type=Path)
    ap.add_argument("normalized", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True)
    args = ap.parse_args()
    result = compare(args.corpus, read(args.chain_binding), args.normalized)
    dump(args.out, result)
    print(NOTICE, result["totals"])
