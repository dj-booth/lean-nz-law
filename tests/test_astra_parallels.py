"""Regression cases for full-corpus parallel runs."""
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from verify.parallels import analyse, compare


class ParallelTests(unittest.TestCase):
    def test_unordered_definitions_retain_multiplicity_and_children(self):
        a = '<def-para><para><label-para><label>a</label></label-para></para></def-para>'
        b = '<def-para><para>term</para></def-para>'
        left = ET.fromstring('<body>' + a + b + '</body>')
        right = ET.fromstring('<body>' + b + a + '</body>')
        self.assertFalse(compare(left, right)["differences"])
        right.find(".//label").text = 'c'
        self.assertEqual(compare(left, right)["differences"][0]["category"], "numbered_structure")
        right.append(ET.fromstring(b))
        self.assertIn("definition count", [d.get("reason") for d in compare(left, right)["differences"]])

    def test_layout_and_empty_nodes_do_not_change_numbers(self):
        a = ET.fromstring('<body><preamble.headlev2>T</preamble.headlev2><heading>H</heading>'
                          '<subprov><para><text><emphasis style="bold">Caption</emphasis></text></para>'
                          '</subprov><subprov><label>1</label><para>one</para><para/>'
                          '<para>two</para></subprov></body>')
        b = ET.fromstring('<body><subprov><label>1</label><para>both</para></subprov></body>')
        differences = compare(a, b)["differences"]
        self.assertCountEqual([d["category"] for d in differences],
                              ["headings", "empty_elements", "paragraph_breaks"])

    def test_offset_aligns_nested_children(self):
        def run(start):
            return [ET.fromstring(f'<subprov><label>{i}</label><para>t<label-para>'
                                  '<label>a</label></label-para></para></subprov>')
                    for i in range(start, start+4)]
        mi, en = run(1), run(10)
        self.assertEqual([d["reason"] for d in compare(mi, en)["differences"]], ["numbering offset"])
        en[1].find(".//label-para/label").text = "b"
        self.assertEqual(len(compare(mi, en)["differences"]), 2)

    def test_language_heading_is_part_of_next_run(self):
        en = '<subprov><label>1</label><para>one</para></subprov>'
        mi = '<subprov xml:lang="mi-NZ"><label>1</label><para>tahi</para></subprov>'
        switch = ('<subprov xml:lang="mi-NZ"><label/><para><text><emphasis style="bold">'
                  'He Whakaaetanga</emphasis></text></para></subprov>')
        def result(children):
            return analyse(ET.fromstring('<act><prov><prov.body>' + children + '</prov.body></prov></act>'))
        r = result(en + switch + mi)
        self.assertEqual(r["classes"], {"headings": 1})
        self.assertEqual(r["pairs"][0]["mi"]["heading-only subprov"], 1)
        both = '<subprov.crosshead>English</subprov.crosshead>' + en + (
            '<subprov.crosshead>Te reo Māori</subprov.crosshead>') + mi
        self.assertEqual(len(result(both + both)["pairs"]), 2)
