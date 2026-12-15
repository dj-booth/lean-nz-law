"""Mechanical history-note checks over raw XML and optional local metadata."""
from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET

MONTHS = "January February March April May June July August September October November December".split()
DAY = r"([0-9]{1,2}) (" + "|".join(MONTHS) + r") ([0-9]{4})"
# Only accept the observed framing. A year with an extra digit, a range,
# or a date in unrelated prose must not become a calendar event.
QUALIFIED = re.compile(
    r"(?:(?:the )?close of |on |at (?:[1-9]|1[0-2]) [ap]m on )?(" + DAY +
    r")(?:[,)]| \((?:applying|effective) [^()]+\))?")
STAMP = re.compile(r"_~?(\d{4}-\d{2}-\d{2})[A-Z]*$")
EXCLUDED = {"skeletons", "skeleton.act", "quote", "quote.in", "amend", "amend.in",
            "schedule.amendments"}


def clean(text):
    return " ".join((text or "").replace("\ufeff", "").split())


def text(node):
    return clean("".join(node.itertext())) if node is not None else ""


def folded(title):
    return unicodedata.normalize("NFC", clean(title)).casefold()


def iso(raw):
    try:
        return date.fromisoformat(raw)
    except (TypeError, ValueError):
        return None


def parse_day(raw):
    """Return a calendar day plus a classification, without inferring a time."""
    raw = clean(raw)
    if not raw:
        return None, "empty"
    match = QUALIFIED.fullmatch(raw)
    if not match:
        value = iso(raw)
        return (value, "ISO") if value else (None, "unparsed")
    try:
        core, number, month, year = match.groups()
        day = date(int(year), MONTHS.index(month) + 1, int(number))
        return day, "standard" if raw == core else "qualified"
    except ValueError:
        return None, "unparsed"


def date_forms(counts):
    """Keep the source wording beside the day for every nonstandard form."""
    for raw, count in sorted(counts.items()):
        day, mode = parse_day(raw)
        if mode != "standard":
            yield dict(text=raw, day=day.isoformat() if day else None, mode=mode, count=count)


def read_manifest(path):
    if not path:
        return []
    if str(path).endswith(".jsonl"):
        with Path(path).open(encoding="utf-8") as stream:
            return [json.loads(line) for line in stream if line.strip()]
    rows = json.loads(Path(path).read_bytes())
    if isinstance(rows, dict):
        rows = rows.get("works", rows.get("instruments", list(rows.values())))
    return rows


def whole_address(note):
    """Only a citation to the entire enclosing provision can test its status."""
    pin = note.find("amended-provision")
    if pin is None or clean(pin.tail) not in ("", ":"):
        return ""
    children = list(note)
    pos = children.index(pin)
    if pos + 1 >= len(children) or children[pos + 1].tag != "amending-operation":
        return ""  # e.g. a bold defined term between section and operation
    return folded(text(pin))


def addresses(label, schedule, part):
    if not label:
        return set()
    names = [label, "section " + label, "second section " + label, "clause " + label]
    if schedule:
        names.append(f"schedule {schedule} clause {label}")
        if part:
            part = re.sub(r"^part\s+", "", part, flags=re.I)
            names.append(f"schedule {schedule} part {part} clause {label}")
    return {folded(s) for s in names}


def bindings(note):
    """Pair adjoining titles and links. A single shared title can cover a list."""
    links = list(note.iter("amending-provision"))
    names = [text(x) for x in note.iter("amending-leg")]
    if not links:
        return [(None, n) for n in names]
    if len(names) <= 1:
        return [(link, names[0] if names else "") for link in links]
    if len(names) == len(links):
        return list(zip(links, names))
    # Never silently assign the first title to every target.
    return [(link, "") for link in links] + [(None, name) for name in names]


