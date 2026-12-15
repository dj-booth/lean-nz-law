"""Defect report for a normalized corpus.

The report lists dangling references, references to instruments outside
the corpus (unverified, and not counted as dangling), references to
repealed provisions, references to repealed instruments, and duplicate
provision labels. Amendment-chain and te reo parity checks are stubs.

Every report starts with the disclaimer. A synthetic corpus says so in
the same header, and its counts are counts of the fixtures.
"""

from __future__ import annotations

import json
from pathlib import Path

from nzlaw import COPYRIGHT_NOTE, DISCLAIMER, MIXED_NOTE, SCHEMA_VERSION, SYNTHETIC_NOTE
from nzlaw.faults import attribution_diagnostics, defect_lists
from nzlaw.generate import load_instruments

AMENDMENT_TODO = (
    "TODO: match each history note's amending legislation to a corpus "
    "instrument by '(YYYY No N)' when present, otherwise by title; check "
    "the amending provision exists; check the note date is on or after "
    "that instrument's assent and that a commencement date exists; check "
    "a repealed provision has a history note recording the repeal, and "
    "the converse; check version dates are monotonic."
)

TE_REO_TODO = (
    "TODO: for instruments that carry mi-NZ spans, compare structure "
    "only (provision counts, order, and headings present in both languages). "
    "Māori and English texts may differ in meaning. Nearly all New Zealand "
    "legislation is English-only, so this check covers a small set."
)


def classification_of(instruments: list[dict]) -> str:
    kinds = {item["classification"] for item in instruments}
    if kinds == {"synthetic"}:
        return "synthetic"
    if "synthetic" in kinds:
        return "mixed"
    return "pco"


def notice_for(classification: str, synthetic_ids: list[str]) -> str:
    if classification == "synthetic":
        return SYNTHETIC_NOTE
    if classification == "mixed":
        listed = ", ".join(synthetic_ids)
        return f"{MIXED_NOTE} Synthetic instruments: {listed}. {COPYRIGHT_NOTE}"
    return COPYRIGHT_NOTE


def build_report(instruments: list[dict]) -> dict:
    classification = classification_of(instruments)
    faults = defect_lists(instruments)
    synthetic_ids = sorted(item["id"] for item in instruments if item["classification"] == "synthetic")
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": "defect-report",
        "classification": classification,
        "disclaimer": DISCLAIMER,
        "notice": notice_for(classification, synthetic_ids),
        "synthetic_instruments": synthetic_ids,
        **faults,
        "amendment_chains": {"status": "stub", "todo": AMENDMENT_TODO},
        "te_reo_parity": {"status": "stub", "todo": TE_REO_TODO},
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# Defect report",
        "",
        f"**{report['disclaimer']}**",
        "",
        report["notice"],
        "",
        "These lists are produced by the same position-and-status lookup the Lean",
        "modules ask the kernel to check. An empty list is a pass for that check.",
        "",
    ]
    lines.extend(_summary(report["summary"]))
    lines.extend(_reference_counts(report["reference_counts"]))
    lines.extend(
        _section(
            "Dangling references",
            report["dangling_refs"],
            _ref_line,
            note=(
                "The reference resolves to no provision, Part, schedule, heading or other "
                "structural element in host text. The reason says what the id is: absent "
                "(nothing loaded carries it), quoted or amending text, a non-target element "
                "such as a history note, or a target in another loaded instrument."
            ),
        )
    )
    lines.extend(
        _section(
            "References to instruments outside the corpus (not checked)",
            report["external_unverified_refs"],
            _ref_line,
            note=(
                "The target instrument is not in this corpus, or the reference names no "
                "target document. These references are unverified. They are not dangling "
                "references."
            ),
        )
    )
    lines.extend(
        _section(
            "References to repealed provisions",
            report["repealed_provision_refs"],
            _ref_line,
        )
    )
    lines.extend(
        _section(
            "References to expired provisions",
            report["expired_provision_refs"],
            _ref_line,
        )
    )
    lines.extend(
        _section(
            "References to repealed instruments",
            report["repealed_instrument_refs"],
            _ref_line,
        )
    )
    lines.extend(
        _section(
            "Reference element type mismatches",
            report["type_mismatch_refs"],
            _ref_line,
            note=(
                "An external reference element whose target is in its own instrument. It "
                "resolves; the markup uses the wrong element type. An internal reference "
                "whose target is in another instrument is listed under dangling references "
                "with that reason."
            ),
        )
    )
    lines.extend(_section("Duplicate provision labels", report["duplicate_labels"], _dup_line))
    if report["duplicate_ids"]:
        lines.extend(_section("Duplicate provision ids", report["duplicate_ids"], _id_line))
    lines.extend(
        [
            "## Amendment chains",
            "",
            report["amendment_chains"]["todo"],
            "",
            "## Te reo parity",
            "",
            report["te_reo_parity"]["todo"],
            "",
        ]
    )
    return "\n".join(lines)


