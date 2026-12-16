"""Resolve references the same way ``NzLaw.Basic`` does.

Each reference is given the index of its target. The status is read back
from that index with one lookup and one id comparison. The index is a
hint: if the row there does not carry the target, the whole list is
searched, and only a target that no row carries is ``absent``. This
module is the Python twin of the Lean functions. The kernel checks the
emitted claims; these functions build the claims and the defect report.

The list a reference resolves in holds the host instrument's structural
targets only (``parse_xml.STRUCTURAL_TARGETS``, host text). An id that is
on a history note, another reference, a defined term or a provision
inside quoted or amending text is not in that list, so a link to it is
``absent`` to the kernel. The report then says which of those it is
(AUDIT-2 item 1); it never counts such a link as live.

An ``extref`` is resolved by its id alone: PCO ids are unique across the
statute book and real ``extref`` elements carry no other attribute
(AUDIT-1 A3). The synthetic fixtures may name the target instrument in a
``document`` attribute. The words of a citation are never used to
resolve or attribute a reference (AUDIT-2 item 3); they are read only by
``attribution_diagnostics``, an internal diagnostic that is not part of
the report.
"""

from __future__ import annotations

import re
from pathlib import Path

from nzlaw.chains import chain_checks, names_title
from nzlaw.cite import fold, match_title
from nzlaw.corpus import (act_form_secondary, act_form_variant, identifier_series, identifier_work_id,
                          normal_work_id, work_id_of)
from nzlaw.counts import InstrumentCounts, denominators
from nzlaw.evidence import all_mechanical, by_evidence, mechanical, proved, row_lists
from nzlaw.evidence import problems as evidence_problems
from nzlaw.instruments import in_id_order
from nzlaw.parse_xml import NON_OPERATIVE_BLOCKS, non_operative
from nzlaw.subdiv import SubdivisionCheck

# Real PCO ids: "DLM" or "LMS" and a number without leading zeros.
PCO_ID = re.compile(r"^(?:DLM|LMS)[1-9][0-9]*$")
WEB_ADDRESS = re.compile(r"^https?://", re.IGNORECASE)

# Reasons for references the loaded corpus cannot check (AUDIT-1 A3,
# AUDIT-3 item 2a). None of them is a Lean claim.
IN_UNLOADED_INSTRUMENT = "target id in an unloaded corpus instrument"
NOWHERE = "target id nowhere in the corpus"
WEB_LINK = "web address, not a legislation id"
HOST_CLASH = "target id is a host target of several instruments"
UNVERIFIED_REASONS = (IN_UNLOADED_INSTRUMENT, NOWHERE, WEB_LINK, HOST_CLASH)
ABSENT = "absent"
ABSENT_FROM_NAMED = "absent-from-named-instrument"
# An intref whose target is in another work: dangling, and a direction
# mismatch (AUDIT-A2 addendum 3).
IN_ANOTHER_INSTRUMENT = "direction mismatch: intref target is in another loaded instrument"
IN_ANOTHER_CORPUS_INSTRUMENT = "direction mismatch: intref target is in another corpus instrument (not loaded)"
# The same, when the other instrument's copy sits in markup the parser
# refuses, so what the element is there is unknown (AUDIT-3 item 7).
IN_ANOTHER_UNPARSED_COPY = (
    "direction mismatch: intref target is in another corpus instrument (not loaded), in markup the parser refuses"
)
INTREF_CLASH = "intref target is a host target of several other instruments"
EXTREF_OWN_INSTRUMENT = "extref target is in its own instrument"
ACT_CITATION_NOT_ROOT = "act citation points at a {kind} element, not an instrument"
QUOTED_TARGET = "target is quoted/amending text"
# Blocks whose contents are another instrument's words (AUDIT-2 item 1).
QUOTED_BLOCKS = {"quote", "amend", "schedule-amendments"}
# "of this Act" and "of this schedule" name the citing instrument.
THIS_INSTRUMENT = {"this act", "this schedule"}

PROV_STATUS = {
    "live": "live",
    "repealed": "repealed",
    "expired": "expired",
    "not-in-force": "not-in-force",
}
INSTR_STATUS = {
    "in-force": "live",
    "repealed": "repealed",
    "not-in-force": "not-in-force",
}


def prov_key(instr_id: str, prov_id: str) -> str:
    return f"{instr_id}#{prov_id}"


def targets_of(instrument: dict) -> list[dict]:
    """The structural id-bearing elements of the instrument, in document order.

    A reference can point at a Part, a schedule, a heading or a form as well
    as a section, so all of them are targets (review N09, AUDIT-1 A2). Host
    and non-host targets are both listed; ``host_targets`` keeps the host
    ones. Documents written before ``targets`` existed fall back to
    provisions.
    """

    if "targets" in instrument:
        return instrument["targets"]
    return [prov for prov in instrument["provisions"] if prov["id"]]


def host_targets(instrument: dict) -> list[dict]:
    """The targets a host reference may resolve to: structural, in host text.

    This is the list the Lean module stores as ``provs``.
    """

    return [target for target in targets_of(instrument) if target.get("host", True)]


def other_ids(instrument: dict) -> dict[str, dict]:
    """Ids of this instrument that are not host targets, first occurrence wins.

    Each entry says what the element is: a structural target in non-host
    text (``target`` true, with its ``block``), or an element that is no
    reference target at all (``target`` false, with its ``kind``).
    """

    found: dict[str, dict] = {}
    for target in targets_of(instrument):
        if target.get("host", True) or not target["id"]:
            continue
        found.setdefault(
            target["id"],
            {"instrument": instrument["id"], "kind": target["kind"], "block": target["block"], "target": True},
        )
    for item in instrument.get("non_targets", []):
        if item["id"]:
            found.setdefault(
                item["id"],
                {"instrument": instrument["id"], "kind": item["kind"], "block": item["block"], "target": False},
            )
    return found


def miss_reason(miss: dict | None) -> str:
    """Why an id that no host target carries is not simply ``absent``."""

    if miss is None:
        return ABSENT
    if miss["target"]:
        if miss["block"] in QUOTED_BLOCKS:
            return QUOTED_TARGET
        return f"target is in non-host text ({miss['block']})"
    return f"href points at a non-target element (kind {miss['kind']})"


def _lookup(rows: list[dict], position: int, target: str, status_of=None) -> str:
    """Twin of the Lean ``resolveProv``: the position is a hint.

    If the row at the hint does not carry the target, every row is
    searched, so a wrong position cannot make an existing target look
    absent. An empty target is always absent.
    """

    status_of = status_of or PROV_STATUS
    if not target:
        return "absent"
    if 0 <= position < len(rows) and rows[position]["id"] == target:
        return status_of[rows[position]["status"]]
    for row in rows:
        if row["id"] == target:
            return status_of[row["status"]]
    return "absent"


def host_refs(instrument: dict) -> list[dict]:
    return [ref for ref in instrument["refs"] if ref["host"]]


def first_positions(rows: list[dict], field: str) -> dict[str, int]:
    """Position of the first row carrying each non-empty value of ``field``.

    The same answer as a linear scan, in one pass. An empty id is never
    indexed, so an empty target cannot match an element without an id.
    The generator's hints use these first positions, so a hint always
    names the row a full search would find (AUDIT-2 note on duplicates).
    """

    found: dict[str, int] = {}
    for index, row in enumerate(rows):
        value = row[field]
        if value and value not in found:
            found[value] = index
    return found


def href_shape(href: str) -> str:
    """``pco-id``, ``web-address``, ``empty`` or ``other``."""

    if not href:
        return "empty"
    if PCO_ID.match(href):
        return "pco-id"
    if WEB_ADDRESS.match(href):
        return "web-address"
    return "other"


def title_index(instruments: list[dict]) -> dict[str, str]:
    """Folded title -> instrument id, first instrument in id order wins."""

    titles: dict[str, str] = {}
    for item in in_id_order(instruments):
        if item.get("title"):
            titles.setdefault(fold(item["title"]), item["id"])
    return titles


HOST_COPY = "host"
NON_HOST_COPY = "non-host"
NON_TARGET_COPY = "non-target"
UNPARSED_COPY = "unparsed"


def _copies(instrument: dict) -> dict[str, dict]:
    """Every id of a loaded instrument and what the element is there."""

    found: dict[str, dict] = {}
    for target in targets_of(instrument):
        if target["id"] and target["id"] not in found:
            found[target["id"]] = {
                "instrument": instrument["id"],
                "kind": target["kind"],
                "block": target.get("block", "operative"),
                "class": HOST_COPY if target.get("host", True) else NON_HOST_COPY,
                "status": target["status"],
                "loaded": True,
            }
    for item in instrument.get("non_targets", []):
        if item["id"] and item["id"] not in found:
            found[item["id"]] = {
                "instrument": instrument["id"],
                "kind": item["kind"],
                "block": item["block"],
                "class": NON_TARGET_COPY,
                "status": item.get("status", "live"),
                "loaded": True,
            }
    return found


