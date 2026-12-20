"""Reconcile Claude's amendment-chain rows with Astra's E3 tables at 35b8fd4 (AUDIT-5 item 8).

usage (repo root):
  python3 docs/review/astra_35b8fd4_e3.py CORPUS CORPUS_NORM IDS_JSON_GZ WORK OUT_JSON

Astra's side: the E3 tables committed at 35b8fd4 (results/astra/timeline*.json),
read with `git show`, and, for the notes and elements on one side only,
Astra's own `scan` run on the raw XML (docs/review/astra_35b8fd4_subjects.py,
in a separate interpreter on `git archive 35b8fd4` unpacked in WORK/astra).
Claude's side: results/corpus/amendment-chain-findings.jsonl.gz (item 6) and,
for one-sided rows, Claude's reading of the note or element: the normalized
instrument (CORPUS_NORM/<root id>.json, from tools/report.py's parse) and
the corpus index (IDS_JSON_GZ), read with tools/nzlaw/chains.py. Where
Claude's check put a note or provision comes from chain_checks itself: a
note's deletion bucket is the change in chain_checks' counts when the note
is left out; a provision's is read from the instrument's _Named lookups.

Rows are joined on (work, history-note id) or (work, element id). The
comparisons:

1. Dates: Claude's assent and signature rows against Astra's bindings dated
   before the amending work's assent or signature, and Claude's undated
   notes against Astra's notes with no single date.
2. Deletions: Claude's deletion-live rows against Astra's "unmarked"
   deletions, and Claude's deleted-unrecorded provisions against Astra's
   reverse screen (marked elements with no matched note).
3. Order: Claude's not-monotone chains against Astra's mixed chains.

Each one-sided row gets a cause, with up to five examples. Then the raw XML
of one example per cause (the first) is read for the hand checks: the
note's text, its holder's id, tag, deletion-status and label, and the
amending work's root dates; for an element, its own and its direct history.
Every Claude-only deletion-live row is read too, with the holder's
subprovisions and the element Claude reads the note as deleting, and so is
every not-monotone chain of Claude's outside Astra's mixed chains. Only
element text, tags, ids, labels and deletion-status are copied, never other
attributes. Structural checks only, never legal advice.
"""

from __future__ import annotations

import gzip
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))

import astra_35b8fd4_checks as checks  # noqa: E402
from nzlaw import chains  # noqa: E402
from nzlaw.chains import (DATE, DELETION_STATUSES, _Dates, _operation, amendment, chain_checks,  # noqa: E402
                          designation, note_date, path_of)
from nzlaw.corpus import CorpusIds, normal_work_id  # noqa: E402

TIP = "35b8fd4"
EXAMPLES = 5
NOTICE = "Structural checks only, never legal advice."
# Ancestors listed in a hand check even without a label.
STRUCTURE = {"part", "subpart", "schedule", "prov", "subprov", "label-para", "schedule.provisions", "schedule.misc",
             "body", "end", "skeletons", "skeleton.act", "skeleton.reg"}


def show(path: str):
    out = subprocess.run(["git", "-C", str(ROOT), "show", f"{TIP}:{path}"], capture_output=True, check=True).stdout
    return json.loads(out)


def tally(causes: dict) -> dict:
    return {cause: {"count": len(items), "examples": items[:EXAMPLES]}
            for cause, items in sorted(causes.items(), key=lambda kv: (-len(kv[1]), kv[0]))}


def keys(items) -> list:
    """Join keys in order; an element or note may have no id (None)."""

    return sorted(items, key=lambda key: tuple("" if part is None else part for part in key))


def sides(claude: set, astra: set) -> dict:
    return {"claude": len(claude), "astra": len(astra), "both": len(claude & astra),
            "claude_only": len(claude - astra), "astra_only": len(astra - claude)}


def chain_class(days: list) -> str:
    rising = all(a <= b for a, b in zip(days, days[1:]))
    falling = all(a >= b for a, b in zip(days, days[1:]))
    return "constant" if rising and falling else "rising" if rising else "falling" if falling else "not monotone"


class Astra:
    def __init__(self):
        self.summary = show("results/astra/timeline.json")
        self.rows = [r for page in self.summary["rows_table"]["pages"] for r in show(f"results/astra/{page}")["rows"]]
        self.dates = show("results/astra/timeline-dates-001.json")["rows"]
        self.missing = [r for page in self.summary["missing_table"]["pages"]
                        for r in show(f"results/astra/{page}")["rows"]]
        self.examples = [r for page in self.summary["examples_table"]["pages"]
                         for r in show(f"results/astra/{page}")["rows"]]
        self.by_note: dict[tuple, list] = defaultdict(list)
        for r in self.rows:
            self.by_note[r[0], r[1]].append(r)

    def target(self, row) -> list | None:
        return self.dates[row[5]] if row[5] is not None else None


