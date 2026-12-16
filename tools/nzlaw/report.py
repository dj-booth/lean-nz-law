"""Defect report for a normalized corpus.

The report lists dangling references, references to instruments outside
the corpus (unverified, and not counted as dangling), references to
repealed provisions, references to repealed instruments, defined-term
links that miss or reach a repealed definition, designations below
section level read from link text (``nzlaw.subdiv``), history-note amendment
links that contradict their note, the amendment-chain checks on history
notes (dates, deletions, versions; ``nzlaw.chains``), and duplicate
provision labels. Act citations (``leg-title``) are checked like external
references. Te reo parity comes from tools/tereo_parity.py's output when it
is given (``parity``): the label claims for the loaded instruments' Māori and
English runs, and the differences as findings.

Every report starts with the disclaimer. A synthetic corpus says so in
the same header, and its counts are counts of the fixtures.
"""

from __future__ import annotations

import json
from pathlib import Path

from nzlaw import COPYRIGHT_NOTE, DISCLAIMER, MIXED_NOTE, SCHEMA_VERSION, SYNTHETIC_NOTE
from nzlaw import coverage as coverage_section
from nzlaw.counts import SITE_KINDS
from nzlaw.counts import dumps as dump_counts
from nzlaw.evidence import LIST_EVIDENCE, PROVED, all_mechanical, by_evidence
from nzlaw.evidence import problems as evidence_problems
from nzlaw.faults import (
    HOST_CLASH,
    IN_UNLOADED_INSTRUMENT,
    NOWHERE,
    WEB_LINK,
    attribution_diagnostics,
    defect_lists,
)
from nzlaw.generate import load_instruments
from nzlaw.subdiv import clean

AMENDMENT_TODO = (
    "Not checked: notes on a Part or schedule itself (the parser keeps the "
    "notes of provisions), so a deleted provision in a deleted Part or "
    "schedule with no note of its own is counted as not checked; deletion "
    "notes whose name is not a label path, list, range or Part with its "
    "sections (a definition, a heading, \"This Act\"); the date of an "
    "amending instrument outside the corpus, or with no corpus index that "
    "has dates. The chain checks never name an amending instrument by its "
    "title alone; the amendment links' title route is counted apart."
)

# The per-instrument denominators (``nzlaw.counts``), beside report.json.
COUNTS_FILE = "counts.json"

TE_REO_NOT_RUN = (
    "Not run for this report. tools/tereo_parity.py checks te reo parity over the corpus "
    "(results/corpus/tereo-parity.json); pass --parity with its output to include the loaded "
    "instruments. Labels are compared, never text: Māori and English texts may differ in meaning."
)
TE_REO_NOTE = (
    "Pairs of a Māori run and its English run, as Astra's pairing (tools/verify/parallels.py) finds "
    "them. Labels are compared, never text: Māori and English texts may differ in meaning. Each pair "
    "whose labels match has a Lean claim (`labelsMatch`, NzLaw/TeReo.lean) for the kernel. The findings "
    "are Astra's difference records, with Astra's classes, and the pairs whose labels differ."
)
PARITY_GROUPS = ("same structure", "differences in other classes only", "numbered-structure differences")
PARITY_STATUSES = ("labels match", "labels match; definitions in another order", "no labels on either side",
                   "labels differ")


def parity_section(parity: dict | None, instruments: list[dict]) -> dict:
    """The te reo parity results for the loaded instruments (matched by root id)."""

    if parity is None:
        return {"status": "not run", "note": TE_REO_NOT_RUN}
    loaded = {item["id"] for item in instruments}
    entries = [entry for entry in parity["per_instrument"] if entry["root_id"] in loaded]
    keep = {entry["work_id"] for entry in entries}
    pairs = [pair for entry in entries for pair in entry["pairs"]]
    findings = [row for row in parity["findings"] if row["work_id"] in keep]
    classes = ("numbered_structure", "paragraph_breaks", "headings", "empty_elements")
    return {
        "status": "checked",
        "note": TE_REO_NOTE,
        "astra_commit": parity["astra_commit"],
        "rule": parity["rule"],
        "instruments": len(entries),
        "instruments_in_parity_results": len(parity["per_instrument"]),
        "pairs": len(pairs),
        "labels_by_astra_group": {
            group: {status: sum(p["group"] == group and p["status"] == status for p in pairs)
                    for status in PARITY_STATUSES}
            for group in PARITY_GROUPS
        },
        "lean_claims": {group: sum(p["group"] == group and "theorem" in p for p in pairs) for group in PARITY_GROUPS},
        "astra_classes": {
            name: {"instruments": len({r["work_id"] for r in findings if r.get("category") == name}),
                   "records": sum(r.get("category") == name for r in findings)}
            for name in classes
        },
        # Astra's records and the label comparison: mechanical, not Lean
        # claims (the pairs whose labels match are; ``lean_claims``).
        "undetermined": all_mechanical([{"work_id": e["work_id"], "title": e["title"]} for e in entries
                                        if e["outcome"] == "undetermined"]),
        "findings": all_mechanical(findings),
    }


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