class CorpusIndex:
    """Per-instrument views of the loaded corpus, built once.

    ``status`` maps each instrument id to its status, ``hosts`` to its host
    targets (the Lean ``provs`` rows, in document order) and ``positions``
    to the first position of each id in those rows.

    Which instrument an id belongs to (AUDIT-3 item 3, AUDIT-A2 addendum 1).
    The same id can sit in several files: an amending instrument carries a
    copy of the provision it inserts, inside ``<amend>``. The rule is the
    same for loaded instruments and, when ``corpus`` (a full-corpus
    ``nzlaw.corpus.CorpusIds``) is given, for corpus files that are not
    loaded:

    * one host copy: the id belongs to that instrument, whatever non-host
      or non-target copies other files hold (``owner`` if it is loaded,
      ``lookup`` basis ``unloaded`` if not);
    * two or more host copies: a clash (``host_clashes``). It is reported
      and no instrument is picked: a reference to it is not a Lean claim,
      and a row that reports it names every instrument with a host copy
      (``holders``, ``candidates``), never one of them alone (AUDIT-4 item
      4, M21);
    * no host copy: if a corpus file carries it in markup the parser
      refuses (class ``unparsed``), its class there is unknown and it is
      not loaded (basis ``unloaded``);
      otherwise the first loaded non-host or non-target copy in id order
      (``others``), which makes a link to it a finding; otherwise the first
      unloaded copy (basis ``unloaded``).

    ``clashes`` lists every id two or more loaded instruments carry, in
    any class, with how it was decided.
    """

    @staticmethod
    def candidates(copies: list[dict]) -> list[str]:
        """The instruments holding a host copy, sorted: who could own a
        clashing id. Sorted, so the row does not depend on the order the
        instruments or corpus files come in."""

        return sorted({copy["instrument"] for copy in copies if copy["class"] == HOST_COPY})

    def __init__(self, instruments: list[dict], corpus=None):
        ordered = in_id_order(instruments)
        self.corpus = corpus
        self.status: dict[str, str] = {}
        self.hosts: dict[str, list[dict]] = {}
        self.positions: dict[str, dict[str, int]] = {}
        self.owner: dict[str, str] = {}
        self.others: dict[str, dict] = {}
        self.unloaded: dict[str, dict] = {}
        self.host_clashes: dict[str, list[dict]] = {}
        loaded: dict[str, list[dict]] = {}
        for item in ordered:
            ident = item["id"]
            if ident in self.status:
                continue
            rows = host_targets(item)
            self.status[ident] = item["status"]
            self.hosts[ident] = rows
            self.positions[ident] = first_positions(rows, "id")
            for value, copy in _copies(item).items():
                loaded.setdefault(value, []).append(copy)
        self._loaded = loaded
        self._decided: dict[str, tuple[str, dict | None, list[dict]]] = {}
        for value in loaded:
            basis, holder, copies = self.lookup(value)
            if basis == "owner":
                self.owner[value] = holder["instrument"]
            elif basis == "other":
                self.others[value] = {
                    "instrument": holder["instrument"],
                    "kind": holder["kind"],
                    "block": holder["block"],
                    "target": holder["class"] == NON_HOST_COPY,
                }
        self.clashes = {
            value: [copy["instrument"] for copy in copies] for value, copies in loaded.items() if len(copies) > 1
        }

    @classmethod
    def build(cls, instruments: list[dict], corpus=None) -> "CorpusIndex":
        return cls(instruments, corpus)

    def copies(self, value: str) -> list[dict]:
        """Every copy of ``value``: loaded instruments first (id order), then
        corpus files that are not loaded."""

        found = list(self._loaded.get(value, []))
        if self.corpus is not None:
            found.extend(copy for copy in self.corpus.holders(value) if copy["instrument"] not in self.status)
        return found

    def lookup(self, value: str) -> tuple[str, dict | None, list[dict]]:
        """``(basis, holder, copies)`` for an id, by the rule above. ``basis``
        is ``owner``, ``other``, ``unloaded``, ``clash`` or ``none``."""

        if value in self._decided:
            return self._decided[value]
        copies = self.copies(value) if value else []
        hosts = [copy for copy in copies if copy["class"] == HOST_COPY]
        if len(hosts) == 1:
            decided = ("owner" if hosts[0]["loaded"] else "unloaded", hosts[0], copies)
        elif len(hosts) > 1:
            decided = ("clash", None, copies)
            self.host_clashes[value] = copies
        elif any(copy["class"] == UNPARSED_COPY for copy in copies):
            decided = ("unloaded", next(copy for copy in copies if copy["class"] == UNPARSED_COPY), copies)
        elif any(copy["loaded"] for copy in copies):
            decided = ("other", next(copy for copy in copies if copy["loaded"]), copies)
        elif copies:
            decided = ("unloaded", copies[0], copies)
        else:
            decided = ("none", None, [])
        self._decided[value] = decided
        return decided

    def shared_ids(self) -> list[dict]:
        """Ids several loaded instruments carry, or one loaded instrument and
        a corpus file that is not loaded, with how each was decided; and
        every other id a lookup decided is a clash: an id a loaded reference
        cites whose host copies are all in corpus files that are not loaded
        (AUDIT-4 item 4, M20). Call it after the references are resolved.

        A clash row names every instrument with a host copy (``holders``,
        sorted); ``instruments`` and ``copies`` list every copy, loaded
        instruments first (id order), then corpus files (path order)."""

        rows = []
        candidates = set(self.clashes) | set(self.host_clashes)
        if self.corpus is not None:
            candidates.update(value for value in self._loaded if len(self.copies(value)) > 1)
        for value in sorted(candidates):
            basis, holder, copies = self.lookup(value)
            if basis == "clash":
                decision = "clash: several host copies; no instrument picked"
            elif basis == "owner":
                decision = f"host copy in {holder['instrument']}"
            elif basis == "unloaded":
                decision = f"belongs to {holder['instrument']} ({holder['class']} copy, not loaded)"
            else:
                decision = f"no host copy; first loaded copy in {holder['instrument']}"
            row = {
                "id": value,
                "instruments": [copy["instrument"] for copy in copies],
                "copies": [
                    {key: copy.get(key) for key in ("instrument", "class", "kind", "status", "loaded")}
                    for copy in copies
                ],
                "decision": decision,
            }
            if basis == "clash":
                row["holders"] = self.candidates(copies)
            rows.append(row)
        return rows


def resolve_instrument(instrument: dict, index: CorpusIndex | None = None) -> dict:
    """Return internal and external refs with positions and statuses filled in.

    ``index`` describes the loaded corpus; without one, the instrument is
    its own corpus. ``int_refs[i]["ref_index"]`` and
    ``ext_refs[i]["ref_index"]`` give the reference's place in
    ``instrument["refs"]``, so one reference can be counted once however
    many lists it is on.
    """

    index = index or CorpusIndex([instrument])
    hosts = host_targets(instrument)
    own = first_positions(hosts, "id")
    own_other = other_ids(instrument)
    own_elements: dict[str, dict] | None = None
    pco = instrument.get("classification") == "pco"
    internal = []
    external = []
    terms = []
    for ref_index, ref in enumerate(instrument["refs"]):
        if not ref["host"]:
            continue
        if ref["kind"] == "term":
            if own_elements is None:
                own_elements = elements_of(instrument)
            terms.append(
                {"ref_index": ref_index, "site_status": ref.get("site_status", "live"),
                 **_resolve_term(ref, own_elements, index, pco)}
            )
            continue
        if ref["kind"] == "intref":
            href = ref["href"] or ""
            position, status = _find_prov(hosts, href, own)
            miss = None
            if status == "absent" and href:
                # Not a host target here. Say what the id is, if anything
                # in the corpus carries it; the claim stays ``absent``.
                miss = own_other.get(href)
                if miss is None:
                    miss = _intref_miss(index, href)
            internal.append(
                {
                    "ref_index": ref_index,
                    "site": ref["site"],
                    "site_status": ref.get("site_status", "live"),
                    "target": href,
                    "position": position,
                    "status": status,
                    "miss": miss,
                    "shape": href_shape(href),
                    "text": ref.get("text", ""),
                }
            )
            continue
        if ref["kind"] not in EXTERNAL_KINDS:
            continue
        # An Act citation (leg-title) points at an instrument's root id,
        # which is a host target of that instrument (kind act, regulation):
        # it resolves by id exactly like an extref, and when the instrument
        # is loaded it is a Lean ExtRef claim (AUDIT-3 item 5, M6).
        external.append(
            {"ref_index": ref_index, "site_status": ref.get("site_status", "live"), **_resolve_ext(ref, index)}
        )
    return {"int_refs": internal, "ext_refs": external, "term_refs": terms}


# Reference elements resolved by id against the whole loaded corpus.
EXTERNAL_KINDS = ("extref", "leg-title")
# What a defined-term link (``term``) may point at: the defined term itself
# or its definition. In the 25 pilot Acts 19,358 term links point at a
# def-term and 3,529 at a def-para.
DEFINITION_KINDS = frozenset({"def-term", "def-para"})
TERM_IN_ANOTHER = "direction mismatch: term link to an element of another instrument"


def elements_of(instrument: dict) -> dict[str, dict]:
    """Every id of the instrument, structural or not, first occurrence wins:
    its kind, whether it is host text, its block and its status."""

    found: dict[str, dict] = {}
    for target in targets_of(instrument):
        if target["id"]:
            found.setdefault(target["id"], {"kind": target["kind"], "host": target.get("host", True),
                                            "block": target.get("block", "operative"), "status": target["status"]})
    for item in instrument.get("non_targets", []):
        if item["id"]:
            found.setdefault(item["id"], {"kind": item["kind"], "host": item.get("host", True),
                                          "block": item["block"], "status": item.get("status", "live")})
    return found


def _resolve_term(ref: dict, own: dict[str, dict], index: CorpusIndex, pco: bool) -> dict:
    """Resolve a defined-term link against its own instrument.

    A ``term`` element links a use of a defined term to the term's
    definition in the same instrument. ``status`` is the definition's
    status (``live``, ``repealed``, ``expired``, ``not-in-force``) when the
    href is a host definition of this instrument; otherwise it is ``absent``
    and ``reason`` says why. Report only: term links are not Lean claims.
    """

    href = ref["href"] or ""
    shape = href_shape(href)
    element = own.get(href) if href else None
    status, reason, holder, holders = "absent", None, None, None
    if shape == "empty":
        reason = "empty-href"
    elif element is None and pco and shape != "pco-id":
        reason = "malformed-href"
    elif element is None:
        basis, found, copies = index.lookup(href)
        if basis == "clash":
            # Several instruments hold a host copy: name them all, not one.
            reason, holders = TERM_IN_ANOTHER, index.candidates(copies)
        elif found is not None or copies:
            reason, holder = TERM_IN_ANOTHER, (found or copies[0])["instrument"]
        else:
            reason = ABSENT
    elif element["kind"] not in DEFINITION_KINDS:
        reason = f"term link points at a {element['kind']} element, not a definition"
    elif not element["host"]:
        reason = f"definition is in non-host text ({element['block']})"
    else:
        status = PROV_STATUS.get(element["status"], element["status"])
    return {
        "site": ref["site"],
        "target": href,
        "status": status,
        "reason": reason,
        "holder": holder,
        "holders": holders,
        "kind": element["kind"] if element else None,
        "shape": shape,
        "text": ref.get("text", ""),
    }