class Audit:
    def __init__(self, db, metadata, stream):
        self.db = db
        self.stream = stream
        self.stats = Counter()
        self.per_act = defaultdict(Counter)
        self.findings = []
        self.unusual = Counter()
        self.unusual_notes = defaultdict(list)
        self.titles = defaultdict(set)
        self.assent = {}
        self.loaded = set()
        self.metadata = defaultdict(list)
        self.by_version = {}
        self.work_dates = defaultdict(dict)
        self.db.execute("CREATE TABLE targets (id TEXT, work TEXT, kind TEXT, version TEXT)")
        for item in metadata:
            version = item.get("version_id", "")
            work = item.get("work_id") or version.split("_en_")[0] or folded(item.get("title"))
            if item.get("title"):
                self.titles[folded(item["title"])].add(work)
            self.metadata[work].append(item)
            if version:
                self.by_version[version] = work
            assent = item.get("date.assent") or item.get("date_assent") or item.get("assent_date")
            if assent:
                self.assent[work] = iso(assent)

    def count(self, key):
        self.stats[key] += 1
        self.per_act[self.source][key] += 1

    def emit(self, status, reason, **data):
        self.count(reason)
        item = dict(evidence="mechanical", status=status, reason=reason, source=self.source, **data)
        if status == "review":
            self.findings.append(item)
        if self.stream is not None:
            self.stream.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")

    def index(self, path, root):
        self.source = path.stem
        self.count("files")
        title = text(root.find("cover/title")) or text(root.find("title"))
        work = self.by_version.get(path.stem)
        if not work and root.get("year") and root.get("act.no"):
            work = "act_{}_{}_{}".format(root.get("act.type", "public"), root.get("year"), root.get("act.no"))
        work = work or root.get("id") or path.stem
        if not root.get("year") and work not in self.metadata:
            possible = self.titles.get(folded(title), set())
            if len(possible) == 1 and next(iter(possible)) in self.metadata:
                work = next(iter(possible))
        self.loaded.add(work)
        if title:
            self.titles[folded(title)].add(work)
        assent = iso(root.get("date.assent"))
        if assent:
            self.assent[work] = assent
        as_at = iso(root.get("date.as.at"))
        if not as_at:
            self.emit("review", "missing or invalid as-at")
        elif assent and as_at < assent:
            self.emit("review", "as-at before assent")
        reprint = text(root.find("cover/reprint-date"))
        if reprint and iso(reprint) != as_at:
            self.emit("review", "cover differs from as-at", cover=reprint)
        versions = [path.stem]
        for item in self.metadata[work]:
            vid = item.get("version_id")
            if vid and (vid == path.stem or len(self.metadata[work]) == 1):
                versions.append(vid)
            if item.get("date_as_at") and iso(item["date_as_at"]) != as_at and (
                    vid == path.stem or len(self.metadata[work]) == 1):
                self.emit("review", "metadata differs from as-at", version=vid)
        for version in dict.fromkeys(versions):
            stamp = STAMP.search(version)
            if stamp:
                if iso(stamp[1]) != as_at:
                    self.emit("review", "version differs from as-at", version=version)
                if as_at:
                    self.work_dates[work][version] = as_at

        def entries(e, blocked=False):
            blocked = (blocked or e.tag in EXCLUDED or e.get("quote", "") not in ("", "0")
                       or e.get("in.amend") in ("1", "true", "yes"))
            if e.get("id"):
                yield e.get("id"), work, ("embedded " if blocked else "") + e.tag, path.stem
            for child in e:
                yield from entries(child, blocked)
        self.db.executemany("INSERT INTO targets VALUES (?,?,?,?)", entries(root))

    def complete_index(self):
        self.db.execute("CREATE INDEX by_id ON targets(id)")
        for versions in self.work_dates.values():
            ordered = sorted(versions, key=lambda version: STAMP.search(version)[1])
            for a, b in zip(ordered, ordered[1:]):
                if versions[a] > versions[b]:
                    self.source = b
                    self.emit("review", "as-at sequence reversed", previous=a)

    def check_link(self, link, title, days, site):
        info = dict(site, title=title)
        owners = self.titles.get(folded(title), set()) if title else set()
        named = next(iter(owners)) if len(owners) == 1 else None
        if title:
            if not owners:
                self.emit("coverage", "name outside corpus and metadata", **info)
            elif not named:
                self.emit("coverage", "ambiguous Act title", **info)
            else:
                self.count("named Act loaded" if named in self.loaded else "named Act metadata only")
        else:
            self.count("no named Act")
        resolved = None
        if link is not None:
            href = clean(link.get("href"))
            info.update(href=href, link=link.get("id"))
            self.count("amending-provision")
            if "href" in link.attrib:
                self.count("hrefs")
            matches = list(self.db.execute("SELECT work, kind, version FROM targets WHERE id=?", (href,)))
            targets = {(work, kind) for work, kind, _ in matches}
            if targets:
                self.count("href matches loaded ID")
            if not href:
                self.emit("review", "empty amending href", **info)
            elif not targets:
                if named in self.loaded:
                    self.emit("review", "provision missing from named Act", **info)
                else:
                    self.emit("coverage", "target not in loaded corpus", **info)
            elif len(targets) != 1 or len(matches) != len(set(matches)):
                self.emit("coverage", "ambiguous target ID", **info)
            else:
                owner, kind = next(iter(targets))
                if kind != "prov":
                    self.emit("review", "target is not a host provision", kind=kind, **info)
                elif named and named != owner:
                    self.emit("review", "target belongs to another Act", owner=owner, **info)
                else:
                    resolved = owner
                    self.count("host provision resolved")
                    if named == owner:
                        self.count("provision and title agree")
        assent = self.assent.get(named or resolved)
        if days and assent:
            self.count("assent comparisons")
            if any(day < assent for day in days):
                self.emit("review", "amendment before assent", assent=str(assent), **info)
        else:
            self.count("date comparison unavailable")

    def notes(self, path, root):
        self.source = path.stem
        as_at = iso(root.get("date.as.at"))
        parents = {child: node for node in root.iter() for child in node}

        def above(e, kind):
            while e in parents:
                e = parents[e]
                if e.tag == kind:
                    return e
            return None

        # Prefer physical attachment. A schedule can also carry a second,
        # freestanding note for one of its clauses.
        by_address = defaultdict(list)
        local = {}
        for prov in root.iter():
            if prov.tag not in ("prov", "item"):
                continue
            schedule = above(prov, "schedule")
            if prov.tag == "item" and schedule is None:
                continue
            part = above(prov, "part")
            if part is None:
                part = above(prov, "head1")
            local[prov] = addresses(text(prov.find("label")), text_parent(schedule), text_parent(part))
            for address in local[prov]:
                if (schedule is None and address.startswith("section ")) or address.startswith("schedule "):
                    by_address[address].append(prov)
        events = defaultdict(list)
        for note in root.iter("history-note"):
            self.count("history notes")
            site = dict(note=note.get("id"), amended=text(note.find("amended-provision")))
            dates = [text(e) for e in note.iter("amendment-date")]
            days = []
            if not dates:
                self.count("no date element")
                # Some notes carry a calendar date in untagged connecting prose.
                found = re.search(r"\bon (?:the )?(?:close of )?(" + DAY + r")\b", text(note))
                if found:
                    dates = [found[1]]
                    self.count("inline date recovered")
            for raw in dates:
                day, mode = parse_day(raw)
                if mode != "standard":
                    self.unusual[raw] += 1
                    self.unusual_notes[raw or "(empty)"].append(note.get("id") or path.stem)
                if day:
                    days.append(day)
                else:
                    self.emit("coverage", "unusable amendment date", raw=raw, **site)
            site["dates"] = list(map(str, days))
            site["date_text"] = dates
            if days and as_at and any(d > as_at for d in days):
                self.emit("staged", "after as-at", **site)
            for link, title in bindings(note):
                self.check_link(link, title, days, site)
            operation = text(note.find("amending-operation")).lower()
            prov = above(note, "prov")
            address = whole_address(note)
            if address not in local.get(prov, ()):
                candidates = by_address.get(address, ())
                if len(candidates) == 1:
                    prov = candidates[0]
                    self.count("whole provision matched by address")
                else:
                    if operation.startswith("repealed"):
                        if re.fullmatch(r"(?:section|schedule \w+(?: part \w+)? clause) (?:[a-z]{1,3} )?\d+[a-z]*", address):
                            reason = "ambiguous repeal address" if candidates else "repeal address missing"
                            self.emit("coverage" if candidates else "review", reason, **site)
                        else:
                            self.count("repeal outside whole provision scope")
                    continue
            events[prov].append((operation, max(days, default=None), site))

        for prov in local:
            marked = prov.get("deletion-status") in ("repealed", "revoked")
            records = events[prov]
            repeals = [r for r in records if r[0].startswith("repealed")]
            if marked:
                self.count("marked repealed provisions" if prov.tag == "prov" else "marked repealed schedule items")
                if not repeals:
                    self.emit("review", "repeal history missing", provision=prov.get("id"),
                              label=text(prov.find("label")))
            for operation, day, site in repeals:
                self.count("whole provision repeal notes" if prov.tag == "prov" else "schedule item repeal notes")
                if marked or (day and as_at and day > as_at):
                    continue
                parent = prov
                while parent in parents:
                    parent = parents[parent]
                    if parent.get("deletion-status") in ("repealed", "revoked"):
                        break
                if parent.get("deletion-status") in ("repealed", "revoked"):
                    self.emit("coverage", "repeal inherited from ancestor", provision=prov.get("id"),
                              ancestor=parent.get("id"), **site)
                    continue
                if day and any(op.startswith(("inserted", "replaced", "added", "substituted"))
                               and d and d >= day for op, d, _ in records):
                    self.emit("coverage", "possible label reuse", provision=prov.get("id"), **site)
                else:
                    self.emit("review", "repeal note on unmarked provision", provision=prov.get("id"), **site)


