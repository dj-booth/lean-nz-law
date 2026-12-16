"""Coverage warnings: what the checks could not see (backlog B8).

A list can be empty because its check found nothing, or because the check
had nothing to read. These warnings count the second kind, each with its
denominator, so they are read before the lists:

* instruments with no host cross-reference (``intref``, ``extref``,
  ``leg-title``), where the reference checks read nothing; each is put in
  one class: Arbortext links in host text (link metadata standing where a
  cross-reference would, which no check reads), other host references only
  (defined-term, page or amending-provision links), references in non-host
  text only, or no reference parsed at all;
* host reference elements that no check reads, by kind;
* reference element kinds the report has no description for (none is
  expected: the parser refuses a file with an ``href`` on an element it
  does not read as a reference, or link metadata it cannot classify);
* host references that were read but got no result (none is expected:
  every host cross-reference and defined-term link gets exactly one);
* ``deletion-status`` values read, and any the parser's table does not hold
  (none is expected: the parser refuses such a file);
* the ingest's refusals, when its refusal list is given: the files refused
  for reference-like markup, for an unseen ``deletion-status`` value, or
  for anything else. A refused file is not in the report at all.

Mechanical counts from the per-instrument denominators (``nzlaw.counts``)
and the instruments, not Lean claims and not findings. Structural checks of
published text, not legal advice.
"""

from __future__ import annotations

from typing import Iterable

from nzlaw.evidence import all_mechanical
from nzlaw.parse_xml import DELETION_STATUS

CROSS_REFERENCE_KINDS = ("intref", "extref", "leg-title")
# Kinds whose every host reference gets one result (``counts.RESULTS``).
CHECKED_KINDS = ("intref", "extref", "leg-title", "term")
ARBORTEXT_KINDS = ("atidlm:link", "resourcepair")
# Refusal reasons for markup that carries or may carry a reference
# (``parse_xml.markup_problems``).
REFERENCE_LIKE_REASONS = ("unread-href", "unclassified-link")
DELETION_LISTS = (
    ("provisions", "provision records, host"),
    ("non_host_provisions", "provision records, non-host"),
    ("targets", "id-bearing elements, host"),
    ("non_targets", "id-bearing elements, non-host"),
)
# The classes of an instrument with no host cross-reference, in order.
NO_CROSS_CLASSES = {
    "arbortext-links": "Arbortext links in host text, which no check reads",
    "other-host-references": "other host references only (defined-term, page or amending-provision links)",
    "non-host-references-only": "references in non-host text only",
    "no-reference-parsed": "no reference parsed, host or not",
}
SIZE_BANDS = ((0, "0"), (3, "1-3"), (10, "4-10"), (50, "11-50"), (None, "over 50"))

NOTE = (
    "What the checks could not see. A list can be empty because its check found nothing, or because it had "
    "nothing to read; these warnings count the second kind. Mechanical counts, not Lean claims and not "
    "findings."
)
REFUSALS_NOT_GIVEN = (
    "not counted: no refusal list from the ingest was given or found beside the instruments. The parser "
    "refuses a whole file with markup outside its vocabulary, an href on an element it does not read as a "
    "reference, link metadata it cannot classify, or an unseen deletion-status value; such a file is not in "
    "this report."
)


def deletion_census(instruments: Iterable[dict]) -> dict:
    """Raw ``deletion-status`` values on each record list, provision bodies
    apart (``body_deletion_status``), and every value the parser's table
    (``parse_xml.DELETION_STATUS``) does not hold."""

    values: dict[str, dict[str, int]] = {name: {} for name, _ in DELETION_LISTS}
    values["provision_bodies"] = {}
    unknown = []
    records = 0
    for instrument in instruments:
        for name, _ in DELETION_LISTS:
            for record in instrument.get(name) or []:
                records += 1
                for key, into in (("deletion_status", name), ("body_deletion_status", "provision_bodies")):
                    raw = record.get(key)
                    if raw is None:
                        continue
                    values[into][raw] = values[into].get(raw, 0) + 1
                    if raw not in DELETION_STATUS:
                        unknown.append({"instrument_id": instrument["id"], "list": name, "field": key,
                                        "id": record.get("id"), "path": record.get("path"), "value": raw})
    return {
        "records_read": records,
        "values": {name: dict(sorted(found.items())) for name, found in values.items()},
        "known_values": sorted(DELETION_STATUS),
        "unknown": unknown,
    }


