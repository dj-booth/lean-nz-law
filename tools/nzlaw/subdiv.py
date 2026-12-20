"""References below section level, read from link text (brief 2 item 3).

Subsections, paragraphs and subparagraphs carry no ids in PCO XML (none of
the pilot's 44,463 ``subprov`` and 69,170 ``label-para`` elements has one),
so no ``href`` can name one. A link such as ``section 14(2)(b) and (c)``
names section 14 by its href and the subdivisions only in its words. This
module reads the designations that follow the target provision's own
label in the link text and looks each one up in that provision's label
tree: its subsections, paragraphs and subparagraphs, as the parser records
them (provision rows in document order, with label paths and statuses).

What is read, and what is not:

- Only a designation that follows the target's own label, as in
  ``section 14(2)(b)``, ``EE 50(5)(b)(ii)`` or ``s 14(4)``. A relative one
  (``subsection (2)``, ``paragraph (a)``) is not read: its href names the
  enclosing provision, and which subsection it means depends on where the
  link is.
- Lists and ranges after it: ``(2)(b) and (c)``, ``(3)(a) or (4)(a)``,
  ``(a) to (d)``. A later item replaces the part of the earlier one whose
  level its label's kind fits (a number is a subsection, a letter a
  paragraph, a roman numeral a subparagraph, a capital a sub-subparagraph;
  ``(ia)`` and ``(l)`` can be either of the middle two, and the deepest
  fitting part is replaced). Only the two ends of a range are looked up.
  Lists and ranges are counted apart from single designations, because
  their reading is less certain.
- Outcomes (``look_up``): ``present``, with the subdivision's status;
  ``implicit (1)``, for ``(1)(a)`` of a provision with no subsection (1)
  but an ``(a)`` straight under it; ``under (N)``, for ``(a)`` of a
  provision whose one ``(a)`` is in subsection ``(N)`` (the words leave out
  a subsection the provision now has); and ``absent``. The middle two are
  counted and listed apart, not as findings.
- Labels are compared without brackets (the Income Tax Act 2007 labels
  one paragraph ``(bb)`` in its XML), and U+FEFF, zero-width spaces and
  no-break spaces are removed or made plain spaces first (PCO link text
  has U+FEFF between labels).

A designation that is not in the tree is a finding (``absent``), and so is
one whose subdivision is repealed or expired. These are mechanical results:
deterministic, computed from the link text and the extracted structure,
not Lean claims, and a reading of the words could disagree. Structural
checks of published text, not legal advice.
"""

from __future__ import annotations

import re

from nzlaw.instruments import instruments_with

SPACES = re.compile(r"[\s  -   　]+")
INVISIBLE = re.compile(r"[﻿​‌‍⁠]")
DASHES = re.compile(r"[‐-―−]")
TOKEN = r"[0-9]+[A-Z]{0,3}|[a-z]{1,4}|[A-Z]{1,3}"
GROUP = re.compile(r"\s?\((" + TOKEN + r")\)")
SEPARATOR = re.compile(r"\s*(?:,\s*(?:and|or)\s+|,\s*|\s+and\s+|\s+or\s+|\s+to\s+|\s*-\s*)(?=\()")
# A roman numeral, with the letter an inserted subparagraph adds ((iia), (iiib)).
ROMAN = re.compile(r"^(?=[ivxl])l?x{0,3}(?:ix|iv|v?i{0,3})[a-z]?$")

NUM, ALPHA, ROMAN_LEVEL, UPPER = 0, 1, 2, 3
SUBDIVISIONS = {"subprov", "label-para"}
# Target statuses whose subdivisions are checked: a reference to a repealed
# or expired provision is already on the report's lists.
LIVE = frozenset({"live", "not-in-force"})
# Subdivision statuses that make a designation a finding.
FINDING_STATUSES = frozenset({"repealed", "expired"})
# Citing-site statuses left out of the summary's live-site counts.
INACTIVE_SITES = frozenset({"repealed", "expired"})
FORMS = ("single", "list", "range")
READ_STATUSES = ("read", "no designation", "label not in text", "not read")
EVIDENCE = "mechanical"


def clean(text: str) -> str:
    text = INVISIBLE.sub("", text or "")
    text = DASHES.sub("-", text)
    return SPACES.sub(" ", text).strip()


