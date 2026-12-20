"""Amendment-chain checks on history notes (AUDIT-5 item 6).

The parser keeps each history note on the host provision whose ``history``
element holds it (``provisions[].history``): its id, its text, and the
structured fields PCO marks up (``amended-provision``,
``amending-operation``, ``amendment-date``). Three checks read them:

1. **Dates.** Every note has a commencement date: its ``amendment-date``
   (the first "d Month yyyy" in it) or, without one, "on d Month yyyy" in
   its text. A retrospective "with effect on" date is not the commencement
   date and is never used. A note can record several events, each with its
   own operation, dates and amending instrument ("inserted, as from 17
   October 1960, by ... (1960 No 32) and repealed, as from 1 January 1967,
   by ... (1966 No 39)"): every ``amendment-date`` of every event is read
   (``note_events``, ``event_dates``), and each event is checked on its own
   below. The note's commencement date is its first event's first date; a
   version check reads its latest date. With a corpus index whose entries carry root
   dates (``tools/corpus_index.py``), that date is compared with the
   amending instrument's assent (an Act's ``date.assent``) or signature (a
   secondary instrument's ``date.signed``). The amending instrument is the
   one the note's single identifier names ("(2019 No 4)", "(SR 1999/238)"),
   when the note bears it out: its amending-provision link's one host holder
   is that instrument, or its text gives that instrument's title. In a
   regulation's note "(2017 No 29)" may be SR 2017/29, a named format
   variant. An identifier the note does not bear out is reported in its own
   class (``identifier-mismatch``) and never bound (``_Dates.amending``). A
   note with no identifier is bound to the corpus file that holds its
   amending-provision link. An earlier note date is listed, but it is
   usually a retrospective provision, not a defect.
2. **Deletions.** A provision marked repealed, revoked, expired or spent
   (its own ``deletion-status``, or, when it has none, that of its body's
   one unlabelled subsection: ``marked_deletion``, Income Tax Act 2007
   s MB 14) has a note one of whose operations records
   a deletion and whose name covers it: the provision, one containing it, a
   range or list holding it ("Sections 26 to 28", "Subsections (1)-(4)")
   or a Part with the sections it comprises ("Part 1 (sections 2 to
   60)"). The note is looked for on the provision and those above it, then
   anywhere in the instrument. A provision inside a deleted Part or
   schedule with no such note is counted as not checked: the parser keeps
   the notes of provisions, not of Parts and schedules, where its deletion
   may be recorded. A provision with no such note whose own note, or one
   above it, records an editorial change made under section 87(o) of the
   Legislation Act 2019 ("changes may be made to show the effect of any
   amendment or repeal") and names it is counted as recorded by an
   editorial change, not as a finding (backlog B7: Accident Compensation
   Act 2001 s 329(1)(m)). Such a note is not a deletion note for the
   converse check. Conversely, a note recording a deletion
   names provisions that the text marks deleted, or that a later note (by
   date) restores. A note whose operation removes words from its provision
   ("In subsection (1) the words ... were omitted") records a partial
   deletion: the provision stays, so it is an amendment, not a deletion
   note (``removes_words``). Names are read as label paths ("Section 24(2)(ka)",
   "Schedule 1 clause 3(2)", "This section"), lists, ranges and Parts that
   list their sections. Definitions, headings and other names are counted
   as not read.
3. **Versions.** The commencement dates of the notes for one amended
   provision (the same name), in document order, are monotone: all rising
   or all falling. PCO lists the note that made the provision's text
   ("inserted", "replaced") first, then the amendments, newest first in
   recent versions and oldest first in older ones, so notes that insert,
   replace or delete are left out of the sequence. And no date in a note
   (its latest) is after the version's as-at date (``date.as.at``).

Each finding is a row with the note's text as its excerpt. Report only:
history notes are not Lean claims. Structural checks only, not legal
advice.
"""

from __future__ import annotations

import datetime
import re
import unicodedata
from pathlib import Path

from nzlaw.corpus import HOST, act_form_secondary, identifier_work_id, normal_work_id, work_id_of
from nzlaw.instruments import in_id_order, notes_count
from nzlaw.parse_xml import note_identifiers

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
DATE = re.compile(r"\b(\d{1,2}) (" + "|".join(MONTHS) + r") (\d{4})\b")
ON_DATE = re.compile(r"(?<!effect )\bon (\d{1,2}) (" + "|".join(MONTHS) + r") (\d{4})\b")
EXCERPT = 240

DELETION_STATUSES = {"repealed", "revoked", "expired", "spent"}
# Not "ceased to apply": the provision stays in the text.
DELETING = ("repealed", "revoked", "expired", "spent", "omitted", "impliedly repealed")
RESTORING = ("inserted", "replaced", "substituted", "added", "re-enacted", "reinstated")

# A label: "24", "7A", "1.2", or the Income Tax Act's "CX 16".
LABEL = r"(?:[A-Z]{2} )?[0-9A-Za-z][0-9A-Za-z.]*"
GROUPS = r"((?:\([0-9A-Za-z.]+\))*)"
TOP_KIND = r"(?i:Section|Regulation|Rule|Clause|Bylaw|Order|Article|Form)"
SUB_KIND = r"(?i:Subsection|Subclause|Subregulation|Subrule|Paragraph|Subparagraph)"
KIND = r"(?:" + TOP_KIND + "|" + SUB_KIND + ")"
KINDS = (r"(?i:Sections|Regulations|Rules|Clauses|Bylaws|Articles|Subsections|Subclauses|Subregulations|Subrules|"
         r"Paragraphs|Subparagraphs)")
SCHEDULE_KIND = r"(?i:clause|item|rule|regulation|form|paragraph|section|order|article)"
# "Section 24(2)(ka)", "DB 55(3)", and the old "Subsection 2(1)" (subsection (1) of section 2).
MAIN_NAME = re.compile(r"(?:" + TOP_KIND + r" )?(" + LABEL + ")" + GROUPS)
SUB_MAIN_NAME = re.compile(SUB_KIND + r" (" + LABEL + ")" + GROUPS)
# "(2)(a)", "Subsection (2)", and "Regulation (2)(c)" (a slip for 10(2)(c) in regulation 10).
RELATIVE_NAME = re.compile(r"(?:" + KIND + r" )?((?:\([0-9A-Za-z.]+\))+)")
# "Section 18(1) proviso paragraph (b)": a proviso's paragraphs are on the subsection's path.
PROVISO_NAME = re.compile(r"(.+?) proviso (?:sub)?paragraph ((?:\([0-9A-Za-z.]+\))+)")
# "Schedule 1 clause 3(2)", "Schedule 1 part D clause 2", and in a schedule
# with no label "Schedule clause 9".
SCHEDULE_NAME = re.compile(r"Schedule(?: (?!(?i:part|clause|item|rule|regulation|form|paragraph|section|order|"
                           r"article)\b)(" + LABEL + r"))?(?: (?i:part) (?:" + LABEL + r"))? " + SCHEDULE_KIND + " ("
                           + LABEL + ")" + GROUPS)
