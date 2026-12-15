"""Independent history census and identifier comparison. Structural checks only, not legal advice."""
import argparse
import gzip
import hashlib
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from contextlib import nullcontext
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.amend import (annual_key, chain_bindings, date_forms, folded, link_evidence, note_dates,
                         amended_address, monotonicity, provision_check, text, text_parent)
from verify.archives import extract, revision
from verify.chains import identify, series_keys
from verify.corpus import NOTICE, compare_reports, dump, pages
from verify.links import Index, enclosing, walk
from verify.pilot_review import history_vote
from verify.history_join import normal
from verify.review import python

REV = revision("3a6ed75")
DIGEST = "16e8eb3ae77afa6500f14dc465d5726dde72fee7c07fda725f64b7b42978a0a9"
ISSUES = {"missing provision", "missing subdivision", "label conflict", "ambiguous provision"}


def reference(corpus, archives, cache):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if not cache:
            extract(ROOT, folder, [REV], archives)
            cache = folder / "index.gz"
            python(folder / REV[:7], "tools/corpus_index.py", corpus.resolve() / "xml",
                   "--manifest", corpus.resolve() / "manifest.jsonl", "-o", cache)
        with gzip.open(cache) as stream:
            data = json.load(stream)["history"]
    if hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() != DIGEST:
        raise ValueError("Unexpected history comparison index")
    return data


def work_keys(index):
    keys = defaultdict(set)
    for work in index.metadata:
        m = re.fullmatch(r"(act_public|secondary-legislation_pco-drafted)_(\d{4})_(\d+[A-Za-z]*)", work)
        if m:
            keys["act" if m[1] == "act_public" else "secondary", m[2], m[3].lstrip("0") or "0"].add(work)
    return keys


def conflict_class(annual, holders, titles, keys):
    """Adjudicate only exact cross-series collisions. An absent href proves no owner."""
    if annual:
        series, year, number = annual
        if series == "P" and holders and holders == keys.get(("act", year, number)):
            return "private Act"
        secondary = keys.get(("secondary", year, number), set())
        if (series == "act" and len(secondary) == 1 and titles == secondary
                and (not holders or holders == secondary)):
            return "format variant"
    return "mismatch"


def targets(root):
    by_label, by_id = defaultdict(list), defaultdict(list)
    for n, stack, _, _, deletion, block in walk(root, {"prov", "item"}):
        if block:
            continue
        entry = (n, deletion)
        if n.get("id"):
            by_id[n.get("id")].append(entry)
        if text_parent(n):
            key = folded(text_parent(n))
            if enclosing(stack, "schedule") is not None:
                key = ("schedule", key)
            by_label[key].append(entry)
    if root.find("external-document") is not None and not by_label:
        by_label["external-document"] = True
    return by_label, by_id


def join_votes(astra, claude):
    for href in sorted(astra.keys() | claude.keys()):
        a, c = astra.get(href), claude.get(href)
        yield ("confirmed" if a == c else "Claude only" if not a else "Astra only" if not c
               else "different"), href, a, c