def build_report(instruments: list[dict], corpus=None, parity: dict | None = None, refusals: dict | None = None,
                 refusals_source: str | None = None) -> dict:
    """``corpus``: an optional full-corpus id index (``nzlaw.corpus.CorpusIds``).
    ``parity``: optional output of tools/tereo_parity.py. ``refusals``: the
    ingest's refusal list for these instruments, if there is one, with the
    name the report gives it (``refusals_source``)."""

    classification = classification_of(instruments)
    faults = defect_lists(instruments, corpus)
    # Backlog B8: what the checks could not see, read before the lists.
    coverage = coverage_section.coverage_warnings(
        faults["counts"], faults["reference_counts"], coverage_section.deletion_census(instruments),
        refusals, refusals_source)
    synthetic_ids = sorted(item["id"] for item in instruments if item["classification"] == "synthetic")
    te_reo = parity_section(parity, instruments)
    if te_reo["status"] == "checked":
        faults["summary"]["te_reo_parity_findings"] = len(te_reo["findings"])
        faults["summary"]["denominators"]["te_reo_parity_findings"] = {
            "of": "Māori and English run pairs compared", "all": te_reo["pairs"], "live_sites": None,
        }
        for name in ("findings", "undetermined"):
            faults["summary"]["evidence"][f"te_reo_parity/{name}"] = by_evidence(te_reo[name])
    header = {
        "schema_version": SCHEMA_VERSION,
        "classification": classification,
        "disclaimer": DISCLAIMER,
        "notice": notice_for(classification, synthetic_ids),
        "synthetic_instruments": synthetic_ids,
    }
    # The per-instrument denominators go to counts.json (``write_report``).
    counts = {**faults.pop("counts"), **header}
    report = {
        **header,
        "kind": "defect-report",
        "coverage": coverage,
        **faults,
        "amendment_chains": {**faults["amendment_chains"], "todo": AMENDMENT_TODO},
        "te_reo_parity": te_reo,
    }
    # Every row carries its evidence label (backlog B3): fail closed.
    unlabelled = evidence_problems(report)
    if unlabelled:
        raise ValueError("report rows without an evidence label: " + "; ".join(unlabelled[:5]))
    return {**report, "counts": counts}