THIS_NAME = re.compile(r"(?i:This (?:section|regulation|clause|rule|article|bylaw))")
# "Sections 26 to 28", "Sections 2-6 and 12", "Subsections (1)-(4)", and
# the singular "Section 12 and 13".
LIST_NAME = re.compile(r"(?:" + KINDS + "|" + KIND + r") (.+)")
# "Part 1 (comprising sections 3 to 187)", "Part 2, comprising sections 15-29,".
PART_NAME = re.compile(r"Parts? [0-9A-Za-z.]+(?: and [0-9A-Za-z.]+)?\s*[(,]\s*(?:comprising\s+)?(?:remaining\s+)?("
                       + KINDS + r" [^()]+?)\s*\)?,?")
RANGE = re.compile(r"(.+?)\s*(?:\bto\b|-|–|—)\s*(.+)")
ITEM = re.compile(r"(" + LABEL + ")?" + GROUPS)
# Where the name ends: "Section 2(1) colour of right: repealed", "Sections 3
# and 4 were repealed", and, with neither, "Sections 2 to 3 repealed, as from".
HEAD_END = re.compile(r":| (?:was|were|has been|have been) ")
BARE_END = re.compile(r" (?=(?:repealed|revoked|expired|spent|omitted|amended|inserted|replaced|substituted|added)\b)")
OLD_OPERATION = re.compile(r"\b(?:was|were|has been|have been)\s+((?:impliedly\s+)?[a-z-]+)")
# "Repealed, as from 1 April 1987, by ...": a note naming nothing, on the provision it deletes.
BARE_NOTE = re.compile(r"(?:Repealed|Revoked|Expired|Spent)\b")

NOTES_OUTSIDE_PROVISIONS = (
    "These checks read the history notes the parser keeps on a host provision record (on_provisions). "
    "The rest (outside_provisions) are not read: the notes of Parts, subparts and schedules, of schedule "
    "paragraphs and forms, of the body element, of end-matter copies of other instruments, of the front "
    "matter (cover, long title, preamble), and of non-host text. history_notes counts every history note, "
    "as the extract does.")

CHECK_TEXT = {
    "commencement": "the note has no commencement date",
    # The date compared is the row's compared_date: for a note of one event
    # its commencement date, and for a note of several, the earliest date of
    # the events bound to that instrument (queue 10 item 1).
    "assent": "the earliest date of the note's events by the amending Act is before that Act's assent",
    "signature": "the earliest date of the note's events by the amending instrument is before it was signed",
    "identifier-mismatch": ("the note's identifier names a corpus instrument that neither its link nor its text "
                            "names, so no date is compared"),
    "deleted-unrecorded": "the provision is marked deleted, and no note records its deletion",
    "deletion-live": "a note records the provision's deletion, and the text has it in force",
    "deletion-missing": "a note records a deletion of a provision the text does not have",
    "not-monotone": "the commencement dates of the notes for one amended provision are not monotone",
    "after-version": "the note's commencement date is after the version's as-at date",
}


def _date(day: str, month: str, year: str) -> datetime.date | None:
    try:
        return datetime.date(int(year), MONTHS.index(month) + 1, int(day))
    except ValueError:
        return None


def note_events(note: dict) -> list[dict]:
    """The events the note records (queue 09 item 1, bug 2): the parser's
    ``events`` for a note with more than one ``amending-operation`` or
    ``amendment-date``, or else the note as its one event."""

    if note.get("events"):
        return note["events"]
    return [{"amending_operation": note.get("amending_operation"),
             "amendment_dates": [note["amendment_date"]] if note.get("amendment_date") else [],
             "amending_provision_href": note.get("amending_provision_href"),
             "amending_leg": note.get("amending_leg"), "raw": note.get("raw") or ""}]


def event_dates(event: dict) -> list[datetime.date]:
    """The event's dates: the first date in each of its ``amendment-date``
    elements, in order, or, when none holds one, "on <date>" in its text
    (never "with effect on")."""

    raw = " ".join((event.get("raw") or "").split())
    out = []
    for element in event.get("amendment_dates") or []:
        match = DATE.search(element)
        if match is None:
            continue
        day = _date(*match.groups())
        # Ten notes mark the retrospective date instead: "inserted (with
        # effect on 25 October 1989), on 19 December 1995".
        if re.search(r"with effect (?:on|from) " + re.escape(match.group(0)), raw):
            other = ON_DATE.search(raw)
            if other:
                day = _date(*other.groups())
        if day is not None:
            out.append(day)
    if out or event.get("amendment_dates"):
        return out
    match = ON_DATE.search(raw)
    day = _date(*match.groups()) if match else None
    return [day] if day else []


JOINED = re.compile(r"(?:^|[\s,])and$")
# The subject of a later event: the words between the last sentence break and
# its verb, "... (SR 1965/128). Section 84A was <repealed>".
SUBJECT = re.compile(r"(?:^|[.;:]\s)\s*([^.;:]*?)\s*\b(?:was|were|has been|have been)(?:\s+(?:further|in turn|also))?$")
SELF = re.compile(r"(?i:it|this (?:section|subsection|paragraph|subparagraph|clause|subclause|regulation|"
                  r"subregulation|rule|subrule|item|definition|provision|schedule|part|form|proviso))")


def subject_events(note: dict) -> list[dict]:
    """The events about the provision the note names (queue 09 item 1, bug
    2): its first; each later one joined to the one before by "and" alone
    ("Section 85B was inserted, as from ..., by ... (1960 No 32) and
    repealed, as from ...") and about it too; and each whose own subject is
    the note's provision ("... Section 84A was repealed", "This section was
    repealed", "It was further amended"). A later event with another subject
    ("..., and paragraph (d) was repealed", "That Act was in turn repealed")
    is about something else."""

    events = note_events(note)
    name = name_key(designation(note)) if designation(note) else None
    about = [True]
    for before, event in zip(events, events[1:]):
        tail = " ".join((before.get("raw") or "").split())
        if JOINED.search(tail):
            about.append(about[-1])
            continue
        match = SUBJECT.search(tail)
        subject = match.group(1).strip() if match else ""
        about.append(bool(SELF.fullmatch(subject)) or (name is not None and bool(subject)
                                                      and name_key(subject) == name))
    return [event for event, flag in zip(events, about) if flag]


def note_dates(note: dict) -> list[tuple[dict, list[datetime.date]]]:
    """(event, its dates) for each of the note's events that has a date."""

    return [(event, days) for event in note_events(note) for days in [event_dates(event)] if days]