class Claude:
    """Claude's rows, and Claude's reading of chosen notes and elements."""

    def __init__(self, norm: Path, corpus: CorpusIds):
        self.norm, self.corpus, self.dates = norm, corpus, _Dates(corpus)
        self.entry_of_root = {e["root_id"]: e for e in corpus.files if e["root_id"]}
        self.entry_of_work = {normal_work_id(e["work_id"]): e for e in corpus.files}
        with gzip.open(ROOT / "results/corpus/amendment-chain-findings.jsonl.gz", "rt", encoding="utf-8") as handle:
            self.rows = [json.loads(line) for line in handle]
        for row in self.rows:
            entry = self.entry_of_root.get(row["instrument_id"])
            row["work"] = entry["work_id"] if entry else None

    def entry(self, work: str) -> dict | None:
        return self.entry_of_work.get(normal_work_id(work))

    def instrument(self, work: str) -> dict | None:
        entry = self.entry(work)
        path = self.norm / f"{entry['root_id']}.json" if entry and entry["root_id"] else None
        return json.loads(path.read_text(encoding="utf-8")) if path and path.exists() else None

    def note_view(self, record: dict, note: dict) -> dict:
        when = note_date(note)
        # ``amending`` returns a dict since queue 09 item 1 (bug 1).
        found = self.dates.amending(note)
        entry, how = found["entry"], found["how"]
        out = {"holder": f"{record['ctx']}:{'/'.join(record['path'])}", "date": when.isoformat() if when else None,
               "amendment_date": note.get("amendment_date"),
               "with_effect": bool(re.search(r"with effect (?:on|from)", note.get("raw") or "")),
               "operation": _operation(note) or None, "designation": designation(note), "found_by": how,
               "amending_leg": note.get("amending_leg"), "amending_work": entry["work_id"] if entry else None}
        if entry:
            kind = "assent" if entry["kind"] == "act" else "signed"
            out["compared_with"] = kind
            out["made"] = (entry.get("dates") or {}).get(kind)
            out["amending_title"] = entry.get("title")
            out["names_agree"] = same_name(note.get("amending_leg"), entry.get("title"))
        return out


def same_name(leg: str | None, title: str | None) -> bool | None:
    """Whether a note's amending-leg names the instrument with this title
    (case, spacing, macrons and punctuation aside). None without a name."""

    if not leg or not title:
        return None

    def key(text: str) -> str:
        text = unicodedata.normalize("NFKD", text.casefold())
        return " ".join(re.sub(r"[^0-9a-z]+", " ", "".join(c for c in text if not unicodedata.combining(c))).split())

    return key(leg) == key(title)


def deletion_bucket(instrument: dict, note_id: str, base: dict) -> str:
    """Where chain_checks counts the note among deletion notes: the change in
    its counts when the note is left out of the instrument."""

    copy = {**instrument, "provisions": [
        {**record, "history": [n for n in record.get("history") or [] if n.get("id") != note_id]}
        for record in instrument.get("provisions") or []]}
    after = chain_checks([copy])[1]["checks"]["deletion_notes"]
    if base["notes"] == after["notes"]:
        return "Claude does not read the operation as a deletion"
    for reason, count in base["not_checked"].items():
        if count != after["not_checked"].get(reason, 0):
            return f"Claude does not check it: {reason}"
    for key, text in (("not_in_text", "Claude: the named provision is not in the text (a deletion-missing row)"),
                      ("deleted_in_text", "Claude: the named provision is deleted in the text"),
                      ("restored_later", "Claude: a later note restores the named provision"),
                      ("live", "Claude: deletion-live")):
        if base[key] != after[key]:
            return text
    return "other"


def recorded_lookups(instrument: dict) -> tuple[dict, set]:
    """chain_checks' answer, for each deleted provision it looked up elsewhere
    in the instrument, of whether a deletion note names it; and its unrecorded ids."""

    log = {}
    original = chains._Named.covers

    def covers(self, ctx, path):
        result = original(self, ctx, path)
        log[ctx, path] = result
        return result

    chains._Named.covers = covers
    try:
        rows, _ = chain_checks([instrument])
    finally:
        chains._Named.covers = original
    return log, {r["holder_id"] for r in rows if r["check"] == "deleted-unrecorded"}


def element_bucket(instrument: dict, element_id: str, log: dict, unrecorded: set) -> str:
    records = [r for r in instrument.get("provisions") or [] if r.get("id") == element_id]
    if not records:
        return "not a provision record in Claude's parse"
    record = records[0]
    if record.get("deletion_status") not in DELETION_STATUSES:
        return "Claude's record is not marked deleted"
    if element_id in unrecorded:
        return "Claude: unrecorded"
    key = (record["ctx"], path_of(record))
    if key not in log:
        return "Claude: a deletion note on it or above names it"
    return ("Claude: a deletion note elsewhere in the instrument names it" if log[key]
            else "Claude: inside a deleted Part or schedule (not checked)")


