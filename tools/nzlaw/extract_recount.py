"""Recount the report's reference findings from a canonical extract alone.

The defect report (``tools/report.py`` with a corpus index) reads the
normalized JSON of every instrument. Version 2 of the canonical extract
(docs/EXTRACT-FORMAT.md) did not carry the facts about a reference's target
that the report reads: whether the element a reference names is one a host
reference may land on, the status it inherits, the instrument's status, and
the citation around an extref. Version 3 does. This module reads a version
3 extract once, in stream order, one file at a time, and counts what the
report counts for its reference findings, with no XML and no normalized
JSON.

It is a second implementation of the report's rules (``nzlaw.faults``:
``CorpusIndex``, ``resolve_instrument``, ``defect_lists``, ``summary``,
``reference_counts``, ``non_operative_counts``), written from the extract's
rows. It imports nothing from the report's code; the reason strings it
shares with the report are checked to be the report's own by
``tests/test_extract_recount.py``.

What the recount mirrors: the report over the files the extract read, with
a corpus index of the same files, on PCO input (``tools/ingest.py
--classification pco``), which is how the corpus report is run. It refuses
an extract with a refused file (the report's corpus index still reads the
ids of a refused file; the extract does not hold them) and one whose read
files share a root id (ingest refuses the second as a collision).

What it reproduces, under the report's own names (``comparable``):

* ``summary``: the length of each reference list (dangling, repealed and
  expired targets, repealed instruments, type mismatches, unverified
  external references) and of the defined-term faults; each reference
  list by kind of reference and by the status of the citing site;
  ``references_with_findings``; unverified references by reason;
  ``host_id_clashes``; and the same counts over live sites;
* ``list_lengths``: the lists above, ``shared_ids`` and ``duplicate_ids``;
* ``reference_counts``: references by element kind (all, host, host from
  live sites, non-operative) and the cross-reference totals;
* ``non_operative.if_read_as_host.checks``: what the same checks find
  when they read non-operative matter alone, as if it were host text.

What it does not: the reason on each row below the list level (it needs
the name of the block around a target that is not host text), designations
below section level, amendment links and chains, duplicate labels, te reo
parity, coverage warnings and the unresolved count of unverified
references (it needs history links and the corpus manifest). The extract
holds no text, and none of these are its target facts.

Memory: the id index (one entry per distinct id: the files that hold it,
the class of each copy, and the status of the first copy a reference may
land on) and the external references, resolved after the last file so that
a reference to a later file resolves. On the corpus that is under 1 GiB
(docs/EXTRACT-FORMAT.md, version 3).

Structural checks only, not legal advice.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from nzlaw.extract_format import NOTICE, iter_rows

FORMAT = "nzlaw-extract-recount"
FORMAT_VERSION = 1
NEEDED_VERSION = 3

# The report's lists (nzlaw.faults: REFERENCE_FINDINGS, ROW_LISTS).
REFERENCE_FINDINGS = ("dangling_refs", "repealed_provision_refs", "expired_provision_refs",
                      "repealed_instrument_refs", "type_mismatch_refs")
UNVERIFIED = "external_unverified_refs"
TERM_FAULTS = "defined_term_faults"
ROW_LISTS = REFERENCE_FINDINGS + (UNVERIFIED,)
LISTS = ROW_LISTS + (TERM_FAULTS,)
# Why an external reference cannot be checked (nzlaw.faults.UNVERIFIED_REASONS).
IN_UNLOADED_INSTRUMENT = "target id in an unloaded corpus instrument"
NOWHERE = "target id nowhere in the corpus"
WEB_LINK = "web address, not a legislation id"
HOST_CLASH = "target id is a host target of several instruments"
UNVERIFIED_REASONS = (IN_UNLOADED_INSTRUMENT, NOWHERE, WEB_LINK, HOST_CLASH)
CROSS_REFERENCE_KINDS = ("intref", "extref", "leg-title")
INACTIVE_SITES = frozenset({"repealed", "expired"})
LIVE_STATUSES = frozenset({"live", "not-in-force"})
DEFINITION_KINDS = frozenset({"def-term", "def-para"})
PCO_ID = re.compile(r"^(?:DLM|LMS)[1-9][0-9]*$")
WEB_ADDRESS = re.compile(r"^https?://", re.IGNORECASE)

# One copy of an id in one file, packed in an int: the file's number, the
# class of the copy (decided by the file's first target row with the id, or
# its non-target rows if no target has it), and the status of the file's
# first target row with the id that a reference may land on (0: none).
HOST, NON_HOST, NON_TARGET = 0, 1, 2
STATUS_NAMES = (None, "live", "repealed", "expired", "not-in-force")
STATUS_CODES = {name: code for code, name in enumerate(STATUS_NAMES)}


def pack(file_number: int, copy_class: int, status: str | None) -> int:
    return (file_number << 5) | (copy_class << 3) | STATUS_CODES[status]


def file_of(copy: int) -> int:
    return copy >> 5


def class_of(copy: int) -> int:
    return (copy >> 3) & 3


def status_of(copy: int) -> str | None:
    return STATUS_NAMES[copy & 7]


class RecountError(Exception):
    """The extract cannot be recounted exactly (its version, a refused
    file, a repeated root id, a broken stream)."""


class Tally:
    """One reference at a time, counted the way the report's summary counts
    its rows: per list, by kind of reference and by citing site, each
    reference once across the finding lists, unverified ones by reason, and
    all of it again over live sites."""

    def __init__(self) -> None:
        self.lists = dict.fromkeys(LISTS, 0)
        self.by_kind = {name: Counter() for name in ROW_LISTS}
        self.by_site = {name: Counter() for name in ROW_LISTS}
        self.with_findings = 0
        self.by_reason = Counter()
        self.live_lists = dict.fromkeys(LISTS, 0)
        self.live_by_kind = {name: Counter() for name in ROW_LISTS}
        self.live_with_findings = 0
        self.live_by_reason = Counter()

    def add(self, scope: str, site: str, findings: tuple[str, ...], reason: str | None = None) -> None:
        live = site not in INACTIVE_SITES
        for name in findings:
            self.lists[name] += 1
            self.live_lists[name] += live
            if name in self.by_kind:
                self.by_kind[name][scope] += 1
                self.by_site[name][site] += 1
                if live:
                    self.live_by_kind[name][scope] += 1
        if any(name in REFERENCE_FINDINGS for name in findings):
            self.with_findings += 1
            self.live_with_findings += live
        if reason is not None:
            self.by_reason[reason] += 1
            if live:
                self.live_by_reason[reason] += 1

    @staticmethod
    def reasons(counts: Counter) -> dict[str, int]:
        found = dict.fromkeys(UNVERIFIED_REASONS, 0)
        for reason, number in counts.items():
            found[reason] = found.get(reason, 0) + number
        return found

    @staticmethod
    def tables(tables: dict[str, Counter]) -> dict[str, dict[str, int]]:
        return {name: dict(sorted(counts.items())) for name, counts in tables.items()}

    def summary(self) -> dict:
        return {
            **self.lists,
            "references_with_findings": self.with_findings,
            "by_reference_kind": self.tables(self.by_kind),
            "by_site_status": self.tables(self.by_site),
            "external_unverified_by_reason": self.reasons(self.by_reason),
            "live_sites": {
                **self.live_lists,
                "references_with_findings": self.live_with_findings,
                "by_reference_kind": self.tables(self.live_by_kind),
                "external_unverified_by_reason": self.reasons(self.live_by_reason),
            },
        }


class Recount:
    """Feed it each read file's rows (``add_file``), then ``finish``."""

    def __init__(self) -> None:
        # id -> one packed copy, or a tuple of them (one per file that holds it).
        self.index: dict[str, int | tuple[int, ...]] = {}
        self.roots: list[str] = []
        self.statuses: list[str] = []
        self.file_by_root: dict[str, int] = {}
        # External references (extref, leg-title), resolved once every file is read.
        self.pending: list[tuple] = []
        self.host = Tally()
        self.non_operative = Tally()
        self.reference_counts: dict[str, dict[str, int]] = {}
        self.duplicate_ids = 0

    def add_file(self, record: dict, rows: dict[str, list[dict]]) -> None:
        number = len(self.roots)
        root = record.get("root_id") or ""
        if root in self.file_by_root:
            raise RecountError(f"{record['file']}: root id {root!r} is also the root of another read file; "
                               "the report loads one instrument per id")
        self.file_by_root[root] = number
        self.roots.append(root)
        self.statuses.append(record["status"])
        # The file's ids. ``first_target`` and ``first_other`` hold the kind,
        # whether a reference may land there, and the status of the first
        # target and first non-target row of each id; ``landing`` the status
        # of the first target row a reference may land on.
        first_target: dict[str, tuple[str, bool, str]] = {}
        first_other: dict[str, tuple[str, bool, str]] = {}
        landing: dict[str, str] = {}
        seen = Counter()
        for row in rows.get("id", ()):
            ident = row["id"]
            seen[ident] += 1
            fact = (row["kind"], row["scope"] != "non-host", row["status"])
            if row["class"] == "target":
                first_target.setdefault(ident, fact)
                if fact[1]:
                    landing.setdefault(ident, row["status"])
            else:
                first_other.setdefault(ident, fact)
        self.duplicate_ids += sum(1 for count in seen.values() if count > 1)
        for ident in seen:
            if ident in first_target:
                copy = pack(number, HOST if first_target[ident][1] else NON_HOST, landing.get(ident))
            else:
                copy = pack(number, NON_TARGET, None)
            held = self.index.get(ident)
            self.index[ident] = copy if held is None else (held, copy) if isinstance(held, int) else held + (copy,)
        for ref in rows.get("ref", ()):
            kind = ref["kind"]
            site = ref["site_status"]
            entry = self.reference_counts.setdefault(kind, {"all": 0, "host": 0, "host_live_site": 0,
                                                            "non_operative": 0})
            entry["all"] += 1
            if ref["host"]:
                entry["host"] += 1
                entry["host_live_site"] += site not in INACTIVE_SITES
                tally = self.host
            elif ref["non_operative"]:
                entry["non_operative"] += 1
                tally = self.non_operative
            else:
                continue
            href = ref["href"] or ""
            if kind == "intref":
                # Against the citing instrument's own targets a reference may
                # land on: the first one with the id gives the status.
                status = landing.get(href) if href else None
                findings = (("dangling_refs",) if status is None else ("repealed_provision_refs",)
                            if status == "repealed" else ("expired_provision_refs",) if status == "expired" else ())
                tally.add("internal", site, findings)
            elif kind == "term":
                # Against the citing instrument's own elements: the first
                # target with the id, else the first non-target.
                element = (first_target.get(href) or first_other.get(href)) if href else None
                fine = (element is not None and element[0] in DEFINITION_KINDS and element[1]
                        and element[2] in LIVE_STATUSES)
                tally.add("defined-term", site, () if fine else (TERM_FAULTS,))
            elif kind in ("extref", "leg-title"):
                self.pending.append((number, tally is self.host, kind == "leg-title", site, href,
                                     tuple(ref["citation_titles"])))

    def copies(self, ident: str) -> tuple[int, ...]:
        held = self.index.get(ident)
        return () if held is None else (held,) if isinstance(held, int) else held

    def resolve_external(self, citing: int, act_citation: bool, href: str,
                         titles: tuple[str, ...]) -> tuple[tuple[str, ...], str | None]:
        """The lists an extref or Act citation is on, and why it is
        unverified if it is. By its id first: the one file holding a copy a
        reference may land on; with none, the first file in id order that
        holds any copy (the reference is then dangling unless that file
        also holds an addressable copy further on); several such files are a
        clash. An id no file holds names its instrument only through the
        one leg-title of the citation around it, when that is a read file's
        root id; otherwise it is malformed if it is not shaped like a PCO
        id, and unverified if it is."""

        if not href:
            return ("dangling_refs",), None
        if WEB_ADDRESS.match(href):
            return (UNVERIFIED,), WEB_LINK
        copies = self.copies(href)
        by_id = bool(copies)
        if copies:
            hosts = [copy for copy in copies if class_of(copy) == HOST]
            if len(hosts) > 1:
                return (UNVERIFIED,), HOST_CLASH
            chosen = hosts[0] if hosts else min(copies, key=lambda copy: self.roots[file_of(copy)])
            owner, status = file_of(chosen), status_of(chosen)
        else:
            cited = titles[0] if len(titles) == 1 and titles[0] else None
            if cited is not None and cited in self.file_by_root:
                owner, status = self.file_by_root[cited], None
            elif not PCO_ID.match(href):
                return ("dangling_refs",), None
            else:
                return (UNVERIFIED,), NOWHERE
        if status is None:
            return ("dangling_refs",), None
        findings = []
        if act_citation:
            if href != self.roots[owner]:
                findings.append("type_mismatch_refs")
        elif by_id and owner == citing:
            findings.append("type_mismatch_refs")
        if status == "repealed":
            findings.append("repealed_provision_refs")
        elif status == "expired":
            findings.append("expired_provision_refs")
        if self.statuses[owner] == "repealed":
            findings.append("repealed_instrument_refs")
        return tuple(findings), None

    def finish(self) -> dict:
        for citing, host, act_citation, site, href, titles in self.pending:
            findings, reason = self.resolve_external(citing, act_citation, href, titles)
            tally = self.host if host else self.non_operative
            tally.add("act-citation" if act_citation else "external", site, findings, reason)
        self.pending = []
        shared = clashes = 0
        for held in self.index.values():
            if not isinstance(held, int):
                shared += 1
                clashes += sum(1 for copy in held if class_of(copy) == HOST) > 1
        summary = {**self.host.summary(), "host_id_clashes": clashes}
        by_kind = dict(sorted(self.reference_counts.items()))
        return {
            "summary": summary,
            "list_lengths": {**self.host.lists, "shared_ids": shared, "duplicate_ids": self.duplicate_ids},
            "reference_counts": {
                "by_kind": by_kind,
                "host_cross_references": sum(by_kind.get(kind, {}).get("host", 0) for kind in CROSS_REFERENCE_KINDS),
                "host_cross_references_live_site": sum(by_kind.get(kind, {}).get("host_live_site", 0)
                                                       for kind in CROSS_REFERENCE_KINDS),
                "non_operative_cross_references": sum(by_kind.get(kind, {}).get("non_operative", 0)
                                                      for kind in CROSS_REFERENCE_KINDS),
            },
            "non_operative": {"if_read_as_host": {"checks": dict(self.non_operative.lists)}},
        }