def note_date(note: dict) -> datetime.date | None:
    """The note's commencement date: the first date of its first dated
    event (``event_dates``)."""

    dated = note_dates(note)
    return dated[0][1][0] if dated else None


def iso_date(value: str | None) -> datetime.date | None:
    if not value or value == "nulldate":
        return None
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        return None


def plain(label: str) -> str:
    """A label without its brackets: "(aa)" -> "aa"."""

    return label[1:-1] if label.startswith("(") and label.endswith(")") else label


def _groups(text: str) -> tuple[str, ...]:
    return tuple(re.findall(r"\(([^)]+)\)", text))


def named_path(name: str | None, ctx: str, holder_label: str) -> tuple[str, tuple[str, ...]] | None:
    """``(context, label path)`` that an amended-provision name gives, for a
    note held in the provision labelled ``holder_label`` in ``ctx``:

    * "Section 24(2)(ka)" or the Income Tax Act's "DB 55(3)" -> (ctx,
      ("24", "2", "ka")), (ctx, ("DB 55", "3")); the old "Subsection 2(1)"
      -> (ctx, ("2", "1"));
    * "(2)(a)" or "Subsection (2)" -> (ctx, (holder_label, "2", "a"));
    * "This section" -> (ctx, (holder_label,));
    * "Schedule 1 clause 3(2)", "Schedule 1 part D clause 2" -> ("sch1",
      ("3", "2")), ("sch1", ("2",)): a schedule's Parts are not on the path.
      "Schedule clause 9", in a schedule with no label, is a clause of the
      holder's schedule.

    None for any other name (definitions, headings, Parts, forms by name)."""

    if not name:
        return None
    name = " ".join(name.split())
    if name.startswith("Schedule Schedule "):
        name = name[len("Schedule "):]
    match = MAIN_NAME.fullmatch(name)
    if match:
        label, groups = match.groups()
        return ctx, (label, *_groups(groups))
    match = SUB_MAIN_NAME.fullmatch(name)
    if match:
        # "Subsection 2(1)" is subsection (1) of section 2; "Subsection 6"
        # is the holder's subsection 6.
        label, groups = match.groups()
        return ctx, (label, *_groups(groups)) if groups else (holder_label, label)
    match = PROVISO_NAME.fullmatch(name)
    if match:
        head = named_path(match.group(1), ctx, holder_label)
        return (head[0], (*head[1], *_groups(match.group(2)))) if head is not None else None
    match = RELATIVE_NAME.fullmatch(name)
    if match:
        return ctx, (holder_label, *_groups(match.group(1)))
    if THIS_NAME.fullmatch(name):
        return ctx, (holder_label,)
    match = SCHEDULE_NAME.fullmatch(name)
    if match:
        schedule, label, groups = match.groups()
        if schedule is not None:
            return "sch" + schedule.replace(" ", ""), (label, *_groups(groups))
        if ctx.startswith("sch#"):
            return ctx, (label, *_groups(groups))
    return None


def _items(text: str, ctx: str, holder_label: str, relative: bool) -> list[tuple] | None:
    """The targets a list names: "26 to 28", "2-6 and 12", "(1)-(4)",
    "2(3) and (4)". None when an item is not a label (it may name another
    kind of provision, such as "Schedule 11")."""

    out = []
    previous: tuple[str, ...] = (holder_label,) if relative else ()
    for item in re.split(r",\s*and\s+|,\s*|\s+and\s+", text.strip()):
        if re.match(r"[A-Za-z]{3,} ", item):
            # "Sections 14, 15, 48 and Schedule 11": another kind of
            # provision ends the list.
            break
        bounds = RANGE.fullmatch(item)
        ends = [bounds.group(1), bounds.group(2)] if bounds else [item]
        paths = []
        for end in ends:
            match = ITEM.fullmatch(end.strip())
            if match is None or not end.strip():
                return None
            label, groups = match.groups()
            if label is not None:
                path = (label, *_groups(groups))
            elif previous:
                # "(4)" after "2(3)" is 2(4); "(1)" in "Subsections (1)-(4)"
                # is the holder's.
                base = previous[:-1] if len(previous) > 1 or not relative else previous
                path = (*base, *_groups(groups))
            else:
                return None
            paths.append(path)
        if len(paths) == 2:
            low, high = paths
            if len(low) != len(high) or low[:-1] != high[:-1]:
                return None
            out.append((ctx, low, high[-1]))
        else:
            out.append((ctx, paths[0], None))
        previous = paths[-1]
    return out or None


def note_targets(note: dict, ctx: str, holder_label: str,
                 holder_path: tuple[str, ...] | None = None) -> list[tuple] | None:
    """What a note names, as targets ``(context, label path, upto)``:
    ``upto`` None for one provision (and what it contains), or the last
    label of a range at the path's depth ("Sections 26 to 28" -> ("body",
    ("26",), "28")). Read from the note's designation: a label path
    (``note_path``), a list or range of sections or subsections, or a Part
    with the sections it comprises ("Part 1 (sections 2 to 60)"). A note
    that names nothing and starts "Repealed, as from ..." names the
    provision holding it, given as ``holder_path`` only when that provision
    is itself marked deleted (``bare_path``). None when the name is none of
    these (a definition, a heading, a Part alone)."""

    found = note_path(note, ctx, holder_label)
    if found is not None:
        return [(found[0], found[1], None)]
    name = designation(note)
    if not name:
        raw = " ".join((note.get("raw") or "").split())
        if holder_path and BARE_NOTE.match(raw):
            return [(ctx, tuple(holder_path), None)]
        return None
    name = " ".join(name.split())
    match = PART_NAME.fullmatch(name)
    if match:
        name = match.group(1)
    match = LIST_NAME.fullmatch(name)
    if match is None:
        return None
    relative = name.lower().startswith(("sub", "paragraph"))
    return _items(match.group(1), ctx, holder_label, relative)


def label_key(label: str) -> tuple:
    """An ordering key for labels in a range: "54A" after "54", "CX 16"
    with "CX 17"; letters ("aa") in alphabetical order."""

    match = re.fullmatch(r"(?:([A-Z]{2}) )?(\d+)([A-Za-z]*)(.*)", label)
    if match:
        return match.group(1) or "", 0, int(match.group(2)), match.group(3).lower(), match.group(4)
    return "", 1, 0, label.lower(), ""


def in_range(label: str, low: str, high: str) -> bool:
    key, first, last = label_key(label), label_key(low), label_key(high)
    return key[:2] == first[:2] == last[:2] and first <= key <= last


def flat(path: tuple[str, ...]) -> tuple[str, ...]:
    """The path as notes name it when labels repeat their parent's: clause
    10's subclause "10.5" is "Clause 10.5", so ("10", "10.5") -> ("10.5",)."""

    return tuple(label for index, label in enumerate(path)
                 if not (index + 1 < len(path) and path[index + 1].startswith(label + ".")))