def render_markdown(report: dict, counts: dict | None = None) -> str:
    """``counts``: the counts document written beside the report
    (``COUNTS_FILE``); ``build_report``'s own when not given."""

    counts = counts if counts is not None else report.get("counts")
    lines = [
        "# Defect report",
        "",
        f"**{report['disclaimer']}**",
        "",
        report["notice"],
        "",
        "These lists are produced by the same position-and-status lookup the Lean",
        "modules ask the kernel to check. An empty list is a pass for that check over",
        "what it read: the coverage warnings below say what it could not read.",
        "",
        *coverage_section.HOW_TO_READ,
    ]
    if report.get("coverage"):
        lines.extend(coverage_section.markdown(report["coverage"]))
    lines.extend(_summary(report["summary"]))
    lines.extend(_reference_counts(report["reference_counts"]))
    lines.extend(_denominator_tables(counts))
    lines.extend(_provision_counts(report.get("provision_counts"), report.get("non_operative")))
    lines.extend(
        _section(
            "Dangling references",
            report["dangling_refs"],
            _ref_line,
            note=(
                "The reference resolves to no provision, Part, schedule, heading or other "
                "structural element in host text. The reason says what the id is: absent "
                "(nothing in the corpus carries it), quoted or amending text, a non-target "
                "element such as a history note, or a target in another instrument (a "
                "direction mismatch)."
            ),
        )
    )
    lines.extend(_corpus_scope(report.get("corpus"), report.get("shared_ids"),
                               report["summary"].get("host_id_clashes")))
    unverified = report["external_unverified_refs"]
    for reason, title, note in UNVERIFIED_SECTIONS:
        lines.extend(
            _section(
                title,
                [row for row in unverified if row["reason"] == reason],
                _ref_line,
                note=note + " Not checked, not dangling, and not a Lean claim.",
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
                "An external reference element whose target is in its own instrument, or an "
                "Act citation whose href is not an instrument's root id. It resolves; the "
                "markup uses the wrong element type. An internal reference whose target is in "
                "another instrument is listed under dangling references with that reason."
            ),
        )
    )
    lines.extend(
        _section(
            "Defined-term links",
            report.get("defined_term_faults", []),
            _ref_line,
            note=(
                "A `term` link whose href is not a host definition (`def-term` or `def-para`) of "
                "its own instrument, or whose definition is repealed or expired. Report only: "
                "not a Lean claim."
            ),
        )
    )
    lines.extend(_subdivision_lines(report))
    chains = report["amendment_chains"]
    lines.extend(
        _section(
            "Amendment links",
            report.get("amendment_faults", []),
            _ref_line,
            note=(
                "History-note `amending-provision` links that contradict their note: the "
                "instrument the note's identifier names is loaded or in the corpus but carries "
                "no element with the link's id, or the id is a host target of another "
                "instrument. Report only: not a Lean claim."
            ),
        )
    )
    lines.extend(
        _section(
            "Amendment-chain findings",
            report.get("amendment_chain_findings", []),
            _chain_line,
            note=(
                "History notes checked for dates (a commencement date, not before the amending "
                "instrument's assent or signature), deletions (a deleted provision has a note recording "
                "it, and the converse) and versions (one provision's amendment dates are monotone, and "
                "none is after the version's as-at date). Descriptive: a date before assent is usually a "
                "retrospective provision. Report only: not Lean claims."
            ),
        )
    )
    lines.extend(_section("Duplicate provision labels", report["duplicate_labels"], _dup_line))
    if report["duplicate_ids"]:
        lines.extend(_section("Duplicate provision ids", report["duplicate_ids"], _id_line))
    outcome_lines = []
    if chains.get("outcomes"):
        outside = chains.get("outside_history_notes")
        not_read = (f" Not read: {outside} in no history note (an amends-note's citation of the enactment "
                    "the instrument amends)." if outside else "")
        outcome_lines = [f"Amendment links read: {chains['links']}.{not_read}", "", "| Outcome | Links |",
                         "|---|---|"]
        outcome_lines += [f"| {name} | {number} |" for name, number in chains["outcomes"].items()]
        outcome_lines.append("")
        if chains.get("named_by"):
            # Queue 09 item 6: the title route is its own row, never part of
            # the identifier count.
            outcome_lines += ["How each link's note named its instrument:", "", "| Named by | Links |", "|---|---|"]
            outcome_lines += [f"| {name} | {number} |" for name, number in chains["named_by"].items()]
            outcome_lines.append("")
        for row in chains.get("undetermined", []):
            outcome_lines.append(
                f"- Undetermined: `{row['instrument_id']}` {row['site']} → `{row['target_id']}`: the note names "
                f"{row['note_identifier']}; the id's copy ({row['holder_kind']}) is in {row['holder_work_id']}, "
                f"in markup the parser refuses.{_label(row)}"
            )
        if chains.get("undetermined"):
            outcome_lines.append("")
        for row in chains.get("format_variants", []):
            outcome_lines.append(
                f"- Format variant, not a fault: `{row['instrument_id']}` {row['site']} → `{row['target_id']}`: "
                f"the note gives {row['note_identifier']} in Act form; the target is in {row['holder_work_id']}, "
                f"the secondary legislation of that year and number.{_label(row)}"
            )
        if chains.get("format_variants"):
            outcome_lines.append("")
        for row in chains.get("own_instrument_links", []):
            outcome_lines.append(
                f"- Own-instrument link, not a fault: `{row['instrument_id']}` {row['site']} → `{row['target_id']}`: "
                f"the link is to a provision of this instrument and no amending-leg ties it to another; the note's "
                f"identifier {row['note_identifier']} is another instrument's.{_label(row)}"
            )
        if chains.get("own_instrument_links"):
            outcome_lines.append("")
        for row in chains.get("format_variants_outside", []):
            outcome_lines.append(
                f"- Format variant outside the corpus, not a fault: `{row['instrument_id']}` {row['site']} → "
                f"`{row['target_id']}`: the note gives {row['note_identifier']} in Act form, and its amending-leg "
                f"gives another instrument's title, not that Act's; read as {row['read_as_work_id']}, which is "
                f"outside the corpus.{_label(row)}"
            )
        if chains.get("format_variants_outside"):
            outcome_lines.append("")
        if chains.get("by_series"):
            names = list(next(iter(chains["by_series"].values())))
            outcome_lines += ["The same links by the series of the note's one identifier (a note with none: by how "
                              "it named its instrument, or nothing):", "",
                              "| Series | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
            outcome_lines += [f"| {series} | " + " | ".join(str(counts[name]) for name in names) + " |"
                              for series, counts in chains["by_series"].items()]
            outcome_lines.append("")
    checks = chains.get("chain_checks")
    if checks:
        outside = checks.get("notes_outside_provisions")
        if outside:
            outcome_lines.append(
                f"History notes read: {checks['notes']}, of {outside['history_notes']} in the instruments. "
                f"{outside['outside_provisions']} are outside every host provision and not read: the notes of "
                "Parts, subparts and schedules, of schedule paragraphs and forms, of the body element, of "
                "end-matter copies, of the front matter, and of non-host text. Chain checks, with what each "
                "could not check:")
        else:
            outcome_lines.append(f"History notes read: {checks['notes']}. Chain checks, with what each could not check:")
        outcome_lines.append("")
        for name, group in checks["checks"].items():
            parts = []
            for key, value in group.items():
                if key == "not_checked":
                    continue
                if isinstance(value, dict):
                    inner = ", ".join(f"{item} {number}" for item, number in value.items())
                    parts.append(f"{key.replace('_', ' ')} ({inner})")
                else:
                    parts.append(f"{key.replace('_', ' ')} {value}")
            parts += [f"not checked ({reason}) {number}" for reason, number in group.get("not_checked", {}).items()]
            outcome_lines.append(f"- {name}: " + "; ".join(parts))
        outcome_lines.append("")
    lines.extend(
        [
            "## Amendment chains",
            "",
            *outcome_lines,
            chains["todo"],
            "",
            *_parity_lines(report["te_reo_parity"]),
        ]
    )
    return "\n".join(lines)


def _parity_lines(section: dict) -> list[str]:
    lines = ["## Te reo parity", "", section["note"], ""]
    if section["status"] != "checked":
        return lines
    lines += [
        f"Rule: {section['rule']}",
        "",
        f"Instruments: {section['instruments']} loaded, of the {section['instruments_in_parity_results']} with "
        f"`mi-NZ` markup. Pairs: {section['pairs']} (Astra's pairing at {section['astra_commit'][:7]}).",
        "",
        "| Astra's outcome for the pair | " + " | ".join(PARITY_STATUSES) + " | Lean claims |",
        "|---|" + "---|" * (len(PARITY_STATUSES) + 1),
    ]
    for group in PARITY_GROUPS:
        row = section["labels_by_astra_group"][group]
        lines.append(f"| {group} | " + " | ".join(str(row[status]) for status in PARITY_STATUSES)
                     + f" | {section['lean_claims'][group]} |")
    lines += ["", "| Astra's class | Instruments | Records |", "|---|---|---|"]
    lines += [f"| {name.replace('_', ' ')} | {value['instruments']} | {value['records']} |"
              for name, value in section["astra_classes"].items()]
    lines.append("")
    lines += [f"- Undetermined (Astra finds no pair): `{row['work_id']}` {row['title']}.{_label(row)}"
              for row in section["undetermined"]]
    if section["undetermined"]:
        lines.append("")
    lines += ["Findings:", ""]
    lines += [f"- {_parity_line(row)}{_label(row)}" for row in section["findings"]] or ["None."]
    lines.append("")
    return lines


def _short(value) -> str:
    if isinstance(value, list) and len(value) > 12:
        return json.dumps(value[:12], ensure_ascii=False)[:-1] + ", …]"
    return json.dumps(value, ensure_ascii=False)


def _parity_line(row: dict) -> str:
    where = f"`{row['work_id']}` {row['title']}, pair {row['pair']} ({row['basis']}, at `{row['site']}`)"
    if row["source"] == "labels":
        first = row["first_difference"]
        if first["where"] == "definitions":
            detail = f"the definitions differ ({first['mi_definitions']} Māori, {first['en_definitions']} English)"
        else:
            def show(label):
                return "none" if label is None else f"{label[1]} “{label[2]}” at depth {label[0]}"
            detail = (f"first difference at label {first['position'] + 1}: Māori {show(first['mi'])}, "
                      f"English {show(first['en'])}")
        return f"{where}: label sequence (Astra: {row['astra_group']}): {detail}"
    reason = f", {row['reason']}" if row.get("reason") else ""
    return (f"{where}: {row['category'].replace('_', ' ')} at `{row['path']}`{reason} "
            f"(Astra): Māori {_short(row['mi'])}, English {_short(row['en'])}")


SUMMARY_ROWS = (
    ("dangling_refs", "Dangling references"),
    ("repealed_provision_refs", "References to repealed provisions"),
    ("expired_provision_refs", "References to expired provisions"),
    ("repealed_instrument_refs", "References to repealed instruments"),
    ("type_mismatch_refs", "Reference element type mismatches"),
    ("references_with_findings", "References on any list above, each counted once"),
    ("external_unverified_refs", "References the loaded corpus cannot check (not findings)"),
    ("defined_term_faults", "Defined-term links that miss or reach a repealed or expired definition"),
    ("subdivision_refs", "Designations below section level that are absent, repealed or expired (from link text)"),
    ("amendment_faults", "Amendment links that contradict their history note"),
    ("amendment_chain_findings", "Amendment-chain findings on history notes (descriptive)"),
    ("duplicate_labels", "Duplicate provision labels"),
    ("duplicate_ids", "Duplicate ids"),
    ("te_reo_parity_findings", "Te reo parity findings (Astra's difference records and label differences)"),
)


SITE_STATUSES = ("live", "repealed", "expired", "not-in-force")
# Summary keys whose rows are a list inside a section (``nzlaw.evidence``).
EVIDENCE_PATHS = {"te_reo_parity_findings": "te_reo_parity/findings"}

# The unverified external references, one section per reason (AUDIT-3 item 2a).
UNVERIFIED_SECTIONS = (
    (
        IN_UNLOADED_INSTRUMENT,
        "External references into corpus instruments that are not loaded",
        "The target id is in a corpus instrument this report did not load. The row names "
        "that instrument and what the element is there.",
    ),
    (
        NOWHERE,
        "External references whose target id is nowhere in the corpus",
        "No corpus file carries the target id. Where a history note links the id with one "
        "instrument identifier, or a document attribute names one, the row names that "
        "instrument; the rest are unresolved. Most cite instruments outside the in-force "
        "corpus (repealed or revoked).",
    ),
    (
        HOST_CLASH,
        "External references to an id that several instruments hold as a host target",
        "The same id is a host target of two or more instruments, so no instrument is picked.",
    ),
    (WEB_LINK, "External references to web addresses", "The link is a web address, not a legislation id."),
)


def _corpus_scope(corpus: dict | None, shared: list[dict] | None = None, clashes: int | None = None) -> list[str]:
    if not corpus:
        return []
    index = corpus.get("index")
    if index is None:
        text = (
            f"No corpus index was given: the {corpus['loaded']} loaded instruments are the whole "
            "corpus, so \"nowhere in the corpus\" means \"in no loaded instrument\"."
        )
    else:
        text = (
            f"Corpus index: {index['files']} files ({index['parsed']} parsed, {index['refused']} refused "
            f"and indexed by a plain scan), {index['ids']} ids, {index['shared_ids']} ids in more than one "
            f"file, {index['history_links']} history links. Loaded: {corpus['loaded']} instruments."
        )
    lines = ["## Corpus", "", text, ""]
    if shared is not None:
        lines.extend([
            f"Shared ids decided for the loaded instruments (`shared_ids`): {len(shared)}, of which "
            f"{clashes or 0} are host targets of several instruments (a clash: no instrument is picked, "
            "and the row names every holder). A clash is listed when a loaded instrument carries the id "
            "or a loaded reference cites it.",
            "",
        ])
    return lines


def _summary(counts: dict) -> list[str]:
    # Every count two ways (AUDIT-4 item 7): all host sites, and live sites
    # only. Duplicate labels and ids are about provisions, not citing sites:
    # their kinds say which are live.
    live = counts.get("live_sites", {})
    denominators = counts.get("denominators", {})
    evidence = counts.get("evidence", {})

    def dash(number) -> str:
        return "—" if number is None else str(number)

    def label_cell(key: str | None) -> str:
        # The rows by evidence label; a list with no rows shows what its
        # rows would be. Rows "of which" belong to the list above them.
        if key is None:
            return ""
        found = evidence.get(EVIDENCE_PATHS.get(key, key))
        if found:
            return ", ".join(f"{name} {number}" for name, number in found.items())
        return LIST_EVIDENCE.get(key, "")

    def both(label: str, number: int, live_number, key: str | None = None, list_key: str | None = None) -> str:
        out_of = denominators.get(key)
        cell = f"{out_of['all']} / {dash(out_of['live_sites'])} {out_of['of']}" if out_of else ""
        return f"| {label} | {number} | {dash(live_number)} | {cell} | {label_cell(list_key)} |"

    lines = [
        "## Summary",
        "",
        "Each count is given over all host sites, and over live sites only: without the references",
        "that cite from inside a repealed or expired provision or schedule. The fourth column gives",
        "what each count is out of, the same two ways. Per-instrument denominators (references by",
        "element, kind of site, non-host block and result; provisions by status; rows on each list)",
        f"are in {COUNTS_FILE} beside this report. The last column gives each list's rows by evidence",
        "label: proved (each row names the theorem of its instrument's generated Lean check module that",
        "states it; the kernel checks the theorem when that module is built), mechanical (deterministic",
        "code, not a Lean claim) or reading-based (docs/EVIDENCE-LABELS.md). A list with no rows shows",
        "what its rows would be. Every row below ends with its label.",
        "",
        "| List | All host sites | Live sites only | Out of (all host sites / live sites only) | Evidence |",
        "|---|---|---|---|---|",
    ]
    for key, label in SUMMARY_ROWS:
        if key not in counts:
            continue
        lines.append(both(label, counts[key], live.get(key), key, key))
        if key == "external_unverified_refs" and "external_unverified_by_reason" in counts:
            live_reasons = live.get("external_unverified_by_reason", {})
            for reason, number in counts["external_unverified_by_reason"].items():
                lines.append(both(f"&nbsp;&nbsp;of which: {reason}", number,
                                  live_reasons.get(reason) if live else None))
            lines.append(both("&nbsp;&nbsp;of which: nowhere, and no structure names the instrument (unresolved)",
                              counts["unresolved_external"], live.get("unresolved_external")))
        if key == "defined_term_faults" and counts.get("defined_term_faults_by_reason"):
            live_reasons = live.get("defined_term_faults_by_reason", {})
            for reason, number in counts["defined_term_faults_by_reason"].items():
                lines.append(both(f"&nbsp;&nbsp;of which: {reason}", number,
                                  live_reasons.get(reason, 0) if live else None))
        if key == "subdivision_refs" and counts.get("subdivision_refs_by_outcome"):
            for outcome, number in counts["subdivision_refs_by_outcome"].items():
                lines.append(both(f"&nbsp;&nbsp;of which: {outcome}", number, None))
        if key == "amendment_chain_findings" and counts.get("amendment_chain_findings_by_check"):
            for check, number in counts["amendment_chain_findings_by_check"].items():
                lines.append(both(f"&nbsp;&nbsp;of which: {check}", number, None))
        if key == "duplicate_labels" and "duplicate_labels_by_kind" in counts:
            for kind, number in counts["duplicate_labels_by_kind"].items():
                lines.append(both(f"&nbsp;&nbsp;of which: {kind}", number, None))
    lines.append("")
    by_kind = counts.get("by_reference_kind")
    if by_kind and any(by_kind.values()):
        live_kind = live.get("by_reference_kind", {})
        scopes = sorted({scope for rows in by_kind.values() for scope in rows})
        lines.extend(
            [
                "Rows by reference kind: internal (`intref`), external (`extref`), act-citation (`leg-title`).",
                "Each cell: all host sites / live sites only.",
                "",
                "| List | " + " | ".join(scopes) + " |",
                "|---|" + "---|" * len(scopes),
            ]
        )
        for key, label in SUMMARY_ROWS:
            if key in by_kind:
                cells = [
                    f"{by_kind[key].get(scope, 0)} / {live_kind[key].get(scope, 0)}" if key in live_kind
                    else str(by_kind[key].get(scope, 0))
                    for scope in scopes
                ]
                lines.append(f"| {label} | " + " | ".join(cells) + " |")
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
        "stated with these counts. *Non-operative* references are not host text only",
        "because they sit in non-operative matter (a convention's end matter, a",
        "signature block, a provision marked `skeleton=\"yes\"`, struck-out words).",
        "",
        "| Element | Host | Host, live sites only | Non-operative | All | What it is | Checked |",
        "|---|---|---|---|---|---|---|",
    ]
    for kind, entry in counts["by_kind"].items():
        lines.append(
            f"| `{kind}` | {entry['host']} | {entry.get('host_live_site', '—')} | {entry.get('non_operative', '—')} "
            f"| {entry['all']} | {entry['role']} | {entry['checked']} |"
        )
    live = counts.get("host_cross_references_live_site")
    lines.extend(
        [
            "",
            f"Host cross-references (`intref`, `extref`, `leg-title`): {counts['host_cross_references']}"
            + (f" ({live} from live sites)." if live is not None else ".")
            + (f" Non-operative: {counts['non_operative_cross_references']}."
               if "non_operative_cross_references" in counts else ""),
            "",
        ]
    )
    return lines