def text_parent(node):
    return text(node.find("label")) if node is not None else ""


def run(paths, manifest=None, stream=None):
    """Index once, then parse one document at a time. SQLite temp storage is file-backed."""
    paths = sorted(paths)
    if not paths:
        raise ValueError("no XML files")
    with closing(sqlite3.connect("")) as db:
        db.execute("PRAGMA temp_store=FILE")
        db.execute("PRAGMA cache_size=-65536")
        audit = Audit(db, read_manifest(manifest), stream)
        for path in paths:
            audit.index(path, ET.parse(path).getroot())
        audit.complete_index()
        for path in paths:
            audit.notes(path, ET.parse(path).getroot())
        return dict(evidence="mechanical", totals=dict(audit.stats),
                    unusual={k or "(empty)": n for k, n in audit.unusual.items()},
                    date_forms=list(date_forms(audit.unusual)),
                    unusual_notes=dict(audit.unusual_notes), per_act=dict(audit.per_act),
                    findings=audit.findings)


# Corpus chain checks. Keep the earlier pilot audit's event definitions stable.
ANNUAL = re.compile(r"\((?:(\d{4}) No\.? (\d+[A-Za-z]*)(?:\s*\(([LP])\))?|"
                    r"(SR|LI|SL) (\d{4})/(\d+[A-Za-z]*))\)")