def covers(target: tuple, ctx: str, path: tuple[str, ...]) -> bool:
    """Whether a target names the provision at ``(ctx, path)`` or one containing it."""

    target_ctx, labels, upto = target
    if target_ctx != ctx or not labels:
        return False
    size = len(labels)
    for candidate in {path, flat(path)}:
        if len(candidate) < size:
            continue
        if upto is None and candidate[:size] == labels:
            return True
        if upto is not None and candidate[:size - 1] == labels[:-1] and in_range(candidate[size - 1], labels[-1], upto):
            return True
    return False


def names_top(target: tuple, label: str) -> bool:
    """Whether a target names the provision labelled ``label`` or something in it."""

    _, labels, upto = target
    if len(labels) == 1 and upto is not None:
        return in_range(label, labels[0], upto)
    # "Clause 10.5" names subclause 10.5 of clause 10.
    return labels[0] == label or labels[0].startswith(label + ".")


class _Named:
    """The targets of an instrument's deletion notes, to ask whether any covers a provision."""

    def __init__(self):
        self.paths: set[tuple[str, tuple[str, ...]]] = set()
        self.ranges: dict[tuple[str, tuple[str, ...]], list[tuple[str, str]]] = {}

    def add(self, target: tuple) -> None:
        ctx, labels, upto = target
        if not labels:
            return
        if upto is None:
            self.paths.add((ctx, labels))
        else:
            self.ranges.setdefault((ctx, labels[:-1]), []).append((labels[-1], upto))

    def covers(self, ctx: str, path: tuple[str, ...]) -> bool:
        for candidate in {path, flat(path)}:
            for size in range(1, len(candidate) + 1):
                if (ctx, candidate[:size]) in self.paths:
                    return True
                if any(in_range(candidate[size - 1], low, high)
                       for low, high in self.ranges.get((ctx, candidate[:size - 1]), [])):
                    return True
        return False


CONTAINERS = {"part", "subpart", "schedule"}


def in_deleted_containers(instrument: dict) -> set[tuple[str, str]]:
    """``(context, label)`` of each provision inside a deleted Part, subpart
    or schedule, from the instrument's tree and the statuses of its
    targets. The parser keeps the notes of provisions, not of Parts and
    schedules, so a note recording such a container's deletion is not seen."""

    targets = {target["id"]: target for target in instrument.get("targets") or [] if target.get("id")}
    out: set[tuple[str, str]] = set()

    def walk(nodes: list[dict], ctx: str, deleted: bool) -> None:
        for node in nodes:
            target = targets.get(node.get("id") or "")
            here, gone = ctx, deleted
            if node["kind"] in CONTAINERS and target is not None:
                here = target["ctx"] if node["kind"] == "schedule" else ctx
                gone = deleted or target.get("deletion_status") in DELETION_STATUSES
            if node.get("label") and node["kind"] not in CONTAINERS:
                if gone:
                    out.add((here, plain(node["label"])))
                continue
            walk(node.get("children") or [], here, gone)

    walk(instrument.get("tree") or [], "body", False)
    return out


def path_of(record: dict) -> tuple[str, ...]:
    """A provision's label path without brackets, as notes name it."""

    return tuple(plain(label) for label in record["path"])


def marked_deletion(record: dict) -> str | None:
    """The deletion status the text marks on a provision: its own
    ``deletion-status``, or else that of its body when the body is one
    unlabelled subsection marked deleted (``body_deletion_status``: Income
    Tax Act 2007 s MB 14, queue 09 item 1, bug 4)."""

    return record.get("deletion_status") or record.get("body_deletion_status")


def bare_path(record: dict) -> tuple[str, ...] | None:
    """The path a note naming nothing ("Repealed, as from ...") names when
    this record holds it: the record's own, if it is itself marked deleted.
    On a provision in force such a note may concern a subsection."""

    return path_of(record) if marked_deletion(record) in DELETION_STATUSES else None


def top(record: dict) -> str:
    """The label of the provision a record belongs to ("" if it has none)."""

    path = path_of(record)
    return path[0] if path else ""


def designation(note: dict) -> str | None:
    """What the note amends, as its text names it before the colon (or, in
    older notes, before "was" or "were"): "Section 2(1) colour of right"
    where the ``amended-provision`` element holds only "Section 2(1)" (a
    definition in subsection (1)), and "Part 1 (sections 2 to 60)" where it
    holds only "1". The element's text when the note's text does not hold
    it; without an element, the text before the colon or verb."""

    element = " ".join((note.get("amended_provision") or "").split()).rstrip(":,").strip()
    raw = " ".join((note.get("raw") or "").split())
    end = HEAD_END.search(raw) or BARE_END.search(raw)
    head = raw[:end.start()].strip() if end else ""
    # "Section 40, which amended section 84(f) of the principal Act, was repealed"
    head = re.sub(r", which .*$", "", head)
    if not element:
        return head if head and len(head) <= 120 else None
    if element in head and len(head) <= len(element) + 120:
        return head
    return element


DEFINITION_PARAGRAPH = re.compile(r"(.+) (?:sub)?paragraph ((?:\([0-9A-Za-z.]+\))+)")


def note_path(note: dict, ctx: str, holder_label: str) -> tuple[str, tuple[str, ...]] | None:
    """The ``(context, label path)`` a note amends, read from its
    designation (``named_path``). One more form: a paragraph of a
    definition, "Section CF 1(2) accident compensation payment paragraph
    (i)", is the element's path ("Section CF 1(2)") and the paragraph's
    labels. The defined term in between is not matched: two definitions in
    one subsection can both have a paragraph (i)."""

    name = designation(note)
    found = named_path(name, ctx, holder_label)
    element = " ".join((note.get("amended_provision") or "").split())
    if found is not None or not name or not element or name == element or not name.startswith(element):
        return found
    match = DEFINITION_PARAGRAPH.fullmatch(name[len(element):].strip())
    head = named_path(element, ctx, holder_label)
    if match is None or head is None:
        return None
    return head[0], (*head[1], *re.findall(r"\(([^)]+)\)", match.group(2)))


def _operation(note: dict) -> str:
    """The note's operation: its ``amending-operation``, or without one the
    words after the colon ("inserted, on ..." -> "inserted")."""

    operation = note.get("amending_operation")
    if not operation:
        raw = " ".join((note.get("raw") or "").split())
        end = HEAD_END.search(raw)
        if end is None:
            operation = ""
        elif end.group() == ":":
            operation = re.split(r"[,(]", raw[end.end():], maxsplit=1)[0]
        else:
            # "Sections 6 to 14 were repealed, as from 1 July 2003, ..."
            match = OLD_OPERATION.match(raw, end.start() + 1)
            operation = match.group(1) if match else ""
    return " ".join(operation.lower().split())


def _deletes(item: dict) -> bool:
    """Whether a note or event's operation records a deletion."""

    return _operation(item).startswith(DELETING)