def _denominator_tables(counts: dict | None) -> list[str]:
    """The totals of counts.json (``nzlaw.counts``) as tables: references
    parsed by element, the host ones by kind of site, the non-host ones by
    the block that excludes them, and what each checked reference came to
    (backlog B8)."""

    if not counts or "totals" not in counts:
        return []
    totals = counts["totals"]
    by_element = totals.get("by_element", {})
    results = totals.get("results", {})
    kinds = [kind for kind, value in by_element.items() if value["total"]]
    if not kinds:
        return []
    lines = [
        f"Denominators from {COUNTS_FILE}, over the {totals.get('instruments', 0)} loaded instruments: references "
        "parsed by element, how many are host text, how many are excluded as non-host, and how many got a "
        "result. A host `intref`, `extref`, `leg-title` or `term` gets exactly one result; every "
        "`amending-provision` link gets one, host or not; the other elements get none (no check reads them).",
        "",
        "| Element | Parsed | Host | Excluded (non-host) | Results |",
        "|---|---|---|---|---|",
    ]
    for kind in kinds:
        value = by_element[kind]
        lines.append(f"| `{kind}` | {value['total']} | {value['host']} | {value['nonhost']} "
                     f"| {sum(results.get(kind, {}).values())} |")
    lines.append("")
    site = totals.get("host_by_site_kind", {})
    site_kinds = [name for name in SITE_KINDS if any(name in row for row in site.values())]
    site_kinds += sorted({name for row in site.values() for name in row} - set(site_kinds))
    if site_kinds:
        columns = [kind for kind in kinds if kind in site]
        lines += ["Host references by the kind of site that holds them (counts.json `site_kinds`):", "",
                  "| Site | " + " | ".join(f"`{kind}`" for kind in columns) + " |",
                  "|---|" + "---|" * len(columns)]
        lines += [f"| {name} | " + " | ".join(str(site[kind].get(name, 0)) for kind in columns) + " |"
                  for name in site_kinds]
        lines.append("")
    blocks = totals.get("nonhost_by_block", {})
    block_names = sorted({name for row in blocks.values() for name in row})
    if block_names:
        columns = [kind for kind in kinds if kind in blocks]
        lines += ["References excluded as non-host, by the block that excludes them (counts.json `blocks`):", "",
                  "| Block | " + " | ".join(f"`{kind}`" for kind in columns) + " |",
                  "|---|" + "---|" * len(columns)]
        lines += [f"| {name} | " + " | ".join(str(blocks[kind].get(name, 0)) for kind in columns) + " |"
                  for name in block_names]
        lines.append("")
    if results:
        lines += ["What each checked reference came to (counts.json `results`):", ""]
        lines += [f"- `{kind}`: " + "; ".join(f"{name} {number}" for name, number in
                                              sorted(found.items(), key=lambda item: (-item[1], item[0])))
                  for kind, found in results.items()]
        lines.append("")
    return lines