SUMMARY_ROWS = (
    ("dangling_refs", "Dangling references"),
    ("repealed_provision_refs", "References to repealed provisions"),
    ("expired_provision_refs", "References to expired provisions"),
    ("repealed_instrument_refs", "References to repealed instruments"),
    ("type_mismatch_refs", "Reference element type mismatches"),
    ("references_with_findings", "References on any list above, each counted once"),
    ("external_unverified_refs", "References the loaded corpus cannot check (not findings)"),
    ("duplicate_labels", "Duplicate provision labels"),
    ("duplicate_ids", "Duplicate ids"),
)


SITE_STATUSES = ("live", "repealed", "expired", "not-in-force")


def _summary(counts: dict) -> list[str]:
    lines = ["## Summary", "", "| List | Count |", "|---|---|"]
    for key, label in SUMMARY_ROWS:
        lines.append(f"| {label} | {counts[key]} |")
    lines.append("")
    by_site = counts.get("by_site_status")
    if by_site:
        lines.extend(
            [
                "Rows by the status of the citing site. A reference from inside a repealed or",
                "expired provision or schedule is an artefact of that repeal more often than a",
                "drafting slip.",
                "",
                "| List | " + " | ".join(f"from {status} text" for status in SITE_STATUSES) + " |",
                "|---|" + "---|" * len(SITE_STATUSES),
            ]
        )
        for key, label in SUMMARY_ROWS:
            if key in by_site:
                cells = " | ".join(str(by_site[key].get(status, 0)) for status in SITE_STATUSES)
                lines.append(f"| {label} | {cells} |")
        lines.append("")
    return lines


def _reference_counts(counts: dict) -> list[str]:
    """The denominators of the finding counts: references read, by kind."""

    lines = [
        "## References read, by kind",
        "",
        "Finding counts depend on which references are host text, so they are",
        "stated with these counts.",
        "",
        "| Element | Host | All | What it is | Checked |",
        "|---|---|---|---|---|",
    ]
    for kind, entry in counts["by_kind"].items():
        lines.append(f"| `{kind}` | {entry['host']} | {entry['all']} | {entry['role']} | {entry['checked']} |")
    lines.extend(
        [
            "",
            f"Host cross-references (`intref`, `extref`, `leg-title`): {counts['host_cross_references']}.",
            "",
        ]
    )
    return lines


def _section(title: str, rows: list[dict], render, note: str | None = None) -> list[str]:
    lines = [f"## {title}", ""]
    if note:
        lines.extend([note, ""])
    if not rows:
        lines.append("None.")
        lines.append("")
        return lines
    for row in rows:
        lines.append(f"- {render(row)}")
    lines.append("")
    return lines


def _ref_line(row: dict) -> str:
    document = f" in `{row['document']}`" if row.get("document") else ""
    holder = f", held by `{row['holder']}`" if row.get("holder") and row["holder"] != row.get("document") else ""
    return (
        f"`{row['instrument_id']}` `{row['site']}` → `{row['target_id']}`"
        f"{document} ({row['scope']}, {row['reason']}{holder})"
    )


def _dup_line(row: dict) -> str:
    ids = ", ".join(f"`{ident}`" for ident in row["ids"])
    scope = row.get("scope")
    within = f" (numbering scope `{scope}`)" if scope and scope != row["path"] else ""
    return (
        f"`{row['instrument_id']}` context `{row['ctx']}` path `{row['path']}`{within}: {ids}"
    )


def _id_line(row: dict) -> str:
    sites = ", ".join(f"`{site}`" for site in row["sites"])
    return f"`{row['instrument_id']}` id `{row['id']}` at {sites}"


def write_report(instruments: list[dict], out_dir: Path) -> tuple[Path, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = build_report(instruments)
    json_path = out_dir / "report.json"
    md_path = out_dir / "report.md"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, md_path


def write_report_dir(source: Path, out_dir: Path) -> tuple[Path, Path]:
    return write_report(load_instruments(source), out_dir)


def write_diagnostics(instruments: list[dict], out_dir: Path) -> Path:
    """Write internal diagnostics. These are not part of the report.

    ``attribution-diagnostic.json`` lists links whose words seem to name a
    different Act from the one that holds the target. A hand check found
    10 of 10 sampled sites to be artefacts (AUDIT-2 item 3a), so the list
    is for developers checking the citation reader, not a finding.
    """

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "attribution-diagnostic.json"
    payload = {
        "kind": "internal-diagnostic",
        "note": (
            "Not a defect list. Heuristic reading of citation words; 10 of 10 "
            "hand-checked sites were artefacts. Never feeds the report or the Lean claims."
        ),
        "rows": attribution_diagnostics(instruments),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path
