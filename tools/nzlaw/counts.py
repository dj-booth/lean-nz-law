"""Per-instrument denominators: ``counts.json`` (review N32, brief 2 item 9).

A finding count means little without a count of what was checked: zero
dangling references from an instrument where nothing was read looks the
same as zero from a clean one. ``InstrumentCounts`` counts, in the report's
one pass (``faults.defect_lists``), for each loaded instrument:

* ``by_element``: its reference elements by kind, ``total``, ``host`` and
  ``nonhost``. A reference is host text unless a non-host block encloses
  it (``parse_xml.apply_block``);
* ``host_by_site_kind``: its host references by the kind of site that
  holds them (``SITE_KINDS``): a labelled provision, a table cell, a
  schedule's empowering provision, a heading, and the rest;
* ``host_by_site_status``: its host references by the status of the
  citing site (a reference from inside a repealed provision cites from
  repealed text);
* ``nonhost_by_block``: its non-host references by the block that makes
  them non-host (``block_reasons`` gives the elements and attributes that
  open each block);
* ``results``: what each checked reference came to, one result per
  reference (``RESULTS``; the history links by the amendment check's
  outcomes);
* ``provisions``: its provisions read, the host ones by status;
* ``findings``: its rows on each list of the report, and its references
  on any reference-finding list, each counted once.

``totals`` sums them over the instruments. ``denominators`` gives, for each
headline count of the report's summary, the count it is out of, over all
host sites and over live sites only. Mechanical: counts of the normalized
JSON and of the rows the checks write, not Lean claims. Structural checks of
published text, not legal advice.
"""

from __future__ import annotations

import json
import re

from nzlaw.parse_xml import (
    HEAD_LEVELS,
    IN_AMEND_VALUES,
    NON_HOST_TAGS,
    NON_OPERATIVE_BLOCKS,
    OUTER_PARTS,
    QUOTE_VALUES,
    SITE_CONTAINERS,
    SKELETON_VALUES,
    SKELETONISED,
    non_operative,
)

EVIDENCE = "mechanical"
# The reference elements every instrument's entry gives, zero or not.
ELEMENTS = ("intref", "extref", "leg-title", "term", "amending-provision")
CROSS_REFERENCES = ("intref", "extref", "leg-title")
EXTERNAL = ("extref", "leg-title")
INACTIVE_SITES = frozenset({"repealed", "expired"})

# The kind of site that holds a host reference. A reference inside a
# labelled provision has the provision's site; one outside every labelled
# provision has the innermost container's (review N02, AUDIT-1 A6;
# ``parse_xml.SITE_CONTAINERS``, ``container_site``).
LABELLED = "labelled"
UNCLASSIFIED = "unclassified"
SITE_KINDS = {
    LABELLED: "inside a labelled provision: a section, subsection, paragraph or clause",
    "table": "a table cell (entry) outside every labelled provision",
    "schedule-citation": "a schedule's empowering provision, the words naming the section it is made under",
    "heading": "a Part, subpart, cross-heading or head1 to head6 element (its heading, or text directly under it) "
               "outside every labelled provision",
    "schedule-text": "schedule.misc text outside every labelled provision",
    "form": "a form outside every labelled provision",
    "title": "the long title, the preamble or a regulation's enacting words",
    "front": "the front matter",
    "cover": "the cover",
    "end": "the end matter",
    "context": "body or schedule text in no container",
    UNCLASSIFIED: "a site whose name this table does not read (none is expected)",
}
CONTAINER_KINDS = {
    "entry": "table",
    "empowering-prov": "schedule-citation",
    "part": "heading",
    "subpart": "heading",
    "crosshead": "heading",
    **{head: "heading" for head in HEAD_LEVELS},
    "schedule.misc": "schedule-text",
    "form": "form",
    "preamble": "title",
    "long-title": "title",
    "pursuant": "title",
}
# A site is "<ctx>:<label path>" inside a labelled provision, else
# "<ctx>#<container>" (a Part, subpart or form adds ":<label>"), "<ctx>",
# or an outer part's name (``parse_xml.site_of``, ``container_site``). The
# context of an unlabelled schedule is "sch#<id>".
SITE = re.compile(r"(sch#[^#:]*|[^#:]*)([#:]?)(.*)\Z", re.S)