def _provision_counts(counts: dict | None, non_operative: dict | None) -> list[str]:
    """Provisions read, and the non-operative class counted apart."""

    if counts is None:
        return []
    lines = [
        "## Provisions read, by kind",
        "",
        "| Element | Host | Non-operative | Other non-host | All |",
        "|---|---|---|---|---|",
    ]
    for kind, entry in counts["by_kind"].items():
        lines.append(f"| `{kind}` | {entry['host']} | {entry['non_operative']} | {entry['other_non_host']} "
                     f"| {entry['all']} |")
    lines.append(f"| all | {counts['host']} | {counts['non_operative']} | {counts['other_non_host']} "
                 f"| {counts['all']} |")
    lines.append("")
    if non_operative is None:
        return lines
    checks = non_operative["if_read_as_host"]["checks"]
    lines.extend([
        "## Non-operative matter",
        "",
        non_operative["note"],
        "",
        f"Instruments with non-operative matter: {non_operative['instruments']}.",
        "",
        "| Block | Provisions | References |",
        "|---|---|---|",
    ])
    for block in non_operative["blocks"]:
        lines.append(f"| `{block}` | {non_operative['provisions_by_block'].get(block, 0)} "
                     f"| {non_operative['references_by_block'].get(block, 0)} |")
    lines.append(f"| all | {non_operative['provisions']} | {non_operative['references']} |")
    lines.extend(["", "Read alone, as if it were host text:", ""])
    for name, number in checks.items():
        lines.append(f"- `{name}`: {number}")
    lines.append(f"- history notes on its provisions: {non_operative['if_read_as_host']['history_notes_on_provisions']}")
    lines.append("")
    return lines