PINPOINT = re.compile(r"(?:(?:sections?|clauses?|regulations?|rules?|wehenga|bylaws?|s|cl|r)\.?\s+)?"
                      r"((?:[A-Z]{1,3} )?\d+[A-Za-z]*(?:\.\d+[A-Za-z]*)*)"
                      r"((?:\([A-Za-z0-9]+\))*)[.,]?", re.I)


def annual_key(name):
    """Only use an annual reference adjoining this name. Preserve local series."""
    if name is None:
        return None
    m = ANNUAL.match(clean(name.tail)) or re.search(ANNUAL.pattern + "$", text(name))
    if not m:
        return None
    year, number = (m[1], m[2]) if m[1] else (m[5], m[6])
    return m[3] or ("act" if m[1] else "secondary"), year, number.lstrip("0") or "0"


def chain_bindings(names, refs):
    """Every name and every provision once, except an explicitly shared name."""
    if len(names) == 1 and refs:
        return [(names[0], ref) for ref in refs]
    if len(names) == len(refs):
        return list(zip(names, refs))
    return [(n, None) for n in names] + [(None, r) for r in refs]


def link_evidence(index, keys, name, ref):
    annual = annual_key(name)
    title = text(name)
    titles = index.titles.get(folded(title), set()) if title else set()
    numbered = keys.get(annual, set())
    holders = index.ids.get(ref.get("href"), ()) if ref is not None else ()
    owners = {h.work for h in holders if not h.embedded}
    if annual and annual[0] in {"L", "P"}:
        return ("conflict" if owners or titles else "local or private Act"), None
    signals = [s for s in (owners, numbered, titles) if s]
    if annual and not numbered:
        return ("conflict" if signals else "missed"), None
    if not signals:
        return ("title-only" if title else "missed"), None
    common = set.intersection(*signals)
    if len(common) != 1:
        return "conflict", None
    return ("matched by href" if owners else "matched by number" if numbered else
            "title-only"), next(iter(common))


