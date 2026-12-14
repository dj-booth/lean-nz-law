"""Resolve references the same way ``NzLaw.Basic`` does.

Each reference is given the index of its target. The status is read back
from that index with one lookup and one id comparison. The index is a
hint: if the row there does not carry the target, the whole list is
searched, and only a target that no row carries is ``absent``. This
module is the Python twin of the Lean functions. The kernel checks the
emitted claims; these functions build the claims and the defect report.

An ``extref`` is resolved by its id alone: PCO ids are unique across the
statute book and real ``extref`` elements carry no other attribute
(AUDIT-1 A3). The words of the citation are read only to say which Act
the text names, so that an id missing from a loaded Act the text names
is reported, and a link whose text names a different Act is listed.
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
    """Every id-bearing element of the instrument, in document order.

    A reference can point at a Part, a schedule, a heading or a form as well
    as a section, so all of them are targets (review N09, AUDIT-1 A2).
    Documents written before ``targets`` existed fall back to provisions.
    """

    if "targets" in instrument:
        return instrument["targets"]
    return [prov for prov in instrument["provisions"] if prov["id"]]


def corpus_indexes(instruments: list[dict]) -> tuple[list[dict], list[dict]]:
    """Instrument rows, then target rows, both in id order.

    Target rows inside one instrument stay in document order. Every
    id-bearing element is a row, host or not: a reference into an
    amendment schedule group is a reference to something that exists.
    """

    ordered = sorted(instruments, key=lambda item: item["id"])
    instr_rows = [{"id": item["id"], "status": item["status"]} for item in ordered]
    prov_rows: list[dict] = []
    for item in ordered:
        for target in targets_of(item):
            prov_rows.append(
                {
                    "instr_id": item["id"],
                    "id": target["id"],
                    "key": prov_key(item["id"], target["id"]),
                    "status": target["status"],
                }
            )
    return instr_rows, prov_rows


def _lookup(rows: list[dict], position: int, target: str, field: str, status_of) -> str:
    """Twin of the Lean ``resolve*`` functions: the position is a hint.

    If the row at the hint does not carry the target, every row is
    searched, so a wrong position cannot make an existing target look
    absent. An empty target is always absent.
    """

    if not target:
        return "absent"
    if 0 <= position < len(rows) and rows[position][field] == target:
        return status_of[rows[position]["status"]]
    for row in rows:
        if row[field] == target:
            return status_of[row["status"]]
    return "absent"


def host_refs(instrument: dict) -> list[dict]:
    return [ref for ref in instrument["refs"] if ref["host"]]


def first_positions(rows: list[dict], field: str) -> dict[str, int]:
    """Position of the first row carrying each non-empty value of ``field``.

    The same answer as a linear scan, in one pass. An empty id is never
    indexed, so an empty target cannot match an element without an id.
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
    """Dict views of the corpus rows, built once per corpus.

    ``owner`` maps each target id to the instrument that holds it; an id
    held by two loaded instruments is listed in ``clashes`` and resolves to
    the first in id order. ``titles`` maps folded titles to instrument ids
    for reading citation text.
    """

    def __init__(self, instr_rows: list[dict], prov_rows: list[dict], titles: dict[str, str] | None = None):
        self.instr_rows = instr_rows
        self.prov_rows = prov_rows
        self.instr_pos = first_positions(instr_rows, "id")
        self.key_pos = first_positions(prov_rows, "key")
        self.titles = titles or {}
        self.owner: dict[str, str] = {}
        self.clashes: dict[str, list[str]] = {}
        for row in prov_rows:
            ident = row["id"]
            if not ident:
                continue
            first = self.owner.setdefault(ident, row["instr_id"])
            if first != row["instr_id"]:
                holders = self.clashes.setdefault(ident, [first])
                if row["instr_id"] not in holders:
                    holders.append(row["instr_id"])

    @classmethod
    def build(cls, instruments: list[dict]) -> "CorpusIndex":
        instr_rows, prov_rows = corpus_indexes(instruments)
        return cls(instr_rows, prov_rows, title_index(instruments))


def named_instrument(ref: dict, citing_id: str, index: CorpusIndex) -> tuple[str | None, str]:
    """The loaded instrument the citation's words name, and how it was found.

    Returns ``(instrument id or None, basis)``. ``basis`` is ``this-act``
    ("of this Act"), ``title`` (the exact title of a loaded instrument),
    ``anaphor`` ("of that Act": not followed back), ``named-not-loaded``
    (looks like an Act name, matches no loaded title), ``not-an-act``
    (another "of" phrase) or ``none``.
    """

    cited = ref.get("cited_act")
    if not cited:
        return None, "none"
    if cited["kind"] == "anaphor":
        if fold(cited["name"]) in THIS_INSTRUMENT:
            return citing_id, "this-act"
        return None, "anaphor"
    ident = match_title(cited["rest"], index.titles)
    if ident is not None:
        return ident, "title"
    return None, "named-not-loaded" if cited["kind"] == "name" else "not-an-act"