SUBDIVISION_NOTE = (
    "Subsections, paragraphs and subparagraphs have no ids, so a link names them only in its words: "
    "`section 14(2)(b)` links to section 14. The designation after the target's own label is read from "
    "the link text and looked up in the target provision's labels (`nzlaw.subdiv`). One row per "
    "designation: a list or range gives several, and only the two ends of a range are looked up. "
    "A finding is a designation the provision does not have (absent) or whose subdivision is repealed "
    "or expired. Mechanical: computed from link text and extracted structure, not a Lean claim, and a "
    "reading of the words could disagree."
)
SUBDIVISION_READINGS_NOTE = (
    "Read with a level the words leave out, so listed apart and not counted as findings: `under (N)`, "
    "a designation such as `(a)` of a provision whose one `(a)` is in subsection (N), and `implicit (1)`, "
    "`(1)(a)` of a provision with no subsection (1) but an `(a)` straight under it."
)


def _subdivision_lines(report: dict) -> list[str]:
    counts = report.get("subdivision_counts")
    if counts is None:
        return []
    read = counts["references_read"]
    statuses = list(next(iter(read.values())))
    lines = [
        "## References below section level",
        "",
        SUBDIVISION_NOTE,
        "",
        "References read (host `intref` and `extref` whose target is a live or not-yet-in-force section in a "
        "loaded instrument):",
        "",
        "| Reference | " + " | ".join(statuses) + " |",
        "|---|" + "---|" * len(statuses),
    ]
    lines += [f"| {scope} | " + " | ".join(str(read[scope][status]) for status in statuses) + " |"
              for scope in read]
    outcomes = sorted({key for form in counts["designations"].values() for key in form})
    if outcomes:
        lines += [
            "",
            "Designations read, by form and outcome:",
            "",
            "| Form | " + " | ".join(outcomes) + " |",
            "|---|" + "---|" * len(outcomes),
        ]
        lines += [f"| {form} | " + " | ".join(str(values.get(key, 0)) for key in outcomes) + " |"
                  for form, values in counts["designations"].items()]
    else:
        lines += ["", "Designations read: none."]
    lines.append("")
    if counts.get("not_looked_up"):
        lines += [f"Not looked up (no label tree for the target): {counts['not_looked_up']}.", ""]
    lines += [f"Findings: {counts['findings']} designations in {counts['references_with_findings']} references.", ""]
    lines += [f"- {_subdivision_line(row)}{_label(row)}" for row in report.get("subdivision_refs", [])] or ["None."]
    lines += ["", "### Read with a missing or implicit subsection", "", SUBDIVISION_READINGS_NOTE, ""]
    lines += ([f"- {_subdivision_line(row)}{_label(row)}" for row in report.get("subdivision_readings", [])]
              or ["None."])
    lines.append("")
    return lines