def kinds(label: str) -> set[int]:
    """The levels a label can stand at: a number, a letter, a roman numeral, a capital.

    A lower-case label can always be a paragraph (``(ia)`` and ``(l)`` are
    paragraphs in some sections); it can also be a subparagraph if it reads
    as a roman numeral.
    """

    if label[0].isdigit():
        return {NUM}
    if label.isupper():
        return {UPPER}
    if ROMAN.match(label):
        return {ALPHA, ROMAN_LEVEL}
    return {ALPHA}


def levels(chain: list[str], last: int = -1) -> list[int]:
    """Assign each label of one chain the shallowest level deeper than the last.

    A label with no level deeper than the last keeps its own shallowest kind:
    some provisions number the paragraphs of a subsection (the Natural
    Environment Act 2026, s 321(1)(12)). Levels only decide which part of the
    item before a later list item replaces; the look-up uses the labels.
    """

    out = []
    for label in chain:
        fitting = sorted(level for level in kinds(label) if level > last)
        level = fitting[0] if fitting else min(kinds(label))
        out.append(level)
        last = level
    return out


def _chain_at(text: str, start: int) -> tuple[list[str], int]:
    labels, pos = [], start
    while True:
        match = GROUP.match(text, pos)
        if not match:
            return labels, pos
        labels.append(match.group(1))
        pos = match.end()


def designations(text: str, label: str) -> dict:
    """The designations in ``text`` that follow ``label`` (the target's own label).

    Returns ``{"status", "items"}``. ``status`` is ``"read"``, ``"no designation"``
    (the label is in the text with no bracket after it), ``"label not in text"`` or
    ``"not read"`` (a bracket that does not close inside the link, or a list
    item whose kind fits no part of the item before). ``items`` is a list of
    ``{"path", "form"}``: ``path`` the labels below the target, ``form``
    ``single``, ``list`` or ``range``.
    """

    text = clean(text)
    label = clean(label)
    if not label:
        return {"status": "label not in text", "items": []}
    pattern = re.compile(r"(?<![0-9A-Za-z])" + re.escape(label) + r"(?=\s?\()")
    starts = [m.end() for m in pattern.finditer(text)]
    if not starts:
        plain = re.compile(r"(?<![0-9A-Za-z])" + re.escape(label) + r"(?![0-9A-Za-z])")
        return {"status": "no designation" if plain.search(text) else "label not in text", "items": []}
    items = []
    for start in starts:
        chain, pos = _chain_at(text, start)
        if not chain:
            # A bracket that does not close inside the link ("section FE 5(1BB").
            return {"status": "not read", "items": []}
        chain_levels = levels(chain)
        group = [{"path": tuple(chain), "form": "single"}]
        while True:
            sep = SEPARATOR.match(text, pos)
            if not sep:
                break
            following, after = _chain_at(text, sep.end())
            if not following:
                break
            # The part of the item before that the next item replaces: the
            # deepest whose level its first label's kind fits.
            fits = [i for i, level in enumerate(chain_levels) if level in kinds(following[0])]
            if not fits:
                return {"status": "not read", "items": []}
            at = fits[-1]
            rest = levels(following[1:], chain_levels[at])
            new = chain[:at] + following
            new_levels = chain_levels[:at] + [chain_levels[at]] + rest
            form = "range" if sep.group(0).strip() in {"to", "-"} else "list"
            group[-1]["form"] = form if group[-1]["form"] == "single" else group[-1]["form"]
            group.append({"path": tuple(new), "form": form})
            chain, chain_levels, pos = new, new_levels, after
        items.extend(group)
    return {"status": "read" if items else "no designation", "items": items}


def bare(label: str) -> str:
    """A subdivision label without the brackets some PCO labels carry (``(bb)``)."""

    label = clean(label)
    if label.startswith("(") and label.endswith(")"):
        label = label[1:-1].strip()
    return label


