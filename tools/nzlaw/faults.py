"""Resolve references the same way ``NzLaw.Basic`` does.

Each reference is given the index of its target. The status is read back
from that index with one lookup and one id comparison. The index is a
hint: if the row there does not carry the target, the whole list is
searched, and only a target that no row carries is ``absent``. This
module is the Python twin of the Lean functions. The kernel checks the
emitted claims; these functions build the claims and the defect report.
"""

from __future__ import annotations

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


class CorpusIndex:
    """Dict views of the corpus rows, built once per corpus."""

    def __init__(self, instr_rows: list[dict], prov_rows: list[dict]):
        self.instr_rows = instr_rows
        self.prov_rows = prov_rows
        self.instr_pos = first_positions(instr_rows, "id")
        self.key_pos = first_positions(prov_rows, "key")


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
            position, status = _find_prov(targets, ref["href"], own)
            internal.append(
                {
                    "site": ref["site"],
                    "target": ref["href"],
                    "position": position,
                    "status": status,
                }
            )
            continue
        if ref["kind"] != "extref":
            continue
        external.append(_resolve_ext(ref, index))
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
    instr_rows, prov_rows = index.instr_rows, index.prov_rows
    document = ref.get("document") or ""
    href = ref["href"] or ""
    instr_pos = len(instr_rows)
    instr_status = "absent"
    if document and document in index.instr_pos:
        instr_pos = index.instr_pos[document]
        instr_status = INSTR_STATUS[instr_rows[instr_pos]["status"]]
    key = prov_key(document, href) if document else href
    prov_pos = len(prov_rows)
    prov_status = "absent"
    if instr_status != "absent" and href and key in index.key_pos:
        prov_pos = index.key_pos[key]
        prov_status = PROV_STATUS[prov_rows[prov_pos]["status"]]
    return {
        "site": ref["site"],
        "instr_target": document,
        "instr_pos": instr_pos,
        "prov_target": key,
        "prov_pos": prov_pos,
        "instr_status": instr_status,
        "prov_status": prov_status,
        "href": href,
        "document": document or None,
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

    An external reference whose target instrument is not in the corpus
    (or that names no target document) is not a dangling reference: the
    corpus cannot say whether its target exists. It is listed in
    ``external_unverified_refs``, not in ``dangling_refs``, and it is not
    also listed as a missing provision. The Lean lists keep both raw
    kernel checks (``extDanglingInstr`` and ``extDanglingProv``).
    """

    instr_rows, prov_rows = corpus_indexes(instruments)
    index = CorpusIndex(instr_rows, prov_rows)
    dangling = []
    unverified = []
    repealed_provs = []
    expired_provs = []
    repealed_instrs = []
    for instrument in sorted(instruments, key=lambda item: item["id"]):
        resolved = resolve_instrument(instrument, instr_rows, prov_rows, index)
        title = instrument["title"]
        ident = instrument["id"]
        for ref in resolved["int_refs"]:
            base = _row(ident, title, ref["site"], "internal", ref["target"], None)
            if ref["status"] == "absent":
                dangling.append({**base, "reason": "absent"})
            elif ref["status"] == "repealed":
                repealed_provs.append({**base, "reason": "repealed-provision"})
            elif ref["status"] == "expired":
                expired_provs.append({**base, "reason": "expired-provision"})
        for ref in resolved["ext_refs"]:
            base = _row(ident, title, ref["site"], "external", ref["href"], ref["document"])
            if ref["instr_status"] == "absent":
                reason = "instrument-not-in-corpus" if ref["document"] else "no-target-document"
                unverified.append({**base, "reason": reason})
            elif ref["prov_status"] == "absent":
                dangling.append({**base, "reason": "provision-absent"})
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
        "duplicate_labels": duplicate_labels(instruments),
        "duplicate_ids": duplicate_ids(instruments),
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


def _row(ident, title, site, scope, target, document) -> dict:
    return {
        "instrument_id": ident,
        "instrument_title": title,
        "site": site,
        "scope": scope,
        "target_id": target,
        "document": document,
    }
