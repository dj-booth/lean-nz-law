"""Amendment dates and deletion evidence. Structural checks only, never legal advice."""
import argparse
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.amend import (amended_address, chain_bindings, deletion_result, deletion_subject,
                         folded, iso, link_evidence, monotonicity, note_dates, text,
                         text_parent, work_dates)
from verify.amendments import work_keys
from verify.corpus import NOTICE, compare_reports, dump, pages
from verify.links import DELETED, Index, walk
from verify.history_join import pilot_join

DATES = ("assent", "signed", "first.valid", "commencement")
SUBJECTS = {"prov", "item", "schedule", "part", "subpart", "subprov", "label-para"}


def describe(note, address, stack):
    """Use full note wording, but only the amended address for heading cues."""
    words = folded(text(note))
    retrospective = bool(re.search(r"\b(?:with effect on|applying for)\b", words))
    if re.search(r"\b(?:heading|crosshead|crossheading|subheading)\b", address):
        kind = "heading"
    elif re.match(r"schedule\b", address) or any(a.tag == "schedule" for a in stack):
        kind = "schedule"
    else:
        kind = "section"
    return retrospective, kind, bool(re.search(r"\bwith effect\b", words))


def timing(day, dates):
    """Do not treat absent dates, missing works or multi-date notes as passes."""
    if not dates:
        return "no work"
    if not day:
        return "no single date"
    return tuple("unknown" if not dates[k] else "before" if day < dates[k] else
                 "same" if day == dates[k] else "after" for k in DATES)


def scan(root):
    """Keep the E3 chronology key and document order, including non-host notes."""
    chains, replacements = defaultdict(list), defaultdict(list)
    events, marked, inherited, linked = [], {}, set(), set()
    as_at = root.get("date.as.at") if iso(root.get("date.as.at")) else None
    for node, stack, _, embedded, deleted, block in walk(root, SUBJECTS | {"history-note"}):
        if node.tag != "history-note":
            if node.get("deletion-status") in DELETED and not block:
                marked[node] = len(marked) + 1
            if deleted in DELETED and not node.get("deletion-status"):
                inherited.add(node)
            continue
        days = note_dates(node)
        day = days[0] if len(days) == 1 else None
        address = amended_address(node)
        retro, kind, effect = describe(node, address, stack)
        anchor = next((a for a in reversed(stack) if a.tag in {"prov", "item", "part", "schedule", "body"}), root)
        op = folded(text(node.find("amending-operation")))
        subject = deletion_subject(node, stack)
        if subject is not None and day and op.startswith(("inserted", "replaced", "added", "substituted", "re-enacted")):
            replacements[subject].append(day)
        event = dict(node=node, note=node.get("id") or "#" + str(len(events)+1), day=day, op=op,
                     subject=subject, retrospective=retro, address_kind=kind, with_effect=effect,
                     order="uncompared", turn=False, embedded=embedded)
        events.append(event)
        if day and address:
            chains[anchor, address].append((day, event))
    orders = Counter()
    for chain in chains.values():
        order, turns = monotonicity(chain) if len(chain) > 1 else ("singleton", [])
        orders[order] += 1
        for i, (_, event) in enumerate(chain):
            event.update(order=order, turn=i in turns)
    for event in events:
        subject = event["subject"]
        status = deletion_result(event["op"], subject, subject in inherited,
                                 event["day"], as_at, replacements.get(subject, ()))
        event["deletion"] = status
        if status and subject is not None and not event["embedded"]:
            linked.add(subject)
    return events, orders, [(n, pos) for n, pos in marked.items() if n not in linked], len(marked)