def recount(source: Path) -> dict:
    """Recount an extract (a manifest, a directory of shards or one
    .jsonl[.gz] file). Raises ``RecountError`` when it cannot be exact."""

    header = None
    tally = Recount()
    files = 0
    current: str | None = None
    record: dict | None = None
    rows: dict[str, list[dict]] = {}

    def close() -> None:
        nonlocal files
        if current is None:
            return
        if record is None:
            raise RecountError(f"{current}: rows with no file record first")
        files += 1
        if not record.get("accepted"):
            raise RecountError(f"{current} was refused ({', '.join(record.get('reasons') or [])}); the report's "
                               "corpus index reads its ids, the extract does not hold them, so a recount from the "
                               "extract alone cannot be exact")
        tally.add_file(record, rows)

    for row in iter_rows(source):
        kind = row.get("type")
        if kind == "header":
            if header is not None or current is not None:
                raise RecountError("the header is not the first line, or not the only one")
            header = row
            if row.get("format") != "nzlaw-extract" or row.get("version") != NEEDED_VERSION:
                raise RecountError(f"the extract is format version {row.get('version')!r}; a recount from the "
                                   f"extract alone needs version {NEEDED_VERSION} (its target facts): write it with "
                                   "tools/extract.py")
            continue
        if header is None:
            raise RecountError("the first line is not a header")
        name = row.get("file")
        if name != current:
            if current is not None and (name is None or name <= current):
                raise RecountError(f"files out of order: {name!r} after {current!r}")
            close()
            current, record, rows = name, None, {}
            if kind != "file":
                raise RecountError(f"{name}: the first row is not its file record")
            record = row
            continue
        if kind == "file":
            raise RecountError(f"{name}: two file records")
        rows.setdefault(kind, []).append(row)
    close()
    if header is None:
        raise RecountError("no header")
    if header.get("corpus_files") != files:
        raise RecountError(f"the header says {header.get('corpus_files')} files, the extract has {files}")
    counts = tally.finish()
    return {
        "format": FORMAT,
        "version": FORMAT_VERSION,
        "extract": {key: header.get(key) for key in ("format", "version", "parser", "parser_revision",
                                                       "corpus_files")},
        **counts,
        "notice": NOTICE,
    }