# What each checked reference came to. Cross-references (intref, extref,
# leg-title) and defined-term links are host references; every history
# link is read, host or not, as the amendment check reads it.
RESULTS = {
    "live target": "resolves to a live target",
    "not-in-force target": "resolves to a target not yet in force (not a finding)",
    "repealed target": "resolves to a repealed target: on references to repealed provisions",
    "expired target": "resolves to an expired target: on references to expired provisions",
    "dangling": "resolves to no host target: on dangling references",
    "unverified": "an external reference no loaded instrument can check (not a finding)",
    "live definition": "a defined-term link to a live host definition",
    "not-in-force definition": "a defined-term link to a host definition not yet in force (not a finding)",
    "repealed definition": "a defined-term link to a repealed definition: on defined-term links",
    "expired definition": "a defined-term link to an expired definition: on defined-term links",
    "no host definition": "a defined-term link whose href is not a host definition of its instrument: on "
                          "defined-term links",
    "amends-note (not read)": "an amending-provision in an amends-note, citing the enactment amended",
    "outside history notes (not checked)": "an amending-provision outside the history block",
}
TARGET_RESULTS = {status: f"{status} target" for status in ("live", "not-in-force", "repealed", "expired")}
DEFINITION_RESULTS = {status: f"{status} definition" for status in ("live", "not-in-force", "repealed", "expired")}
NOT_READ = "amends-note (not read)"
NOT_CHECKED = "outside history notes (not checked)"

# The report lists counted per instrument.
FINDING_LISTS = (
    "dangling_refs",
    "repealed_provision_refs",
    "expired_provision_refs",
    "repealed_instrument_refs",
    "type_mismatch_refs",
    "external_unverified_refs",
    "defined_term_faults",
    "subdivision_refs",
    "amendment_faults",
    "amendment_chain_findings",
    "duplicate_labels",
    "duplicate_ids",
)
REFERENCE_FINDINGS = (
    "dangling_refs",
    "repealed_provision_refs",
    "expired_provision_refs",
    "repealed_instrument_refs",
    "type_mismatch_refs",
)

NOTE = (
    "Denominators for every count of the report, per loaded instrument (per_act, keyed by the "
    "instrument's id) and in total. by_element: reference elements by kind, host and non-host. "
    "host_by_site_kind: host references by the kind of site that holds them (site_kinds). "
    "host_by_site_status: host references by the status of the citing site. nonhost_by_block: "
    "non-host references by the block that makes them non-host (blocks). results: what each checked "
    "reference came to, one result per reference (results): host cross-references and defined-term "
    "links, and every history link. provisions: provisions read, the host ones by status. findings: "
    "rows on each list of the report, and references on any reference-finding list, each counted "
    "once. Mechanical counts, not Lean claims. Structural checks of published text, not legal advice."
)


def site_kind(site: str) -> str:
    """The kind of site (``SITE_KINDS``) a reference's ``site`` names."""

    if site in OUTER_PARTS:
        return site
    ctx, separator, rest = SITE.match(site).groups()
    if not ctx:
        return UNCLASSIFIED
    if not separator:
        return "context"
    if separator == ":":
        return LABELLED if rest and "#" not in rest else UNCLASSIFIED
    return CONTAINER_KINDS.get(rest.split(":", 1)[0], UNCLASSIFIED)


def block_reasons() -> dict[str, str]:
    """For each non-host block, what opens it: the elements and attributes
    ``parse_xml.apply_block`` reads."""

    opened: dict[str, list[str]] = {}
    for tag, block in NON_HOST_TAGS.items():
        opened.setdefault(block, []).append(f"<{tag}>")

    def attribute(name: str, values: dict[str, bool]) -> str:
        return f"{name}=" + "|".join(sorted(f'"{value}"' for value, on in values.items() if on and value))

    opened.setdefault("quote", []).append(attribute("quote", QUOTE_VALUES))
    opened.setdefault("amend", []).append(attribute("in.amend", IN_AMEND_VALUES))
    opened.setdefault(SKELETONISED, []).append(attribute("skeleton", SKELETON_VALUES))
    return {
        block: ", ".join(names) + ("; non-operative matter" if block in NON_OPERATIVE_BLOCKS else "")
        for block, names in sorted(opened.items())
    }


def _bump(table: dict, kind: str, key: str, number: int = 1) -> None:
    row = table.setdefault(kind, {})
    row[key] = row.get(key, 0) + number


def _add(into: dict, more: dict) -> None:
    """Add ``more``'s numbers into ``into``, nested dicts key by key."""

    for key, value in more.items():
        if isinstance(value, dict):
            _add(into.setdefault(key, {}), value)
        elif isinstance(value, int) and not isinstance(value, bool):
            into[key] = into.get(key, 0) + value


def _sorted(table: dict) -> dict:
    return {key: _sorted(value) if isinstance(value, dict) else value for key, value in sorted(table.items())}


def is_history_link(ref: dict) -> bool:
    """A link ``faults.amendment_links`` checks: an amending-provision in a
    history note (an amends-note's is not one)."""

    return (ref["kind"] == "amending-provision" and ref.get("block") == "history"
            and ref.get("in_history_note") is not False)


