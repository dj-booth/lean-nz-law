"""Coverage warnings and "How to read this report" (backlog B8).

The warnings say what the checks could not see: instruments with no host
cross-reference (and why), host reference elements no check reads,
reference kinds the report has no description for, host references with no
result, deletion-status values outside the parser's table, and the ingest's
refusals. Each case below plants one and checks that it is counted, listed
and rendered; the fixture corpus gives the zero cases.
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import shutil
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import report as report_cli  # noqa: E402
from nzlaw import DISCLAIMER  # noqa: E402
from nzlaw.coverage import HOW_TO_READ, NO_CROSS_CLASSES, deletion_census  # noqa: E402
from nzlaw.evidence import problems  # noqa: E402
from nzlaw.generate import load_instruments  # noqa: E402
from nzlaw.report import build_report, render_markdown  # noqa: E402

NORMALIZED = ROOT / "fixtures" / "synthetic" / "normalized"
HOST = "DLM-SYN-HOST"


def instruments() -> list[dict]:
    return load_instruments(NORMALIZED)


def with_host_refs_as(kind: str) -> list[dict]:
    """The fixtures, with every host cross-reference of the host Act made a
    reference of ``kind`` (an Arbortext link, say): the markup a check does
    not read, standing where a cross-reference would."""

    documents = instruments()
    for document in documents:
        if document["id"] == HOST:
            for ref in document["refs"]:
                if ref["host"] and ref["kind"] in ("intref", "extref", "leg-title"):
                    ref["kind"] = kind
    return documents


REFUSALS = {
    "kind": "ingest-refusals",
    "summary": {
        "files_read": 6, "normalized": 3, "refused": 3,
        "refused_by_reason": {"not-well-formed": 1, "unread-href": 1, "unseen-value": 1},
        "refused_files_by_element": {}, "refused_files_by_attribute": {},
    },
    "refusals": [
        {"file": "a.xml", "reason": "unread-href", "elements": ["widget"], "attributes": ["href"], "id": "X1",
         "message": "<widget href=...>: an href on an element not read as a reference",
         "reasons": [{"reason": "unread-href", "elements": ["widget"], "attributes": ["href"], "id": "X1",
                      "message": "m"}]},
        {"file": "b.xml", "reason": "unseen-value", "elements": ["prov"], "attributes": ["deletion-status=withdrawn"],
         "id": "X2", "message": "<prov deletion-status='withdrawn'>: unseen value"},
        {"file": "c.xml", "reason": "not-well-formed", "elements": [], "attributes": [], "id": None,
         "message": "mismatched tag"},
    ],
}


class FixtureCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = build_report(instruments())
        cls.section = cls.report["coverage"]
        cls.text = render_markdown(cls.report)

    def test_zero_host_instruments_are_listed_with_their_class(self):
        summary = self.section["summary"]
        # The other two fixture Acts hold no reference at all.
        self.assertEqual(summary["instruments_without_host_references"], 2)
        self.assertEqual(summary["instruments_without_host_cross_references"], 2)
        rows = self.section["instruments_without_host_cross_references"]
        self.assertEqual([row["instrument_id"] for row in rows], ["DLM-SYN-OTHER", "DLM-SYN-REPEALED"])
        self.assertEqual({row["class"] for row in rows}, {"no-reference-parsed"})
        self.assertEqual({row["evidence"] for row in rows}, {"mechanical"})
        self.assertEqual(summary["instruments_without_host_cross_references_by_class"],
                         {"arbortext-links": 0, "other-host-references": 0, "non-host-references-only": 0,
                          "no-reference-parsed": 2})
        self.assertEqual(sum(summary["instruments_without_host_cross_references_by_host_provisions"].values()), 2)
        self.assertEqual(problems(self.report), [])

    def test_the_zero_cases(self):
        summary = self.section["summary"]
        self.assertEqual(summary["unknown_reference_kinds"], [])
        self.assertEqual(summary["host_references_no_check_reads"], {})
        self.assertEqual({kind: value["without_a_result"]
                          for kind, value in summary["host_references_without_a_result"].items()},
                         {"intref": 0, "extref": 0, "leg-title": 0, "term": 0})
        self.assertEqual(summary["host_references_without_a_result"]["intref"]["host"], 7)
        self.assertEqual(summary["deletion_status"]["unknown"], 0)
        self.assertEqual(summary["ingest_refusals"]["status"], "not given")
        self.assertIn("each has exactly one result.", self.text)
        self.assertIn("- Ingest refusals: not counted: no refusal list", self.text)

    def test_header_and_section_order(self):
        lines = self.text.splitlines()
        self.assertEqual(lines[0], "# Defect report")
        self.assertEqual(lines[2], f"**{DISCLAIMER}**")
        self.assertTrue(DISCLAIMER.startswith(
            "Structural checks of published text. Not legal advice. Not an official version"))
        order = [self.text.index(heading) for heading in
                 ("## How to read this report", "## Coverage warnings", "## Summary", "## References read, by kind",
                  "Denominators from counts.json")]
        self.assertEqual(order, sorted(order))
        for line in HOW_TO_READ:
            self.assertIn(line, lines)
        self.assertNotRegex(self.text.lower(), r"law is wrong|error in the law")

    def test_denominator_tables_reconcile_with_counts(self):
        totals = self.report["counts"]["totals"]
        for kind, value in totals["by_element"].items():
            if not value["total"]:
                continue
            got = sum(totals["results"].get(kind, {}).values())
            self.assertIn(f"| `{kind}` | {value['total']} | {value['host']} | {value['nonhost']} | {got} |",
                          self.text)
        self.assertIn("| labelled | 5 | 7 |", self.text)
        self.assertIn("| history | 1 | 1 |", self.text)


class PlantedCoverageTests(unittest.TestCase):
    def test_arbortext_links_in_place_of_cross_references(self):
        report = build_report(with_host_refs_as("atidlm:link"))
        summary = report["coverage"]["summary"]
        rows = {row["instrument_id"]: row for row in report["coverage"]["instruments_without_host_cross_references"]}
        self.assertEqual(rows[HOST]["class"], "arbortext-links")
        self.assertEqual(rows[HOST]["host_references_by_element"], {"atidlm:link": 12})
        self.assertEqual(summary["instruments_without_host_cross_references"], 3)
        self.assertEqual(summary["instruments_without_host_references"], 2)
        self.assertEqual(summary["host_references_no_check_reads"]["atidlm:link"]["host"], 12)
        self.assertEqual(summary["host_references_no_check_reads"]["atidlm:link"]["instruments"], 1)
        self.assertEqual(summary["unknown_reference_kinds"], [])
        text = render_markdown(report)
        self.assertIn(f"| {NO_CROSS_CLASSES['arbortext-links']} | 1 |", text)
        self.assertIn("`atidlm:link` 12, in 1 instruments", text)

    def test_unknown_reference_kind(self):
        report = build_report(with_host_refs_as("mystery-link"))
        summary = report["coverage"]["summary"]
        self.assertEqual(summary["unknown_reference_kinds"], ["mystery-link"])
        self.assertEqual(summary["host_references_no_check_reads"]["mystery-link"]["role"], "unknown")
        row = next(row for row in report["coverage"]["instruments_without_host_cross_references"]
                   if row["instrument_id"] == HOST)
        self.assertEqual(row["class"], "other-host-references")
        self.assertIn("kinds this report has no description for: `mystery-link`; not checked.",
                      render_markdown(report))

    def test_deletion_status_outside_the_table(self):
        documents = instruments()
        host = next(document for document in documents if document["id"] == HOST)
        host["provisions"][0]["deletion_status"] = "withdrawn"
        host["provisions"][1]["body_deletion_status"] = "repealed"
        census = deletion_census(documents)
        self.assertEqual(len(census["unknown"]), 1)
        self.assertEqual(census["unknown"][0]["value"], "withdrawn")
        self.assertEqual(census["unknown"][0]["list"], "provisions")
        self.assertEqual(census["values"]["provision_bodies"], {"repealed": 1})
        self.assertEqual(census["values"]["provisions"]["withdrawn"], 1)
        report = build_report(documents)
        self.assertEqual(report["coverage"]["summary"]["deletion_status"]["unknown"], 1)
        self.assertEqual(report["coverage"]["unknown_deletion_statuses"][0]["evidence"], "mechanical")
        text = render_markdown(report)
        self.assertIn("): 1.", text)
        self.assertIn("deletion_status='withdrawn' — mechanical", text)

    def test_host_reference_without_a_result(self):
        report = build_report(instruments())
        counts = copy.deepcopy(report["counts"])
        counts["totals"]["results"]["intref"]["live target"] -= 1
        from nzlaw.coverage import coverage_warnings, markdown
        section = coverage_warnings(counts, report["reference_counts"], deletion_census(instruments()))
        self.assertEqual(section["summary"]["host_references_without_a_result"]["intref"]["without_a_result"], 1)
        self.assertIn("some have no result: `intref` 1.", "\n".join(markdown(section)))

    def test_refusals_are_counted_by_reason(self):
        report = build_report(instruments(), refusals=REFUSALS, refusals_source="norm.refusals.json")
        section = report["coverage"]
        refusals = section["summary"]["ingest_refusals"]
        self.assertEqual(refusals["status"], "read")
        self.assertEqual((refusals["files_read"], refusals["normalized"], refusals["refused"]), (6, 3, 3))
        self.assertEqual(refusals["refused_for_reference_like_markup"], 1)
        self.assertEqual(refusals["refused_for_deletion_status"], 1)
        self.assertEqual([row["file"] for row in section["refused_files"]], ["a.xml", "b.xml", "c.xml"])
        self.assertEqual({row["evidence"] for row in section["refused_files"]}, {"mechanical"})
        self.assertEqual(problems(report), [])
        text = render_markdown(report)
        self.assertIn("- Ingest refusals (norm.refusals.json): 6 files read, 3 normalized, 3 refused", text)
        self.assertIn("  - Refused: `b.xml` (unseen-value)", text)


class CommandLineTests(unittest.TestCase):
    def test_refusal_list_beside_the_source_is_read(self):
        with TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            source = tmp / "norm"
            shutil.copytree(NORMALIZED, source)
            self.assertIsNone(report_cli.default_refusals(source))
            (tmp / "norm.refusals.json").write_text(json.dumps(REFUSALS), encoding="utf-8")
            self.assertEqual(report_cli.default_refusals(source), tmp / "norm.refusals.json")
            out = tmp / "out"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(report_cli.main([str(source), "-o", str(out)]), 0)
            report = json.loads((out / "report.json").read_text(encoding="utf-8"))
            refusals = report["coverage"]["summary"]["ingest_refusals"]
            # The name only: no path of this machine goes into the report.
            self.assertEqual(refusals["file"], "norm.refusals.json")
            self.assertEqual(refusals["refused"], 3)
            self.assertNotIn(str(tmp), (out / "report.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