def _intref_miss(index: CorpusIndex, href: str) -> dict | None:
    """What another instrument's copy of an intref's missing target is."""

    basis, holder, copies = index.lookup(href)
    if basis == "owner":
        return {"instrument": holder["instrument"], "kind": holder["kind"], "block": "operative", "target": True,
                "host": True, "loaded": True}
    if basis == "other":
        return index.others[href]
    if basis == "unloaded":
        return {"instrument": holder["instrument"], "kind": holder["kind"], "block": None,
                "target": holder["class"] in {HOST_COPY, NON_HOST_COPY}, "host": holder["class"] == HOST_COPY,
                "loaded": False, "class": holder["class"], "work_id": holder.get("work_id")}
    if basis == "clash":
        # No instrument is picked, so none is named alone (AUDIT-4 item 4,
        # M21): ``clash`` lists every instrument with a host copy.
        return {"instrument": None, "kind": None, "block": None, "target": True, "host": True,
                "loaded": any(copy["loaded"] for copy in copies if copy["class"] == HOST_COPY),
                "clash": index.candidates(copies)}
    return None


def _find_prov(provs: list[dict], target: str, positions: dict[str, int] | None = None) -> tuple[int, str]:
    # An empty target names nothing. It must not match an element that has
    # no id, so it is absent (and the Lean lookup agrees).
    if not target:
        return len(provs), "absent"
    positions = positions if positions is not None else first_positions(provs, "id")
    found = positions.get(target)
    if found is None:
        return len(provs), "absent"
    return found, PROV_STATUS[provs[found]["status"]]


def _cited_root(ref: dict, index: CorpusIndex) -> str | None:
    """The root id that names the instrument of an extref whose id is
    nowhere in the corpus: the one ``leg-title`` href of the citation
    around it, when that href is the root id of a loaded instrument or a
    corpus file (AUDIT-5 item 5; Astra's ``cited_root``). Structure only:
    the leg-title's words are never read. Only with a corpus index, since
    without one "nowhere" means only "in no loaded instrument"."""

    if index.corpus is None:
        return None
    hrefs = ref.get("citation_titles") or []
    if len(hrefs) != 1 or not hrefs[0]:
        return None
    href = hrefs[0]
    return href if href in index.status or href in index.corpus.roots else None


def _resolve_ext(ref: dict, index: CorpusIndex) -> dict:
    """Resolve an extref by its id.

    The id decides first (``CorpusIndex.lookup``): the loaded instrument
    that holds its one host copy (``basis`` ``id``); else, with no host copy
    anywhere, the loaded instrument that carries it on another element
    (``basis`` ``id``; the target is then absent from that instrument's host
    targets, a finding); else a corpus instrument that is not loaded
    (``basis`` ``corpus``); else several host copies (``basis`` ``clash``,
    no instrument picked). With none of these, the ``document`` attribute
    (synthetic fixtures only; real PCO extrefs have none), then, with a
    corpus index, the root id of the citation's one leg-title (``basis``
    ``cited-root``, ``_cited_root``). Otherwise the id is nowhere
    (``basis`` ``none``). Only a reference attributed to a loaded
    instrument is checked: the rest have ``instr_status`` ``absent``, are
    unverified, and are not Lean claims. A web address is never looked up.

    ``position`` indexes the attributed instrument's host targets, the rows
    its Lean ``provs`` hold.
    """

    document = ref.get("document") or ""
    href = ref["href"] or ""
    shape = href_shape(href)
    other = None
    found = None
    copies: list[dict] = []
    if shape == "web-address":
        attributed, basis = "", "web-address"
    else:
        decided, found, copies = index.lookup(href) if href else ("none", None, [])
        if decided == "owner":
            attributed, basis = found["instrument"], "id"
        elif decided == "other":
            other = index.others[href]
            attributed, basis = other["instrument"], "id"
        elif decided == "unloaded":
            attributed, basis = found["instrument"], "corpus"
        elif decided == "clash":
            attributed, basis = "", "clash"
        elif document:
            attributed, basis = document, "document-attribute"
        elif (root := _cited_root(ref, index)) is not None:
            attributed, basis = root, "cited-root"
        else:
            attributed, basis = "", "none"
    instr_status = "absent"
    prov_status = "absent"
    position = 0
    target_kind = None
    if attributed and attributed in index.status:
        instr_status = INSTR_STATUS[index.status[attributed]]
        position, prov_status = _find_prov(index.hosts[attributed], href, index.positions[attributed])
        if prov_status != "absent":
            target_kind = index.hosts[attributed][position]["kind"]
    return {
        "target_kind": target_kind,
        "kind": ref.get("kind", "extref"),
        "site": ref["site"],
        "instr_target": attributed,
        "position": position,
        "instr_status": instr_status,
        "prov_status": prov_status,
        "href": href,
        "document": document or None,
        "basis": basis,
        "miss": other if prov_status == "absent" else None,
        "corpus_copy": found if basis == "corpus" else None,
        # A clash names every instrument with a host copy, sorted.
        "copies": index.candidates(copies) if basis == "clash" else None,
        "shape": shape,
        "text": ref.get("text", ""),
    }


def lean_ext_refs(resolved: dict) -> list[dict]:
    """The external references that are Lean claims: those attributed to a
    loaded instrument. The rest are unverified and the kernel says nothing
    about them."""

    return [ref for ref in resolved["ext_refs"] if ref["instr_status"] != "absent"]


def lean_faults(resolved: dict) -> dict[str, list[list[str]]]:
    """The lists the generated theorems state, as ``[site, target]`` pairs.

    External targets are written ``instrument id#target id``.
    """

    ints = resolved["int_refs"]
    exts = lean_ext_refs(resolved)

    def internal(want: str) -> list[list[str]]:
        return [[ref["site"], ref["target"]] for ref in ints if ref["status"] == want]

    def external(want: str) -> list[list[str]]:
        return [[ref["site"], prov_key(ref["instr_target"], ref["href"])] for ref in exts if ref["prov_status"] == want]

    return {
        "int_dangling": internal("absent"),
        "int_repealed": internal("repealed"),
        "int_expired": internal("expired"),
        "ext_dangling": external("absent"),
        "ext_repealed": external("repealed"),
        "ext_expired": external("expired"),
        "ext_repealed_instr": [[ref["site"], ref["instr_target"]] for ref in exts if ref["instr_status"] == "repealed"],
    }


def statuses_agree(resolved: dict, instrument: dict, index: CorpusIndex | None = None) -> bool:
    """Recompute every claim from the loaded data. Mirrors the Lean checks.

    A reference that is not a Lean claim (unverified) must really be
    uncheckable: its id is on no loaded instrument, and any instrument a
    ``document`` attribute names is not loaded.
    """

    index = index or CorpusIndex([instrument])
    provs = host_targets(instrument)
    for ref in resolved["int_refs"]:
        if _lookup(provs, ref["position"], ref["target"]) != ref["status"]:
            return False
    for ref in resolved["ext_refs"]:
        if ref["instr_status"] == "absent":
            if ref["href"] in index.owner or ref["href"] in index.others:
                return False
            if ref["instr_target"] in index.status:
                return False
            continue
        rows = index.hosts.get(ref["instr_target"])
        if rows is None or INSTR_STATUS[index.status[ref["instr_target"]]] != ref["instr_status"]:
            return False
        if _lookup(rows, ref["position"], ref["href"]) != ref["prov_status"]:
            return False
    return True


LIVE_STATUSES = {"live", "not-in-force"}


DUPLICATE_KINDS = ("live", "reused-after-repeal", "all-repealed", "parallel-text", "alternatives", "note-mark",
                   "unlabelled")

# A label that marks an item instead of numbering it (AUDIT-4 item 1): a note
# mark ("*1", "†3", "*(a)": a form's "delete what does not apply" or note
# marker), or a checkbox, bullet or dash used alone ("□", "•", "—"). This is
# Astra's predicate (codex/astra-tooling 8600dd4, review_duplicates.classify),
# so the two tools count the same rows. Quoted numbers ("“1") and bracketed
# numerals ("(ii)") stay numbers.
NOTE_MARK = re.compile(r"^(?:[*†‡]|[□•—–-]$)")


def is_note_mark(label: str) -> bool:
    """True for a label that is a mark, not a list number."""

    return bool(NOTE_MARK.match(label or ""))


def duplicate_kind(
    statuses: list[str],
    runs: list | None = None,
    alternatives: list | None = None,
    labels: list[str] | None = None,
) -> str:
    """What the copies of one duplicated key are, first match wins.

    ``unlabelled``: fewer than two copies carry a label of their own. A
    ``prov`` wrapper with an id and an empty label is a record (it is a
    reference target), but it numbers nothing, so no number is used twice
    (Astra's request 2 at fcf050a: the Age of Majority Act 1970 schedule).
    ``note-mark``: the label is a mark, not a list number (``is_note_mark``).
    Both stay listed, with their cascades, for review; neither is a live
    duplicate number.
    ``parallel-text``: each copy is in a
    different run of a container whose labels run S then S again, the
    shape of a Māori and an English text without xml:lang (the parser's
    ``parallel_run``); not a same-language duplicate (AUDIT-A2 section 4).
    ``alternatives``: every copy after the first follows the copy before it
    and a line that reads only "or" (the parser's ``alternative``), two
    versions of one clause to choose from, not a second clause with the
    same number (Public Bodies Leases Act 1969 Sch 1 cl 17).
    ``live``: two or more copies are live (or not yet in force), a real
    duplicate number. ``reused-after-repeal``: one copy is live and the rest
    are repealed or expired, so the number was used again after a repeal.
    ``all-repealed``: no copy is live."""

    if labels is not None:
        own = [label for label in labels if label]
        if len(own) < 2:
            return "unlabelled"
        if any(is_note_mark(label) for label in own):
            return "note-mark"
    if runs and all(runs) and len(set(runs)) == len(runs):
        return "parallel-text"
    if alternatives and len(alternatives) >= 2 and all(alternatives[1:]):
        return "alternatives"
    live = sum(1 for status in statuses if status in LIVE_STATUSES)
    if live >= 2:
        return "live"
    if live == 1:
        return "reused-after-repeal"
    return "all-repealed"