# Queue 09 item 1, bug 3: "In subsection (1) the words the Corporation or
# ... were omitted" removes words from subsection (1), which stays. The
# subject of the operation is the words, alone or placed by "In ...".
WORDS_SUBJECT = re.compile(r"(?:In\s+[^;]*?\s+)?the\s+(?:words?|expressions?)\b", re.IGNORECASE)


def removes_words(item: dict) -> bool:
    """Whether a note or event that records a deletion removes words from
    its provision, not the provision: the subject of its operation (its
    text before the operation) is "the words", "the word" or "the
    expression", alone or placed by "In ..." ("The words returnable in the
    said Court were omitted", "In subsection (1) the words the Corporation
    or ... were omitted", "In subsection (4) the expression or section 46
    was omitted"). A partial deletion: the provision stays in the text
    (queue 09 item 1, bug 3). A subject that names a provision first
    ("Subsection (3), and the words ... in subsection (2), were repealed")
    still deletes that provision."""

    operation = _operation(item)
    if not operation:
        return False
    text = " ".join((item.get("raw") or "").split())
    cut = text.lower().find(operation)
    return cut > 0 and bool(WORDS_SUBJECT.match(text[:cut]))


def _deletes_provision(item: dict) -> bool:
    """Whether a note or event records the deletion of its provision: a
    deleting operation that does not remove words only (``removes_words``)."""

    return _deletes(item) and not removes_words(item)


def deleting(note: dict) -> bool:
    """Whether an event about the note's own provision records its deletion
    ("inserted ... and repealed ..." does; ``subject_events``). Words
    omitted from it do not (``removes_words``)."""

    return any(_deletes_provision(event) for event in subject_events(note))


def removing_words(note: dict) -> bool:
    """Whether the note records only a partial deletion of its provision
    (its status in the deletion checks): an event about it removes words
    (``removes_words``) and none deletes it. Such a note is an amendment of
    the provision, not a deletion note."""

    return not deleting(note) and any(_deletes(event) and removes_words(event) for event in subject_events(note))


# Backlog B7: PCO's editorial change "to show the effect of any amendment or
# repeal" (Legislation Act 2019 s 87(o)), recorded in a provision's note.
EDITORIAL_EFFECT = re.compile(r"\b87\(o\)")


def shows_effect(note: dict) -> bool:
    """An editorial-change note made under section 87(o) of the
    Legislation Act 2019, which lets PCO change the text to show the effect
    of an amendment or repeal ("Section 329(1)(m): editorial change made by
    the PCO, on 29 April 2026, under sections 86(1) and 87(o) of the
    Legislation Act 2019")."""

    raw = " ".join((note.get("raw") or "").split())
    return (_operation(note).startswith("editorial change") and "Legislation Act 2019" in raw
            and bool(EDITORIAL_EFFECT.search(raw)))


def restoring(item: dict) -> bool:
    return _operation(item).startswith(RESTORING)


def amendment(item: dict) -> bool:
    """A note or event in a provision's sequence of amendments: not the one
    that made its text ("inserted", "replaced", "renumbered"), not a
    deletion, and not PCO's editorial changes or a commencement ("sections 3
    to 6 brought into force")."""

    operation = _operation(item)
    return not (restoring(item) or _deletes_provision(item) or operation.startswith(("renumbered", "editorial"))
                or "brought into force" in operation)


def _excerpt(note: dict) -> str:
    return (note.get("raw") or "")[:EXCERPT]


def name_key(text: str | None) -> str:
    """Text for comparing a title with a note: case, diacritics, dashes,
    apostrophes, brackets and other punctuation ignored, and padded with
    spaces, so that a title matches whole words only ("Land Act 1948" is
    not in "Island Act 1948")."""

    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    text = re.sub(r"[’‘'`]", "", text)
    return " " + " ".join(re.sub(r"[^0-9a-z]+", " ", text).split()) + " "


# One letter written straight after a year (queue 10 item 4). Two notes of
# the Reserves and other Lands Disposal and Public Bodies Empowering Act 1922
# (act_public_1922_50) name their amending Act "... Empowering Act 1924x
# (1924 No 55)" and "Decimal Currency Act 1964x (1964 No 27)": a stray "x"
# in the published text, after the year of the Act the identifier names.
YEAR_LETTER = re.compile(r" ((?:18|19|20)\d\d)[a-z](?= )")


def title_key(text: str | None) -> str:
    """``name_key``, with one letter straight after a four-digit year
    dropped ("Decimal Currency Act 1964x" reads as "Decimal Currency Act
    1964"). For titles only: provision designations keep their letters."""

    return YEAR_LETTER.sub(r" \1", name_key(text))


def names_title(note: dict, title: str | None) -> bool:
    """Whether the note's text gives the title (``title_key``)."""

    return bool(title) and title_key(title) in title_key(note.get("raw"))


# What the date check does with a note whose one identifier is not borne out
# (queue 09 item 1, bug 1). Each is counted under ``assent.not_checked``.
IDENTIFIER_MISMATCH = ("identifier-mismatch: the note's identifier names a corpus instrument that neither its link "
                       "nor its text names")
VARIANT_OUTSIDE = ("format variant: the secondary legislation of the note's Act-form number is outside the corpus")
# Queue 09 item 1, bug 2: a later event of a note with the amending
# instrument of an earlier one ("The first proviso was amended, as from 15
# April 1976, by ... (1976 No 30). The second proviso was amended, as from 15
# April 1976, by ... (1976 No 30)").
SAME_INSTRUMENT = "an earlier event of the note has the same amending instrument (compared once)"


