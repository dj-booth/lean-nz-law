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

from nzlaw.cite import fold, match_title

# Real PCO ids: "DLM" or "LMS" and a number without leading zeros.
PCO_ID = re.compile(r"^(?:DLM|LMS)[1-9][0-9]*$")
WEB_ADDRESS = re.compile(r"^https?://", re.IGNORECASE)

# Reasons for references the loaded corpus cannot check (AUDIT-1 A3).
NOT_IN_CORPUS = "target id not in loaded corpus"
INSTRUMENT_NOT_LOADED = "target instrument not in loaded corpus"
WEB_LINK = "web address, not a legislation id"
ABSENT = "absent"
ABSENT_FROM_NAMED = "absent-from-named-instrument"
IN_ANOTHER_INSTRUMENT = "intref target is in another loaded instrument"
EXTREF_OWN_INSTRUMENT = "extref target is in its own instrument"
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
    for item in sorted(instruments, key=lambda item: item["id"]):
        if item.get("title"):
            titles.setdefault(fold(item["title"]), item["id"])
    return titles


class CorpusIndex:
    """Per-instrument views of the loaded corpus, built once.

    ``status`` maps each instrument id to its status, ``hosts`` to its host
    targets (the Lean ``provs`` rows, in document order) and ``positions``
    to the first position of each id in those rows. ``owner`` maps each
    host-target id to the instrument that holds it. ``others`` maps every
    other id of a loaded instrument (non-host targets and non-target
    elements) to what it is, for ids no host target carries. ``clashes``
    lists ids that two loaded instruments both carry; such an id resolves
    to the first instrument in id order.
    """

    def __init__(self, instruments: list[dict]):
        ordered = sorted(instruments, key=lambda item: item["id"])
        self.status: dict[str, str] = {}
        self.hosts: dict[str, list[dict]] = {}
        self.positions: dict[str, dict[str, int]] = {}
        self.owner: dict[str, str] = {}
        others: dict[str, dict] = {}
        holders: dict[str, list[str]] = {}
        for item in ordered:
            ident = item["id"]
            if ident in self.status:
                continue
            rows = host_targets(item)
            self.status[ident] = item["status"]
            self.hosts[ident] = rows
            self.positions[ident] = first_positions(rows, "id")
            for row in rows:
                if row["id"]:
                    self.owner.setdefault(row["id"], ident)
            mine = {target["id"] for target in targets_of(item) if target["id"]}
            mine.update(entry["id"] for entry in item.get("non_targets", []) if entry["id"])
            for value in mine:
                holders.setdefault(value, []).append(ident)
            for value, entry in other_ids(item).items():
                others.setdefault(value, entry)
        self.others = {value: entry for value, entry in others.items() if value not in self.owner}
        self.clashes = {value: found for value, found in holders.items() if len(found) > 1}

    @classmethod
    def build(cls, instruments: list[dict]) -> "CorpusIndex":
        return cls(instruments)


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
    internal = []
    external = []
    for ref_index, ref in enumerate(instrument["refs"]):
        if not ref["host"]:
            continue
        if ref["kind"] == "intref":
            href = ref["href"] or ""
            position, status = _find_prov(hosts, href, own)
            miss = None
            if status == "absent" and href:
                # Not a host target here. Say what the id is, if anything
                # loaded carries it; the claim stays ``absent``.
                miss = own_other.get(href)
                if miss is None and href in index.owner:
                    miss = {"instrument": index.owner[href], "kind": None, "block": "operative", "target": True,
                            "host": True}
                if miss is None:
                    miss = index.others.get(href)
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
        if ref["kind"] != "extref":
            continue
        external.append(
            {"ref_index": ref_index, "site_status": ref.get("site_status", "live"), **_resolve_ext(ref, index)}
        )
    return {"int_refs": internal, "ext_refs": external}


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