def _band(number: int) -> str:
    for top, name in SIZE_BANDS:
        if top is None or number <= top:
            return name
    raise AssertionError(number)


def _no_cross_rows(per_act: dict) -> list[dict]:
    rows = []
    for ident, entry in sorted(per_act.items()):
        by_element = entry["by_element"]
        if any(by_element.get(kind, {}).get("host", 0) for kind in CROSS_REFERENCE_KINDS):
            continue
        host = {kind: value["host"] for kind, value in sorted(by_element.items()) if value["host"]}
        parsed = sum(value["total"] for value in by_element.values())
        if any(kind in host for kind in ARBORTEXT_KINDS):
            kind = "arbortext-links"
        elif host:
            kind = "other-host-references"
        elif parsed:
            kind = "non-host-references-only"
        else:
            kind = "no-reference-parsed"
        rows.append({
            "instrument_id": ident,
            "title": entry["title"],
            "class": kind,
            "host_provisions": sum(entry["provisions"]["host"].values()),
            "host_references_by_element": host,
            "references_parsed": parsed,
        })
    return rows


def _refused_rows(refusals: dict) -> list[dict]:
    rows = []
    for row in refusals.get("refusals", []):
        reasons = row.get("reasons") or [row]
        rows.append({
            "file": row.get("file"),
            "reasons": sorted({item["reason"] for item in reasons}),
            "elements": sorted({name for item in reasons for name in item.get("elements", [])}),
            "attributes": sorted({name for item in reasons for name in item.get("attributes", [])}),
            "id": row.get("id"),
            "message": row.get("message"),
        })
    return rows


def _refusal_section(refusals: dict | None, source: str | None) -> dict:
    if refusals is None:
        return {"status": "not given", "note": REFUSALS_NOT_GIVEN}
    summary = refusals["summary"]
    rows = _refused_rows(refusals)
    return {
        "status": "read",
        "file": source,
        "files_read": summary["files_read"],
        "normalized": summary["normalized"],
        "refused": summary["refused"],
        "refused_by_reason": summary["refused_by_reason"],
        "refused_for_reference_like_markup": sum(
            any(reason in REFERENCE_LIKE_REASONS for reason in row["reasons"]) for row in rows),
        "refused_for_deletion_status": sum(
            any(name.startswith("deletion-status=") for name in row["attributes"]) for row in rows),
    }