def label_trees(instrument: dict, wanted: set[str] | None = None) -> dict[str, dict]:
    """For each provision id (or each in ``wanted``): its label tree.

    ``{"path", "ctx", "subdivisions", "first_level"}``. ``subdivisions``
    maps a label path below the provision to the statuses of the
    subdivisions with that path (definitions can repeat ``(a)``). They are
    the ``subprov`` and ``label-para`` rows that follow the provision, in
    its context, whose path extends its path. An unlabelled subsection has
    no row (the parser writes none), so the paragraphs of a section with
    one are at its first level. Labels are taken without brackets
    (``bare``).

    Both ``provisions`` and ``non_host_provisions`` are read, each on its
    own: a convention's end matter (the Takeovers Code in the Takeovers
    Regulations 2000) has provisions that are host targets but whose rows
    the parser keeps as non-host. Each list is read in document order: by
    ``order`` where the rows have it, else in list order, which is document
    order (the report's slimmed rows drop ``order``; the parser writes each
    list in document order). The first tree for an id is kept.
    """

    trees: dict[str, dict] = {}
    for rows in (instrument["provisions"], instrument.get("non_host_provisions") or []):
        if rows and "order" in rows[0]:
            rows = sorted(rows, key=lambda row: row.get("order", 0))
        current = None
        for row in rows:
            if row["kind"] in SUBDIVISIONS and current is not None:
                path = tuple(row["path"])
                base = current["path"]
                if row["ctx"] == current["ctx"] and path[:len(base)] == base and len(path) > len(base):
                    below = tuple(bare(label) for label in path[len(base):])
                    current["subdivisions"].setdefault(below, []).append(row["status"])
                    current["first_level"].add(below[0])
                    continue
            current = None
            ident = row.get("id")
            if row["kind"] == "prov" and ident and (wanted is None or ident in wanted) and ident not in trees:
                current = {"path": tuple(row["path"]), "ctx": row["ctx"], "subdivisions": {}, "first_level": set()}
                trees[ident] = current
    return trees


def _status(found: list[str]) -> str:
    if "live" in found:
        return "live"
    if "not-in-force" in found:
        return "not-in-force"
    return found[0]


def look_up(tree: dict, path: tuple[str, ...]) -> dict:
    """``{"outcome", "subdivision_status"?, "reason"?, "under"?}`` for one designation.

    Outcomes: ``present`` (with the subdivision's status), ``implicit (1)``,
    ``under (N)`` (with the subsection, ``under``) and ``absent`` (with the
    deepest part that does exist, ``reason``). See the module notes.
    """

    found = tree["subdivisions"].get(path)
    if found:
        return {"outcome": "present", "subdivision_status": _status(found)}
    if path[0] == "1" and "1" not in tree["first_level"] and len(path) > 1:
        rest = tree["subdivisions"].get(path[1:])
        if rest:
            return {"outcome": "implicit (1)", "subdivision_status": _status(rest)}
    if NUM not in kinds(path[0]):
        homes = sorted(first for first in tree["first_level"]
                       if NUM in kinds(first) and (first,) + path in tree["subdivisions"])
        if len(homes) == 1:
            return {"outcome": "under (N)", "under": homes[0],
                    "subdivision_status": _status(tree["subdivisions"][(homes[0],) + path])}
    # The deepest prefix that exists says where the designation stops.
    for cut in range(len(path) - 1, 0, -1):
        if path[:cut] in tree["subdivisions"]:
            return {"outcome": "absent", "reason": f"no ({path[cut]}) in {designation(path[:cut])}"}
    if not tree["subdivisions"]:
        return {"outcome": "absent", "reason": "the provision has no labelled subdivisions"}
    return {"outcome": "absent", "reason": f"no ({path[0]}) at the provision's first level"}


def designation(path: tuple[str, ...]) -> str:
    return "".join(f"({label})" for label in path)


def outcome_key(result: dict) -> str:
    """``absent``, or the outcome with the subdivision's status (``present, live``)."""

    if result["outcome"] == "absent":
        return "absent"
    return f"{result['outcome']}, {result['subdivision_status']}"


def is_finding(result: dict) -> bool:
    return result["outcome"] == "absent" or result.get("subdivision_status") in FINDING_STATUSES