def coverage(claude: Claude, corpus_dir: Path, expected: int) -> tuple[dict, dict]:
    """Every history note in the corpus (raw XML): whether Claude's parse
    holds it on a provision record, and, if not, the tag of the element
    whose notes hold it. The held total must equal chain_checks' note count."""

    missed: dict[tuple, str] = {}
    held_total, raw_total, in_unloaded = 0, 0, 0
    by_tag, by_region, without_id = Counter(), Counter(), Counter()
    unloaded = []
    for entry in claude.corpus.files:
        path = claude.norm / f"{entry['root_id']}.json" if entry["root_id"] else None
        held: set = set()
        loaded = bool(path and path.exists())
        if loaded:
            instrument = json.loads(path.read_text(encoding="utf-8"))
            for record in instrument.get("provisions") or []:
                for note in record.get("history") or []:
                    held_total += 1
                    held.add(note.get("id"))
            del instrument
        else:
            unloaded.append(entry["work_id"])
        root = ET.parse(corpus_dir / entry["path"]).getroot()
        parents = {child: parent for parent in root.iter() for child in parent}
        for node in root.iter("history-note"):
            raw_total += 1
            if not loaded:
                in_unloaded += 1
                continue
            holder = parents.get(node)
            while holder is not None and holder.tag in {"history", "notes"}:
                holder = parents.get(holder)
            tag = holder.tag if holder is not None else "(root)"
            if not node.get("id"):
                without_id[tag] += 1
            elif node.get("id") not in held:
                missed[normal_work_id(entry["work_id"]), node.get("id")] = tag
                by_tag[tag] += 1
                by_region[f"{tag} in {region(node, parents)}"] += 1
    if held_total != expected:
        raise ValueError(f"Claude's parse holds {held_total} notes here, {expected} in chain_checks")
    return missed, {"history_notes_in_the_raw_xml": raw_total, "claude_notes_held": held_total,
                    "notes_in_files_claudes_parser_refuses": in_unloaded,
                    "notes_not_held_by_holder_tag": dict(by_tag.most_common()),
                    "notes_not_held_by_holder_tag_and_region": dict(by_region.most_common()),
                    "notes_without_an_id_by_holder_tag": dict(without_id.most_common()),
                    "files_not_in_claudes_normalized_corpus": unloaded}


def region(node, parents: dict) -> str:
    """Where a note is: in a schedule, else in the end matter (skeletons of
    other instruments), else in the body, else in the front matter."""

    seen = set()
    up = parents.get(node)
    while up is not None:
        seen.add(up.tag)
        up = parents.get(up)
    return ("a schedule" if "schedule" in seen else "the end matter" if "end" in seen
            else "the body" if "body" in seen else "the front matter")


def raw_children(corpus_dir: Path, rel: str, element_id: str) -> list[dict]:
    """The labelled subprovisions and paragraphs of an element, with their
    deletion-status and direct history (raw XML)."""

    root = ET.parse(corpus_dir / rel).getroot()
    node = next((n for n in root.iter() if n.get("id") == element_id), None)
    if node is None:
        return []
    return [{**raw_element(child),
             "direct_history": [" ".join("".join(n.itertext()).split())[:240]
                                for n in child.findall("./notes/history/history-note")]}
            for child in node.iter() if child is not node and child.tag in {"subprov", "label-para"}
            and child.find("label") is not None][:40]


def run_scan(work_dir: Path, corpus_dir: Path, request: dict) -> dict:
    checks.setup(work_dir)
    with tempfile.TemporaryDirectory() as tmp:
        ask, out = Path(tmp) / "request.json", Path(tmp) / "out.json"
        ask.write_text(json.dumps(request), encoding="utf-8")
        subprocess.run([sys.executable, "-I", "-B", str(HERE / "astra_35b8fd4_subjects.py"), str(work_dir / "astra"),
                        str(corpus_dir), str(ask), str(out)], check=True)
        return json.loads(out.read_text(encoding="utf-8"))


def raw_element(node) -> dict:
    label = node.find("label")
    return {"tag": node.tag, "id": node.get("id"), "deletion_status": node.get("deletion-status"),
            "label": " ".join("".join(label.itertext()).split()) if label is not None else None}