def coverage_warnings(counts: dict, reference_counts: dict, census: dict, refusals: dict | None = None,
                      refusals_source: str | None = None) -> dict:
    """``counts``: the counts document (``InstrumentCounts.finish``);
    ``reference_counts``: ``faults.reference_counts``; ``census``:
    ``deletion_census``; ``refusals``: the ingest's refusal list, if given,
    read from ``refusals_source`` (a name for the report, not a path)."""

    per_act = counts["per_act"]
    totals = counts["totals"]
    no_cross = _no_cross_rows(per_act)
    by_class = {name: sum(row["class"] == name for row in no_cross) for name in NO_CROSS_CLASSES}
    by_band = {name: 0 for _, name in SIZE_BANDS}
    for row in no_cross:
        by_band[_band(row["host_provisions"])] += 1
    unread = {}
    for kind, entry in reference_counts["by_kind"].items():
        if kind in CHECKED_KINDS or not entry["host"]:
            continue
        unread[kind] = {
            "host": entry["host"],
            "instruments": sum(1 for item in per_act.values()
                               if item["by_element"].get(kind, {}).get("host", 0)),
            "role": entry["role"],
            "checked": entry["checked"],
        }
    results = totals.get("results", {})
    no_result = {}
    for kind in CHECKED_KINDS:
        host = totals["by_element"].get(kind, {}).get("host", 0)
        got = sum(results.get(kind, {}).values())
        no_result[kind] = {"host": host, "with_a_result": got, "without_a_result": host - got}
    zero_host = sum(1 for row in no_cross if row["class"] in ("non-host-references-only", "no-reference-parsed"))
    refused = (_refused_rows(refusals) if refusals is not None else [])
    return {
        "note": NOTE,
        "instruments": len(per_act),
        "summary": {
            "instruments_without_host_references": zero_host,
            "instruments_without_host_cross_references": len(no_cross),
            "instruments_without_host_cross_references_by_class": by_class,
            "instruments_without_host_cross_references_by_host_provisions": by_band,
            "host_references_no_check_reads": unread,
            "unknown_reference_kinds": sorted(kind for kind, entry in reference_counts["by_kind"].items()
                                              if entry["role"] == "unknown"),
            "host_references_without_a_result": no_result,
            "deletion_status": {**{key: census[key] for key in ("records_read", "values", "known_values")},
                                "unknown": len(census["unknown"])},
            "ingest_refusals": _refusal_section(refusals, refusals_source),
        },
        "classes": NO_CROSS_CLASSES,
        "instruments_without_host_cross_references": all_mechanical(no_cross),
        "unknown_deletion_statuses": all_mechanical(census["unknown"]),
        "refused_files": all_mechanical(refused),
    }


def markdown(section: dict, largest: int = 25) -> list[str]:
    """The report's "Coverage warnings" section."""

    summary = section["summary"]
    total = section["instruments"]
    lines = ["## Coverage warnings", "", section["note"], ""]

    refusals = summary["ingest_refusals"]
    if refusals["status"] == "read":
        reasons = ", ".join(f"{name} {count}" for name, count in refusals["refused_by_reason"].items())
        lines.append(
            f"- Ingest refusals ({refusals['file']}): {refusals['files_read']} files read, "
            f"{refusals['normalized']} normalized, {refusals['refused']} refused"
            + (f" ({reasons})" if reasons else "")
            + ". Refused for reference-like markup (an href on an element not read as a reference, or link "
              f"metadata that does not classify): {refusals['refused_for_reference_like_markup']}. Refused for an "
              f"unseen deletion-status value: {refusals['refused_for_deletion_status']}. A refused file is not in "
              "this report."
        )
        for row in section["refused_files"]:
            lines.append(f"  - Refused: `{row['file']}` ({', '.join(row['reasons'])}): {row['message']} — "
                         f"{row['evidence']}")
    else:
        lines.append(f"- Ingest refusals: {refusals['note']}")

    unknown_kinds = summary["unknown_reference_kinds"]
    lines.append(
        "- Reference element kinds this report has no description for: "
        + (", ".join(f"`{kind}`" for kind in unknown_kinds) + "; not checked." if unknown_kinds else "none.")
    )

    deletion = summary["deletion_status"]
    seen: dict[str, int] = {}
    for found in deletion["values"].values():
        for value, number in found.items():
            seen[value] = seen.get(value, 0) + number
    lines.append(
        f"- deletion-status values, over {deletion['records_read']} provision records and id-bearing elements "
        "(a provision with an id is both): "
        + (", ".join(f"{value} {number}" for value, number in sorted(seen.items())) or "none")
        + f". Values outside the parser's table ({', '.join(deletion['known_values'])}): {deletion['unknown']}."
    )
    for row in section["unknown_deletion_statuses"]:
        lines.append(f"  - Outside the table: `{row['instrument_id']}` {row['list']} `{row['id']}` "
                     f"{row['field']}={row['value']!r} — {row['evidence']}")

    results = summary["host_references_without_a_result"]
    without = {kind: value for kind, value in results.items() if value["without_a_result"]}
    checked = ", ".join(f"`{kind}` {value['host']}" for kind, value in results.items())
    lines.append(
        f"- Host references the checks read ({checked}): "
        + ("each has exactly one result." if not without else
           "some have no result: " + ", ".join(f"`{kind}` {value['without_a_result']}"
                                               for kind, value in without.items()) + ".")
    )

    unread = summary["host_references_no_check_reads"]
    lines.append(
        "- Host reference elements no check reads: "
        + ("; ".join(f"`{kind}` {value['host']}, in {value['instruments']} instruments ({value['checked']})"
                     for kind, value in unread.items()) + "." if unread else "none.")
    )

    rows = section["instruments_without_host_cross_references"]
    lines.append(
        f"- Instruments with no reference of any kind in host text: {summary['instruments_without_host_references']} "
        f"of {total}. Instruments with no host cross-reference (`intref`, `extref`, `leg-title`), so the reference "
        f"checks read nothing in them: {len(rows)} of {total}."
    )
    lines.append("")
    if not rows:
        return lines
    classes = summary["instruments_without_host_cross_references_by_class"]
    bands = summary["instruments_without_host_cross_references_by_host_provisions"]
    lines += ["Instruments with no host cross-reference, by what their references are:", "",
              "| Class | Instruments |", "|---|---|"]
    lines += [f"| {section['classes'][name]} | {number} |" for name, number in classes.items()]
    lines += ["", "The same instruments by their number of host provisions:", "",
              "| Host provisions | " + " | ".join(bands) + " |", "|---|" + "---|" * len(bands),
              "| Instruments | " + " | ".join(str(number) for number in bands.values()) + " |", ""]
    shown = sorted(rows, key=lambda row: (-row["host_provisions"], row["instrument_id"]))[:largest]
    if len(rows) > len(shown):
        lines += [f"The {len(shown)} with the most host provisions (all {len(rows)} are in report.json, "
                  "`coverage.instruments_without_host_cross_references`):", ""]
    for row in shown:
        host = ", ".join(f"`{kind}` {number}" for kind, number in row["host_references_by_element"].items())
        lines.append(f"- `{row['instrument_id']}` {row['title']} ({row['class']}): host provisions "
                     f"{row['host_provisions']}; host references {host or 'none'}; references parsed "
                     f"{row['references_parsed']} — {row['evidence']}")
    lines.append("")
    return lines


