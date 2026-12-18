"""Check Arbortext resource-pair joins and the distinction between occurrences and IDs."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify import arbor_check as arbor


class ArborTests(unittest.TestCase):
    def test_resourcepair_counted_once_with_or_without_link(self):
        pair = '<a:resourcepair a:targetXmlId="DLM42" a:markupType="extref"/>'
        xml = ('<act xmlns:a="http://www.arbortext.com/namespace/atidlm"><body>'
               '<intref/><a:link>' + pair + '</a:link><signature-block>' + pair +
               '</signature-block></body></act>')
        links, host = arbor.metadata(ET.fromstring(xml))
        self.assertEqual(host, [1])
        self.assertEqual(links, {2: ("atidlm:link", True, "DLM42", "extref"),
                                 3: ("atidlm:resourcepair", False, "DLM42", "extref")})
        with self.assertRaises(ValueError):
            arbor.metadata(ET.fromstring(xml.replace(pair, pair + pair)))

    def test_shared_target_and_repeated_absence(self):
        copies = {"DLM1": (("a", "non-host", "live"), ("b", "host", "repealed"))}
        pending = {"a": [("extref", "DLM1", "live", True),
                         ("extref", "DLM2", "live", True), ("leg-title", "DLM2", "expired", True),
                         ("intref", "DLM2", "live", True), ("amending-provision", "DLM3", "live", True)],
                   "c": [("intref", "DLM4", "live", False)]}
        actual = arbor.measure(copies, {"b": "in-force"}, pending, True)
        self.assertEqual(actual["instruments"], 1)
        self.assertEqual(actual["read"], 4)
        self.assertEqual(actual["counts"]["repealed_provision_refs"], 1)
        self.assertEqual(actual["counts"]["dangling_refs"], 1)
        self.assertEqual(actual["counts"]["external_unverified_refs"], 2)
        self.assertEqual(actual["live_sites"]["external_unverified_refs"], 1)
        self.assertEqual(actual["distinct_unverified_ids"], 1)

    def test_pinned_populations(self):
        result = arbor.read(ROOT / "results/astra/brief13/arbor.json")
        self.assertEqual(result["headline_differences"], 0)
        self.assertEqual(result["checked_against_xml"]["host resourcepair"], 1)
        for key, files, count in [("all_instruments", 1922, 40745), ("those_instruments_only", 1912, 39028)]:
            group = result[key]
            self.assertEqual((group["instruments"], group["entries"]), (files, count))
            self.assertEqual(group["read"] + group["excluded_amendment_links"], count)
            self.assertEqual(group["clear"] + group["references_with_findings"] +
                             group["counts"]["external_unverified_refs"], group["read"])
            for name, n in group["counts"].items():
                self.assertEqual(n, sum(group["by_reference_kind"][name].values()))
