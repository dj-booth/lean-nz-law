"""Mutations of real XML for the amendment-chain checks (backlog B5).

The brief (B5): "point an amending-provision href at a fake id; remove a
repeal history note; move a date before assent. Report the detection
table." Each mutation is made in the XML of a real corpus instrument, one
at a time on a fresh copy, and the instrument then goes through the
report's own path: ``parse_instrument``, then ``defect_lists`` with the
corpus id index (``tools/corpus_index.py``, which records root dates). Two
lists are compared with the unmutated run: ``amendment_faults`` (the
history-link check, ``faults.amendment_links``) and
``amendment_chain_findings`` (``nzlaw.chains``).

  C0  control: the XML parsed, written back unchanged and parsed again.
      Neither list may change.
  C1  fake link: a history note's amending-provision href is set to an id
      of PCO shape that no corpus file carries ("DLM9000000nn"). Expected:
      one new amendment-link fault at that link, "dangling: ...".
      Picked: notes with exactly one amending-provision link and exactly
      one instrument identifier, whose work is in the corpus, and whose
      link has one host holder in the corpus index, in that same work. So
      the link resolves before the mutation, and the note names an
      instrument the corpus holds.
  C2  repeal note removed: the history note that records a provision's
      repeal (or revocation or expiry) is taken out of the XML. Expected:
      one new "deleted-unrecorded" row for the provision.
      Picked: provisions (prov) in the body whose own deletion-status is
      repealed, revoked or expired, with no ancestor marked deleted, whose
      history holds exactly one note with a deleting operation; that note
      records one event and names the provision itself ("Section 12", or a
      bare "Repealed, ..."). No other note in the instrument with a deleting
      operation may sit in or above the provision, name its label, or name
      a range, list, Part or schedule. These conditions are read from the
      XML, not from the check, so the expected row does not depend on the
      code tested.
  C3  date before assent: the note's amendment-date is set to the day
      before its amending instrument's assent (an Act) or signature
      (secondary legislation). Expected: one new "assent" or "signature"
      row for the note, at that date.
      Picked: notes with one event and one amendment-date, no "with effect"
      words, that the chain check's own binder (``_Dates.amending``) binds to
      a corpus instrument with that date, and that are not already before
      it. The binder picks the instrument; the mutation tests the date
      reading and the comparison.
  C3= boundary: the same note's date set to the assent or signature day
      itself. Expected: no assent or signature row for the note.

"Caught" means every expected row is new (C3=: no such row). "Exact"
means nothing else changed either. Other new or gone rows are listed as
side effects: for instance a fake link no longer bears out the note's
identifier, so the binder may report an identifier-mismatch. Rows about a
removed note go with it; that is expected, not a side effect.

Instruments: a seeded shuffle of the corpus Acts and of its secondary
legislation, read in turn (Act, secondary, ...), until every case has
``--target`` applications or ``--max-instruments`` have been read. Each
instrument gives up to ``--per-case`` picks per case, drawn with the same
seed.

usage: chain_mutation.py OUT_JSON --index IDS_JSON_GZ --corpus-xml DIR [--seed S] [--per-case N]
                         [--target N] [--max-instruments N]

Offline; reads local XML only. Structural checks of published text, not
legal advice. Not an official version.
"""

from __future__ import annotations

import argparse
import datetime
import json
import random
import re
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from nzlaw.chains import MONTHS, _Dates, event_dates, iso_date, note_events  # noqa: E402
from nzlaw.corpus import HOST, CorpusIds, identifier_work_id, normal_work_id, work_id_of  # noqa: E402
from nzlaw.faults import defect_lists  # noqa: E402
from nzlaw.parse_xml import parse_history_note, parse_instrument  # noqa: E402

CASES = ("C0", "C1", "C2", "C3", "C3=")
SERIES = ("act-public", "secondary-legislation-pco-drafted")
DELETION_STATUSES = {"repealed", "revoked", "expired"}
DELETING = ("repealed", "revoked", "expired", "spent", "omitted", "impliedly repealed")
KIND = r"(?:Section|Regulation|Rule|Clause|Bylaw|Article|Order|Form)"
BARE = re.compile(r"(?:Repealed|Revoked|Expired)\b")
# A name that may cover more than one provision: a range, a list, a Part
# or a schedule.
WIDE = re.compile(r" to |[-–—,&]| and |\bParts?\b|\bSchedules?\b", re.IGNORECASE)


def serialise(root) -> bytes:
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="utf-8")


def lists_of(xml: bytes, name: str, corpus) -> tuple[list[dict], list[dict], dict]:
    document = parse_instrument(xml, name, classification="pco")
    lists = defect_lists([document], corpus=corpus, with_non_operative=False)
    return lists["amendment_faults"], lists["amendment_chain_findings"], document