HOW_TO_READ = (
    "## How to read this report",
    "",
    "- Each row is a structural fact about the published XML: an id that resolves to nothing, a label used "
    "twice, a history note dated after the version it is in. It is a structural check of published text, not "
    "a statement about the law, and this is not an official version.",
    "- Read the coverage warnings first. They say what the checks could not see: files the parser refused, "
    "instruments with no host cross-reference, and link markup no check reads. An empty list means the check "
    "found nothing in what it read.",
    "- Only host text is checked: the instrument's own operative words. Quoted and amending text, history and "
    "explanatory notes, and the rest are counted apart as non-host, with the block that makes each so, and "
    "are not checked as references.",
    "- Every count has a denominator. The Summary gives each count over all host sites and over live sites "
    "only, with what it is out of. \"References read, by kind\" gives what was parsed, what was excluded and "
    "why, and what each checked reference came to. The per-instrument figures are in counts.json beside this "
    "report.",
    "- Every row ends with its evidence label: proved (a theorem of the instrument's generated Lean module "
    "states it, and the kernel checks it when that module is built), mechanical (deterministic code, not a "
    "Lean claim) or reading-based (docs/EVIDENCE-LABELS.md).",
    "- Many rows are deliberate drafting or publishing patterns, not slips: amending instructions that cite "
    "text they insert or remove, a label reused after a repeal, parallel Māori and English texts, a PCO "
    "editorial change recorded after the version's as-at date. docs/FINDINGS-SAMPLE.md reads two samples of "
    "50 corpus rows in the XML and says which patterns are deliberate.",
    "- A reference from repealed or expired text is more often an artefact of that repeal than a slip; the "
    "Summary counts it apart. References the loaded corpus cannot check are unverified, not findings.",
    "",
)