def resolve_instrument(
    instrument: dict,
    instr_rows: list[dict],
    prov_rows: list[dict],
    index: CorpusIndex | None = None,
) -> dict:
    """Return internal and external refs with positions and statuses filled in."""

    index = index or CorpusIndex(instr_rows, prov_rows)
    targets = targets_of(instrument)
    own = first_positions(targets, "id")
    internal = []
    external = []
    for ref in host_refs(instrument):
        if ref["kind"] == "intref":
            href = ref["href"] or ""
            position, status = _find_prov(targets, href, own)
            holder = index.owner.get(href) if href else None
            named, named_basis = named_instrument(ref, instrument["id"], index)
            internal.append(
                {
                    "site": ref["site"],
                    "target": href,
                    "position": position,
                    "status": status,
                    # The instrument that holds the id, when it is not this one.
                    "elsewhere": holder if holder and holder != instrument["id"] else None,
                    "named": named,
                    "named_basis": named_basis,
                    "cited": (ref.get("cited_act") or {}).get("name") or None,
                    "shape": href_shape(href),
                    "text": ref.get("text", ""),
                }
            )
            continue
        if ref["kind"] != "extref":
            continue
        external.append(_resolve_ext(ref, index, instrument["id"]))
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


def _resolve_ext(ref: dict, index: CorpusIndex, citing_id: str = "") -> dict:
    """Resolve an extref by its id; fall back to what the reference names.

    The instrument checked is, in order: the loaded instrument that holds
    the id (``basis`` ``id``); else the ``document`` attribute (synthetic
    fixtures only; real PCO extrefs have none); else the loaded instrument
    the citation's words name. With none of these the target cannot be
    checked: ``instr_target`` is empty and the reference is unverified. A
    web address is never looked up as an id.
    """

    instr_rows, prov_rows = index.instr_rows, index.prov_rows
    document = ref.get("document") or ""
    href = ref["href"] or ""
    shape = href_shape(href)
    holder = index.owner.get(href) if href else None
    named, named_basis = named_instrument(ref, citing_id, index)
    if shape == "web-address":
        attributed, basis = "", "web-address"
    elif holder:
        attributed, basis = holder, "id"
    elif document:
        attributed, basis = document, "document-attribute"
    elif named:
        attributed, basis = named, "citation-text"
    else:
        attributed, basis = "", "none"
    instr_pos = len(instr_rows)
    instr_status = "absent"
    if attributed and attributed in index.instr_pos:
        instr_pos = index.instr_pos[attributed]
        instr_status = INSTR_STATUS[instr_rows[instr_pos]["status"]]
    key = prov_key(attributed, href) if attributed else href
    prov_pos = len(prov_rows)
    prov_status = "absent"
    if instr_status != "absent" and href and key in index.key_pos:
        prov_pos = index.key_pos[key]
        prov_status = PROV_STATUS[prov_rows[prov_pos]["status"]]
    return {
        "site": ref["site"],
        "instr_target": attributed,
        "instr_pos": instr_pos,
        "prov_target": key,
        "prov_pos": prov_pos,
        "instr_status": instr_status,
        "prov_status": prov_status,
        "href": href,
        "document": document or None,
        "basis": basis,
        "shape": shape,
        "named": named,
        "named_basis": named_basis,
        "cited": (ref.get("cited_act") or {}).get("name") or None,
        "text": ref.get("text", ""),
    }


def _pairs(refs: list[dict], status_field: str, target_field: str, want: str) -> list[list[str]]:
    return [
        [ref["site"], ref[target_field]]
        for ref in refs
        if ref[status_field] == want
    ]


def lean_faults(resolved: dict) -> dict[str, list[list[str]]]:
    """The lists the generated theorems state, as ``[site, target]`` pairs."""

    return {
        "int_dangling": _pairs(resolved["int_refs"], "status", "target", "absent"),
        "int_repealed": _pairs(resolved["int_refs"], "status", "target", "repealed"),
        "int_expired": _pairs(resolved["int_refs"], "status", "target", "expired"),
        "ext_dangling_instr": _pairs(resolved["ext_refs"], "instr_status", "instr_target", "absent"),
        "ext_dangling_prov": _pairs(resolved["ext_refs"], "prov_status", "prov_target", "absent"),
        "ext_repealed_prov": _pairs(resolved["ext_refs"], "prov_status", "prov_target", "repealed"),
        "ext_expired_prov": _pairs(resolved["ext_refs"], "prov_status", "prov_target", "expired"),
        "ext_repealed_instr": _pairs(resolved["ext_refs"], "instr_status", "instr_target", "repealed"),
    }