def link_key(row: dict) -> tuple:
    # Not ref_index: removing a note renumbers the references after it.
    return ("link", row["site"], row["target_id"], row["reason"])


def chain_key(row: dict) -> tuple:
    return ("chain", row["check"], row.get("holder_id"), row["holder_path"], row.get("note_id"),
            row.get("compared_date"), row.get("event"), row.get("named_path"))


def keys(links: list[dict], chains: list[dict]) -> Counter:
    return Counter([link_key(row) for row in links] + [chain_key(row) for row in chains])


def day_text(day: datetime.date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def deleting(note: dict) -> bool:
    events = note.get("events") or [note]
    return any((event.get("amending_operation") or "").lower().startswith(DELETING) for event in events)


def link_candidates(document: dict, root, corpus) -> list[dict]:
    position = {el: index for index, el in enumerate(root.iter())}
    refs = {ref["order"]: (index, ref) for index, ref in enumerate(document["refs"])
            if ref["kind"] == "amending-provision" and ref.get("block") == "history"
            and ref.get("in_history_note") is not False}
    out = []
    for note in root.iter("history-note"):
        links = list(note.iter("amending-provision"))
        if len(links) != 1 or not note.get("id"):
            continue
        found = refs.get(position[links[0]])
        if found is None:
            continue
        ref_index, ref = found
        if ref["href"] != links[0].get("href"):
            raise ValueError(f"reference order does not match the XML at {note.get('id')}")
        identifiers = ref.get("note_identifiers") or []
        if len(identifiers) != 1:
            continue
        work = normal_work_id(identifier_work_id(identifiers[0]) or "")
        if not work or not corpus.has_work(work):
            continue
        holders = {normal_work_id(holder["work_id"]) for holder in corpus.holders(ref["href"] or "")
                   if holder["class"] == HOST}
        if holders != {work}:
            continue
        out.append({"note_id": note.get("id"), "order": position[links[0]], "ref_index": ref_index,
                    "site": ref["site"], "href": ref["href"], "identifier": identifiers[0], "named_work_id": work})
    return out


def deletion_candidates(document: dict, root) -> list[dict]:
    parents = {child: parent for parent in root.iter() for child in parent}
    by_id: dict[str, ET.Element] = {}
    for el in root.iter():
        if el.get("id"):
            by_id.setdefault(el.get("id"), el)
    notes = [(el, parse_history_note(el)) for el in root.iter("history-note")]
    deleting_notes = [(el, note) for el, note in notes if deleting(note)]

    def ancestors(el) -> list:
        out = []
        while el in parents:
            el = parents[el]
            out.append(el)
        return out

    out = []
    for record in document["provisions"]:
        if record["kind"] != "prov" or record["ctx"] != "body" or record.get("deletion_status") not in DELETION_STATUSES:
            continue
        prov = by_id.get(record["id"] or "")
        if prov is None or prov.tag != "prov":
            continue
        above = ancestors(prov)
        if any(el.get("deletion-status") for el in above):
            continue
        own = [note for note in record.get("history") or [] if deleting(note)]
        if len(own) != 1 or own[0].get("events") or not own[0].get("id"):
            continue
        note = own[0]
        label = record.get("label") or ""
        name = note.get("amended_provision")
        if name is None:
            if not BARE.match(note.get("raw") or ""):
                continue
        elif not re.fullmatch(KIND + r" " + re.escape(label), name, flags=re.IGNORECASE):
            continue
        element = by_id.get(note["id"])
        if element is None or element.tag != "history-note":
            continue
        token = re.compile(r"(?<![0-9A-Za-z])" + re.escape(label) + r"(?![0-9A-Za-z])")
        inside = set(prov.iter())
        clear = True
        for other, parsed in deleting_notes:
            if other is element:
                continue
            holder = parents.get(parents.get(other))
            other_name = parsed.get("amended_provision") or ""
            if other in inside or holder in above or token.search(other_name) or WIDE.search(other_name):
                clear = False
                break
        if not clear:
            continue
        link = next(iter(element.iter("amending-provision")), None)
        # As the row has it: a record with no id has holder_id None.
        out.append({"provision_id": record["id"] or None, "holder_path": f"{record['ctx']}:{'/'.join(record['path'])}",
                    "label": label, "deletion_status": record["deletion_status"], "note_id": note["id"],
                    "note": note.get("raw"), "link_href": link.get("href") if link is not None else None})
    return out


def date_candidates(document: dict, root, corpus, name: str) -> list[dict]:
    dates = _Dates(corpus)
    citing_work = normal_work_id(work_id_of(Path(name)))
    elements = {}
    for el in root.iter("history-note"):
        if el.get("id"):
            elements.setdefault(el.get("id"), el)
    out = []
    for record in document["provisions"]:
        for note in record.get("history") or []:
            if note.get("events") or not note.get("amendment_date") or not note.get("id"):
                continue
            if "with effect" in (note.get("raw") or ""):
                continue
            element = elements.get(note["id"])
            if element is None or len(list(element.iter("amendment-date"))) != 1:
                continue
            event = note_events(note)[0]
            days = event_dates(event)
            if len(days) != 1:
                continue
            found = dates.amending(event, citing_work)
            entry = found["entry"]
            if entry is None:
                continue
            kind = "assent" if entry["kind"] == "act" else "signature"
            made = iso_date((entry.get("dates") or {}).get("assent" if kind == "assent" else "signed"))
            if made is None or days[0] < made:
                continue
            out.append({"note_id": note["id"], "provision_id": record["id"] or None,
                        "holder_path": f"{record['ctx']}:{'/'.join(record['path'])}", "kind": kind,
                        "made": made.isoformat(), "note_date": days[0].isoformat(),
                        "amending_work_id": entry["work_id"], "found_by": found["how"]})
    return out


def fake_ids(corpus, document: dict):
    taken = {target.get("id") for target in document.get("targets") or []}
    number = 0
    while True:
        number += 1
        candidate = f"DLM9{number:08d}"
        if candidate not in corpus and candidate not in taken:
            yield candidate


def run_instrument(path: Path, corpus, seed: int, per_case: int, fakes_from) -> dict:
    raw = path.read_bytes()
    name = path.name
    started = time.time()
    base_links, base_chains, document = lists_of(raw, name, corpus)
    base = keys(base_links, base_chains)
    root = ET.fromstring(raw)
    control_links, control_chains, _ = lists_of(serialise(root), name, corpus)
    control = keys(control_links, control_chains) == base
    fakes = fakes_from(corpus, document)
    pools = {
        "C1": link_candidates(document, root, corpus),
        "C2": deletion_candidates(document, root),
        "C3": date_candidates(document, root, corpus, name),
    }
    picks = {case: random.Random(f"{seed}:{name}:{case}").sample(pool, min(per_case, len(pool)))
             for case, pool in pools.items()}
    runs = [{"case": "C0", "caught": control, "exact": control,
             "result": "unchanged" if control else "the round trip changed the lists"}]

    def compare(case: str, mutated_root, item: dict, expected: Counter, expected_gone: set,
                forbidden=None) -> dict:
        links, chains, _ = lists_of(serialise(mutated_root), name, corpus)
        after = keys(links, chains)
        new = after - base
        gone = base - after
        if forbidden is not None:
            caught = not any(forbidden(key) for key in after)
            other_new = new
        else:
            caught = all(new[key] >= count for key, count in expected.items())
            other_new = new - expected
        other_gone = Counter({key: count for key, count in gone.items() if key not in expected_gone})
        side = sorted({"amendment-link" if key[0] == "link" else key[1] for key in list(other_new) + list(other_gone)})
        return {"case": case, **item, "caught": caught, "exact": caught and not other_new and not other_gone,
                "new": sum(new.values()), "gone": sum(gone.values()),
                "side_effects_new": [list(key) for key in sorted(other_new)],
                "side_effects_gone": [list(key) for key in sorted(other_gone)],
                "side_effect_checks": side}

    for item in picks["C1"]:
        mutated = ET.fromstring(raw)
        element = list(mutated.iter())[item["order"]]
        fake = next(fakes)
        element.set("href", fake)
        expected_reason = "dangling: the instrument the note names is {} and carries no element with this id".format(
            "loaded" if item["named_work_id"] == normal_work_id(work_id_of(Path(name))) else "in the corpus")
        expected = Counter({("link", item["site"], fake, expected_reason): 1})
        runs.append(compare("C1", mutated, {**item, "fake_id": fake, "expected_reason": expected_reason},
                            expected, set()))
    for item in picks["C2"]:
        mutated = ET.fromstring(raw)
        parents = {child: parent for parent in mutated.iter() for child in parent}
        element = next(el for el in mutated.iter("history-note") if el.get("id") == item["note_id"])
        history = parents[element]
        history.remove(element)
        removed_history = False
        if len(history) == 0 and not (history.text or "").strip():
            parents[history].remove(history)
            removed_history = True
        expected = Counter({("chain", "deleted-unrecorded", item["provision_id"], item["holder_path"], None, None,
                             None, None): 1})
        expected_gone = {key for key in base if (key[0] == "chain" and key[4] == item["note_id"])
                         or (key[0] == "link" and item["link_href"] and key[2] == item["link_href"])}
        runs.append(compare("C2", mutated, {**item, "history_element_removed": removed_history}, expected,
                            expected_gone))
    as_at = iso_date(document.get("date_as_at"))
    for item in picks["C3"]:
        made = datetime.date.fromisoformat(item["made"])
        for case, day in (("C3", made - datetime.timedelta(days=1)), ("C3=", made)):
            mutated = ET.fromstring(raw)
            note = next(el for el in mutated.iter("history-note") if el.get("id") == item["note_id"])
            date = next(note.iter("amendment-date"))
            for child in list(date):
                date.remove(child)
            date.text = day_text(day)
            expected = Counter({("chain", item["kind"], item["provision_id"], item["holder_path"], item["note_id"],
                                 day.isoformat(), None, None): 1})
            # A note dated after the version's as-at date had an
            # after-version row; its new, earlier date ends it.
            moved = {key for key in base if key[0] == "chain" and key[1] == "after-version" and key[4] == item["note_id"]
                     and (as_at is None or day <= as_at)}
            if case == "C3":
                runs.append(compare(case, mutated, {**item, "set_to": day.isoformat()}, expected, moved))
            else:
                runs.append(compare(case, mutated, {**item, "set_to": day.isoformat()}, Counter(), moved,
                                    forbidden=lambda key, note_id=item["note_id"]: key[0] == "chain"
                                    and key[1] in {"assent", "signature"} and key[4] == note_id))
    return {"file": name, "title": document["title"], "control_unchanged": control,
            "candidates": {case: len(pool) for case, pool in pools.items()},
            "base_rows": {"amendment_faults": len(base_links), "amendment_chain_findings": len(base_chains)},
            "seconds": round(time.time() - started, 1), "runs": runs}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path)
    parser.add_argument("--index", type=Path, required=True, help="corpus id index (tools/corpus_index.py)")
    parser.add_argument("--corpus-xml", type=Path, required=True, help="the corpus xml folder")
    parser.add_argument("--seed", type=int, default=20261217)
    parser.add_argument("--per-case", type=int, default=2)
    parser.add_argument("--target", type=int, default=40)
    parser.add_argument("--max-instruments", type=int, default=120)
    args = parser.parse_args()
    corpus = CorpusIds.load(args.index)
    queues = []
    for number, series in enumerate(SERIES):
        files = sorted((args.corpus_xml / series).glob("*.xml"))
        random.Random(args.seed + number).shuffle(files)
        queues.append(files)
    order = [queue[i] for i in range(max(len(q) for q in queues)) for queue in queues if i < len(queue)]
    instruments = []
    table = {case: {"applied": 0, "caught": 0, "exact": 0} for case in CASES}
    for path in order:
        if len(instruments) >= args.max_instruments:
            break
        if all(table[case]["applied"] >= args.target for case in ("C1", "C2", "C3")):
            break
        result = run_instrument(path, corpus, args.seed, args.per_case, fake_ids)
        instruments.append(result)
        for run in result["runs"]:
            row = table[run["case"]]
            row["applied"] += 1
            row["caught"] += int(run["caught"])
            row["exact"] += int(run["exact"])
        print(f"{len(instruments):3d} {path.name[:60]:60s} {result['candidates']} {result['seconds']}s", flush=True)
    side = {case: Counter() for case in CASES}
    for result in instruments:
        for run in result["runs"]:
            side[run["case"]].update(run.get("side_effect_checks") or [])
    payload = {
        "notice": "Structural checks of published text, not legal advice. Not an official version.",
        "command": (f"python3 docs/review/chain_mutation.py OUT --index IDS --corpus-xml DIR --seed {args.seed} "
                    f"--per-case {args.per_case} --target {args.target} --max-instruments {args.max_instruments}"),
        "index": corpus.stats(),
        "instruments_read": len(instruments),
        "by_series": dict(Counter(item["file"].split("_")[0] for item in instruments)),
        "controls_unchanged": all(item["control_unchanged"] for item in instruments),
        "table": table,
        "side_effects_by_check": {case: dict(sorted(counter.items())) for case, counter in side.items() if counter},
        "instruments": instruments,
    }
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"instruments_read": len(instruments), "controls_unchanged": payload["controls_unchanged"],
                      "table": table, "side_effects_by_check": payload["side_effects_by_check"]}))
    for result in instruments:
        for run in result["runs"]:
            if not run["caught"]:
                print("MISSED", run["case"], result["file"], run.get("note_id"), run.get("provision_id"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
