"""Per-instrument denominators, counts.json (review N32, brief 2 item 9).

Every count reconciles: each checked reference has one result, the results
add up to the host references of their kind and to the report's lists, and
the totals are the report's own reference and provision counts.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "verify"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import recount  # noqa: E402
from nzlaw.counts import (  # noqa: E402
    CONTAINER_KINDS,
    CROSS_REFERENCES,
    SITE_KINDS,
    block_reasons,
    dumps,
    site_kind,
)
from nzlaw.faults import AMEND_NAMED_OUTSIDE, AMEND_RESOLVED, AMENDMENT_OUTCOMES, defect_lists  # noqa: E402
from nzlaw.generate import load_instruments  # noqa: E402
from nzlaw.instruments import InstrumentStore  # noqa: E402
from nzlaw.parse_xml import NON_HOST_TAGS, OUTER_PARTS, SITE_CONTAINERS, parse_instrument  # noqa: E402
from nzlaw.report import COUNTS_FILE, build_report, write_report  # noqa: E402
from test_links import AMENDING, CITING, OLD, OTHER  # noqa: E402

NORMALIZED = ROOT / "fixtures" / "synthetic" / "normalized"
COMMITTED = ROOT / "results" / "fixtures"

# References outside labelled provisions (as in test_parse): a schedule's
# empowering provision, a heading, a table cell, quoted text, and a
# repealed schedule's empowering provision.
CONTAINERS = """<?xml version="1.0"?>
<act id="A" stage="in-force">
  <cover><title>Tiny</title></cover>
  <body>
    <prov id="P1"><label>1</label>
      <prov.body><para><text>Text.</text></para></prov.body>
    </prov>
    <prov id="P2" deletion-status="repealed"><label>2</label>
      <prov.body/>
    </prov>
  </body>
  <schedule.group>
    <schedule id="S1">
      <label>1</label>
      <empowering-prov><citation><intref href="P2">s 2</intref></citation></empowering-prov>
      <heading>Things</heading>
      <schedule.misc>
        <head1 id="H1"><label>Part A</label>
          <para><text><citation><intref href="P1">s 1</intref></citation></text></para>
        </head1>
        <para><table id="T1"><tgroup><tbody><row>
          <entry><intref href="GONE">s 9</intref></entry>
          <entry><pageref href="H1" id="PG1"/></entry>
        </row></tbody></tgroup></table></para>
        <para quote="1"><text><intref href="QUOTED-GONE">s 8</intref></text></para>
      </schedule.misc>
    </schedule>
    <schedule id="S2" deletion-status="repealed">
      <label>2</label>
      <empowering-prov><citation><intref href="P2">s 2</intref></citation></empowering-prov>
      <heading>Repealed with section 2</heading>
    </schedule>
  </schedule.group>