class _Dates:
    """Assent and signature dates of corpus instruments, from the index."""

    def __init__(self, corpus):
        self.corpus = corpus
        self.dated = corpus is not None and any("dates" in entry for entry in corpus.files)
        self.by_work = {}
        if corpus is not None:
            for entry in corpus.files:
                self.by_work.setdefault(normal_work_id(entry["work_id"]), entry)

    def amending(self, note: dict, citing_work: str = "") -> dict:
        """The note's amending instrument: ``entry`` (its corpus entry, or
        None), ``how`` it was found (or why it was not), ``confirmed_by``
        ("link" or "title" for an identifier) and, for a note whose
        identifier the note itself does not bear out, the ``mismatch``
        fields of its row.

        One identifier names a candidate: its work, and in a regulation's
        note an Act-form number, "(2005 No 171)", may also be the secondary
        legislation of that year and number (``act_form_secondary``, a named
        format variant, queue 06 item 5). A candidate is bound only when the
        note agrees with it (queue 09 item 1): the link's one host holder is
        that instrument (structure first), or else the note's text gives its
        title (``names_title``). With neither, nothing is bound:

        * the identifier's work is not in the corpus: "identifier outside the
          corpus", as before;
        * a regulation's Act-form number whose Act the note names by neither
          link nor title, while the secondary legislation of that number is
          not in the corpus: the format variant, outside the corpus;
        * otherwise the note's identifier and its own link or text disagree:
          its own reported class (``IDENTIFIER_MISMATCH``), never a bind.

        A note with no identifier is bound to the one corpus file holding its
        amending-provision link, as before."""

        identifiers = note_identifiers(note.get("raw") or "")
        if len(identifiers) > 1:
            return {"entry": None, "how": "several identifiers"}
        if identifiers:
            identifier = identifiers[0]
            work = identifier_work_id(identifier) or ""
            variant = act_form_secondary(identifier, citing_work)
            candidates = [(work, "identifier")] + ([(variant, "format variant")] if variant else [])
            holder = self._one_host_work(note)
            for candidate, how in candidates:
                if holder is not None and holder == candidate and candidate in self.by_work:
                    return {"entry": self.by_work[candidate], "how": how, "confirmed_by": "link"}
            for candidate, how in candidates:
                entry = self.by_work.get(candidate)
                if entry is not None and names_title(note, entry.get("title")):
                    return {"entry": entry, "how": how, "confirmed_by": "title"}
            if work not in self.by_work:
                return {"entry": None, "how": "identifier outside the corpus"}
            if variant and holder is None and variant not in self.by_work:
                return {"entry": None, "how": VARIANT_OUTSIDE}
            named = self.by_work[work]
            return {"entry": None, "how": IDENTIFIER_MISMATCH,
                    "mismatch": {"note_identifier": identifier, "identifier_work_id": named["work_id"],
                                 "identifier_title": named.get("title"), "link_holder_work_id": holder,
                                 "amending_leg": note.get("amending_leg")}}
        href = note.get("amending_provision_href")
        if not href:
            return {"entry": None, "how": "no identifier and no link"}
        files = {holder["work_id"] for holder in self.corpus.holders(href) if holder["class"] == HOST}
        if len(files) == 1:
            return {"entry": self.by_work.get(normal_work_id(next(iter(files)))), "how": "link holder"}
        return {"entry": None, "how": "no identifier, and the link has no single corpus holder"}

    def _one_host_work(self, note: dict) -> str | None:
        """The work of the one corpus file whose host copy the note's link targets."""

        href = note.get("amending_provision_href")
        if not href or self.corpus is None:
            return None
        works = {normal_work_id(holder["work_id"]) for holder in self.corpus.holders(href) if holder["class"] == HOST}
        return next(iter(works)) if len(works) == 1 else None