def _subdivision_line(row: dict) -> str:
    if row["outcome"] == "absent":
        what = f"absent: {row['reason']}"
    elif row["outcome"] == "under (N)":
        what = f"under ({row['under']}), {row['subdivision_status']}"
    else:
        what = f"{row['outcome']}, {row['subdivision_status']}"
    site = "" if row.get("site_status", "live") == "live" else f", from {row['site_status']} text"
    return (f"`{row['instrument_id']}` `{row['site']}` → `{row['target_id']}` ({row['scope']}{site}) "
            f"“{clean(row['text'])}”: {row['designation']} ({row['form']}) {what}")


def _section(title: str, rows: list[dict], render, note: str | None = None) -> list[str]:
    lines = [f"## {title}", ""]
    if note:
        lines.extend([note, ""])
    if not rows:
        lines.append("None.")
        lines.append("")
        return lines
    for row in rows:
        lines.append(f"- {render(row)}{_label(row)}")
    lines.append("")
    return lines


def _label(row: dict) -> str:
    """The row's evidence label (``nzlaw.evidence``), printed after it: the
    theorem for a proved row."""

    if row["evidence"] == PROVED:
        return f" — proved (`{row['lean_theorem']}`)"
    return f" — {row['evidence']}"


def _ref_line(row: dict) -> str:
    document = f" in `{row['document']}`" if row.get("document") else ""
    holder = f", held by `{row['holder']}`" if row.get("holder") and row["holder"] != row.get("document") else ""
    if row.get("holder_work_id"):
        holder += f" (`{row['holder_work_id']}`"
        element = row.get("holder_element")
        if element:
            holder += f", {element['class']} {element['kind']}, {element['status']}"
        holder += ")"
    named = row.get("named_instrument")
    if named:
        holder += f", named by {named['evidence']}: {named['identifier']}"
        if named.get("work_id"):
            holder += f" (`{named['work_id']}`, {named.get('status')})"
    elif row.get("unresolved"):
        holder += ", unresolved"
    if row.get("holders"):
        holder += ", held by " + ", ".join(f"`{item}`" for item in row["holders"])
    return (
        f"`{row['instrument_id']}` `{row['site']}` → `{row['target_id']}`"
        f"{document} ({row['scope']}, {row['reason']}{holder})"
    )