def note_dates(note):
    values = [text(d) for d in note.iter("amendment-date")]
    if not values:
        m = re.search(r"\bon (?:the )?(?:close of )?(" + DAY + r")\b", text(note))
        if m:
            values = [m[1]]
    return [str(day) for day, _ in map(parse_day, values) if day]


def provision_address(raw):
    match = PINPOINT.fullmatch(clean(raw))
    if not match:
        return None
    return [folded(match[1]), *re.findall(r"\(([^)]+)\)", match[2])]


def children_by_label(parent):
    """Descend through prose wrappers but stop at a new numbered level."""
    for child in parent:
        if child.tag in EXCLUDED | {"notes", "history", "example", "footnote", "prov"}:
            continue
        if child.tag in {"subprov", "label-para", "item"} and text_parent(child):
            yield child
        else:
            yield from children_by_label(child)


def provision_check(provisions, by_id, href, raw, day):
    """Resolve the complete visible address or return an explicit limitation."""
    parts = provision_address(raw)
    hits = by_id.get(href, ()) if href else ()
    scheduled = False
    if not hits and parts:
        hits = provisions.get(parts[0], ())
        if not hits:
            hits = provisions.get(("schedule", parts[0]), ())
            scheduled = bool(hits)
    if not hits and provisions.get("external-document"):
        return "external document only", None
    if len(hits) > 1:
        return "ambiguous provision", None
    if not hits:
        return ("missing provision" if parts else "unparsed address"), None
    node, status = hits[0]
    ident = node.get("id")
    if parts and folded(text_parent(node)) != parts[0]:
        return "label conflict", ident
    for label in parts[1:] if parts else ():
        if status in {"repealed", "revoked", "expired", "spent"}:
            break
        children = [c for c in children_by_label(node) if text_parent(c) == label]
        if not children:
            # Some citations omit the intervening subsection. Keep the
            # indirect evidence distinct from an exact path.
            indirect = [c for sub in children_by_label(node) for c in children_by_label(sub)
                        if text_parent(c) == label]
            if indirect:
                return ("indirect label" if len(indirect) == 1 else "ambiguous provision"), ident
            words = folded(text(node.find("prov.body")))
            if re.search(r"amendment\(s\) incorporated|^this (?:section|clause|regulation) amended ", words):
                return "consolidation summary", ident
            return "missing subdivision", ident
        if len(children) > 1:
            return "ambiguous provision", ident
        node = children[0]
        status = node.get("deletion-status", status)
    if status in {"repealed", "revoked", "expired", "spent"}:
        for note in node.findall("./notes/history/history-note"):
            op = folded(text(note.find("amending-operation")))
            if (day and op.startswith(("repealed", "revoked", "expired", "spent"))
                    and whole_address(note) in addresses(text_parent(node), "", "")
                    and any(d > day for d in note_dates(note))):
                return "later deletion recorded", ident
        return "deleted, timing undetermined", ident
    if not parts:
        return "href only, address unparsed", ident
    if scheduled:
        return "schedule label only", ident
    return ("address verified" if href and href == ident else "label only"), ident


def amended_address(note):
    """Include a defined term or paragraph qualifier before the operation."""
    if note.find("amended-provision") is None:
        return ""
    parts = []
    for n in note:
        if n.tag in {"amending-operation", "amendment-date", "amending-provision", "amending-leg"}:
            break
        parts.extend(["".join(n.itertext()), n.tail or ""])
    return folded("".join(parts)).rstrip(" :,")


def monotonicity(events):
    """Equal dates are neutral. Report changes of direction, never sort the chain."""
    direction, turns = 0, []
    for i, ((prior, _), (day, _)) in enumerate(zip(events, events[1:]), 1):
        if day == prior:
            continue
        step = 1 if day > prior else -1
        if direction and direction != step:
            turns.append(i)
        direction = step
    return ("mixed" if turns else {0: "constant", 1: "ascending", -1: "descending"}[direction]), turns