def duplicate_labels(instruments: list[dict]) -> list[dict]:
    """Same label twice in one numbering scope and language of one instrument.

    Subsection labels restart under every section, so the key is the whole
    chain, not the leaf label. Paragraph labels also restart inside every
    definition (``def-para``), table cell, form, schedule Part and heading
    group (``head1``-``head6``, which marks the alternatives of a treaty
    text), so the chain is the provision's ``scope``. A bilingual Act
    numbers its Māori and English texts in parallel, so the inherited
    ``xml:lang`` is part of the key (AUDIT-3 item 4, AUDIT-A2 addendum 5).
    Non-host provisions are not the host's labels.

    One duplicated section number makes every subsection and paragraph
    under it collide too (mutation M4: 9 rows for one number). Such a
    cascade is one finding: a group whose scope has a duplicated ancestor
    in the same context and language is folded into the top-most one, and
    listed under its ``cascade``. Each finding says what its copies are
    (``kind``, see ``duplicate_kind``). A note mark ("*1", "†3", a
    checkbox) or an empty label is not a list number: its rows are kept,
    under the kinds ``note-mark`` and ``unlabelled``, and are not live
    duplicates (AUDIT-4 item 1).
    """

    found = []
    for instrument in in_id_order(instruments):
        groups: dict[tuple, list[dict]] = {}
        order: list[tuple] = []
        for prov in instrument["provisions"]:
            key = (prov["ctx"], prov.get("lang") or "", tuple(prov.get("scope") or prov["path"]))
            if key not in groups:
                order.append(key)
                groups[key] = []
            groups[key].append(prov)
        duplicated = [key for key in order if len(groups[key]) > 1]
        duplicated_set = set(duplicated)
        roots: dict[tuple, list[tuple]] = {}
        for key in duplicated:
            ctx, lang, scope = key
            ancestors = [(ctx, lang, scope[:size]) for size in range(1, len(scope))]
            top = next((ancestor for ancestor in ancestors if ancestor in duplicated_set), None)
            if top is None:
                roots.setdefault(key, [])
            else:
                roots.setdefault(top, []).append(key)
        for key in duplicated:
            if key not in roots:
                continue
            provs = groups[key]
            ctx, lang, scope = key
            statuses = [prov["status"] for prov in provs]
            found.append(
                {
                    "instrument_id": instrument["id"],
                    "instrument_title": instrument["title"],
                    "ctx": ctx,
                    "lang": lang,
                    "path": "/".join(provs[0]["path"]),
                    "scope": "/".join(scope),
                    "ids": [prov["id"] for prov in provs],
                    "statuses": statuses,
                    "kind": duplicate_kind(
                        statuses,
                        [prov.get("parallel_run") for prov in provs],
                        [bool(prov.get("alternative")) for prov in provs],
                        # Records written before ``label`` existed are not read as unlabelled.
                        [prov["label"] for prov in provs] if all("label" in prov for prov in provs) else None,
                    ),
                    "cascade": ["/".join(groups[child][0]["path"]) for child in roots[key]],
                }
            )
    return found


def defect_lists(instruments: list[dict], corpus=None, index: CorpusIndex | None = None,
                 with_non_operative: bool = True) -> dict:
    """Human-facing fault lists. One row per reference and list.

    ``instruments`` is a list, or an ``nzlaw.instruments.InstrumentStore``
    that gives them one at a time (tools/report.py). Every check reads them
    in id order (``in_id_order``).

    ``corpus`` is an optional full-corpus id index (``nzlaw.corpus.CorpusIds``).
    Without one, the loaded instruments are the whole corpus. ``index`` is a
    ``CorpusIndex`` already built for these instruments (by default it is
    built here). ``non_operative`` counts non-operative matter apart
    (``non_operative_counts``); ``with_non_operative=False`` leaves it out.

    ``dangling_refs``: a host reference that resolves to no host target.
    For an intref that is any id its own instrument's host targets lack,
    which is exactly the kernel's ``intDangling``; the ``reason`` says
    what the id is: ``absent`` (nothing in the corpus carries it), a
    structural target in quoted or amending text, a non-target element (a
    history note, another reference, a defined term), or a host target of
    another instrument, loaded or not (a direction mismatch, AUDIT-1 A8,
    AUDIT-A2 addendum 3; the row also names the ``holder``). One rule,
    whatever is loaded: an intref is checked against its own instrument
    (AUDIT-2 item 3c). For an extref it is an id that the loaded instrument
    it belongs to carries only on a non-target or non-host element, or that
    is missing from the loaded instrument a ``document`` attribute names;
    and a missing or malformed id.

    ``external_unverified_refs``: an extref no loaded instrument can check
    (AUDIT-3 item 2a). The ``reason`` is one of: the target id is in a
    corpus instrument that is not loaded (the row names it, and what the
    element is there); the id is nowhere in the corpus (the row names the
    instrument when structure does, else it is ``unresolved``); a web
    address; or the id is a host target of several instruments (a clash).
    These are not dangling and are not Lean claims.

    ``type_mismatch_refs``: an extref whose target is a host target of its
    own instrument. It resolves; the element type is the finding.

    ``subdivision_refs``: a designation below section level in a link's
    words (``section 14(2)(b)``) that is not in the target provision's
    label tree, or whose subdivision is repealed or expired
    (``nzlaw.subdiv``; mechanical, not a Lean claim). One row per
    designation; ``subdivision_readings`` lists the ones read with a
    missing or implicit subsection, and ``subdivision_counts`` the
    denominators.

    Each row carries ``ref_index``, the reference's place in its
    instrument, so ``summary`` counts each reference once.

    ``counts``: the denominators, per instrument and in total
    (``nzlaw.counts``; the report writes them to counts.json). The
    summary's ``denominators`` give, for each of its counts, the count it
    is out of.
    """

    index = index if index is not None else CorpusIndex.build(instruments, corpus)
    dangling = []
    unverified = []
    repealed_provs = []
    expired_provs = []
    repealed_instrs = []
    mismatches = []
    term_faults = []
    subdivisions = SubdivisionCheck(index)
    tally = InstrumentCounts()
    for instrument in in_id_order(instruments):
        resolved = resolve_instrument(instrument, index)
        title = instrument["title"]
        ident = instrument["id"]
        pco = instrument.get("classification") == "pco"
        first_dangling, first_unverified = len(dangling), len(unverified)

        def row_of(ref: dict, scope: str, ident=ident, title=title) -> dict:
            target = ref["target"] if scope == "internal" else ref["href"]
            return _row(ident, title, ref["site"], scope, target, ref.get("document"), ref)

        subdivisions.add(instrument, resolved, row_of)
        for ref in resolved["int_refs"]:
            base = _row(ident, title, ref["site"], "internal", ref["target"], None, ref)
            if ref["status"] == "absent":
                miss = ref["miss"]
                if ref["shape"] == "empty":
                    reason = "empty-href"
                elif pco and ref["shape"] != "pco-id":
                    reason = "malformed-href"
                elif miss is not None and miss.get("clash"):
                    reason = INTREF_CLASH
                elif miss is not None and miss.get("class") == UNPARSED_COPY:
                    reason = IN_ANOTHER_UNPARSED_COPY
                elif miss is not None and miss["target"] and miss.get("host"):
                    reason = IN_ANOTHER_INSTRUMENT if miss.get("loaded", True) else IN_ANOTHER_CORPUS_INSTRUMENT
                else:
                    reason = miss_reason(miss)
                row = {**base, "reason": reason}
                if miss is not None and miss.get("clash"):
                    row["holders"] = miss["clash"]
                elif miss is not None and miss["instrument"] != ident:
                    row["holder"] = miss["instrument"]
                    if miss.get("work_id"):
                        row["holder_work_id"] = miss["work_id"]
                # Every host intref is a Lean claim on its own instrument.
                dangling.append(proved(row, "int_dangling", ref["target"]))
                continue
            if ref["status"] == "repealed":
                repealed_provs.append(proved({**base, "reason": "repealed-provision"}, "int_repealed", ref["target"]))
            elif ref["status"] == "expired":
                expired_provs.append(proved({**base, "reason": "expired-provision"}, "int_expired", ref["target"]))
        for ref in resolved["term_refs"]:
            if ref["status"] in {"live", "not-in-force"}:
                continue
            base = _row(ident, title, ref["site"], "defined-term", ref["target"], None, ref)
            if ref["status"] == "absent":
                row = {**base, "reason": ref["reason"]}
                if ref.get("holder"):
                    row["holder"] = ref["holder"]
                if ref.get("holders"):
                    row["holders"] = ref["holders"]
            else:
                row = {**base, "reason": f"{ref['status']} definition", "target_kind": ref["kind"]}
            term_faults.append(mechanical(row))
        for ref in resolved["ext_refs"]:
            scope = "act-citation" if ref.get("kind") == "leg-title" else "external"
            base = _row(ident, title, ref["site"], scope, ref["href"], ref["document"], ref)
            if ref["shape"] == "empty":
                # No instrument is attributed, so not a Lean claim.
                dangling.append(mechanical({**base, "reason": "empty-href"}))
                continue
            if ref["basis"] == "web-address":
                unverified.append(mechanical({**base, "reason": WEB_LINK}))
                continue
            if ref["basis"] == "clash":
                unverified.append(mechanical({**base, "reason": HOST_CLASH, "holders": ref["copies"]}))
                continue
            if ref["basis"] == "corpus":
                copy = ref["corpus_copy"]
                unverified.append(mechanical(
                    {
                        **base,
                        "reason": IN_UNLOADED_INSTRUMENT,
                        "holder": copy["instrument"],
                        "holder_work_id": copy.get("work_id"),
                        "holder_title": copy.get("title"),
                        "holder_element": {key: copy.get(key) for key in ("kind", "class", "status")},
                    }
                ))
                continue
            if ref["basis"] == "none" and pco and ref["shape"] != "pco-id" and corpus is not None:
                # Nowhere in the whole corpus, and not shaped like a PCO id.
                # Without a corpus index "nowhere" only means "in no loaded
                # instrument", and 12 of the corpus's 1,471,522 ids are not
                # DLM/LMS-shaped: the Criminal Proceeds (Recovery) Act 2009's
                # root id is BILL-SCDRAFT-7242, which the Crimes Act and the
                # Companies Act cite correctly. Such a row is then unverified.
                dangling.append(mechanical({**base, "reason": "malformed-href"}))
                continue
            if ref["basis"] in {"none", "document-attribute", "cited-root"} and ref["instr_status"] == "absent":
                # The id is nowhere in the corpus. Name its instrument from
                # structure only (AUDIT-3 item 2b): a document attribute,
                # the root id of the citation's one leg-title (AUDIT-5 item
                # 5), or a history note that links the id with one instrument
                # identifier. Otherwise it stays unresolved, listed and counted.
                named = None
                if ref["basis"] == "document-attribute":
                    named = {"identifier": ref["document"], "evidence": "document-attribute"}
                elif ref["basis"] == "cited-root":
                    named = {"identifier": ref["instr_target"], "evidence": "cited-root"}
                elif corpus is not None:
                    named = corpus.named_by_history(ref["href"])
                row = {**base, "reason": NOWHERE, "named_instrument": named}
                if named is None:
                    row["unresolved"] = True
                if pco and ref["shape"] != "pco-id":
                    row["id_shape"] = ref["shape"]
                unverified.append(mechanical(row))
                continue
            # From here the reference is attributed to a loaded instrument,
            # so it is a Lean ExtRef claim (``lean_ext_refs``).
            lean_target = prov_key(ref["instr_target"], ref["href"])
            if ref["prov_status"] == "absent":
                reason = miss_reason(ref["miss"]) if ref["miss"] else ABSENT_FROM_NAMED
                row = {**base, "reason": reason, "holder": ref["instr_target"]}
                dangling.append(proved(row, "ext_dangling", lean_target) if ref["instr_status"] != "absent"
                                else mechanical(row))
                continue
            if scope == "act-citation":
                # An Act citation names a whole instrument: its href should
                # be the instrument's root id. Citing its own instrument is
                # normal ("This Act is the Companies Act 1993").
                if ref["href"] != ref["instr_target"]:
                    mismatches.append(mechanical(
                        {**base, "reason": ACT_CITATION_NOT_ROOT.format(kind=ref["target_kind"])}))
            elif ref["basis"] == "id" and ref["instr_target"] == ident:
                mismatches.append(mechanical({**base, "reason": EXTREF_OWN_INSTRUMENT}))
            if ref["prov_status"] == "repealed":
                repealed_provs.append(proved({**base, "reason": "repealed-provision"}, "ext_repealed", lean_target))
            if ref["prov_status"] == "expired":
                expired_provs.append(proved({**base, "reason": "expired-provision"}, "ext_expired", lean_target))
            if ref["instr_status"] == "repealed":
                repealed_instrs.append(proved({**base, "reason": "repealed-instrument"}, "ext_repealed_instr",
                                              ref["instr_target"]))
        tally.add(instrument, resolved, dangling[first_dangling:], unverified[first_unverified:])
    subdivision_lists = subdivisions.finish(instruments)
    history_outcomes: dict[str, dict[str, int]] = {}
    amendment_faults, amendment_summary = amendment_links(instruments, index, corpus, history_outcomes)
    # The amendment-chain checks on history notes: dates, deletions and
    # versions (AUDIT-5 item 6; ``nzlaw.chains``).
    chain_findings, chain_summary = chain_checks(instruments, corpus)
    amendment_summary["chain_checks"] = chain_summary
    # Report only, not Lean claims (``nzlaw.evidence``); the subdivision rows
    # carry their label already.
    for name in ("format_variants", "undetermined", "own_instrument_links", "format_variants_outside"):
        if name in amendment_summary:
            amendment_summary[name] = all_mechanical(amendment_summary[name])
    lists = {
        "dangling_refs": dangling,
        "external_unverified_refs": unverified,
        "repealed_provision_refs": repealed_provs,
        "expired_provision_refs": expired_provs,
        "repealed_instrument_refs": repealed_instrs,
        "type_mismatch_refs": mismatches,
        "defined_term_faults": term_faults,
        **subdivision_lists,
        "amendment_faults": all_mechanical(amendment_faults),
        "amendment_chains": amendment_summary,
        "amendment_chain_findings": all_mechanical(chain_findings),
        "duplicate_labels": all_mechanical(duplicate_labels(instruments)),
        "duplicate_ids": all_mechanical(duplicate_ids(instruments)),
        "shared_ids": all_mechanical(index.shared_ids()),
    }
    unlabelled = evidence_problems(lists)
    if unlabelled:
        raise ValueError("report rows without an evidence label: " + "; ".join(unlabelled[:5]))
    lists["summary"] = summary(lists)
    lists["summary"]["evidence"] = {path: by_evidence(rows) for path, rows in row_lists(lists)}
    lists["reference_counts"] = reference_counts(instruments)
    lists["provision_counts"] = provision_counts(instruments)
    lists["counts"] = tally.finish(lists, history_outcomes)
    lists["summary"]["denominators"] = denominators(lists["counts"], lists)
    if with_non_operative:
        lists["non_operative"] = non_operative_counts(instruments, index, corpus)
    lists["corpus"] = (
        {"index": corpus.stats(), "loaded": len(index.status)}
        if corpus is not None
        else {"index": None, "loaded": len(index.status),
              "note": "no corpus index: the loaded instruments are the whole corpus"}
    )
    return lists