# Comparing a recount with a report.

SUMMARY_KEYS = LISTS + ("references_with_findings", "host_id_clashes", "external_unverified_by_reason")
SUMMARY_TABLES = ("by_reference_kind", "by_site_status")
LIVE_KEYS = LISTS + ("references_with_findings", "external_unverified_by_reason")
LIST_LENGTH_KEYS = LISTS + ("shared_ids", "duplicate_ids")
REFERENCE_COUNT_FIELDS = ("all", "host", "host_live_site", "non_operative")
REFERENCE_COUNT_TOTALS = ("host_cross_references", "host_cross_references_live_site",
                          "non_operative_cross_references")


def comparable(document: dict) -> dict:
    """The counts a recount gives, read from a recount, a full report.json
    or a committed report-summary.json, in one shape. A report-summary has
    no ``non_operative`` section, so it is left out there."""

    summary = document["summary"]
    live = summary["live_sites"]
    lengths = document.get("list_lengths")
    if lengths is None:
        lengths = {key: len(value) for key, value in document.items() if isinstance(value, list)}
    counts = document["reference_counts"]
    out = {
        "summary": {
            **{key: summary[key] for key in SUMMARY_KEYS},
            **{table: {name: summary[table][name] for name in ROW_LISTS} for table in SUMMARY_TABLES},
            "live_sites": {
                **{key: live[key] for key in LIVE_KEYS},
                "by_reference_kind": {name: live["by_reference_kind"][name] for name in ROW_LISTS},
            },
        },
        "list_lengths": {key: lengths[key] for key in LIST_LENGTH_KEYS},
        "reference_counts": {
            "by_kind": {kind: {field: entry[field] for field in REFERENCE_COUNT_FIELDS}
                        for kind, entry in counts["by_kind"].items()},
            **{key: counts[key] for key in REFERENCE_COUNT_TOTALS},
        },
    }
    if "non_operative" in document:
        checks = document["non_operative"]["if_read_as_host"]["checks"]
        out["non_operative"] = {"if_read_as_host": {"checks": {name: checks[name] for name in LISTS}}}
    return out


def canonical(value) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def differences(a, b, path: str = "") -> list[str]:
    """Where two JSON values differ, as paths."""

    if isinstance(a, dict) and isinstance(b, dict):
        found = []
        for key in sorted(set(a) | set(b)):
            where = f"{path}.{key}" if path else str(key)
            if key not in a or key not in b:
                found.append(f"{where}: only in {'the report' if key in b else 'the recount'}")
            else:
                found.extend(differences(a[key], b[key], where))
        return found
    if a != b or type(a) is not type(b):
        return [f"{path}: recount {a!r}, report {b!r}"]
    return []


def compare(recount_counts: dict, report: dict) -> dict:
    """The recount against a report: the sections compared, whether the
    canonical bytes of each side's counts are equal, and where they differ."""

    mine, theirs = comparable(recount_counts), comparable(report)
    if "non_operative" not in theirs:
        mine.pop("non_operative", None)
    a, b = canonical(mine), canonical(theirs)
    return {
        "sections": sorted(theirs),
        "equal": a == b,
        "bytes": len(b),
        "differences": differences(mine, theirs),
    }
