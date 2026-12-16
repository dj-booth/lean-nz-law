"""Evidence labels on report rows (backlog B3; docs/EVIDENCE-LABELS.md).

Every row of the defect report carries ``evidence``, which says how its
claim is established:

``proved``
    The row is an entry of a fault list that a theorem of its instrument's
    generated check module states (``tools/nzlaw/generate.py``, from the
    same normalized JSON and the same corpus index). ``lean_theorem`` names
    the theorem, for example ``dlmSynHost_int_dangling``, and
    ``lean_target`` is the target as the theorem states it (``instrument
    id#target id`` for an external reference, the instrument id for a
    repealed instrument). The kernel checks the theorem (``decide +kernel``)
    when the module builds: ``lake build`` for the committed fixtures,
    ``docs/review/bench_pilot.py`` and ``docs/review/bench_corpus.py`` for
    the pilot and the corpus. The report itself runs no Lean.
``mechanical``
    Computed by deterministic code from the extracted XML, and not stated
    as a Lean theorem.
``reading-based``
    Depends on reading the words around a reference or provision (for
    example, whether a reference to a repealed provision is a savings
    clause or stale text). The report has no such rows; hand-check verdicts
    in ``results/review`` are reading-based.

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import re

PROVED = "proved"
MECHANICAL = "mechanical"
READING = "reading-based"
LABELS = (PROVED, MECHANICAL, READING)

# The fault lists a generated check module states as theorems
# (``generate.INT_LISTS`` and ``generate.EXT_LISTS``): the theorem's
# suffix, after the instrument's Lean name.
THEOREM_KEYS = ("int_dangling", "int_repealed", "int_expired",
                "ext_dangling", "ext_repealed", "ext_expired", "ext_repealed_instr")

# Every list of rows in report.json: top-level lists, and lists inside a
# section (path from the top).
ROW_LISTS = (
    "dangling_refs", "external_unverified_refs", "repealed_provision_refs", "expired_provision_refs",
    "repealed_instrument_refs", "type_mismatch_refs", "defined_term_faults", "subdivision_refs",
    "subdivision_readings", "amendment_faults", "amendment_chain_findings", "duplicate_labels",
    "duplicate_ids", "shared_ids",
)
NESTED_ROW_LISTS = (
    ("amendment_chains", "format_variants"),
    ("amendment_chains", "undetermined"),
    # Backlog B7: counted, not faults (``faults.amendment_links``).
    ("amendment_chains", "own_instrument_links"),
    ("amendment_chains", "format_variants_outside"),
    ("te_reo_parity", "findings"),
    ("te_reo_parity", "undetermined"),
    # Backlog B8: coverage warnings, not findings (``nzlaw.coverage``).
    ("coverage", "instruments_without_host_cross_references"),
    ("coverage", "unknown_deletion_statuses"),
    ("coverage", "refused_files"),
)
# Lists of objects inside a row: parts of that row, labelled by it.
ROW_PARTS = (
    ("amendment_chain_findings", "events"),
    ("amendment_chain_findings", "notes"),
    ("shared_ids", "copies"),
)

# What each list's rows are, for a list with no rows (the summary prints
# the counts by label when there are rows).
LIST_EVIDENCE = {
    "dangling_refs": "proved; mechanical for an external link with an empty or malformed id",
    "repealed_provision_refs": PROVED,
    "expired_provision_refs": PROVED,
    "repealed_instrument_refs": PROVED,
    "type_mismatch_refs": MECHANICAL,
    "external_unverified_refs": MECHANICAL,
    "defined_term_faults": MECHANICAL,
    "subdivision_refs": MECHANICAL,
    "subdivision_readings": MECHANICAL,
    "amendment_faults": MECHANICAL,
    "amendment_chain_findings": MECHANICAL,
    "duplicate_labels": MECHANICAL,
    "duplicate_ids": MECHANICAL,
    "shared_ids": MECHANICAL,
    "te_reo_parity_findings": MECHANICAL,
}


def module_name(instr_id: str) -> str:
    """The Lean module of an instrument (``Gen/Check/<module>.lean``)."""

    parts = re.findall(r"[A-Za-z0-9]+", instr_id)
    name = "".join(part[:1].upper() + part[1:].lower() for part in parts) or "Instr"
    if name[0].isdigit():
        name = "N" + name
    return name


def def_name(module: str) -> str:
    """The prefix of a module's definitions and theorems."""

    return module[:1].lower() + module[1:]


def lean_theorem(instr_id: str, key: str) -> str:
    if key not in THEOREM_KEYS:
        raise ValueError(f"no generated theorem {key!r}")
    return f"{def_name(module_name(instr_id))}_{key}"


def proved(row: dict, key: str, target: str) -> dict:
    """``row`` with the theorem of its instrument's check module that states
    it, and the target as the theorem states it."""

    return {**row, "evidence": PROVED, "lean_theorem": lean_theorem(row["instrument_id"], key),
            "lean_target": target}


def mechanical(row: dict) -> dict:
    return {**row, "evidence": MECHANICAL}


def all_mechanical(rows: list[dict]) -> list[dict]:
    return [mechanical(row) for row in rows]


def by_evidence(rows: list[dict]) -> dict[str, int]:
    """Rows by label, in ``LABELS`` order, labels with no rows left out."""

    counts = {label: 0 for label in LABELS}
    for row in rows:
        counts[row["evidence"]] += 1
    return {label: number for label, number in counts.items() if number}


def row_lists(report: dict) -> list[tuple[str, list]]:
    """Every list of rows in a report (or in ``defect_lists``' output), with
    its path."""

    found = [(name, report[name]) for name in ROW_LISTS if name in report]
    for section, name in NESTED_ROW_LISTS:
        rows = (report.get(section) or {}).get(name)
        if rows is not None:
            found.append((f"{section}/{name}", rows))
    return found


def problems(report: dict) -> list[str]:
    """Rows without a valid label, ``proved`` rows that do not name their
    theorem, and lists of objects that are neither a known row list nor a
    known part of a row. Empty when every row is labelled."""

    found = []
    for path, rows in row_lists(report):
        for number, row in enumerate(rows):
            label = row.get("evidence")
            if label not in LABELS:
                found.append(f"{path}[{number}]: evidence {label!r}")
            elif label == PROVED and not (row.get("lean_theorem") and isinstance(row.get("lean_target"), str)):
                # An empty target is a claim too: an intref with an empty
                # href is absent, and its theorem lists it with "".
                found.append(f"{path}[{number}]: proved without lean_theorem and lean_target")
    known = {name for name in ROW_LISTS} | {f"{section}/{name}" for section, name in NESTED_ROW_LISTS}
    parts = {f"{owner}/{name}" for owner, name in ROW_PARTS}

    def walk(node, path: str, owner: str | None) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, f"{path}/{key}" if path else key, owner)
        elif isinstance(node, list) and any(isinstance(item, dict) for item in node):
            if owner is not None and f"{owner}/{path.rsplit('/', 1)[-1]}" in parts:
                return
            if path not in known:
                found.append(f"{path}: a list of objects that is not a known row list")
                return
            for item in node:
                if isinstance(item, dict):
                    for key, value in item.items():
                        walk(value, key, path)

    for key, value in report.items():
        walk(value, key, None)
    return found