def build(corpus, out, archives=None, cache=None, ledger=None):
    index = Index(corpus)
    keys, old_keys = work_keys(index), series_keys(index)
    totals, names, classes, works, provisions = [Counter() for _ in range(5)]
    chronology = Counter()
    date_text = Counter()
    sl = Counter(match=0, mismatch=0, nowhere=0)
    unmatched, unmatched_notes, defects = Counter(), set(), []
    pending, votes, owner_votes = defaultdict(list), defaultdict(set), defaultdict(set)
    baseline = dict(number="matched by number", loaded_href="matched by href",
                    absent_title_and_number="missed", outside_series="local or private Act",
                    undetermined_title_only="title-only", undetermined_conflict="conflict")

    def issue(reason, site, **fields):
        defects.append(dict(reason=reason, **site, **fields))

    def record(name, ref, site, day):
        kind, work = link_evidence(index, keys, name, ref)
        classes[kind] += 1
        href = ref.get("href") if ref is not None else None
        if href:
            owner_votes[href].add(work)
        coverage = ("loaded" if work in index.files else
                    "metadata only" if work else "unresolved")
        works[coverage] += 1
        row = dict(**site, work=work, href=href, citation=text(ref), name=text(name))
        if ledger:
            print(json.dumps(dict(notice=NOTICE, **row, classification=kind, coverage=coverage),
                             ensure_ascii=False), file=ledger)
        if kind == "conflict":
            annual = annual_key(name)
            holders = {t.work for t in index.ids.get(href, ())}
            titles = index.titles.get(folded(text(name)), set())
            category = conflict_class(annual, holders, titles, keys)
            issue("work conflict", row, annual=annual, holders=sorted(holders),
                  title_works=sorted(titles), **{"class": category})
        elif kind == "missed" and annual_key(name):
            issue("missing work", row, annual=annual_key(name))
        if ref is None:
            return
        if work in index.files:
            pending[work].append((row, day))
        else:
            provisions[coverage] += 1

    for source, path in index.files.items():
        root = ET.parse(path).getroot()
        date_text.update(text(d) for d in root.iter("amendment-date"))
        events, ordinal, contained = defaultdict(list), 0, set()
        for note, stack, *_ in walk(root, {"history-note"}):
            ordinal += 1
            totals["notes"] += 1
            note_names, refs = list(note.iter("amending-leg")), list(note.iter("amending-provision"))
            contained.update(refs)
            totals["names"] += len(note_names)
            totals["without_name"] += not note_names
            totals["without_reference"] += not refs
            totals["history_references"] += len(refs)
            locator = note.get("id") or f"#{ordinal}"
            site = dict(source=source, note=locator, ordinal=ordinal, excerpt=text(note)[:220])
            vote = history_vote(note)
            for ref in refs:
                if ref.get("href"):
                    votes[ref.get("href")].add(vote)
                if vote and vote.startswith("SL "):
                    expected = "secondary-legislation_pco-drafted_" + vote[3:].replace("/", "_")
                    holders = {normal(t.work) for t in index.ids.get(ref.get("href"), ())}
                    sl["nowhere" if not holders else "match" if expected in holders else "mismatch"] += 1
            for name in note_names:
                if text(name) and folded(text(name)) not in index.titles:
                    unmatched_notes.add((source, ordinal))
                    unmatched[baseline[identify(index, old_keys, name, note)[1]]] += 1
                bound = refs if len(note_names) == 1 else (
                    [refs[note_names.index(name)]] if len(refs) == len(note_names) else [])
                evidence = {link_evidence(index, keys, name, r)[0] for r in bound or [None]}
                names[next(iter(evidence)) if len(evidence) == 1 else "conflict"] += 1
            days = note_dates(note)
            totals["undated"] += not days
            totals["multiple_dates"] += len(days) > 1
            address = amended_address(note)
            anchor = next((a for a in reversed(stack) if a.tag in {"prov", "item", "part", "schedule", "body"}), root)
            if address and len(days) == 1:
                key = (anchor, address)
                events[key].append((days[0], site))
            else:
                totals["date_not_comparable"] += 1
            for name, ref in chain_bindings(note_names, refs):
                record(name, ref, site, days[0] if len(days) == 1 else None)
        for (_, address), chain in events.items():
            if len(chain) == 1:
                chronology["singleton"] += 1
                continue
            totals["date_comparisons"] += len(chain) - 1
            order, turns = monotonicity(chain)
            chronology[order] += 1
            for i in turns:
                day, site = chain[i]
                issue("date inversion", site, day=day, address=address,
                      sequence=[[d, item["note"]] for d, item in chain])
        for i, ref in enumerate(root.iter("amending-provision"), 1):
            if ref not in contained:
                totals["outside_history"] += 1
                record(None, ref, dict(source=source, note=None, ordinal=i, excerpt=text(ref)[:220]), None)

    for work, requests in sorted(pending.items()):
        lookup = targets(ET.parse(index.files[work]).getroot())
        for row, day in requests:
            status, ident = provision_check(*lookup, row["href"], row["citation"], day)
            provisions[status] += 1
            if status in ISSUES:
                issue(status, row, target=ident)
    if (sum(names.values()) != totals["names"] or
            sum(provisions.values()) != totals["history_references"] + totals["outside_history"]):
        raise ValueError("Unaccounted name or provision")
    files = len(index.files)
    del pending, index
    # Freeze the independent votes before reading any Claude history.
    astra = {key: next(iter(values)) for key, values in votes.items() if len(values) == 1 and None not in values}
    claude = reference(corpus, archives, cache)
    rows = list(join_votes(astra, claude))
    decisions = Counter(r[0] for r in rows)
    reconciliation = dict(revision=REV, sha256=DIGEST, claude=len(claude), astra=len(astra),
                          unique_pairs={"Claude": len(claude) - decisions["confirmed"],
                                        "Astra": len(astra) - decisions["confirmed"]},
                          sl_links=sl, outcomes=decisions, columns=["result", "href", "Astra identifier", "Claude identifier"],
                          pages=pages(out, "amend-links", rows))
    reconciliation["confirmed_without_unanimous_owner"] = sum(
        kind == "confirmed" and (None in owner_votes[href] or len(owner_votes[href]) != 1)
        for kind, href, *_ in rows)
    defects.sort(key=lambda r: (r["reason"], r["source"], r["ordinal"]))
    result = dict(files=files,
                  amendment_date_elements=sum(date_text.values()), date_forms=list(date_forms(date_text)),
                  totals=totals, chronology=chronology, names=names, links=classes, work_coverage=works,
                  provisions=provisions, unmatched=dict(notes=len(unmatched_notes), names=unmatched),
                  reconciliation=reconciliation, defects=Counter(r["reason"] for r in defects),
                  work_conflicts={group: Counter(r["class"] for r in defects
                                                if r["reason"] == "work conflict"
                                                and (present is None or bool(r["holders"]) == present))
                                  for group, present in [("all", None), ("with_holder", True),
                                                         ("without_holder", False)]},
                  defect_pages=pages(out, "amend-defects", defects))
    dump(out / "amend.json", result)
    print(NOTICE, totals, result["defects"], decisions)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--archives", type=Path)
    ap.add_argument("--index", type=Path, help="optional pinned 3a6ed75 gzip index")
    ap.add_argument("--out", type=Path, default=ROOT / "results/astra")
    ap.add_argument("--ledger", type=Path, help="optional complete local JSONL")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    with (args.ledger.open("w", encoding="utf8") if args.ledger else nullcontext()) as stream:
        if args.check:
            with tempfile.TemporaryDirectory() as tmp:
                build(args.corpus, Path(tmp), args.archives, args.index, stream)
                compare_reports(Path(tmp), args.out, "amend")
        else:
            build(args.corpus, args.out, args.archives, args.index, stream)


if __name__ == "__main__":
    main()