def raw_note(corpus_dir: Path, rel: str, note_id: str) -> dict | None:
    root = ET.parse(corpus_dir / rel).getroot()
    parents = {child: parent for parent in root.iter() for child in parent}
    for node in root.iter("history-note"):
        if node.get("id") != note_id:
            continue
        holder = node
        while holder in parents and holder.tag not in {"prov", "subprov", "label-para", "item", "schedule", "part",
                                                       "subpart"}:
            holder = parents[holder]
        return {"text": " ".join("".join(node.itertext()).split()), "markup": markup(node), "holder": raw_element(holder)}
    return None


def markup(note) -> list[list[str]]:
    """The note's child elements as [local tag, text]: no attribute is copied."""

    return [[child.tag.rsplit("}", 1)[-1], " ".join("".join(child.itertext()).split())[:160]] for child in note]


def raw_holder(corpus_dir: Path, rel: str, element_id: str) -> dict | None:
    root = ET.parse(corpus_dir / rel).getroot()
    parents = {child: parent for parent in root.iter() for child in parent}
    node = next((n for n in root.iter() if n.get("id") == element_id), None)
    if node is None:
        return None
    above, up = [], node
    while up in parents:
        up = parents[up]
        if up.find("label") is not None or up.tag in STRUCTURE:
            above.append(raw_element(up))
    notes = node.findall("./notes/history/history-note")
    return {"element": raw_element(node), "above": above[::-1],
            "direct_history": [" ".join("".join(n.itertext()).split()) for n in notes],
            "direct_history_markup": [{"id": n.get("id"), "markup": markup(n)} for n in notes]}


def raw_named(corpus_dir: Path, rel: str, path: str | None) -> list[dict]:
    """The raw elements a Claude provision path names ("body:27", "body:9/2"):
    body provisions with the first label that are not inside another
    provision (quoted text), then each later label as a labelled subprovision
    or paragraph below. Each comes with the labelled elements above it and its
    direct history."""

    if not path or not path.startswith("body:"):
        return []
    first, *rest = path[len("body:"):].split("/")
    root = ET.parse(corpus_dir / rel).getroot()
    parents = {child: parent for parent in root.iter() for child in parent}
    body = root.find("body")
    if body is None:
        body = root.find(".//body")
    if body is None:
        return []

    def label(node) -> str | None:
        found = node.find("label")
        return " ".join("".join(found.itertext()).split()) if found is not None else None

    def quoted(node) -> bool:
        up = parents.get(node)
        while up is not None and up is not body:
            if up.tag == "prov":
                return True
            up = parents.get(up)
        return False

    found = []
    for node in body.iter("prov"):
        if label(node) != first or quoted(node):
            continue
        for part in rest:
            node = next((n for n in node.iter() if n is not node and n.tag in {"subprov", "label-para"}
                         and label(n) == part), None)
            if node is None:
                break
        if node is None:
            continue
        above, up = [], node
        while up in parents:
            up = parents[up]
            if up.find("label") is not None or up.tag in STRUCTURE:
                above.append(raw_element(up))
        found.append({"element": raw_element(node), "above": above[::-1],
                      "direct_history": [" ".join("".join(n.itertext()).split())[:240]
                                         for n in node.findall("./notes/history/history-note")]})
    return found[:5]


def root_dates(corpus_dir: Path, rel: str) -> dict:
    for _, node in ET.iterparse(corpus_dir / rel, events=("start",)):
        return {k: node.get(k) for k in ("date.assent", "date.signed") if node.get(k)}
    return {}