# Amendment links (AUDIT-3 item 5, M13). Each history note's
# amending-provision link, resolved by id the way an extref is, and
# compared with the one instrument identifier the note carries ("(2019 No
# 4)", read from the note's structure, never from citation words).
AMEND_RESOLVED = "resolved in a loaded instrument"
AMEND_UNLOADED = "in a corpus instrument that is not loaded"
AMEND_NON_HOST = "on a non-host or non-target copy only"
AMEND_CLASH = "host target of several instruments"
AMEND_NAMED_OUTSIDE = "nowhere; the note names an instrument that is not in the corpus"
# The title route (queue 09 item 6): a note with no identifier whose one
# amending-leg title is the title of exactly one manifest work names that
# work. Its own category everywhere, never counted as an identifier match.
TITLE_ROUTE = "amending-leg title"
AMEND_TITLE_OUTSIDE = "nowhere; the note's one amending-leg title names an instrument that is not in the corpus"
AMEND_UNNAMED = "nowhere; the note names no single instrument"
# The note names one instrument and the only copy of the id is in another,
# but in markup the parser refuses, so whether that copy is the other
# instrument's own provision is unknown (AUDIT-3 item 7). Listed, not a fault.
AMEND_UNDETERMINED = "undetermined: the note names another instrument; the copy is in markup the parser refuses"
AMEND_FAULT = "fault"
AMENDMENT_OUTCOMES = (AMEND_RESOLVED, AMEND_UNLOADED, AMEND_NON_HOST, AMEND_CLASH, AMEND_NAMED_OUTSIDE,
                      AMEND_TITLE_OUTSIDE, AMEND_UNNAMED, AMEND_UNDETERMINED, AMEND_FAULT)
AMEND_NAMED_LACKS_ID = "dangling: the instrument the note names is {where} and carries no element with this id"
AMEND_IDENTIFIER_MISMATCH = "the note names {named}, but its link's target is in {holder}"
AMEND_TITLE_MISMATCH = "the note's one amending-leg title, {title}, names {named}, but its link's target is in {holder}"
# An Act's title as an amending-leg gives it ("... Amendment Act 2017"), for
# the Act-form reading in ``amendment_links`` (backlog B7).
ACT_TITLE = re.compile(r"\bAct \d{4}$")
# Each link by the series of the note's one identifier ("Act", "Act (L)",
# "Act (P)", "SR", "LI", "SL"; else "cited root" or "nothing") and what it
# came to (queue 06 item 5, to set beside AUDIT-6's own count by series).
SERIES_OUTCOMES = ("resolved", "format variant", "mismatch", "dangling", "nowhere", "other")


def _work_of(instrument: dict) -> str:
    """The normalized manifest work id of a loaded instrument."""

    return normal_work_id(work_id_of(Path(instrument.get("source_path") or instrument["id"])))


def _works_by_root(instruments: list[dict], work_of: dict[str, str], corpus=None) -> dict[str, str]:
    """Root id -> work id: every loaded instrument and, with ``corpus``,
    every corpus file (read or refused)."""

    roots = {instrument["id"]: work_of[instrument["id"]] for instrument in instruments}
    if corpus is not None:
        for root_id, number in corpus.roots.items():
            roots.setdefault(root_id, normal_work_id(corpus.files[number]["work_id"]))
    return roots


def note_names(ref: dict, roots: dict[str, str], corpus=None) -> tuple[str | None, str | None, str | None]:
    """``(label, work id, evidence)``: the instrument a history note names.

    By structure first. The note's one instrument identifier ("(2019 No
    4)", "(SL 2024/195)") names it. A note with no identifier names the one
    instrument whose root id its leg-title or citation elements link
    (``note_cited_hrefs``; AUDIT-5 item 5). Several identifiers, or root ids
    of several instruments, name nothing.

    Then the title route, its own category (``TITLE_ROUTE``; queue 09 item
    6, the parent decision of 2026-12-15 on M13): a note with no identifier
    and no root link, and exactly one ``amending-leg`` element, names the
    one manifest work whose title is that element's text (folded;
    ``CorpusIds.title_work``). Two amending-leg elements, a title several
    works share, or a title no work has (a year that differs, say) name
    nothing. The route needs the corpus index built with the manifest.

    A link that names nothing is counted under ``named_by`` "nothing".
    """

    identifiers = ref.get("note_identifiers") or []
    if len(identifiers) == 1:
        return identifiers[0], identifier_work_id(identifiers[0]), "identifier"
    if identifiers:
        return None, None, None
    works = {}
    for href in ref.get("note_cited_hrefs") or []:
        if href in roots:
            works.setdefault(roots[href], href)
    if len(works) == 1:
        work, href = next(iter(works.items()))
        return href, work, "cited root"
    if works:
        return None, None, None
    legs = ref.get("note_amending_legs") or []
    if corpus is not None and len(legs) == 1 and legs[0]:
        work = corpus.title_work(legs[0])
        if work:
            return legs[0], work, TITLE_ROUTE
    return None, None, None