def statuses_agree(resolved: dict, instrument: dict, instr_rows: list[dict], prov_rows: list[dict]) -> bool:
    """Recompute every claim from the indexes. Mirrors the Lean agree checks."""

    provs = targets_of(instrument)
    for ref in resolved["int_refs"]:
        found = _lookup(provs, ref["position"], ref["target"], "id", PROV_STATUS)
        if found != ref["status"]:
            return False
    for ref in resolved["ext_refs"]:
        found_i = _lookup(instr_rows, ref["instr_pos"], ref["instr_target"], "id", INSTR_STATUS)
        found_p = _lookup(prov_rows, ref["prov_pos"], ref["prov_target"], "key", PROV_STATUS)
        if found_i != ref["instr_status"] or found_p != ref["prov_status"]:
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
    """Human-facing fault lists. One row per reference.

    ``dangling_refs``: an intref whose id no element of its own instrument
    carries and no other loaded instrument holds; an extref whose id is
    missing from the loaded instrument it is attributed to (by its
    ``document`` attribute or by the words of the citation); a missing or
    malformed id.

    ``external_unverified_refs``: an extref whose target the loaded corpus
    cannot check (its id is not in the corpus and nothing names a loaded
    instrument, the named instrument is not loaded, or it is a web
    address). These are not dangling and not also listed as missing.

    ``type_mismatch_refs`` (AUDIT-1 A8): an extref whose target is in its
    own instrument, an intref whose target is in another loaded
    instrument, and an intref missing from its own instrument whose words
    name another Act. These are listed, not re-attributed: an intref
    missing from its own instrument stays in ``dangling_refs`` too.

    ``attribution_mismatch_refs``: the link resolves, but the instrument
    that holds the target is not the one the words (or the ``document``
    attribute) name. Informational; the words are read heuristically.

    The Lean lists keep the raw kernel checks (``intDangling``,
    ``extDanglingInstr``, ``extDanglingProv`` and the status lists);
    docs/PILOT-claude.md maps each human list onto them.
    """

    index = CorpusIndex.build(instruments)
    instr_rows, prov_rows = index.instr_rows, index.prov_rows
    dangling = []
    unverified = []
    repealed_provs = []
    expired_provs = []
    repealed_instrs = []
    mismatches = []
    attribution = []
    for instrument in sorted(instruments, key=lambda item: item["id"]):
        resolved = resolve_instrument(instrument, instr_rows, prov_rows, index)
        title = instrument["title"]
        ident = instrument["id"]
        pco = instrument.get("classification") == "pco"
        for ref in resolved["int_refs"]:
            base = _row(ident, title, ref["site"], "internal", ref["target"], None, ref)
            names_other = ref["named_basis"] in {"named-not-loaded", "anaphor"} or (
                ref["named_basis"] == "title" and ref["named"] != ident
            )
            if ref["status"] == "absent":
                if ref["elsewhere"]:
                    mismatches.append(
                        {**base, "reason": "intref target is in another loaded instrument", "holder": ref["elsewhere"]}
                    )
                    continue
                malformed = pco and ref["shape"] != "pco-id"
                dangling.append({**base, "reason": "malformed-href" if malformed else "absent"})
                if names_other:
                    mismatches.append({**base, "reason": "intref missing from its own instrument; its words name another Act"})
                continue
            if ref["named_basis"] in {"title", "named-not-loaded"} and names_other:
                attribution.append(
                    {**base, "reason": "intref target is in its own instrument; its words name another Act", "named": ref["named"]}
                )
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
                dangling.append({**base, "reason": "absent-from-named-instrument"})
            if ref["basis"] == "id":
                holder = ref["instr_target"]
                if holder == ident:
                    mismatches.append({**base, "reason": "extref target is in its own instrument"})
                if ref["document"] and ref["document"] != holder:
                    attribution.append({**base, "reason": "document attribute names another instrument", "named": ref["document"]})
                if ref["named"] and ref["named"] != holder:
                    attribution.append({**base, "reason": "words name another instrument", "named": ref["named"]})
            if ref["prov_status"] == "repealed":
                repealed_provs.append({**base, "reason": "repealed-provision"})
            if ref["prov_status"] == "expired":
                expired_provs.append({**base, "reason": "expired-provision"})
            if ref["instr_status"] == "repealed":
                repealed_instrs.append({**base, "reason": "repealed-instrument"})
    return {
        "dangling_refs": dangling,
        "external_unverified_refs": unverified,
        "repealed_provision_refs": repealed_provs,
        "expired_provision_refs": expired_provs,
        "repealed_instrument_refs": repealed_instrs,
        "type_mismatch_refs": mismatches,
        "attribution_mismatch_refs": attribution,
        "duplicate_labels": duplicate_labels(instruments),
        "duplicate_ids": duplicate_ids(instruments),
        "shared_ids": [
            {"id": ident, "instruments": holders} for ident, holders in sorted(index.clashes.items())
        ],
    }


def duplicate_ids(instruments: list[dict]) -> list[dict]:
    """The same PCO id on two elements of one instrument."""

    found = []
    for instrument in sorted(instruments, key=lambda item: item["id"]):
        groups: dict[str, list[str]] = {}
        order: list[str] = []
        for prov in targets_of(instrument):
            ident = prov["id"]
            if ident not in groups:
                order.append(ident)
                groups[ident] = []
            groups[ident].append(prov["ctx"] + ":" + "/".join(prov["path"]))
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
        # The link text and the Act its words name, for checking by hand.
        row["text"] = ref.get("text", "")
        row["cited"] = ref.get("cited")
        if "basis" in ref:
            row["basis"] = ref["basis"]
    return row