class SubdivisionCheck:
    """The check over a corpus, alongside ``faults.defect_lists``.

    ``add`` takes each instrument with its resolved references, in the
    report's one pass; internal references are looked up there and then.
    An external reference needs the label tree of another instrument, so
    ``finish`` reads the instruments external references cite once more
    (only those, ``instruments_with``) and builds the trees of the cited
    provisions only, which keeps the report's memory flat.

    Checked: a host ``intref`` whose target is a live or not-yet-in-force
    provision (kind ``prov``) of its instrument, and a host ``extref``
    whose target is one in a loaded instrument. Act citations name whole
    instruments and are not read.
    """

    def __init__(self, index):
        self.index = index
        self.findings: list[dict] = []
        self.readings: list[dict] = []
        self.read = {scope: dict.fromkeys(READ_STATUSES, 0) for scope in ("internal", "external")}
        self.outcomes = {form: {} for form in FORMS}
        # Designations looked up from live citing sites: the denominator of
        # the summary's live-site count.
        self.live = 0
        self.no_tree = 0
        self.no_tree_targets: set[tuple[str, str]] = set()
        self._pending: dict[str, dict[str, list]] = {}

    def _read(self, scope: str, text: str, label: str) -> list[dict]:
        got = designations(text, label)
        self.read[scope][got["status"]] += 1
        return got["items"]

    def add(self, instrument: dict, resolved: dict, row_of) -> None:
        """``row_of(ref, scope)`` gives the report row of a reference."""

        hosts = self.index.hosts.get(instrument["id"], [])
        wanted: dict[str, list] = {}
        for ref in resolved["int_refs"]:
            if ref["status"] not in LIVE:
                continue
            target = hosts[ref["position"]]
            if target["kind"] != "prov":
                continue
            items = self._read("internal", ref["text"], target.get("label") or "")
            if items:
                wanted.setdefault(ref["target"], []).append((row_of(ref, "internal"), items))
        if wanted:
            self._settle(label_trees(instrument, set(wanted)), wanted)
        for ref in resolved["ext_refs"]:
            if ref["kind"] != "extref" or ref["prov_status"] not in LIVE or ref["target_kind"] != "prov":
                continue
            holder = ref["instr_target"]
            target = self.index.hosts[holder][ref["position"]]
            items = self._read("external", ref["text"], target.get("label") or "")
            if items:
                pending = self._pending.setdefault(holder, {})
                pending.setdefault(ref["href"], []).append(({**row_of(ref, "external"), "holder": holder}, items))

    def _settle(self, trees: dict, wanted: dict) -> None:
        for target, entries in wanted.items():
            tree = trees.get(target)
            for row, items in entries:
                if tree is None:
                    self.no_tree += len(items)
                    self.no_tree_targets.add((row.get("holder") or row["instrument_id"], target))
                    continue
                for number, item in enumerate(items):
                    result = look_up(tree, item["path"])
                    key = outcome_key(result)
                    counts = self.outcomes[item["form"]]
                    counts[key] = counts.get(key, 0) + 1
                    self.live += row.get("site_status", "live") not in INACTIVE_SITES
                    if result["outcome"] == "present" and not is_finding(result):
                        continue
                    record = {**row, "designation": designation(item["path"]), "form": item["form"],
                              "item": number, **result, "evidence": EVIDENCE}
                    (self.findings if is_finding(result) else self.readings).append(record)

    def finish(self, instruments) -> dict:
        """Look up the external references, and return the lists and counts."""

        for instrument in instruments_with(instruments, set(self._pending)):
            wanted = self._pending.pop(instrument["id"], None)
            if wanted:
                self._settle(label_trees(instrument, set(wanted)), wanted)
        for entries in self._pending.values():  # holders that were not loaded: none expected
            self.no_tree += sum(len(items) for rows in entries.values() for _, items in rows)
        self._pending = {}

        def order(row: dict) -> tuple:
            return (row["instrument_id"], row["ref_index"], row["item"])

        self.findings.sort(key=order)
        self.readings.sort(key=order)
        by_outcome: dict[str, int] = {}
        for row in self.findings:
            key = outcome_key(row)
            by_outcome[key] = by_outcome.get(key, 0) + 1
        return {
            "subdivision_refs": self.findings,
            "subdivision_readings": self.readings,
            "subdivision_counts": {
                "references_read": self.read,
                "designations": {form: dict(sorted(counts.items())) for form, counts in self.outcomes.items()},
                "designations_from_live_sites": self.live,
                "findings": len(self.findings),
                "findings_by_outcome": dict(sorted(by_outcome.items())),
                "references_with_findings": len({(row["instrument_id"], row["ref_index"]) for row in self.findings}),
                "readings": len(self.readings),
                "not_looked_up": self.no_tree,
                # (instrument, provision id) of each target with no label tree.
                "not_looked_up_targets": [list(pair) for pair in sorted(self.no_tree_targets)],
                "evidence": EVIDENCE,
            },
        }