def amendment_links(instruments: list[dict], index: CorpusIndex, corpus=None,
                    by_instrument: dict | None = None) -> tuple[list[dict], dict]:
    """Check every history note's amending-provision link.

    ``by_instrument``, if given, is filled with each instrument's outcomes
    (its links counted by ``AMENDMENT_OUTCOMES``), for counts.json.

    The link resolves by id (``CorpusIndex.lookup``, loaded instruments and,
    with ``corpus``, every corpus file). The note's instrument identifier,
    when it carries exactly one, names the amending instrument; with none,
    the one instrument whose root id the note's leg-title or citation
    elements link; with neither, its one amending-leg title, when exactly
    one manifest work has it (``note_names``; the title route, counted
    apart under its own name in ``named_by``, ``by_series`` and the
    outcomes). Faults:

    * an empty or malformed href;
    * the id is nowhere, and the instrument the note names is loaded or in
      the corpus, so that instrument carries no element with this id
      (dangling);
    * the id's one host copy is in a different instrument from the one the
      note names.

    Not a fault: a regulation's note that gives the amending regulation's
    number in Act form, "(2005 No 171)", when the link's holder is the
    secondary legislation of that year and number (``act_form_variant``).
    Such a link counts as resolved and is listed under ``format_variants``.
    A local or private Act's number keeps its "(L)" or "(P)" and so never
    names, or matches, the public Act of that year and number.

    Two readings from backlog B7's hand-checked sample:

    * A link whose one host holder is the citing instrument itself, in a
      note with no ``amending-leg``, is to a provision of that instrument:
      PCO writes "section 109A", not "section 109A of this Act". The note's
      identifier then belongs to another instrument the note cites ("this
      section does not apply ... because of section 109A and the Dairy
      Industry Restructuring (Trading Among Farmers) Order 2012 (SR
      2012/345)"), so it is not compared with the link. The link counts as
      resolved and is listed under ``own_instrument_links``.
    * In a regulation's note, an Act-form number whose link resolves
      nowhere is read as the secondary legislation of that year and number,
      as the chain checks' binder reads it (``chains._Dates.amending``),
      when the note's amending-leg gives another instrument's title: the
      note has one or more amending-legs, none is an Act's title ("... Act
      2017") and none gives the title of the Act of that number, which is
      loaded or in the corpus so its title is known. "(2017 No 29)" after
      "Health Entitlement Cards Amendment Regulations 2017" is SR 2017/29,
      not the Outer Space and High-altitude Activities Act 2017. If that
      regulation is outside the corpus, the link is "nowhere", named
      outside the corpus, and listed under ``format_variants_outside``. A
      note with no amending-leg keeps the Act: PCO may give the Act's title
      in plain text ("section 111(2) of the New Zealand Public Health and
      Disability Act 2000 (2000 No 91)"), and the normalized notes keep only
      the legs.

    Everything else is counted by outcome and listed nowhere: resolved in a
    loaded instrument, in a corpus instrument that is not loaded, nowhere
    and the note names an instrument outside the corpus (most amending Acts
    the in-force corpus no longer holds), or nowhere and the note names no
    single instrument. ``by_series`` counts every link again by the series
    of the note's identifier. Report only: history links are not Lean
    claims.

    Not read: an amending-provision filed under the history block but in no
    history note (``in_history_note`` false). Each is in an ``amends-note``,
    and cites the enactment the instrument amends, not the provision that
    amended it. They are counted as ``outside_history_notes`` (queue 09
    item 3; 24 in the corpus, listed by docs/review/amends_note_links.py).
    """

    work_of = {instrument["id"]: _work_of(instrument) for instrument in instruments}
    loaded_works = set(work_of.values())
    roots = _works_by_root(instruments, work_of, corpus)
    faults: list[dict] = []
    undetermined: list[dict] = []
    format_variants: list[dict] = []
    own_links: list[dict] = []
    variants_outside: list[dict] = []
    # Each work's title, for the Act-form reading below: loaded instruments,
    # then corpus files, then the manifest works the index keeps.
    titles = {work_of[instrument["id"]]: instrument["title"] for instrument in instruments}
    if corpus is not None:
        for entry in corpus.files:
            titles.setdefault(normal_work_id(entry["work_id"]), entry.get("title"))
        for work, entry in (corpus.works or {}).items():
            titles.setdefault(normal_work_id(work), entry.get("title"))
    outcomes = {name: 0 for name in AMENDMENT_OUTCOMES}
    named_by = {"identifier": 0, "cited root": 0, TITLE_ROUTE: 0, "nothing": 0}
    by_series: dict[str, dict[str, int]] = {}
    links = 0
    outside_notes = 0
    for instrument in in_id_order(instruments):
        ident = instrument["id"]
        pco = instrument.get("classification") == "pco"
        before = dict(outcomes)
        for ref_index, ref in enumerate(instrument["refs"]):
            if ref["kind"] != "amending-provision" or ref.get("block") != "history":
                continue
            if ref.get("in_history_note") is False:
                # An amends-note's citation of the enactment amended: not a
                # history link (normalized JSON from before the field is read
                # as before).
                outside_notes += 1
                continue
            links += 1
            href = ref["href"] or ""
            # What the note names: its one identifier or, with none, the one
            # instrument its leg-title or citation hrefs give, or else its
            # one amending-leg title (``note_names``).
            identifier, named, evidence = note_names(ref, roots, corpus)
            named_by[evidence or "nothing"] += 1
            series = identifier_series(identifier) if evidence == "identifier" else evidence or "nothing"
            shape = href_shape(href)
            reason = None
            holder_work = None
            category = "other"
            link_named = named
            if shape == "empty":
                reason = "empty-href"
            else:
                basis, holder, _ = index.lookup(href)
                legs = ref.get("note_amending_legs") or []
                # A regulation's Act-form number, with a link that resolves
                # nowhere and amending-legs that give another instrument's
                # title (none an Act's, none that Act's, a corpus Act so its
                # title is known), is read as the secondary legislation of
                # that number (backlog B7; the chain binder's format variant,
                # ``chains._Dates.amending``).
                link_named, read_as_variant = named, False
                if (basis == "none" and evidence == "identifier" and named and titles.get(named) and legs
                        and not any(ACT_TITLE.search(" ".join((leg or "").split())) for leg in legs)):
                    alternative = act_form_secondary(identifier, work_of[ident])
                    if alternative and not names_title({"raw": " ".join(legs)}, titles.get(named)):
                        link_named, read_as_variant = alternative, True
                if basis == "none" and pco and shape != "pco-id" and corpus is not None:
                    reason = "malformed-href"
                elif basis in {"owner", "unloaded"} and holder.get("class") in {HOST_COPY, None}:
                    holder_work = (work_of.get(holder["instrument"]) if holder.get("loaded")
                                   else normal_work_id(holder.get("work_id") or ""))
                    variant = evidence == "identifier" and act_form_variant(identifier, holder_work, work_of[ident])
                    # The link's holder is this instrument and no amending-leg
                    # ties it to another: a provision of this instrument, and
                    # the identifier is another instrument's (backlog B7).
                    own = bool(named and holder_work == work_of[ident] and named != holder_work and not legs)
                    if own:
                        own_links.append({
                            "instrument_id": ident, "ref_index": ref_index, "site": ref["site"], "target_id": href,
                            "text": ref.get("text", ""), "note_identifier": identifier, "named_by": evidence,
                            "named_work_id": named, "holder_work_id": holder_work,
                        })
                    if named and holder_work and holder_work != named and not variant and not own:
                        reason = (AMEND_TITLE_MISMATCH.format(title=identifier, named=named, holder=holder_work)
                                  if evidence == TITLE_ROUTE else
                                  AMEND_IDENTIFIER_MISMATCH.format(named=identifier, holder=holder_work))
                        category = "mismatch"
                    else:
                        outcomes[AMEND_RESOLVED if basis == "owner" else AMEND_UNLOADED] += 1
                        category = "format variant" if variant else "resolved"
                    if variant:
                        format_variants.append({
                            "instrument_id": ident, "ref_index": ref_index, "site": ref["site"],
                            "target_id": href, "note_identifier": identifier, "named_work_id": named,
                            "holder_work_id": holder_work,
                        })
                elif basis == "unloaded" and holder.get("class") == UNPARSED_COPY and named and \
                        normal_work_id(holder.get("work_id") or "") not in {"", named}:
                    outcomes[AMEND_UNDETERMINED] += 1
                    undetermined.append({
                        "instrument_id": ident, "ref_index": ref_index, "site": ref["site"], "target_id": href,
                        "note_identifier": identifier, "named_by": evidence, "named_work_id": named,
                        "holder_work_id": normal_work_id(holder.get("work_id") or ""),
                        "holder_kind": holder.get("kind"),
                    })
                elif basis in {"other", "unloaded"}:
                    outcomes[AMEND_NON_HOST if basis == "other" else AMEND_UNLOADED] += 1
                elif basis == "clash":
                    outcomes[AMEND_CLASH] += 1
                elif link_named and link_named in loaded_works:
                    reason = AMEND_NAMED_LACKS_ID.format(where="loaded")
                    category = "dangling"
                elif link_named and corpus is not None and corpus.has_work(link_named):
                    reason = AMEND_NAMED_LACKS_ID.format(where="in the corpus")
                    category = "dangling"
                else:
                    outcomes[AMEND_UNNAMED if not named else
                             AMEND_TITLE_OUTSIDE if evidence == TITLE_ROUTE else AMEND_NAMED_OUTSIDE] += 1
                    category = "nowhere"
                    if read_as_variant:
                        variants_outside.append({
                            "instrument_id": ident, "ref_index": ref_index, "site": ref["site"], "target_id": href,
                            "text": ref.get("text", ""), "note_identifier": identifier, "note_amending_legs": legs,
                            "act_work_id": named, "act_title": titles.get(named), "read_as_work_id": link_named,
                        })
            counts = by_series.setdefault(series, {name: 0 for name in SERIES_OUTCOMES})
            counts[category] += 1
            if reason is None:
                continue
            outcomes[AMEND_FAULT] += 1
            row = _row(ident, instrument["title"], ref["site"], "amendment-link", href, None,
                       {**ref, "ref_index": ref_index})
            row.update(reason=reason, note_identifier=identifier if evidence == "identifier" else None,
                       named_work_id=link_named if reason and reason.startswith("dangling") else named)
            if evidence == "cited root":
                row["note_cited_root"] = identifier
            if evidence == TITLE_ROUTE:
                row["note_amending_leg"] = identifier
            if evidence:
                row["named_by"] = evidence
            if holder_work:
                row["holder_work_id"] = holder_work
            faults.append(row)
        if by_instrument is not None:
            gained = {name: outcomes[name] - before[name] for name in AMENDMENT_OUTCOMES if outcomes[name] > before[name]}
            if gained:
                by_instrument[ident] = gained
    summary_row = {
        "status": "checked",
        "links": links,
        # amending-provision elements in the history block but in no history
        # note: an amends-note's citation of the enactment the instrument
        # amends (queue 09 item 3). Not read.
        "outside_history_notes": outside_notes,
        "findings": len(faults),
        "outcomes": outcomes,
        # How each note named its amending instrument: by structure
        # (AUDIT-4 item 8, AUDIT-5 item 5), or by its one amending-leg title,
        # counted apart (queue 09 item 6).
        "named_by": named_by,
        # Every link again, by the series of the note's identifier (queue 06
        # item 5). "resolved" includes the format variants.
        "by_series": {series: by_series[series] for series in sorted(by_series)},
        "undetermined": undetermined,
        "format_variants": format_variants,
        # Backlog B7: links to a provision of the citing instrument in a note
        # whose identifier is another instrument's (resolved, not compared),
        # and regulations' Act-form numbers read as secondary legislation
        # outside the corpus (nowhere, not faults).
        "own_instrument_links": own_links,
        "format_variants_outside": variants_outside,
        "note": (
            "History-note amending-provision links, resolved by id and compared with the instrument "
            "the note names by structure: its one instrument identifier or, with none, the one "
            "instrument whose root id its leg-title or citation elements link. With neither, a note "
            "with one amending-leg element whose title exactly one manifest work has names that work: "
            "the title route, counted apart as \"amending-leg title\", never as an identifier match. "
            "A regulation's note may give its amending regulation's number in Act form "
            "(\"(2005 No 171)\" for SR 2005/171); when the link's holder is that regulation, the link "
            "is a format variant, not a mismatch. A local or private Act's \"(L)\" or \"(P)\" stays in "
            "its identifier and never names the public Act of that number. Not Lean claims."
        ),
    }
    return faults, summary_row


