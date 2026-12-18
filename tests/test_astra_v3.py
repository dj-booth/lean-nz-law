"""V3 projection, inherited facts, reference resolution and duplicate scope."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify import extract_v3 as v3, v3_check as check


def target(key, status="live", scope="host", kind="prov", cls="target"):
    return dict(type="id", id=key, status=status, scope=scope, kind=kind, **{"class": cls})


def link(href, kind="extref", *, site="live", host=True, titles=()):
    return dict(type="ref", kind=kind, href=href, host=host, non_operative=not host,
                site_status=site, citation_titles=titles)


def document(key, *rows, status="in-force"):
    return dict(root_id=key, status=status), [target(key, kind="act"), *rows]


class ExtractV3(unittest.TestCase):
    def test_projection_selective(self):
        row = dict(type="ref", site_status="live", non_operative=True, citation_titles=["a"])
        self.assertEqual(check.project(row, 1), dict(type="ref", site_status="live"))
        self.assertTrue(check.project(row, 2)["non_operative"])
        self.assertNotIn("citation_titles", check.project(row, 2))
        self.assertEqual(check.project(dict(type="header", version=3), 1)["version"], 1)
        self.assertEqual(check.project(dict(type="provision", status="expired"), 2)["status"], "expired")

    def test_xml_inheritance_and_citations(self):
        raw = ('<act id="a" stage="prospective-consolidation"><body deletion-status="spent">'
               '<prov id="p" skeleton="yes"><quote><part id="q"/></quote></prov>'
               '<citation><leg-title href="x"/><leg-title href="x"/><extref/></citation>'
               '<citation jurisdiction="au"><leg-title href="x"/><extref/></citation>'
               '<citation><leg-title href="y"/><citation/><extref/></citation></body></act>')
        status, ids, titles = check.xml_facts(ET.fromstring(raw))
        self.assertEqual(status, "not-in-force")
        self.assertEqual(ids, [("a", "live", "host"), ("p", "expired", "non-operative"),
                               ("q", "expired", "non-host")])
        self.assertEqual(titles, [[], [], ["x"], [], [], [], []])

    def test_multiple_findings_late_owner_and_excluded_copy(self):
        result = v3.recount([
            document("a", target("p", scope="non-host"), link("p", "leg-title", site="expired"),
                     link("p", "intref"), link("p", host=False), link("a")),
            document("b", target("p", "repealed", "non-operative"), status="repealed")])
        summary = result["summary"]
        self.assertEqual(summary["references_with_findings"], 3)
        self.assertEqual(summary["type_mismatch_refs"], 2)
        self.assertEqual(summary["repealed_instrument_refs"], 1)
        self.assertEqual(summary["by_site_status"]["repealed_provision_refs"], {"expired": 1})
        self.assertEqual(summary["live_sites"]["by_reference_kind"]["dangling_refs"], {"internal": 1})
        self.assertEqual(result["non_operative"]["if_read_as_host"]["checks"]["repealed_provision_refs"], 1)

    def test_absent_malformed_shared_and_ineligible_ids(self):
        result = v3.recount([
            document("a", target("DLM1"), target("DLM2", scope="non-host"), link("DLM1"), link("DLM2"),
                     link("DLM3", titles=["b"]), link("DLM4", titles=["b", "a"]),
                     link("malformed"), link("https://example.invalid"), link(None)),
            document("b", target("DLM1"))])
        s = result["summary"]
        self.assertEqual(s["dangling_refs"], 4)
        self.assertEqual(s["external_unverified_refs"], 3)
        self.assertEqual(s["host_id_clashes"], 1)
        self.assertEqual(s["external_unverified_by_reason"], {v3.WEB: 1, v3.MISSING: 1,
                                                              v3.MULTIPLE: 1, v3.UNLOADED: 0})
        changed = deepcopy(result)
        changed["summary"]["by_reference_kind"]["dangling_refs"] = {"internal": 4}
        with self.assertRaisesRegex(ValueError, "summary"):
            check.check_counts(result, changed)

    def test_reject_ambiguous_target_and_repeated_roots(self):
        with self.assertRaises(ValueError):
            v3.recount([document("a", target("x"), target("x"))])
        with self.assertRaises(ValueError):
            v3.recount([document("a"), document("a")])

    def test_pinned_evidence(self):
        data = check.read(ROOT / "results/astra/brief13/extract.json")
        self.assertEqual(data["commit"], check.COMMIT)
        self.assertEqual(data["projections"]["compared_lines_per_version"], 3998343)
        self.assertEqual(data["astra_v2"]["differences"], 0)
        self.assertEqual(data["xml_fields"]["differences"], 0)
        self.assertIsNone(data["v3_only"]["duplicate_labels"])
        self.assertEqual(data["duplicates_with_xml"]["total"], 1052)
        for run in data["v3_only"]["readers"].values():
            self.assertEqual((run["other_opens"], run["shard_reads"]), (0, 853))
            self.assertTrue(0 < run["peak_rss_bytes"] < 2**30)