class InstrumentCounts:
    """The per-instrument counts, built alongside ``faults.defect_lists``.

    ``add`` takes each instrument with its resolved references and the
    dangling and unverified rows its external references gave; ``finish``
    adds the history links' outcomes and the rows of every list.
    """

    def __init__(self):
        self.per_act: dict[str, dict] = {}
        # Over live citing sites only, in total: the summary's second column.
        self.live_results: dict[str, dict[str, int]] = {}
        self.live_history_links = 0

    def add(self, instrument: dict, resolved: dict, dangling: list[dict], unverified: list[dict]) -> None:
        """``dangling`` and ``unverified``: the rows this instrument's
        references gave on those lists."""

        by_element = {kind: {"total": 0, "host": 0, "nonhost": 0} for kind in ELEMENTS}
        site_kinds: dict[str, dict[str, int]] = {}
        site_statuses: dict[str, dict[str, int]] = {}
        blocks: dict[str, dict[str, int]] = {}
        results: dict[str, dict[str, int]] = {}
        refs = instrument["refs"]
        for ref in refs:
            kind = ref["kind"]
            entry = by_element.setdefault(kind, {"total": 0, "host": 0, "nonhost": 0})
            entry["total"] += 1
            if ref["host"]:
                entry["host"] += 1
                _bump(site_kinds, kind, site_kind(ref["site"]))
                _bump(site_statuses, kind, ref.get("site_status", "live"))
            else:
                entry["nonhost"] += 1
                _bump(blocks, kind, ref["block"])
            if kind == "amending-provision" and not is_history_link(ref):
                _bump(results, kind, NOT_READ if ref.get("block") == "history" else NOT_CHECKED)
            elif kind == "amending-provision" and live_site(ref):
                self.live_history_links += 1

        def result(kind: str, name: str, site_status: str) -> None:
            _bump(results, kind, name)
            if site_status not in INACTIVE_SITES:
                _bump(self.live_results, kind, name)

        for ref in resolved["int_refs"]:
            name = "dangling" if ref["status"] == "absent" else TARGET_RESULTS[ref["status"]]
            result("intref", name, ref["site_status"])
        lost = {row["ref_index"]: "dangling" for row in dangling if row["scope"] != "internal"}
        lost.update((row["ref_index"], "unverified") for row in unverified)
        for ref in resolved["ext_refs"]:
            name = lost.get(ref["ref_index"]) or TARGET_RESULTS[ref["prov_status"]]
            result(ref["kind"], name, ref["site_status"])
        for ref in resolved["term_refs"]:
            name = "no host definition" if ref["status"] == "absent" else DEFINITION_RESULTS[ref["status"]]
            result("term", name, ref["site_status"])

        provisions: dict = {"host": {}, "non_operative": 0, "other_non_host": 0}
        for prov in instrument["provisions"] + instrument.get("non_host_provisions", []):
            if prov["host"]:
                provisions["host"][prov["status"]] = provisions["host"].get(prov["status"], 0) + 1
            elif non_operative(prov):
                provisions["non_operative"] += 1
            else:
                provisions["other_non_host"] += 1
        # The elements ``faults.duplicate_ids`` reads, and the notes
        # ``chains.chain_checks`` reads (those on host provision records).
        ids = sum(1 for item in instrument.get("targets", instrument["provisions"]) if item.get("id"))
        ids += sum(1 for item in instrument.get("non_targets", []) if item.get("id"))
        notes = sum(len(prov.get("history") or []) for prov in instrument["provisions"])
        if instrument["id"] in self.per_act:
            raise ValueError(f"two loaded instruments have the id {instrument['id']}")
        self.per_act[instrument["id"]] = {
            "title": instrument["title"],
            "classification": instrument.get("classification"),
            "by_element": by_element,
            "host_by_site_kind": site_kinds,
            "host_by_site_status": site_statuses,
            "nonhost_by_block": blocks,
            "results": results,
            "provisions": provisions,
            "elements_with_ids": ids,
            "history_notes_on_host_provisions": notes,
        }

    def finish(self, lists: dict, history_outcomes: dict[str, dict[str, int]]) -> dict:
        """The counts document: per instrument and in total. ``lists`` are
        ``defect_lists``'s; ``history_outcomes`` the history links'
        outcomes by instrument (``faults.amendment_links``)."""

        for ident, outcomes in history_outcomes.items():
            for name, number in outcomes.items():
                _bump(self.per_act[ident]["results"], "amending-provision", name, number)
        findings: dict[str, dict[str, int]] = {}
        with_findings: dict[str, set] = {}
        for name in FINDING_LISTS:
            for row in lists.get(name, []):
                counts = findings.setdefault(row["instrument_id"], {})
                counts[name] = counts.get(name, 0) + 1
                if name in REFERENCE_FINDINGS:
                    with_findings.setdefault(row["instrument_id"], set()).add(row["ref_index"])
        totals: dict = {"instruments": len(self.per_act)}
        for ident, entry in self.per_act.items():
            entry["findings"] = {
                **findings.get(ident, {}),
                "references_with_findings": len(with_findings.get(ident, ())),
            }
            _add(totals, {key: value for key, value in entry.items() if isinstance(value, (dict, int))
                          and not isinstance(value, bool)})
        totals["results_live_sites"] = self.live_results
        totals["history_links_live_sites"] = self.live_history_links
        return {
            "kind": "denominators",
            "evidence": EVIDENCE,
            "note": NOTE,
            "site_kinds": SITE_KINDS,
            "blocks": block_reasons(),
            "results": RESULTS,
            "per_act": {ident: _sorted(entry) for ident, entry in sorted(self.per_act.items())},
            "totals": _sorted(totals),
        }