def _resolve_ext(ref: dict, index: CorpusIndex) -> dict:
    """Resolve an extref by its id.

    The instrument checked is, in order: the loaded instrument whose host
    targets include the id (``basis`` ``id``); the loaded instrument that
    carries the id on some other element (``basis`` ``id``, and the target
    is then absent from its host targets); the ``document`` attribute
    (synthetic fixtures only; real PCO extrefs have none). With none of
    these, or when the named instrument is not loaded, the target cannot be
    checked: ``instr_status`` is ``absent``, the reference is unverified,
    and it is not a Lean claim. A web address is never looked up as an id.

    ``position`` indexes the attributed instrument's host targets, the rows
    its Lean ``provs`` hold.
    """

    document = ref.get("document") or ""
    href = ref["href"] or ""
    shape = href_shape(href)
    holder = index.owner.get(href) if href else None
    other = index.others.get(href) if href and holder is None else None
    if shape == "web-address":
        attributed, basis = "", "web-address"
    elif holder:
        attributed, basis = holder, "id"
    elif other:
        attributed, basis = other["instrument"], "id"
    elif document:
        attributed, basis = document, "document-attribute"
    else:
        attributed, basis = "", "none"
    instr_status = "absent"
    prov_status = "absent"
    position = 0
    if attributed and attributed in index.status:
        instr_status = INSTR_STATUS[index.status[attributed]]
        position, prov_status = _find_prov(index.hosts[attributed], href, index.positions[attributed])
    return {
        "site": ref["site"],
        "instr_target": attributed,
        "position": position,
        "instr_status": instr_status,
        "prov_status": prov_status,
        "href": href,
        "document": document or None,
        "basis": basis,
        "miss": other if prov_status == "absent" else None,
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


def duplicate_labels(instruments: list[dict]) -> list[dict]:
    """Same label twice in one numbering scope of one instrument.

    Subsection labels restart under every section, so the key is the whole
    chain, not the leaf label. Paragraph labels also restart inside every
    definition (``def-para``), so the chain is the provision's ``scope``:
    its label path plus one step per enclosing definition. Non-host
    provisions are not the host's labels.
    """

    found = []
    for instrument in sorted(instruments, key=lambda item: item["id"]):
        groups: dict[tuple, list[dict]] = {}
        order: list[tuple] = []
        for prov in instrument["provisions"]:
            key = (prov["ctx"], tuple(prov.get("scope") or prov["path"]))
            if key not in groups:
                order.append(key)
                groups[key] = []
            groups[key].append(prov)
        for key in order:
            provs = groups[key]
            if len(provs) < 2:
                continue
            ctx, scope = key
            found.append(
                {
                    "instrument_id": instrument["id"],
                    "instrument_title": instrument["title"],
                    "ctx": ctx,
                    "path": "/".join(provs[0]["path"]),
                    "scope": "/".join(scope),
                    "ids": [prov["id"] for prov in provs],
                }
            )
    return found


def defect_lists(instruments: list[dict]) -> dict:
    """Human-facing fault lists. One row per reference and list.

    ``dangling_refs``: a host reference that resolves to no host target.
    For an intref that is any id its own instrument's host targets lack,
    which is exactly the kernel's ``intDangling``; the ``reason`` says
    what the id is: ``absent`` (nothing loaded carries it), a structural
    target in quoted or amending text, a non-target element (a history
    note, another reference, a defined term), or a host target of another
    loaded instrument (an element type mismatch, AUDIT-1 A8; the row also
    names the ``holder``). One rule, whatever is loaded: an intref is
    checked against its own instrument (AUDIT-2 item 3c). For an extref it
    is an id that the loaded instrument it belongs to carries only on a
    non-target or non-host element, or that is missing from the instrument
    a ``document`` attribute names; and a missing or malformed id.

    ``external_unverified_refs``: an extref the loaded corpus cannot check
    (its id is not in the corpus, the named instrument is not loaded, or it
    is a web address). These are not dangling.

    ``type_mismatch_refs``: an extref whose target is a host target of its
    own instrument. It resolves; the element type is the finding.

    Each row carries ``ref_index``, the reference's place in its
    instrument, so ``summary`` counts each reference once.
    """

    index = CorpusIndex.build(instruments)
    dangling = []
    unverified = []
    repealed_provs = []
    expired_provs = []
    repealed_instrs = []
    mismatches = []
    for instrument in sorted(instruments, key=lambda item: item["id"]):
        resolved = resolve_instrument(instrument, index)
        title = instrument["title"]
        ident = instrument["id"]
        pco = instrument.get("classification") == "pco"
        for ref in resolved["int_refs"]:
            base = _row(ident, title, ref["site"], "internal", ref["target"], None, ref)
            if ref["status"] == "absent":
                miss = ref["miss"]
                if ref["shape"] == "empty":
                    reason = "empty-href"
                elif pco and ref["shape"] != "pco-id":
                    reason = "malformed-href"
                elif miss is not None and miss["target"] and miss.get("host"):
                    reason = IN_ANOTHER_INSTRUMENT
                else:
                    reason = miss_reason(miss)
                row = {**base, "reason": reason}
                if miss is not None and miss["instrument"] != ident:
                    row["holder"] = miss["instrument"]
                dangling.append(row)
                continue
            if ref["status"] == "repealed":
                repealed_provs.append({**base, "reason": "repealed-provision"})
            elif ref["status"] == "expired":
                expired_provs.append({**base, "reason": "expired-provision"})
        for ref in resolved["ext_refs"]:
            base = _row(ident, title, ref["site"], "external", ref["href"], ref["document"], ref)
            if ref["shape"] == "empty":
                dangling.append({**base, "reason": "empty-href"})
                continue
            if ref["basis"] == "web-address":
                unverified.append({**base, "reason": WEB_LINK})
                continue
            if ref["basis"] == "none":
                if pco and ref["shape"] != "pco-id":
                    dangling.append({**base, "reason": "malformed-href"})
                else:
                    unverified.append({**base, "reason": NOT_IN_CORPUS})
                continue
            if ref["instr_status"] == "absent":
                unverified.append({**base, "reason": INSTRUMENT_NOT_LOADED})
                continue
            if ref["prov_status"] == "absent":
                reason = miss_reason(ref["miss"]) if ref["miss"] else ABSENT_FROM_NAMED
                dangling.append({**base, "reason": reason, "holder": ref["instr_target"]})
                continue
            if ref["basis"] == "id" and ref["instr_target"] == ident:
                mismatches.append({**base, "reason": EXTREF_OWN_INSTRUMENT})
            if ref["prov_status"] == "repealed":
                repealed_provs.append({**base, "reason": "repealed-provision"})
            if ref["prov_status"] == "expired":
                expired_provs.append({**base, "reason": "expired-provision"})
            if ref["instr_status"] == "repealed":
                repealed_instrs.append({**base, "reason": "repealed-instrument"})
    lists = {
        "dangling_refs": dangling,
        "external_unverified_refs": unverified,
        "repealed_provision_refs": repealed_provs,
        "expired_provision_refs": expired_provs,
        "repealed_instrument_refs": repealed_instrs,
        "type_mismatch_refs": mismatches,
        "duplicate_labels": duplicate_labels(instruments),
        "duplicate_ids": duplicate_ids(instruments),
        "shared_ids": [
            {"id": ident, "instruments": holders} for ident, holders in sorted(index.clashes.items())
        ],
    }
    lists["summary"] = summary(lists)
    lists["reference_counts"] = reference_counts(instruments)
    return lists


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
    "leg-title": ("cross-reference", "Act citation; not checked yet (AUDIT-3 item 5)"),
    "term": ("defined-term link", "not checked yet (AUDIT-3 item 5)"),
    "amending-provision": ("history link", "sits in history notes, never host text"),
    "pageref": ("navigation", "page link in a contents table; not a cross-reference"),
}
CROSS_REFERENCE_KINDS = ("intref", "extref", "leg-title")