def main() -> None:
    corpus_dir, norm, index, work_dir, out = map(Path, sys.argv[1:6])
    # The index's paths are relative to the corpus's xml/ directory.
    corpus_dir, work_dir = (corpus_dir / "xml").resolve(), work_dir.resolve()
    astra = Astra()
    claude = Claude(norm, CorpusIds.load(index))
    mine = claude.rows
    committed = json.loads((ROOT / "results/corpus/report-summary.json").read_text(encoding="utf-8"))
    missed, notes_coverage = coverage(claude, corpus_dir, committed["amendment_chains"]["chain_checks"]["notes"])
    if notes_coverage["history_notes_in_the_raw_xml"] != astra.summary["totals"]["notes"]:
        raise ValueError("The raw XML holds another number of history notes than Astra's E3")

    def not_held(work: str, note_id: str) -> str:
        return f"Claude's parse holds no such note (it is on a {missed.get((normal_work_id(work), note_id), '?')})"

    def keyed(check: str) -> dict:
        return {(r["work"], r["note_id"]): r for r in mine if r["check"] == check and r.get("note_id")}

    # Astra's sets, by (work, note id) or (work, element id).
    before = {flag: {} for flag in ("assent", "signed")}
    undated, unmarked, mixed, turns = {}, {}, {}, set()
    for r in astra.rows:
        key = (r[0], r[1])
        for flag in before:
            if flag in (r[9] or []):
                before[flag].setdefault(key, r)
        if r[4] is None:
            undated.setdefault(key, r)
        if r[8] == "unmarked":
            unmarked.setdefault(key, r)
        if r[6] == "mixed":
            mixed.setdefault(key, r)
        if r[7]:
            turns.add(key)
    screen = {(r[0], r[1]): r for r in astra.missing if r[1]}
    screen_without_id = Counter(r[2] for r in astra.missing if not r[1])
    # examples: work, note_id, href, binding, target_or_reason, excerpt, subject_id
    subject_of = {(r[0], r[1]): r[6] for r in astra.examples}

    claude_dates = {"assent": keyed("assent"), "signed": keyed("signature")}
    claude_undated = keyed("commencement")
    live = keyed("deletion-live")
    unrecorded = {(r["work"], r["holder_id"]): r for r in mine
                  if r["check"] == "deleted-unrecorded" and r.get("holder_id")}

    # What to read on each side.
    tasks: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    request: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))

    def ask(work: str, kind: str, ident: str) -> None:
        entry = claude.entry(work)
        if entry:
            request[entry["path"]][kind].add(ident)

    for flag in before:
        # Every Claude date row too, for the check of its amending work's name.
        for work, note_id in set(before[flag]) | set(claude_dates[flag]):
            tasks[work]["notes"].add(note_id)
    for work, note_id in set(undated) - set(claude_undated):
        tasks[work]["notes"].add(note_id)
        ask(work, "notes", note_id)
    for work, note_id in set(claude_undated) - set(undated):
        tasks[work]["notes"].add(note_id)
        ask(work, "notes", note_id)
    for work, note_id in set(unmarked) - set(live):
        tasks[work]["deletion_notes"].add(note_id)
        tasks[work]["notes"].add(note_id)
    for work, note_id in set(live) - set(unmarked):
        ask(work, "notes", note_id)
    for work, element_id in set(screen) - set(unrecorded):
        tasks[work]["elements"].add(element_id)
    for work, element_id in set(unrecorded) - set(screen):
        ask(work, "elements", element_id)
    for work, note_id in mixed:
        tasks[work]["order"].add(note_id)
    scanned = run_scan(work_dir, corpus_dir, {k: {kind: sorted(v) for kind, v in kinds.items()}
                                              for k, kinds in request.items()})

    def astra_view(work: str, kind: str, ident: str) -> dict | None:
        entry = claude.entry(work)
        return scanned.get(entry["path"], {}).get(kind, {}).get(ident) if entry else None

    # Claude's readings, one instrument at a time.
    views: dict[tuple, dict] = {}
    buckets: dict[tuple, str] = {}
    order_class: dict[tuple, str] = {}
    order_chain: dict[tuple, tuple] = {}
    for work in sorted(tasks):
        want = tasks[work]
        instrument = claude.instrument(work)
        if instrument is None:
            for note_id in want["notes"] | want["order"]:
                views[work, note_id] = {"missing": "the file is not in Claude's normalized corpus"}
                order_class[work, note_id] = "the file is not in Claude's normalized corpus"
            for ident in want["elements"] | want["deletion_notes"]:
                buckets[work, ident] = "the file is not in Claude's normalized corpus"
            continue
        held = {}
        for record in instrument.get("provisions") or []:
            for note in record.get("history") or []:
                if note.get("id"):
                    held.setdefault(note["id"], (record, note))
        for note_id in want["notes"] | want["order"]:
            if note_id not in held:
                views[work, note_id] = {"missing": not_held(work, note_id)}
                continue
            record, note = held[note_id]
            views[work, note_id] = claude.note_view(record, note)
        if want["deletion_notes"]:
            base = chain_checks([instrument])[1]["checks"]["deletion_notes"]
            for note_id in want["deletion_notes"]:
                buckets[work, note_id] = (deletion_bucket(instrument, note_id, base) if note_id in held
                                          else not_held(work, note_id))
        if want["elements"]:
            log, ids = recorded_lookups(instrument)
            for element_id in want["elements"]:
                buckets[work, element_id] = element_bucket(instrument, element_id, log, ids)
        for note_id in want["order"]:
            if note_id not in held:
                order_class[work, note_id] = not_held(work, note_id)
                continue
            record, note = held[note_id]
            name = designation(note)
            if note_date(note) is None or not name:
                order_class[work, note_id] = "Claude: the note has no date or names nothing"
            elif not amendment(note):
                order_class[work, note_id] = ("Claude leaves the note out (it makes, deletes, renumbers or edits "
                                              "the text, or commences it)")
            else:
                days = [note_date(n) for n in record.get("history") or []
                        if note_date(n) and designation(n) == name and amendment(n)]
                order_class[work, note_id] = ("Claude: one amendment in the chain" if len(days) < 2
                                              else f"Claude's chain is {chain_class(days)}")
                order_chain[work, note_id] = (work, record.get("id") or f"{record['ctx']}:{record['path']}", name)
        del instrument

    data = {"notice": NOTICE + f" Astra's E3 tables at {TIP}, read with git show; Claude's item-6 rows.",
            "astra_totals": {k: astra.summary[k] for k in ("totals", "chronology", "deletions", "earlier_than",
                                                           "coverage", "missing_reasons")},
            "astra_rows": len(astra.rows), "astra_missing_rows": len(astra.missing),
            "claude_rows": dict(sorted(Counter(r["check"] for r in mine).items())),
            "claude_note_rows_without_note_id": sum(1 for r in mine if r["check"] in {
                "assent", "signature", "commencement", "deletion-live"} and not r.get("note_id")),
            "notes": {"astra_notes": astra.summary["totals"]["notes"], **notes_coverage},
            "claude_unrecorded_rows_without_an_id": sum(1 for r in mine if r["check"] == "deleted-unrecorded"
                                                       and not r.get("holder_id")),
            "dates": {}, "deletions": {}, "order": {}}
    picks = []

    def pick(where: str, kind: str, causes: dict, ident: str) -> None:
        for cause, items in sorted(causes.items()):
            picks.append((kind, where, cause, items[0]["work"], items[0][ident]))

    # 1. Dates.
    for flag, name in (("assent", "assent"), ("signed", "signature")):
        theirs, ours = before[flag], claude_dates[flag]
        astra_only, claude_only = defaultdict(list), defaultdict(list)
        for key in keys(set(theirs) - set(ours)):
            r = theirs[key]
            target = astra.target(r)
            view = views.get(key, {})
            ex = {"work": key[0], "note_id": key[1], "astra_day": r[4], "astra_href": r[2],
                  "astra_work": target[0] if target else None,
                  "astra_made": (target[1] if flag == "assent" else target[2]) if target else None, "claude": view}
            if "missing" in view:
                cause = view["missing"]
            elif view["date"] is None:
                cause = ("Claude reads no date: the note's only date is a 'with effect on' date" if view["with_effect"]
                         else "Claude reads no date in the note")
            elif view["amending_work"] is None:
                cause = f"Claude does not compare: {view['found_by']}"
            elif normal_work_id(view["amending_work"]) != normal_work_id(ex["astra_work"] or ""):
                cause = f"Claude names another amending work ({view['found_by']})"
            elif view["date"] != r[4]:
                cause = ("Claude reads the commencement date, Astra the 'with effect on' date in amendment-date"
                         if view["with_effect"] else "Claude reads another note date")
            elif view.get("compared_with") != flag:
                cause = "Claude compares with the other date (assent for an Act, signature otherwise)"
            elif not view.get("made"):
                cause = f"Claude's index has no {flag} date for the amending work"
            else:
                cause = "other"
            astra_only[cause].append(ex)
        for key in keys(set(ours) - set(theirs)):
            row = ours[key]
            view = views.get(key, {})
            bound = astra.by_note.get(key, [])
            ex = {"work": key[0], "note_id": key[1], "claude_date": row.get("note_date"),
                  "claude_amending_work": row.get("amending_work_id"), "claude_amending_title": row.get("amending_title"),
                  "claude_found_by": row.get("amending_found_by"), "note_amending_leg": view.get("amending_leg"),
                  "names_agree": view.get("names_agree"),
                  "astra": [{"href": b[2], "day": b[4], "work": (astra.target(b) or [None])[0], "before": b[9]}
                            for b in bound]}
            if not bound:
                cause = "Astra has no row for the note"
            elif all(b[5] is None for b in bound):
                cause = "Astra finds no single corpus work for the note's link or name"
                if view.get("names_agree") is False:
                    cause += "; the note names another Act than Claude's identifier-bound work"
            elif not any(normal_work_id((astra.target(b) or [""])[0]) == normal_work_id(row["amending_work_id"])
                         for b in bound):
                cause = "Astra binds the note to another work"
            elif all(b[4] is None for b in bound):
                cause = "Astra has no single date for the note (it holds two amendment-date elements)"
            elif all(b[4] != row.get("note_date") for b in bound):
                cause = "Astra reads another note date"
            else:
                cause = "other"
            claude_only[cause].append(ex)
        names = Counter()
        mismatched = []
        for key, row in ours.items():
            agree_ = (views.get(key) or {}).get("names_agree")
            names[{True: "the note's amending-leg names Claude's work", False: "the note names another instrument",
                   None: "the note has no amending-leg"}[agree_]] += 1
            if agree_ is False:
                mismatched.append({"work": key[0], "note_id": key[1], "both": key in theirs,
                                   "note_amending_leg": views[key]["amending_leg"],
                                   "claude_amending_work": row["amending_work_id"],
                                   "claude_amending_title": row.get("amending_title")})
        data["dates"][name] = {**sides(set(ours), set(theirs)), "astra_only_causes": tally(astra_only),
                               "claude_only_causes": tally(claude_only),
                               "claude_rows_by_name_check": dict(names), "claude_rows_naming_another_instrument":
                               mismatched}
        pick(f"dates/{name}", "note", astra_only, "note_id")
        pick(f"dates/{name}", "note", claude_only, "note_id")

    astra_only, claude_only = defaultdict(list), defaultdict(list)
    for key in keys(set(undated) - set(claude_undated)):
        view, theirs = views.get(key, {}), astra_view(*key[:1], "notes", key[1]) or {}
        ex = {"work": key[0], "note_id": key[1], "astra_days": theirs.get("days"), "claude": view}
        if "missing" in view:
            cause = view["missing"]
        elif len(theirs.get("days") or []) > 1:
            cause = "Astra: several dates in the note; Claude takes the first"
        elif not theirs.get("days"):
            cause = ("Astra reads no date: the amendment-date element holds 'on <date>'"
                     if (view.get("amendment_date") or "").startswith("on ") else "Astra reads no date; Claude does")
        else:
            cause = "other"
        astra_only[cause].append(ex)
    for key in keys(set(claude_undated) - set(undated)):
        theirs = astra_view(key[0], "notes", key[1])
        view = views.get(key, {})
        ex = {"work": key[0], "note_id": key[1], "excerpt": claude_undated[key].get("excerpt"),
              "claude_amendment_date": view.get("amendment_date"), "astra_days": (theirs or {}).get("days")}
        if theirs is None:
            cause = "Astra's scan has no such note"
        elif not theirs.get("day"):
            cause = "other"
        elif view.get("amendment_date") and not DATE.search(view["amendment_date"]):
            cause = ("Astra reads a date Claude does not: the first amendment-date element holds no date, "
                     "a later one does")
        elif view.get("with_effect"):
            cause = "Astra reads the 'with effect on' date, which Claude never uses (the note has no other date)"
        else:
            cause = "Astra reads a date Claude does not"
        claude_only[cause].append(ex)
    data["dates"]["undated"] = {**sides(set(claude_undated), set(undated)), "astra_only_causes": tally(astra_only),
                                "claude_only_causes": tally(claude_only)}
    pick("dates/undated", "note", astra_only, "note_id")
    pick("dates/undated", "note", claude_only, "note_id")

    # 2. Deletions.
    astra_only, claude_only = defaultdict(list), defaultdict(list)
    for key in keys(set(unmarked) - set(live)):
        ex = {"work": key[0], "note_id": key[1], "astra_subject": subject_of.get(key), "claude": views.get(key)}
        astra_only[buckets.get(key, "other")].append(ex)
    for key in keys(set(live) - set(unmarked)):
        theirs = astra_view(key[0], "notes", key[1])
        row = live[key]
        ex = {"work": key[0], "note_id": key[1], "claude_holder": row["holder_path"],
              "claude_named": row.get("named_path"), "astra": theirs}
        if theirs is None:
            cause = "Astra's scan has no such note"
        elif theirs["deletion"] is None:
            cause = f"Astra: not a deletion (operation {theirs['operation'].split(' ', 1)[0] or 'none'!r})"
        else:
            cause = f"Astra: {theirs['deletion']}"
        claude_only[cause].append(ex)
    data["deletions"]["deletion_note_on_a_live_element"] = {
        **sides(set(live), set(unmarked)), "astra_only_causes": tally(astra_only),
        "claude_only_causes": tally(claude_only)}
    pick("deletions/live", "note", astra_only, "note_id")
    # Every Claude-only deletion-live row, with the provision holding the note
    # and the element Claude reads the note as deleting.
    for key in keys(set(live) - set(unmarked)):
        picks.append(("note and holder", "deletions/live (Claude only)", "Claude's deletion-live row", key[0], key[1],
                      live[key].get("holder_id"), live[key].get("named_path")))

    astra_only, claude_only = defaultdict(list), defaultdict(list)
    cross = Counter()
    for key in keys(set(screen) - set(unrecorded)):
        r = screen[key]
        bucket = buckets.get(key, "other")
        cross[f"{r[6]} | {bucket}"] += 1
        astra_only[bucket].append({"work": key[0], "id": key[1], "astra_kind": r[2], "astra_label": r[3],
                                   "astra_reason": r[6], "astra_related_note": r[7]})
    for key in keys(set(unrecorded) - set(screen)):
        theirs = astra_view(key[0], "elements", key[1])
        ex = {"work": key[0], "id": key[1], "claude_holder": unrecorded[key]["holder_path"], "astra": theirs}
        if theirs is None or theirs["element"] is None:
            cause = "Astra's scan does not visit the element"
        elif not theirs["marked"]:
            cause = "Astra does not count it as directly marked"
        elif theirs["notes"]:
            cause = "Astra: " + ", ".join(sorted({n["deletion"] or "none" for n in theirs["notes"]})) + " note on it"
        else:
            cause = "other"
        claude_only[cause].append(ex)
    data["deletions"]["deleted_element_with_no_note"] = {
        **sides(set(unrecorded), set(screen)),
        "astra_elements_without_an_id_not_joined": dict(screen_without_id), "astra_only_causes": tally(astra_only),
        "astra_only_by_astra_reason_and_claude_reading": dict(cross.most_common()),
        "claude_only_causes": tally(claude_only)}
    pick("deletions/unrecorded", "element", astra_only, "id")
    pick("deletions/unrecorded", "element", claude_only, "id")

    # 3. Order.
    ours = [r for r in mine if r["check"] == "not-monotone"]
    by_class = defaultdict(list)
    for key in keys(mixed):
        by_class[order_class.get(key, "other")].append({"work": key[0], "note_id": key[1], "turn": key in turns})
    chains_by_class, seen = Counter(), set()
    for key, chain in order_chain.items():
        if chain not in seen:
            seen.add(chain)
            chains_by_class[order_class[key]] += 1
    data["order"] = {
        "claude_not_monotone_chains": len(ours),
        "claude_chains_with_every_note_in_an_astra_mixed_chain": sum(
            all((r["work"], n["note_id"]) in mixed for n in r["notes"]) for r in ours),
        "claude_chains": [{"work": r["work"], "holder": r["holder_path"], "amended_provision": r["amended_provision"],
                           "notes": [{"note_id": n["note_id"], "date": n["note_date"],
                                      "astra_order": (astra.by_note.get((r["work"], n["note_id"]))
                                                      or [[None] * 7])[0][6],
                                      "astra_turn": (r["work"], n["note_id"]) in turns} for n in r["notes"]]}
                          for r in ours],
        "astra_mixed_notes": len(mixed), "astra_turn_notes": len(turns),
        "astra_mixed_notes_by_claude_reading": tally(by_class),
        "claude_chains_holding_astra_mixed_notes_by_class": dict(chains_by_class.most_common())}
    for r in ours:
        if not all((r["work"], n["note_id"]) in mixed for n in r["notes"]):
            picks.append(("holder", "order (Claude's not-monotone chain outside Astra's mixed chains)",
                          r["amended_provision"], r["work"], r["holder_id"]))

    # Hand checks: the raw XML of the first example of each cause, and of the rows picked above.
    rows_by_note = {(r["work"], r.get("note_id")): r for r in mine if r["check"] in {"assent", "signature"}}
    hand = []
    for kind, where, cause, work, ident, *more in picks:
        entry = claude.entry(work)
        item = {"where": where, "cause": cause, "work": work, "id": ident}
        if entry is None:
            item["raw"] = None
        elif kind in {"note", "note and holder"}:
            item["raw"] = raw_note(corpus_dir, entry["path"], ident)
            amending_work = ((views.get((work, ident)) or {}).get("amending_work")
                             or (rows_by_note.get((work, ident)) or {}).get("amending_work_id"))
            amending = claude.entry(amending_work) if amending_work else None
            if amending:
                item["claude_amending_work"] = {"work": amending["work_id"], "title": amending.get("title"),
                                                "root_dates": root_dates(corpus_dir, amending["path"])}
            if kind == "note and holder" and more and more[0]:
                item["holder"] = raw_holder(corpus_dir, entry["path"], more[0])
                item["holder_children"] = raw_children(corpus_dir, entry["path"], more[0])
            if kind == "note and holder" and len(more) > 1 and more[1]:
                item["claude_named"] = {"path": more[1], "raw": raw_named(corpus_dir, entry["path"], more[1])}
        else:
            item["raw"] = raw_holder(corpus_dir, entry["path"], ident)
        hand.append(item)
    data["hand_checks"] = hand
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("notes", data["notes"])
    for section in ("dates", "deletions"):
        for name, d in data[section].items():
            print(section, name, {k: d[k] for k in ("claude", "astra", "both", "claude_only", "astra_only")})
            for side in ("astra_only_causes", "claude_only_causes"):
                print("  ", side, {k: v["count"] for k, v in d[side].items()})
    print("order", {k: v for k, v in data["order"].items() if k not in {"astra_mixed_notes_by_claude_reading",
                                                                          "claude_chains"}})
    print("  ", {k: v["count"] for k, v in data["order"]["astra_mixed_notes_by_claude_reading"].items()})
    print("hand checks", len(hand))


if __name__ == "__main__":
    main()