def _chain_line(row: dict) -> str:
    where = f"`{row['instrument_id']}` `{row['holder_path']}`"
    if row["check"] == "not-monotone":
        dates = ", ".join(item["note_date"] for item in row["notes"])
        return f"{where} {row['check']}: {row['amended_provision']}: {dates}"
    bits = []
    if row.get("note_id"):
        bits.append(f"note `{row['note_id']}`")
    if "note_date" in row:
        bits.append(row["note_date"] or "no date")
    if row.get("compared_date") not in (None, row.get("note_date")):
        event = f", event {row['event']}" if row.get("event") else ""
        bits.append(f"compared {row['compared_date']}{event}")
    for key in ("amending_assent_date", "amending_signature_date", "version_as_at", "named_path", "deletion_status",
                "notes_above"):
        if row.get(key) is not None:
            bits.append(f"{key.replace('_', ' ')} {row[key]}")
    text = f" — {row['excerpt'][:160]}" if row.get("excerpt") else ""
    return f"{where} {row['check']} ({', '.join(bits)}){text}"


def _dup_line(row: dict) -> str:
    ids = ", ".join(f"`{ident or '(no id)'}`" for ident in row["ids"])
    scope = row.get("scope")
    within = f" (numbering scope `{scope}`)" if scope and scope != row["path"] else ""
    lang = f", `{row['lang']}`" if row.get("lang") else ""
    kind = f" — {row['kind']}" if row.get("kind") else ""
    cascade = ""
    if row.get("cascade"):
        cascade = f"; {len(row['cascade'])} labels under it collide as a result: " + ", ".join(
            f"`{path}`" for path in row["cascade"][:8]
        ) + (" …" if len(row["cascade"]) > 8 else "")
    return (
        f"`{row['instrument_id']}` context `{row['ctx']}`{lang} path `{row['path']}`{within}: {ids}{kind}{cascade}"
    )


def _id_line(row: dict) -> str:
    sites = ", ".join(f"`{site}`" for site in row["sites"])
    return f"`{row['instrument_id']}` id `{row['id']}` at {sites}"


def write_report(instruments: list[dict], out_dir: Path, corpus=None, parity: dict | None = None,
                 refusals: dict | None = None, refusals_source: str | None = None) -> tuple[Path, Path]:
    """Write report.json, report.md and counts.json (the per-instrument
    denominators, ``nzlaw.counts``) to ``out_dir``. Returns the first two."""

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report = build_report(instruments, corpus, parity, refusals, refusals_source)
    counts = report.pop("counts")
    json_path = out_dir / "report.json"
    md_path = out_dir / "report.md"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    md_path.write_text(render_markdown(report, counts), encoding="utf-8")
    (out_dir / COUNTS_FILE).write_text(dump_counts(counts), encoding="utf-8")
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