def reference_counts(instruments: list[dict]) -> dict:
    """References read, by element kind: host and all, and what each kind is."""

    by_kind: dict[str, dict] = {}
    for instrument in instruments:
        for ref in instrument["refs"]:
            entry = by_kind.setdefault(ref["kind"], {"host": 0, "all": 0})
            entry["all"] += 1
            if ref["host"]:
                entry["host"] += 1
    for kind, entry in by_kind.items():
        role, checked = REFERENCE_KIND_NOTES.get(kind, ("unknown", "not checked"))
        entry["role"] = role
        entry["checked"] = checked
    return {
        "by_kind": dict(sorted(by_kind.items())),
        "host_cross_references": sum(by_kind.get(kind, {}).get("host", 0) for kind in CROSS_REFERENCE_KINDS),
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


def summary(lists: dict) -> dict:
    """Counts per list, and references counted once across the finding lists.

    A reference can be on two lists (an extref into its own instrument
    whose target is repealed). ``references_with_findings`` counts it once.
    """

    counts = {name: len(lists[name]) for name in REFERENCE_FINDINGS + ("external_unverified_refs",)}
    seen = set()
    by_site: dict[str, dict[str, int]] = {}
    for name in REFERENCE_FINDINGS:
        statuses: dict[str, int] = {}
        for row in lists[name]:
            seen.add((row["instrument_id"], row["ref_index"]))
            status = row.get("site_status", "live")
            statuses[status] = statuses.get(status, 0) + 1
        by_site[name] = dict(sorted(statuses.items()))
    counts["references_with_findings"] = len(seen)
    # Rows per list by the status of the citing site (AUDIT-A2 addendum 2).
    counts["by_site_status"] = by_site
    counts["duplicate_labels"] = len(lists["duplicate_labels"])
    counts["duplicate_ids"] = len(lists["duplicate_ids"])
    return counts


def duplicate_ids(instruments: list[dict]) -> list[dict]:
    """The same PCO id on two elements of one instrument (any element)."""

    found = []
    for instrument in sorted(instruments, key=lambda item: item["id"]):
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
    for instrument in sorted(instruments, key=lambda item: item["id"]):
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