# Reference element kinds, what each is, and whether the report checks it.
# Counts jump whenever the rule for a reference's site changes (AUDIT-3
# item 1: +2,272 host references from N02), so every report states its
# host reference counts by kind next to its finding counts.
#
# ``pageref`` is a page-number link in a contents table, not a cross-
# reference: all 101 in the 25 pilot Acts are empty elements in the
# contents table of the Contract and Commercial Law Act 2017 Schedule 4,
# each pointing at an Article heading (head4) of the reproduced
# Convention. It is counted on its own line and is not in
# ``host_cross_references``.
REFERENCE_KIND_NOTES = {
    "intref": ("cross-reference", "checked against the citing instrument's host targets"),
    "extref": ("cross-reference", "checked when the target id is in a loaded instrument; otherwise unverified"),
    "leg-title": ("cross-reference", "Act citation: checked like an extref; the href should be an instrument's "
                                     "root id"),
    "term": ("defined-term link", "checked against the citing instrument's definitions (report only)"),
    "amending-provision": ("history link", "checked in history notes against the instrument the note names "
                                           "(identifier, cited root, or one amending-leg title, counted "
                                           "apart; report only); elsewhere, host text included, counted but "
                                           "not checked"),
    "pageref": ("navigation", "page link in a contents table; not a cross-reference"),
    # Arbortext link records read as link metadata only (AUDIT-5 item 2).
    "atidlm:link": ("link metadata", "Arbortext link metadata (link_kind, target id); not a cross-reference, "
                                     "not checked"),
    "resourcepair": ("link metadata", "Arbortext link metadata outside a link; not a cross-reference, not checked"),
    # A quoted title with a link (queue 07 item 0; one in the corpus, SR
    # 2016/225). Inside quote.in, so never host text.
    "quote.in": ("quoted citation", "a quoted title that links to an instrument; inside quoted text, so not the "
                                    "host's own reference; not checked"),
}
CROSS_REFERENCE_KINDS = ("intref", "extref", "leg-title")


# Counts are given two ways (AUDIT-4 item 7): over all host sites, and over
# live sites only, leaving out a reference whose citing site is inside a
# repealed or expired provision or schedule. A not-yet-in-force site counts
# as live. Astra's pilot counts use the same split.
INACTIVE_SITES = frozenset({"repealed", "expired"})


def live_site(item: dict) -> bool:
    """True unless the reference (or a row about one) cites from repealed or
    expired text."""

    return item.get("site_status", "live") not in INACTIVE_SITES


def reference_counts(instruments: list[dict]) -> dict:
    """References read, by element kind: host and all, host from live sites
    only, non-operative (not host only because they sit in non-operative
    matter, ``parse_xml.NON_OPERATIVE_BLOCKS``), and what each kind is."""

    by_kind: dict[str, dict] = {}
    by_block: dict[str, int] = {}
    for instrument in instruments:
        for ref in instrument["refs"]:
            entry = by_kind.setdefault(ref["kind"], {"host": 0, "host_live_site": 0, "non_operative": 0, "all": 0})
            entry["all"] += 1
            if ref["host"]:
                entry["host"] += 1
                entry["host_live_site"] += live_site(ref)
            elif non_operative(ref):
                entry["non_operative"] += 1
                by_block[ref["block"]] = by_block.get(ref["block"], 0) + 1
    for kind, entry in by_kind.items():
        role, checked = REFERENCE_KIND_NOTES.get(kind, ("unknown", "not checked"))
        entry["role"] = role
        entry["checked"] = checked
    return {
        "by_kind": dict(sorted(by_kind.items())),
        "host_cross_references": sum(by_kind.get(kind, {}).get("host", 0) for kind in CROSS_REFERENCE_KINDS),
        "host_cross_references_live_site": sum(
            by_kind.get(kind, {}).get("host_live_site", 0) for kind in CROSS_REFERENCE_KINDS
        ),
        "non_operative_cross_references": sum(
            by_kind.get(kind, {}).get("non_operative", 0) for kind in CROSS_REFERENCE_KINDS
        ),
        "non_operative_by_block": {block: by_block.get(block, 0) for block in sorted(NON_OPERATIVE_BLOCKS)},
    }


def provision_counts(instruments: list[dict]) -> dict:
    """Provisions read (every ``prov``, and every ``subprov`` and
    ``label-para`` with a label), by kind: host, non-operative, other
    non-host, and all. The duplicate-label check reads the host ones."""

    by_kind: dict[str, dict] = {}
    by_block: dict[str, int] = {}
    for instrument in instruments:
        for prov in instrument["provisions"] + instrument.get("non_host_provisions", []):
            entry = by_kind.setdefault(prov["kind"], {"host": 0, "non_operative": 0, "other_non_host": 0, "all": 0})
            entry["all"] += 1
            if prov["host"]:
                entry["host"] += 1
            elif non_operative(prov):
                entry["non_operative"] += 1
                by_block[prov["block"]] = by_block.get(prov["block"], 0) + 1
            else:
                entry["other_non_host"] += 1
    totals = {key: sum(entry[key] for entry in by_kind.values())
              for key in ("host", "non_operative", "other_non_host", "all")}
    return {
        "by_kind": dict(sorted(by_kind.items())),
        **totals,
        "non_operative_by_block": {block: by_block.get(block, 0) for block in sorted(NON_OPERATIVE_BLOCKS)},
    }


# Non-operative matter (queue 06 addendum A6 item 4; parent decision of
# 2026-12-15): not host text, and counted apart everywhere.
NON_OPERATIVE_NOTE = (
    "Non-operative matter: a convention's end matter (conv.end), a signature block, a provision marked "
    "skeleton=\"yes\", and words an amendment struck out. It is not host text, so the lists above leave it "
    "out. These are its own counts, and the counts the same checks give when they read it alone, as if it "
    "were host text. A host reference may still land on a target inside it (the Takeovers Code in SR "
    "2000/210 cites its own schedules, which sit in its conv.end)."
)


def non_operative_view(instrument: dict) -> dict | None:
    """The instrument with only its non-operative provisions and references,
    marked host, in place of its host ones. Its targets, definitions and the
    rest are its own, so a reference resolves exactly as it would from host
    text. ``None`` if the instrument has no non-operative matter."""

    provisions = [{**prov, "host": True} for prov in instrument.get("non_host_provisions", []) if non_operative(prov)]
    refs = [{**ref, "host": True} for ref in instrument["refs"] if non_operative(ref)]
    if not provisions and not refs:
        return None
    return {**instrument, "provisions": provisions, "non_host_provisions": [], "refs": refs}


def non_operative_counts(instruments: list[dict], index, corpus=None) -> dict:
    """The non-operative class, counted apart: its provisions and
    references, and the rows each check gives when it reads non-operative
    matter alone (``non_operative_view``), with the same corpus index. These
    rows are counts only; they are not findings of the report."""

    views = [view for view in map(non_operative_view, in_id_order(instruments))
             if view is not None]
    found = defect_lists(views, corpus, index=index, with_non_operative=False) if views else None
    read = reference_counts(instruments)
    references = {kind: entry["non_operative"] for kind, entry in read["by_kind"].items() if entry["non_operative"]}
    provisions = provision_counts(instruments)
    return {
        "note": NON_OPERATIVE_NOTE,
        "blocks": sorted(NON_OPERATIVE_BLOCKS),
        "instruments": len(views),
        "provisions": provisions["non_operative"],
        "provisions_by_kind": {kind: entry["non_operative"] for kind, entry in provisions["by_kind"].items()
                               if entry["non_operative"]},
        "provisions_by_block": provisions["non_operative_by_block"],
        "references": sum(references.values()),
        "references_by_kind": references,
        "references_by_block": read["non_operative_by_block"],
        "if_read_as_host": {
            "checks": {name: len(found[name]) if found else 0 for name in NON_OPERATIVE_CHECKS},
            "duplicate_labels_by_kind": found["summary"]["duplicate_labels_by_kind"] if found else {},
            "amendment_chain_findings_by_check": (found["summary"]["amendment_chain_findings_by_check"]
                                                  if found else {}),
            "history_notes_on_provisions": sum(len(prov["history"]) for view in views for prov in view["provisions"]),
        },
    }


# Lists of reference findings, and whether each is a defect finding or
# only a reference the corpus cannot check.
REFERENCE_FINDINGS = (
    "dangling_refs",
    "repealed_provision_refs",
    "expired_provision_refs",
    "repealed_instrument_refs",
    "type_mismatch_refs",
)
# What the checks are counted for over non-operative matter (non_operative_counts).
NON_OPERATIVE_CHECKS = REFERENCE_FINDINGS + (
    "external_unverified_refs", "defined_term_faults", "amendment_chain_findings", "duplicate_labels",
)