def chain_checks(instruments: list[dict], corpus=None) -> tuple[list[dict], dict]:
    """Rows (one per finding) and a summary of the three checks."""

    dates = _Dates(corpus)
    rows: list[dict] = []
    counts = {
        "notes": 0,
        # Notes; with the events of the dated ones (queue 09 item 1, bug 2):
        # each event is compared with its own amending instrument.
        "commencement": {"dated": 0, "undated": 0, "dated_events": 0, "notes_with_several_dates": 0},
        "assent": {"checked": 0, "before": 0, "checked_against": {"assent": 0, "signature": 0},
                   "before_by_date": {"assent": 0, "signature": 0},
                   "found_by": {"identifier": 0, "format variant": 0, "link holder": 0},
                   # What bore out an identifier or format variant (queue 09 item 1).
                   "confirmed_by": {"link": 0, "title": 0},
                   "not_checked": {}},
        # ``marked_on_its_body``: deleted provisions whose deletion is marked
        # on their one unlabelled subsection, not on themselves (queue 09
        # item 1, bug 4; ``marked_deletion``).
        "deletions": {"deleted_provisions": 0, "marked_on_its_body": 0, "recorded": 0, "recorded_on_it_or_above": 0,
                      "recorded_elsewhere": 0, "recorded_by_an_editorial_change": 0,
                      "not_checked_inside_a_deleted_part_or_schedule": 0, "unrecorded": 0,
                      "unrecorded_with_no_note_above": 0, "unrecorded_with_a_deletion_note_not_read": 0},
        # ``partial_deletions_words_removed``: notes whose only deletion
        # removes words from the provision ("the words ... were omitted"),
        # which stays: partial deletions, not deletion notes, so not in
        # ``notes`` (queue 09 item 1, bug 3).
        "deletion_notes": {"notes": 0, "deleted_in_text": 0, "missing_in_a_deleted_provision": 0,
                           "restored_later": 0, "live": 0, "not_in_text": 0, "partial_deletions_words_removed": 0,
                           "not_checked": {}},
        "versions": {"sequences": 0, "rising": 0, "falling": 0, "constant": 0, "not_monotone": 0,
                     "after_version_date": 0, "after_version_date_editorial": 0, "as_at_checked": 0},
    }

    # Every history note of the instruments (their ``notes`` lists, as in the
    # extract) against the notes these checks read: those on host provision
    # records. The rest sit outside every host provision (queue 09 item 3).
    outside = {"history_notes": 0, "on_provisions": 0, "outside_provisions": 0, "instruments_without_a_notes_list": 0}

    def skip(group: dict, reason: str) -> None:
        group["not_checked"][reason] = group["not_checked"].get(reason, 0) + 1

    for instrument in in_id_order(instruments):
        provisions = instrument.get("provisions") or []
        every = notes_count(instrument)
        if every is not None:
            held = sum(len(record.get("history") or []) for record in provisions)
            outside["history_notes"] += every
            outside["on_provisions"] += held
            outside["outside_provisions"] += every - held
        else:
            outside["instruments_without_a_notes_list"] += 1
        base = {"instrument_id": instrument["id"], "instrument_title": instrument["title"]}
        citing_work = normal_work_id(work_id_of(Path(instrument.get("source_path") or instrument["id"])))
        as_at = iso_date(instrument.get("date_as_at"))
        by_path: dict[tuple[str, tuple[str, ...]], list[dict]] = {}
        by_flat: dict[tuple[str, tuple[str, ...]], list[dict]] = {}
        named = _Named()
        containers_deleted = in_deleted_containers(instrument)
        for record in provisions:
            path = path_of(record)
            by_path.setdefault((record["ctx"], path), []).append(record)
            if flat(path) != path:
                by_flat.setdefault((record["ctx"], flat(path)), []).append(record)
            for note in record.get("history") or []:
                if deleting(note):
                    for target in note_targets(note, record["ctx"], top(record), bare_path(record)) or []:
                        named.add(target)

        def lookup(ctx: str, labels: tuple[str, ...]) -> list[dict]:
            return by_path.get((ctx, labels)) or by_flat.get((ctx, labels)) or []

        def in_text(target: tuple) -> list[tuple[str, ...]]:
            """The label paths in the text that a range target holds, in document order."""

            ctx, labels, _ = target
            out = []
            for record in provisions:
                path = path_of(record)
                if record["ctx"] != ctx or path in out:
                    continue
                if any(len(candidate) == len(labels) and covers(target, ctx, candidate)
                       for candidate in {path, flat(path)}):
                    out.append(path)
            return out

        def deleted_in_text(target: dict) -> bool:
            """Deleted itself (on it or on its body, ``marked_deletion``),
            through a provision above it, or through a Part or schedule
            above it (its effective status)."""

            path = path_of(target)
            return target["status"] in DELETION_STATUSES or any(
                marked_deletion(other) in DELETION_STATUSES
                for size in range(1, len(path) + 1)
                for other in by_path.get((target["ctx"], path[:size]), []))

        def container_deleted(ctx: str, labels: tuple[str, ...]) -> bool:
            """Whether a provision that would contain ``labels`` is in the text and deleted."""

            return any(deleted_in_text(other) for size in range(len(labels) - 1, 0, -1)
                       for other in lookup(ctx, labels[:size]))

        def restores(other: dict, note: dict, when: datetime.date | None) -> bool:
            """Whether ``other`` puts back what ``note`` deleted on ``when``:
            an event of another note, about its own provision, that inserts
            or replaces and is dated later; or, in the deleting note itself,
            such an event after its deletion ("repealed ... and re-enacted")."""

            events = subject_events(other)
            if other is note:
                last = max(number for number, event in enumerate(events) if _deletes_provision(event))
                return any(restoring(event) for event in events[last + 1:])
            return when is not None and any(restoring(event) and days and days[0] > when
                                            for event in events for days in [event_dates(event)])

        def restored_after(target: dict, note: dict, when: datetime.date | None) -> bool:
            """A later event that inserts or replaces the provision or one
            containing it (``restores``)."""

            path = path_of(target)
            for holder, other in notes_over(target):
                if not restores(other, note, when):
                    continue
                if any(covers(item, target["ctx"], path)
                       for item in note_targets(other, holder["ctx"], top(holder)) or []):
                    return True
            return False

        def notes_over(record: dict) -> list[tuple[dict, dict]]:
            """(holder, note) for the notes in this record's history and in
            the histories of the records above it in its provision."""

            out = []
            path = path_of(record)
            for size in range(1, len(path) + 1):
                for holder in by_path.get((record["ctx"], path[:size]), []):
                    out.extend((holder, note) for note in holder.get("history") or [])
            return out

        def row(check: str, holder: dict, note: dict | None, **extra) -> dict:
            out = {**base, "check": check, "reason": CHECK_TEXT[check], "holder_id": holder.get("id") or None,
                   "holder_path": f"{holder['ctx']}:{'/'.join(holder['path'])}", "holder_status": holder["status"]}
            if note is not None:
                out.update(note_id=note.get("id"), excerpt=_excerpt(note))
                when = note_date(note)
                out["note_date"] = when.isoformat() if when else None
            out.update(extra)
            return out

        for record in provisions:
            history = record.get("history") or []
            # 1. Dates, read from every event of the note (bug 2).
            for note in history:
                counts["notes"] += 1
                dated = note_dates(note)
                if not dated:
                    counts["commencement"]["undated"] += 1
                    rows.append(row("commencement", record, note))
                    continue
                counts["commencement"]["dated"] += 1
                counts["commencement"]["dated_events"] += len(dated)
                # A note with more than one date lists them in its rows.
                several = {}
                if len(dated) > 1 or len(dated[0][1]) > 1:
                    several = {"events": [{"operation": _operation(event) or None,
                                           "dates": [day.isoformat() for day in days]} for event, days in dated]}
                    counts["commencement"]["notes_with_several_dates"] += 1
                if as_at is not None:
                    counts["versions"]["as_at_checked"] += 1
                    latest, last = max((day, number) for number, (_, days) in enumerate(dated) for day in days)
                    if latest > as_at:
                        operation = _operation(dated[last][0])
                        counts["versions"]["after_version_date"] += 1
                        counts["versions"]["after_version_date_editorial"] += operation.startswith("editorial")
                        rows.append(row("after-version", record, note, version_as_at=as_at.isoformat(),
                                        operation=operation or None, **several))
                # Each event is bound to its own amending instrument. Events
                # of one note bound to the same instrument are compared once,
                # at their earliest date.
                compared: dict[str, dict] = {}
                for number, (event, days) in enumerate(dated, 1):
                    which = {"event": number} if len(dated) > 1 else {}
                    if corpus is None:
                        skip(counts["assent"], "no corpus index")
                        continue
                    if not dates.dated:
                        skip(counts["assent"], "the corpus index has no dates")
                        continue
                    found = dates.amending(event, citing_work)
                    entry, how = found["entry"], found["how"]
                    if entry is None:
                        skip(counts["assent"], how)
                        if "mismatch" in found:
                            rows.append(row("identifier-mismatch", record, note, **which, **found["mismatch"],
                                            **several))
                        continue
                    if entry["work_id"] in compared:
                        skip(counts["assent"], SAME_INSTRUMENT)
                        earlier = compared[entry["work_id"]]
                        earlier["day"] = min(earlier["day"], min(days))
                        continue
                    compared[entry["work_id"]] = {"entry": entry, "how": how, "confirmed": found.get("confirmed_by"),
                                                  "day": min(days), "which": which}
                for item in compared.values():
                    entry, how, confirmed = item["entry"], item["how"], item["confirmed"]
                    kind = "assent" if entry["kind"] == "act" else "signature"
                    made = iso_date((entry.get("dates") or {}).get("assent" if kind == "assent" else "signed"))
                    if made is None:
                        skip(counts["assent"], f"the amending instrument has no {kind} date")
                        continue
                    counts["assent"]["checked"] += 1
                    counts["assent"]["checked_against"][kind] += 1
                    counts["assent"]["found_by"][how] += 1
                    if confirmed:
                        counts["assent"]["confirmed_by"][confirmed] += 1
                    if item["day"] < made:
                        counts["assent"]["before"] += 1
                        counts["assent"]["before_by_date"][kind] += 1
                        extra = {"amending_confirmed_by": confirmed} if confirmed else {}
                        # note_date is the note's first date; compared_date
                        # is the date compared, which differs for a later
                        # event ("event": 3) or events merged at an earlier
                        # date.
                        rows.append(row(kind, record, note, **item["which"], compared_date=item["day"].isoformat(),
                                        amending_work_id=entry["work_id"], amending_title=entry.get("title"),
                                        amending_found_by=how, **extra,
                                        **{f"amending_{kind}_date": made.isoformat()}, **several))
            # 3. Versions: one amended provision's dates, in document order.
            # A note stands at its commencement date: the later events of one
            # note ("amended, as from 18 November 1964, ... further amended,
            # as from 23 November 1967") continue it, and PCO places the note
            # by its first.
            series: dict[str, list[tuple[datetime.date, dict]]] = {}
            for note in history:
                when = note_date(note)
                name = designation(note)
                if when is not None and name:
                    series.setdefault(name, []).append((when, note))
            for name, items in series.items():
                # PCO lists the note that made the current text first
                # ("inserted", "replaced"), then the amendments, newest
                # first in recent versions and oldest first in older ones.
                # The amendments' dates are compared, in either direction.
                items = [(when, note) for when, note in items if amendment(note)]
                if len(items) < 2:
                    continue
                counts["versions"]["sequences"] += 1
                days = [when for when, _ in items]
                rising = all(a <= b for a, b in zip(days, days[1:]))
                falling = all(a >= b for a, b in zip(days, days[1:]))
                if rising and falling:
                    counts["versions"]["constant"] += 1
                elif rising:
                    counts["versions"]["rising"] += 1
                elif falling:
                    counts["versions"]["falling"] += 1
                else:
                    counts["versions"]["not_monotone"] += 1
                    rows.append(row("not-monotone", record, None, amended_provision=name,
                                    notes=[{"note_id": note.get("id"), "note_date": when.isoformat(),
                                            "excerpt": _excerpt(note)} for when, note in items]))
            # 2a. A deleted provision has a note recording its deletion: a
            # note on it or on a provision above it, or else anywhere in the
            # instrument, that records a deletion and names it, a provision
            # containing it, a range or list holding it, or a Part comprising it.
            if marked_deletion(record) in DELETION_STATUSES:
                group = counts["deletions"]
                group["deleted_provisions"] += 1
                group["marked_on_its_body"] += not record.get("deletion_status")
                path = path_of(record)
                above = notes_over(record)
                deleting_above = [(holder, note) for holder, note in above if deleting(note)]
                unread = 0
                here = False
                for holder, note in deleting_above:
                    targets = note_targets(note, holder["ctx"], top(holder), bare_path(holder))
                    if targets is None:
                        unread += 1
                    elif any(covers(target, record["ctx"], path) for target in targets):
                        here = True
                        break
                if here:
                    group["recorded"] += 1
                    group["recorded_on_it_or_above"] += 1
                elif named.covers(record["ctx"], path):
                    group["recorded"] += 1
                    group["recorded_elsewhere"] += 1
                elif any(covers(target, record["ctx"], path)
                         for holder, note in above if shows_effect(note)
                         for target in note_targets(note, holder["ctx"], top(holder), bare_path(holder)) or []):
                    # Recorded as an editorial change to show the effect of a
                    # repeal (Legislation Act 2019 s 87(o); backlog B7).
                    group["recorded"] += 1
                    group["recorded_by_an_editorial_change"] += 1
                elif (record["ctx"], top(record)) in containers_deleted:
                    group["not_checked_inside_a_deleted_part_or_schedule"] += 1
                else:
                    group["unrecorded"] += 1
                    if not above:
                        group["unrecorded_with_no_note_above"] += 1
                    elif unread:
                        group["unrecorded_with_a_deletion_note_not_read"] += 1
                    body = {} if record.get("deletion_status") else {"deletion_marked_on": "its one unlabelled subsection"}
                    rows.append(row("deleted-unrecorded", record, None, deletion_status=marked_deletion(record),
                                    **body, notes_above=len(above), deletion_notes_above=len(deleting_above),
                                    deletion_notes_not_read=unread))
            # 2b. A note recording a deletion names a deleted provision.
            for note in history:
                if not deleting(note):
                    # Words omitted from the provision are a partial
                    # deletion: counted, and not checked against the text.
                    counts["deletion_notes"]["partial_deletions_words_removed"] += removing_words(note)
                    continue
                group = counts["deletion_notes"]
                group["notes"] += 1
                targets = note_targets(note, record["ctx"], top(record), bare_path(record))
                if targets is None:
                    skip(group, "the amended provision is not a label path")
                    continue
                ctx = record["ctx"]
                holder_tops = {top(record), (flat(path_of(record)) or ("",))[0]}
                if any(target[0] != ctx for target in targets) or not any(
                        names_top(target, label) for target in targets for label in holder_tops):
                    skip(group, "the note names a provision other than its holder")
                    continue
                if ctx.startswith("sch") and " part " in f" {(designation(note) or '').lower()} ":
                    skip(group, "the note names a schedule Part, which is not on the label path")
                    continue
                named_paths: list[tuple[str, ...]] = []
                missing: list[tuple[str, ...]] = []
                duplicate = False
                for target in targets:
                    # A range none of whose provisions is in the text stands
                    # for its first label.
                    for labels in [target[1]] if target[2] is None else in_text(target) or [target[1]]:
                        found = lookup(ctx, labels)
                        if len(found) > 1:
                            duplicate = True
                        elif not found:
                            missing.append(labels)
                        else:
                            named_paths.append(labels)
                if duplicate:
                    skip(group, "two provisions have that label path")
                    continue
                # Subsections of a repealed section are not in the text: the
                # repeal of the section removed them.
                gone = [labels for labels in missing if container_deleted(ctx, labels)]
                missing = [labels for labels in missing if labels not in gone]
                if missing:
                    group["not_in_text"] += 1
                    rows.append(row("deletion-missing", record, note, named_path=f"{ctx}:{'/'.join(missing[0])}"))
                    continue
                # The date of the note's (last) deleting event.
                when = max((days[0] for event in subject_events(note) if _deletes_provision(event)
                            for days in [event_dates(event)] if days), default=None)
                live = [lookup(ctx, labels)[0] for labels in named_paths
                        if not deleted_in_text(lookup(ctx, labels)[0])]
                if not live:
                    group["deleted_in_text"] += 1
                    group["missing_in_a_deleted_provision"] += bool(gone)
                    continue
                unrestored = [target for target in live if not restored_after(target, note, when)]
                if not unrestored:
                    group["restored_later"] += 1
                    continue
                group["live"] += 1
                rows.append(row("deletion-live", record, note,
                                named_path=f"{ctx}:{'/'.join(path_of(unrestored[0]))}",
                                named_status=unrestored[0]["status"]))
    by_check: dict[str, int] = {}
    for item in rows:
        by_check[item["check"]] = by_check.get(item["check"], 0) + 1
    summary = {
        "notes": counts["notes"],
        "notes_outside_provisions": {**outside, "note": NOTES_OUTSIDE_PROVISIONS},
        "findings": len(rows),
        "findings_by_check": dict(sorted(by_check.items())),
        "checks": {key: value for key, value in counts.items() if key != "notes"},
        "check_text": CHECK_TEXT,
        "note": ("Descriptive structural findings, not defects: a note dated before the amending Act's assent "
                 "is usually a retrospective provision, and PCO lists the note that made a provision's text first, "
                 "then its amendments, newest first in recent versions and oldest first in older ones. Report "
                 "only: not Lean claims."),
    }
    return rows, summary