</act>
"""


def parse(text: str, name: str) -> dict:
    return parse_instrument(text, name, classification="pco")


class SiteKindTests(unittest.TestCase):
    def test_each_site_shape(self):
        cases = {
            "body:A 2/1B": "labelled",
            "sch1:1/2": "labelled",
            "sch2#entry": "table",
            "sch2#empowering-prov": "schedule-citation",
            "body#part:1": "heading",
            "body#subpart:OB": "heading",
            "schTeĀpitihanga7#part:Te Wāhanga 1": "heading",
            "sch1#head1": "heading",
            "sch1#crosshead": "heading",
            "sch13#schedule.misc": "schedule-text",
            "sch2#form:4A": "form",
            "body#preamble": "title",
            "body#long-title": "title",
            "body#pursuant": "title",
            "front": "front",
            "cover": "cover",
            "end": "end",
            "sch1": "context",
            "body": "context",
            # An unlabelled schedule's context is "sch#<id>" (review N20).
            "sch#DLM5": "context",
            "sch#DLM5:3": "labelled",
            "sch#DLM5#entry": "table",
            "sch#7#part:2": "heading",
            "": "unclassified",
            "body#mystery": "unclassified",
            "body:1#entry": "unclassified",
        }
        for site, kind in cases.items():
            with self.subTest(site=site):
                self.assertEqual(site_kind(site), kind)

    def test_the_tables_cover_the_parser(self):
        self.assertEqual(set(CONTAINER_KINDS), set(SITE_CONTAINERS))
        self.assertTrue(set(CONTAINER_KINDS.values()) <= set(SITE_KINDS))
        self.assertTrue(set(OUTER_PARTS) <= set(SITE_KINDS))
        blocks = block_reasons()
        self.assertTrue(set(NON_HOST_TAGS.values()) | {"quote", "amend", "skeletonised"} <= set(blocks))
        self.assertIn('quote="1"|"2"', blocks["quote"])
        self.assertIn('skeleton="yes"', blocks["skeletonised"])
        self.assertIn("non-operative matter", blocks["convention-end"])
        self.assertNotIn("non-operative matter", blocks["history"])


class Reconciles:
    """Checks every counts document against the lists it came with."""

    def assert_reconciles(self, lists: dict) -> None:
        counts = lists["counts"]
        per_act, totals = counts["per_act"], counts["totals"]
        self.assertEqual(totals["instruments"], len(per_act))
        for ident, entry in per_act.items():
            for kind, element in entry["by_element"].items():
                with self.subTest(instrument=ident, kind=kind):
                    self.assertEqual(element["total"], element["host"] + element["nonhost"])
                    self.assertEqual(sum(entry["host_by_site_kind"].get(kind, {}).values()), element["host"])
                    self.assertEqual(sum(entry["host_by_site_status"].get(kind, {}).values()), element["host"])
                    self.assertEqual(sum(entry["nonhost_by_block"].get(kind, {}).values()), element["nonhost"])
                    results = sum(entry["results"].get(kind, {}).values())
                    if kind in CROSS_REFERENCES + ("term",):
                        self.assertEqual(results, element["host"])
                    elif kind == "amending-provision":
                        self.assertEqual(results, element["total"])
                    else:
                        self.assertEqual(results, 0)
            self.assertNotIn("unclassified", {key for row in entry["host_by_site_kind"].values() for key in row})
        # The totals are the report's own counts.
        read = lists["reference_counts"]["by_kind"]
        self.assertEqual({kind: (row["host"], row["all"]) for kind, row in read.items()},
                         {kind: (row["host"], row["total"]) for kind, row in totals["by_element"].items()
                          if row["total"]})
        provisions = lists["provision_counts"]
        self.assertEqual(sum(totals["provisions"]["host"].values()), provisions["host"])
        self.assertEqual(totals["provisions"]["non_operative"], provisions["non_operative"])
        self.assertEqual(totals["provisions"]["other_non_host"], provisions["other_non_host"])
        self.assertEqual(totals["history_notes_on_host_provisions"],
                         lists["amendment_chains"]["chain_checks"]["notes"])
        # Each result is the list a reference is on.
        results = totals.get("results", {})

        def result(name: str, kinds=CROSS_REFERENCES) -> int:
            return sum(results.get(kind, {}).get(name, 0) for kind in kinds)

        self.assertEqual(result("dangling"), len(lists["dangling_refs"]))
        self.assertEqual(result("unverified"), len(lists["external_unverified_refs"]))
        self.assertEqual(result("repealed target"), len(lists["repealed_provision_refs"]))
        self.assertEqual(result("expired target"), len(lists["expired_provision_refs"]))
        self.assertEqual(sum(result(name, ("term",)) for name in
                             ("no host definition", "repealed definition", "expired definition")),
                         len(lists["defined_term_faults"]))
        history = results.get("amending-provision", {})
        chains = lists["amendment_chains"]
        self.assertEqual({name: history.get(name, 0) for name in AMENDMENT_OUTCOMES}, chains["outcomes"])
        self.assertEqual(history.get("amends-note (not read)", 0), chains["outside_history_notes"])
        # Rows on each list, per instrument, add up to the list.
        for name, number in totals["findings"].items():
            if name != "references_with_findings":
                self.assertEqual(number, len(lists[name]), name)
        self.assertEqual(totals["findings"]["references_with_findings"],
                         lists["summary"]["references_with_findings"])
        # The summary's denominators.
        denominators = lists["summary"]["denominators"]
        self.assertEqual(denominators["dangling_refs"]["all"], lists["reference_counts"]["host_cross_references"])
        self.assertEqual(denominators["dangling_refs"]["live_sites"],
                         lists["reference_counts"]["host_cross_references_live_site"])
        self.assertEqual(denominators["amendment_faults"]["all"], chains["links"])
        self.assertEqual(denominators["duplicate_labels"]["all"], provisions["host"])
        self.assertEqual(denominators["external_unverified_refs"]["all"],
                         sum(read.get(kind, {}).get("host", 0) for kind in ("extref", "leg-title")))
        # Each count is at most its denominator. The chain findings are
        # about notes and about deleted provisions, so their row gives both.
        for name, row in denominators.items():
            if name in lists["summary"] and isinstance(lists["summary"][name], int) and name != \
                    "amendment_chain_findings":
                self.assertLessEqual(lists["summary"][name], row["all"], name)
        deletions = chains["chain_checks"]["checks"]["deletions"]
        checked = deletions["deleted_provisions"] - deletions["not_checked_inside_a_deleted_part_or_schedule"]
        self.assertIn(f"and {checked} deleted host provisions checked", denominators["amendment_chain_findings"]["of"])


class ContainerTests(Reconciles, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = parse(CONTAINERS, "act_public_2001_1_en_2020-01-01.xml")
        cls.lists = defect_lists([cls.document])
        cls.entry = cls.lists["counts"]["per_act"]["A"]

    def test_reconciles(self):
        self.assert_reconciles(self.lists)

    def test_sites_blocks_and_results(self):
        entry = self.entry
        self.assertEqual(entry["by_element"]["intref"], {"total": 5, "host": 4, "nonhost": 1})
        self.assertEqual(entry["by_element"]["pageref"], {"total": 1, "host": 1, "nonhost": 0})
        self.assertEqual(entry["host_by_site_kind"],
                         {"intref": {"heading": 1, "schedule-citation": 2, "table": 1}, "pageref": {"table": 1}})
        self.assertEqual(entry["host_by_site_status"]["intref"], {"live": 3, "repealed": 1})
        self.assertEqual(entry["nonhost_by_block"], {"intref": {"quote": 1}})
        self.assertEqual(entry["results"], {"intref": {"dangling": 1, "live target": 1, "repealed target": 2}})
        self.assertEqual(entry["provisions"], {"host": {"live": 1, "repealed": 1}, "non_operative": 0,
                                               "other_non_host": 0})
        # Section 2 and Schedule 2 are deleted, and no note records it.
        self.assertEqual(entry["findings"], {"amendment_chain_findings": 1, "dangling_refs": 1,
                                             "repealed_provision_refs": 2, "references_with_findings": 3})

    def test_denominators_two_ways(self):
        # Schedule 2 is repealed: its empowering provision's intref is left
        # out of the live-site denominators, and of the live-site results.
        denominators = self.lists["summary"]["denominators"]
        self.assertEqual(denominators["dangling_refs"], {
            "of": "host cross-references checked (intref, extref, leg-title)", "all": 4, "live_sites": 3})
        self.assertEqual((denominators["repealed_provision_refs"]["all"],
                          denominators["repealed_provision_refs"]["live_sites"]), (3, 2))
        self.assertEqual(self.lists["counts"]["totals"]["results_live_sites"],
                         {"intref": {"dangling": 1, "live target": 1, "repealed target": 1}})

    def test_a_mutation_moves_one_result_and_no_denominator(self):
        # Point the heading's intref at an id nothing carries: one result
        # moves from "live target" to "dangling"; what was read is unchanged.
        mutated = parse(CONTAINERS.replace('<intref href="P1">', '<intref href="NOPE">'),
                        "act_public_2001_1_en_2020-01-01.xml")
        lists = defect_lists([mutated])
        self.assert_reconciles(lists)
        entry = lists["counts"]["per_act"]["A"]
        self.assertEqual(entry["results"], {"intref": {"dangling": 2, "repealed target": 2}})
        for key in ("by_element", "host_by_site_kind", "host_by_site_status", "nonhost_by_block", "provisions"):
            self.assertEqual(entry[key], self.entry[key], key)
        self.assertEqual(lists["summary"]["denominators"]["dangling_refs"],
                         self.lists["summary"]["denominators"]["dangling_refs"])
        self.assertEqual(entry["findings"]["dangling_refs"], 2)

    def test_recount_reads_the_same_element_counts(self):
        # Astra's independent raw-XML recount (tools/verify/recount.py) reads
        # counts.json's per_act and totals by element: total, host, non-host.
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "act_public_2001_1_en_2020-01-01.xml"
            path.write_text(CONTAINERS, encoding="utf-8")
            result, problems = recount.recount([path])
        self.assertEqual(problems, [])
        checked, issues = recount.report_diff(result, json.loads(dumps(self.lists["counts"])))
        self.assertEqual(issues, [])
        self.assertIn("act_public_2001_1_en_2020-01-01 host.intref", checked)
        self.assertIn("act_public_2001_1_en_2020-01-01 nonhost.intref", checked)
        self.assertIn("counts intref", checked)

    def test_recount_sees_a_wrong_count(self):
        counts = json.loads(dumps(self.lists["counts"]))
        counts["per_act"]["A"]["by_element"]["intref"]["host"] += 1
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "act_public_2001_1_en_2020-01-01.xml"
            path.write_text(CONTAINERS, encoding="utf-8")
            result, _ = recount.recount([path])
        _, issues = recount.report_diff(result, counts)
        self.assertEqual(issues, ["act_public_2001_1_en_2020-01-01 host.intref computed=4 supplied=5"])


class LinkTests(Reconciles, unittest.TestCase):
    """Act citations, defined-term links and history links (test_links)."""

    @classmethod
    def setUpClass(cls):
        cls.docs = [parse(CITING, "act_public_2010_3_en_2020-01-01.xml"),
                    parse(OTHER, "act_public_2001_7_en_2020-01-01.xml"),
                    parse(OLD, "act_public_1990_9_en_2005-01-01.xml"),
                    parse(AMENDING, "act_public_2011_16_en_2020-01-01.xml")]
        cls.lists = defect_lists(cls.docs)
        cls.per_act = cls.lists["counts"]["per_act"]

    def test_reconciles(self):
        self.assert_reconciles(self.lists)

    def test_results_by_element(self):
        results = self.per_act["DLM100"]["results"]
        # DLM999 and AUDITFAKE1 are in no loaded instrument and there is no
        # corpus index: unverified. DLM201 is a section, so that citation
        # also has a type mismatch row, and DLM300 is the root of a repealed
        # Act (a repealed-instrument row); both resolve to live targets.
        self.assertEqual(results["leg-title"], {"live target": 4, "unverified": 2})
        self.assertEqual(self.per_act["DLM100"]["findings"]["type_mismatch_refs"], 1)
        self.assertEqual(self.per_act["DLM100"]["findings"]["repealed_instrument_refs"], 1)
        self.assertEqual(results["term"], {"live definition": 2, "no host definition": 3, "repealed definition": 1})
        self.assertEqual(sum(results["amending-provision"].values()), 5)
        self.assertEqual(results["amending-provision"].get(AMEND_RESOLVED), 1)
        self.assertEqual(results["amending-provision"].get(AMEND_NAMED_OUTSIDE), 1)
        # The amending Act cites the Act it amends in its text (host, not a
        # history link) and in its amends-note (not read).
        amending = self.per_act["DLM500"]
        self.assertEqual(amending["by_element"]["amending-provision"], {"total": 2, "host": 1, "nonhost": 1})
        self.assertEqual(amending["results"], {"amending-provision": {
            "amends-note (not read)": 1, "outside history notes (not checked)": 1}})
        self.assertEqual(amending["host_by_site_kind"], {"amending-provision": {"labelled": 1}})
        self.assertEqual(amending["nonhost_by_block"], {"amending-provision": {"history": 1}})


class FixtureTests(Reconciles, unittest.TestCase):
    def test_reconciles(self):
        self.assert_reconciles(defect_lists(load_instruments(NORMALIZED)))

    def test_counts_json_is_written_and_committed(self):
        with TemporaryDirectory() as tmp:
            write_report(InstrumentStore.load(NORMALIZED), Path(tmp))
            written = (Path(tmp) / COUNTS_FILE).read_text(encoding="utf-8")
            report = json.loads((Path(tmp) / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(written, (COMMITTED / COUNTS_FILE).read_text(encoding="utf-8"))
        self.assertNotIn("counts", report)
        counts = json.loads(written)
        self.assertEqual(counts["classification"], "synthetic")
        self.assertEqual(counts["evidence"], "mechanical")
        self.assertIn("not legal advice", counts["note"])
        self.assertEqual(sorted(counts["per_act"]), counts["synthetic_instruments"])

    def test_format(self):
        counts = build_report(load_instruments(NORMALIZED))["counts"]
        text = dumps(counts)
        self.assertEqual(json.loads(text), json.loads(json.dumps(counts)))
        # One line per instrument.
        lines = text.splitlines()
        for ident in counts["per_act"]:
            self.assertEqual(sum(line.startswith(f'    "{ident}": {{') for line in lines), 1)
        self.assertEqual(json.loads(dumps({"per_act": {}})), {"per_act": {}})


if __name__ == "__main__":
    unittest.main()