SITE_COUNTED_LISTS = REFERENCE_FINDINGS + ("external_unverified_refs", "defined_term_faults", "amendment_faults",
                                          "subdivision_refs")
# Lists counted by the status of the citing site and by reference kind. The
# subdivision rows (one per designation) are mechanical and report only:
# they are not in ``references_with_findings``.
ROW_LISTS = REFERENCE_FINDINGS + ("external_unverified_refs", "subdivision_refs")


def _live_site_counts(lists: dict) -> dict:
    """The summary's reference counts, over rows that cite from live sites
    only (``live_site``): per list, each reference once, by reference
    kind, unverified by reason, and unresolved."""

    keep = {name: [row for row in lists.get(name, []) if live_site(row)] for name in SITE_COUNTED_LISTS}
    counts: dict = {name: len(rows) for name, rows in keep.items()}
    counts["references_with_findings"] = len(
        {(row["instrument_id"], row["ref_index"]) for name in REFERENCE_FINDINGS for row in keep[name]}
    )
    by_scope: dict[str, dict[str, int]] = {}
    for name in ROW_LISTS:
        scopes: dict[str, int] = {}
        for row in keep[name]:
            scopes[row["scope"]] = scopes.get(row["scope"], 0) + 1
        by_scope[name] = dict(sorted(scopes.items()))
    counts["by_reference_kind"] = by_scope
    reasons = {reason: 0 for reason in UNVERIFIED_REASONS}
    for row in keep["external_unverified_refs"]:
        reasons[row["reason"]] = reasons.get(row["reason"], 0) + 1
    counts["external_unverified_by_reason"] = reasons
    counts["unresolved_external"] = sum(1 for row in keep["external_unverified_refs"] if row.get("unresolved"))
    term_reasons: dict[str, int] = {}
    for row in keep["defined_term_faults"]:
        term_reasons[row["reason"]] = term_reasons.get(row["reason"], 0) + 1
    counts["defined_term_faults_by_reason"] = dict(sorted(term_reasons.items()))
    return counts


def summary(lists: dict) -> dict:
    """Counts per list, and references counted once across the finding lists.

    A reference can be on two lists (an extref into its own instrument
    whose target is repealed). ``references_with_findings`` counts it once.
    ``live_sites`` gives the same counts over live citing sites only.
    """

    counts = {name: len(lists.get(name, [])) for name in ROW_LISTS}
    seen = set()
    by_site: dict[str, dict[str, int]] = {}
    for name in ROW_LISTS:
        statuses: dict[str, int] = {}
        for row in lists.get(name, []):
            if name in REFERENCE_FINDINGS:
                seen.add((row["instrument_id"], row["ref_index"]))
            status = row.get("site_status", "live")
            statuses[status] = statuses.get(status, 0) + 1
        by_site[name] = dict(sorted(statuses.items()))
    counts["references_with_findings"] = len(seen)
    # Rows per list by the status of the citing site (AUDIT-A2 addendum 2),
    # the unverified list included (AUDIT-4 item 4, M33): unverified rows
    # are not findings, but the split says how many cite from live text.
    counts["by_site_status"] = by_site
    # Rows per list by the kind of reference: internal (intref), external
    # (extref) or act-citation (leg-title), so a count can be read against
    # the host reference counts of its own kind (AUDIT-3 item 1).
    by_scope: dict[str, dict[str, int]] = {}
    for name in ROW_LISTS:
        scopes: dict[str, int] = {}
        for row in lists.get(name, []):
            scopes[row["scope"]] = scopes.get(row["scope"], 0) + 1
        by_scope[name] = dict(sorted(scopes.items()))
    counts["by_reference_kind"] = by_scope
    # Designations below section level (brief 2 item 3): mechanical, report
    # only, one row per designation; by outcome.
    if "subdivision_counts" in lists:
        counts["subdivision_refs_by_outcome"] = lists["subdivision_counts"]["findings_by_outcome"]
        counts["subdivision_references_with_findings"] = lists["subdivision_counts"]["references_with_findings"]
    # Defined-term links and history links (AUDIT-3 item 5): report only.
    counts["defined_term_faults"] = len(lists.get("defined_term_faults", []))
    term_reasons: dict[str, int] = {}
    for row in lists.get("defined_term_faults", []):
        term_reasons[row["reason"]] = term_reasons.get(row["reason"], 0) + 1
    counts["defined_term_faults_by_reason"] = dict(sorted(term_reasons.items()))
    counts["amendment_faults"] = len(lists.get("amendment_faults", []))
    # History-note chain findings (AUDIT-5 item 6): report only.
    chain_rows = lists.get("amendment_chain_findings", [])
    counts["amendment_chain_findings"] = len(chain_rows)
    chain_checks_found: dict[str, int] = {}
    for row in chain_rows:
        chain_checks_found[row["check"]] = chain_checks_found.get(row["check"], 0) + 1
    counts["amendment_chain_findings_by_check"] = dict(sorted(chain_checks_found.items()))
    # Unverified references by reason, and the nowhere rows no structure
    # names an instrument for (AUDIT-3 item 2).
    reasons = {reason: 0 for reason in UNVERIFIED_REASONS}
    for row in lists["external_unverified_refs"]:
        reasons[row["reason"]] = reasons.get(row["reason"], 0) + 1
    counts["external_unverified_by_reason"] = reasons
    counts["unresolved_external"] = sum(1 for row in lists["external_unverified_refs"] if row.get("unresolved"))
    # The same counts over live sites only (AUDIT-4 item 7).
    counts["live_sites"] = _live_site_counts(lists)
    counts["host_id_clashes"] = sum(1 for row in lists.get("shared_ids", []) if row["decision"].startswith("clash"))
    counts["duplicate_labels"] = len(lists["duplicate_labels"])
    kinds = {kind: 0 for kind in DUPLICATE_KINDS}
    for row in lists["duplicate_labels"]:
        kinds[row.get("kind", "live")] = kinds.get(row.get("kind", "live"), 0) + 1
    counts["duplicate_labels_by_kind"] = kinds
    counts["duplicate_ids"] = len(lists["duplicate_ids"])
    return counts


def duplicate_ids(instruments: list[dict]) -> list[dict]:
    """The same PCO id on two elements of one instrument (any element)."""

    found = []
    for instrument in in_id_order(instruments):
        groups: dict[str, list[str]] = {}
        order: list[str] = []
        elements = [
            (target["id"], target["ctx"] + ":" + "/".join(target["path"])) for target in targets_of(instrument)
        ] + [(item["id"], item["kind"]) for item in instrument.get("non_targets", [])]
        for ident, where in elements:
            if ident not in groups:
                order.append(ident)
                groups[ident] = []
            groups[ident].append(where)
        for ident in order:
            sites = groups[ident]
            if not ident or len(sites) < 2:
                continue
            found.append(
                {
                    "instrument_id": instrument["id"],
                    "id": ident,
                    "sites": sites,
                }
            )
    return found


def _row(ident, title, site, scope, target, document, ref: dict | None = None) -> dict:
    row = {
        "instrument_id": ident,
        "instrument_title": title,
        "site": site,
        "scope": scope,
        "target_id": target,
        "document": document,
    }
    if ref is not None:
        # The link text, for checking by hand, and the reference's place
        # in its instrument.
        row["ref_index"] = ref["ref_index"]
        row["text"] = ref.get("text", "")
        if "basis" in ref:
            row["basis"] = ref["basis"]
        # The status of the citing site: a reference from inside a repealed
        # or expired provision or schedule is a true statement about the
        # markup but an artefact of the repeal, not a drafting slip
        # (AUDIT-A2 addendum 2). Non-host references are never on a list.
        row["site_status"] = ref.get("site_status", "live")
    return row


def named_instrument(ref: dict, citing_id: str, titles: dict[str, str]) -> tuple[str | None, str]:
    """The loaded instrument the citation's words name, and how it was found.

    Diagnostic only: this reads published wording heuristically and is
    never used to resolve a reference. Returns ``(instrument id or None,
    basis)``. ``basis`` is ``this-act`` ("of this Act"), ``title`` (the
    exact title of a loaded instrument), ``anaphor`` ("of that Act": not
    followed back), ``named-not-loaded`` (looks like an Act name, matches
    no loaded title), ``not-an-act`` (another "of" phrase) or ``none``.
    """

    cited = ref.get("cited_act")
    if not cited:
        return None, "none"
    if cited["kind"] == "anaphor":
        if fold(cited["name"]) in THIS_INSTRUMENT:
            return citing_id, "this-act"
        return None, "anaphor"
    ident = match_title(cited["rest"], titles)
    if ident is not None:
        return ident, "title"
    return None, "named-not-loaded" if cited["kind"] == "name" else "not-an-act"


def attribution_diagnostics(instruments: list[dict]) -> list[dict]:
    """Host links whose words seem to name a different Act from the target's.

    AUDIT-2 item 3a: a hand check of 10 such sites found 10 artefacts (a
    later "of the X Act" belongs to another item of the same list). This
    list is an internal diagnostic. It is not part of the defect report,
    no headline counts it, and nothing here feeds the dangling lists or
    the Lean claims.
    """

    index = CorpusIndex.build(instruments)
    titles = title_index(instruments)
    rows = []
    for instrument in in_id_order(instruments):
        ident = instrument["id"]
        own = {target["id"] for target in host_targets(instrument)}
        for ref_index, ref in enumerate(instrument["refs"]):
            if not ref["host"] or ref["kind"] not in {"intref", "extref"}:
                continue
            named, basis = named_instrument(ref, ident, titles)
            if basis not in {"title", "this-act", "named-not-loaded"}:
                continue
            href = ref["href"] or ""
            holder = index.owner.get(href) or (index.others.get(href) or {}).get("instrument")
            if ref["kind"] == "intref" and href in own:
                holder = ident
            # The words name an Act that is not loaded, or a loaded one other
            # than the instrument that holds the target.
            if holder and holder != named:
                rows.append(
                    {
                        "instrument_id": ident,
                        "site": ref["site"],
                        "kind": ref["kind"],
                        "target_id": href,
                        "holder": holder,
                        "words_name": named,
                        "basis": basis,
                        "text": ref.get("text", ""),
                        "cited": (ref.get("cited_act") or {}).get("name"),
                        "ref_index": ref_index,
                    }
                )
    return rows