def work_dates(root):
    """Keep first-valid metadata independent of unqualified commencement evidence."""
    from datetime import timedelta
    fields = {k: iso(root.get("date." + k)) for k in ("assent", "signed", "first.valid")}
    dates = defaultdict(set)
    cover = root.find("cover/commencement")
    day, mode = parse_day(text(cover))
    if day and mode in {"standard", "ISO"}:
        dates[day].add("cover")
    def provisions(node):
        for child in node:
            if child.tag == "prov":
                if child.get("quote", "0") == "0" and child.get("in.amend", "0") not in {"1", "true", "yes"}:
                    yield child
            elif child.tag in {"body", "part", "subpart", "head1", "head2"} and not child.get("deletion-status"):
                yield from provisions(child)

    for prov in provisions(root):
        if folded(text(prov.find("heading"))) != "commencement" or prov.get("deletion-status"):
            continue
        body = text(prov.find("prov.body"))
        match = re.fullmatch(r"(?:This (?:Act|order|notice|rule|determination) (?:comes into force on|takes effect from)"
                             r"|These (?:regulations|rules|bylaws) come into force on) (.+?)\.?", body, re.I)
        if not match:
            continue
        phrase = match[1]
        day, mode = parse_day(phrase)
        if day and mode == "standard":
            dates[day].add("clause")
            continue
        rel = re.fullmatch(r"the day (after (?:the date on which it receives the |the date of )?"
                           r"|on which it receives the )royal assent", phrase, re.I)
        if rel and fields["assent"]:
            day = fields["assent"] + timedelta(days=int(rel[1].lower().startswith("after")))
            dates[day].add("assent clause")
    fields["commencement"] = next(iter(dates)) if len(dates) == 1 else None
    return {k: str(v) if v else None for k, v in fields.items()}, {
        str(day): sorted(sources) for day, sources in sorted(dates.items())}


def deletion_subject(note, stack):
    """Return only the enclosing numbered subject or its exact numbered descendant."""
    address = whole_address(note)
    if not address:
        # Legacy notes keep "Section" and "was" outside amended-provision.
        pins = note.findall("amended-provision")
        prefix = folded(note.text)
        if (len(pins) != 1 or len(note) < 2 or note[0] is not pins[0] or note[1].tag != "amending-operation"
                or folded(pins[0].tail) != "was" or prefix not in
                {"", "section", "rule", "regulation", "clause", "schedule", "part", "subpart"}):
            return None
        address = folded(prefix + " " + text(pins[0]))
    anchor = next((n for n in reversed(stack) if n.tag in {"prov", "item", "schedule", "part", "subpart"}), None)
    if anchor is None:
        return None
    label = folded(text_parent(anchor))
    if not label:
        return None
    if anchor.tag in {"part", "subpart", "schedule"}:
        if address in {anchor.tag + " " + label, label if label.startswith(anchor.tag + " ") else None}:
            return anchor
        return None
    # Anchor in the same schedule, never borrow an identically numbered clause elsewhere.
    if address.startswith("schedule "):
        schedule = next((n for n in reversed(stack) if n.tag == "schedule"), None)
        schedule_label = folded(text_parent(schedule))
        if not schedule_label or not address.startswith("schedule " + schedule_label + " "):
            return None
        address = address[len("schedule " + schedule_label + " "):]
        if address.startswith("part "):
            part = next((n for n in reversed(stack) if n.tag == "part"), None)
            prefix = "part " + re.sub("^part ", "", folded(text_parent(part))) + " "
            if not address.startswith(prefix):
                return None
            address = address[len(prefix):]
    address = re.sub(r"^(?:section|clause|regulation|rule|bylaw|item) ", "", address)
    match = re.fullmatch(re.escape(label) + r"((?:\([a-z0-9]+\))*)", address)
    if not match:
        return None
    node = anchor
    for token in re.findall(r"\((\w+)\)", match[1]):
        hits = [c for c in children_by_label(node) if folded(text_parent(c)) == token]
        if len(hits) != 1:
            return None
        node, = hits
    return node


def deletion_result(operation, node, inherited, day, as_at, replacements):
    """A date or label conflict is evidence for review, never an inference of legal effect."""
    verb = operation.split(" ", 1)[0]
    if verb not in {"repealed", "revoked", "expired", "spent"}:
        return None
    if node is None:
        return "unresolved address"
    status = node.get("deletion-status")
    if status:
        return "same status" if verb == status else "different status"
    if inherited:
        return "inherited"
    if day and as_at and day > as_at:
        return "after as-at"
    if day and any(d >= day for d in replacements):
        return "possible reuse"
    return "unmarked"