def build(corpus, out, pilot, archives=None, cache=None):
    index = Index(corpus)
    keys = work_keys(index)
    dates, calendar, sources = {}, [], Counter()
    for work, path in index.files.items():
        root = ET.parse(path).getroot()
        fields, evidence = work_dates(root)
        dates[work] = fields
        sources.update(k for k, v in fields.items() if v)
        sources["conflicting commencement"] += len(evidence) > 1
        if fields["commencement"] and fields["first.valid"]:
            sources["commencement differs from first.valid"] += fields["commencement"] != fields["first.valid"]
        calendar.append([work, *fields.values(), evidence])
    print(NOTICE, sources, flush=True)
    identifiers = {work: i for i, work in enumerate(dates)}
    rows, missing, examples = [], [], []
    totals, orders, deletions, unmatched, flags, coverage = [Counter() for _ in range(6)]
    missing_reasons = Counter()
    comparisons = {k: Counter() for k in DATES}
    breakdown = {k: {group: Counter(heading=0, section=0, schedule=0)
                     for group in ("retrospective", "other")}
                 for k in (*DATES, "date inversion", "assent review")}
    for work, path in index.files.items():
        root = ET.parse(path).getroot()
        events, chronology, unlinked, marked = scan(root)
        orders.update(chronology)
        totals.update(notes=len(events), marked=marked, no_matched_note=len(unlinked))
        for n, pos in unlinked:
            unmatched[n.tag] += 1
            notes = n.findall("./notes/history/history-note")
            related = [h for h in notes if folded(text(h.find("amending-operation"))).split(" ", 1)[0] in DELETED]
            reason = "other deletion address" if related else "other history" if notes else "no direct history"
            missing_reasons[reason] += 1
            missing.append([work, n.get("id"), n.tag, text_parent(n), n.get("deletion-status"), pos, reason,
                            related[0].get("id") if related else None])
        for event in events:
            node, day = event["node"], event["day"]
            deletion = event["deletion"]
            retro, address = event["retrospective"], event["address_kind"]
            group = "retrospective" if retro else "other"
            if event["turn"]:
                breakdown["date inversion"][group][address] += 1
            if deletion:
                deletions[deletion] += 1
            totals["turns"] += event["turn"]
            totals["no_note_id"] += not node.get("id")
            refs, names = list(node.iter("amending-provision")), list(node.iter("amending-leg"))
            totals["history_refs"] += len(refs)
            bound = chain_bindings(names, refs) or [(None, None)]
            for i, (name, ref) in enumerate(bound, 1):
                href = ref.get("href") if ref is not None else None
                kind, target = link_evidence(index, keys, name, ref)
                relation = timing(day, dates.get(target))
                early = []
                if isinstance(relation, tuple):
                    coverage["compared"] += 1
                    for key, result in zip(DATES, relation):
                        comparisons[key][result] += 1
                        if result == "before":
                            early.append(key)
                            breakdown[key][group][address] += 1
                else:
                    coverage[relation] += 1
                key = [work, event["note"], href]
                flags.update(early)
                review = "assent" in early and not event["with_effect"]
                if review:
                    breakdown["assent review"][group][address] += 1
                rows.append([*key, i, day, identifiers.get(target), event["order"],
                             int(event["turn"]), deletion, retro, address, early])
                if set(early) - {"first.valid"} or deletion in {"unmarked", "different status"}:
                    subject = event["subject"]
                    examples.append([*key, i, target or kind, text(node)[:180],
                                     subject.get("id") if subject is not None else None, retro, address, review])
    old = json.loads((ROOT / "results/astra/amend.json").read_bytes())
    if (orders != old["chronology"] or totals["turns"] != old["defects"]["date inversion"]
            or totals["notes"] != old["totals"]["notes"] or totals["history_refs"] != old["totals"]["history_references"]):
        raise ValueError("Changed E3 note population or date order")
    primary = ("work", "note_id", "href", "binding")
    report = dict(files=len(dates), totals=totals, calendar=sources, chronology=orders, deletions=deletions,
                  missing_by_kind=unmatched, missing_reasons=missing_reasons, rows=len(rows), coverage=coverage, comparisons=comparisons,
                  earlier_than=flags, by_wording_and_address=breakdown,
                  interpretation="Earlier dates count bindings. Inversions count notes in source order. "
                  "Both are descriptive. Review dates before the amending work’s assent without ‘with effect’.",
                  retrospective_rule="Full note contains ‘with effect on’ or ‘applying for’.")
    report["pilot"] = pilot_join(corpus, pilot, index, rows, archives, cache)
    for family, columns, data in (
        ("dates", ("work", *DATES, "commencement_evidence"), calendar),
        ("rows", (*primary, "day", "target_date_row_zero_based", "order", "turn", "deletion", "retrospective", "address_kind", "before"), rows),
        ("missing", ("work", "id", "kind", "label", "status", "marked_ordinal", "reason", "related_note"), missing),
        ("examples", (*primary, "target_or_reason", "excerpt", "subject_id", "retrospective", "address_kind", "assent_review"), examples)):
        report[family + "_table"] = dict(columns=columns, count=len(data), pages=pages(out, "timeline-" + family, data))
    dump(out / "timeline.json", report)
    print(NOTICE, totals, orders, deletions, coverage, flags, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "results/astra")
    parser.add_argument("--pilot-xml", type=Path)
    parser.add_argument("--archives", type=Path)
    parser.add_argument("--index", type=Path, help="optional verified 79fb26a corpus index")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    options = (args.pilot_xml or args.corpus.parent / "pilot/xml", args.archives, args.index)
    if args.check:
        with tempfile.TemporaryDirectory() as tmp:
            build(args.corpus, Path(tmp), *options)
            compare_reports(Path(tmp), args.out, "timeline")
    else:
        build(args.corpus, args.out, *options)


if __name__ == "__main__":
    main()