def live_site(item: dict) -> bool:
    return item.get("site_status", "live") not in INACTIVE_SITES


def _sum(results: dict, kinds: tuple[str, ...], names: tuple[str, ...] | None = None) -> int:
    return sum(number for kind in kinds for name, number in results.get(kind, {}).items()
               if names is None or name in names)


RESOLVED = tuple(TARGET_RESULTS.values())


def denominators(counts: dict, lists: dict) -> dict:
    """For each headline count of the summary: what it is out of, over all
    host sites and over live sites only (``None`` where the summary gives no
    live-site count)."""

    totals = counts["totals"]
    every, live = totals.get("results", {}), totals["results_live_sites"]
    subdivision = lists.get("subdivision_counts", {})
    chains = lists.get("amendment_chains", {}).get("chain_checks", {})
    host_provisions = sum(totals.get("provisions", {}).get("host", {}).values())
    # The chain checks read two things: the history notes on host
    # provisions, and the deleted host provisions, each checked for a note
    # that records its deletion (``deleted-unrecorded``; those inside a
    # deleted Part or schedule are not checked).
    deletions = chains.get("checks", {}).get("deletions", {})
    deleted = deletions.get("deleted_provisions", 0) - deletions.get("not_checked_inside_a_deleted_part_or_schedule", 0)

    def row(of: str, all_sites: int, live_sites: int | None) -> dict:
        return {"of": of, "all": all_sites, "live_sites": live_sites}

    checked = row("host cross-references checked (intref, extref, leg-title)",
                  _sum(every, CROSS_REFERENCES), _sum(live, CROSS_REFERENCES))
    resolved = row("host cross-references that resolve to a target in a loaded instrument",
                   _sum(every, CROSS_REFERENCES, RESOLVED), _sum(live, CROSS_REFERENCES, RESOLVED))
    external = row("host external references and Act citations that resolve in a loaded instrument",
                   _sum(every, EXTERNAL, RESOLVED), _sum(live, EXTERNAL, RESOLVED))
    return {
        "dangling_refs": checked,
        "repealed_provision_refs": resolved,
        "expired_provision_refs": resolved,
        "repealed_instrument_refs": external,
        "type_mismatch_refs": external,
        "references_with_findings": checked,
        "external_unverified_refs": row("host external references and Act citations (extref, leg-title)",
                                        _sum(every, EXTERNAL), _sum(live, EXTERNAL)),
        "defined_term_faults": row("host defined-term links (term)", _sum(every, ("term",)), _sum(live, ("term",))),
        "subdivision_refs": row("designations below section level read from link text and looked up",
                                sum(sum(forms.values()) for forms in subdivision.get("designations", {}).values()),
                                subdivision.get("designations_from_live_sites")),
        "amendment_faults": row("history-note amendment links checked",
                                lists.get("amendment_chains", {}).get("links", 0), totals["history_links_live_sites"]),
        "amendment_chain_findings": row(
            f"history notes on host provisions read; and {deleted} deleted host provisions checked for a note "
            "recording the deletion", chains.get("notes", 0), None),
        "duplicate_labels": row("host provisions read (prov, and subprov and label-para with a label)",
                                host_provisions, None),
        "duplicate_ids": row("elements with an id read", totals.get("elements_with_ids", 0), None),
    }


def dumps(counts: dict) -> str:
    """``counts.json``: indented, with each instrument's entry on one line,
    so the corpus's file stays small and diffs by instrument."""

    parts = []
    for key in sorted(counts):
        value = counts[key]
        if key == "per_act" and value:
            body = "{\n" + ",\n".join(
                f"    {json.dumps(ident, ensure_ascii=False)}: {json.dumps(entry, ensure_ascii=False, sort_keys=True)}"
                for ident, entry in value.items()
            ) + "\n  }"
        else:
            body = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True).replace("\n", "\n  ")
        parts.append(f"  {json.dumps(key)}: {body}")
    return "{\n" + ",\n".join(parts) + "\n}\n"
