"""Regression checks for the independent private preview audit at 1cdeb57."""
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify import site_check as site


class SiteTests(unittest.TestCase):
    def test_overlap_survives_per_row_reconciliation(self):
        url = "https://www.legislation.govt.nz/act/public/1991/38/en/latest/"
        manifest = {"work": {"xml_path": "present", "formats": {"html": url}}}
        entry = dict(work_id="work", id="root", url=url, in_corpus="yes", findings="1", not_findings="0")
        counts = site.instruments([entry, dict(entry, id="", in_corpus="no")], manifest,
                                  [{"work_id": "work"}], [])
        self.assertEqual(counts["also_in_corpus"], {"work": "root"})
        self.assertEqual(counts["outside_only"], 0)
        self.assertEqual(counts["column_sums"]["findings"], 2)

    def test_pco_links(self):
        page = "https://www.legislation.govt.nz/act/public/1991/38/en/latest/"
        self.assertTrue(site.PCO.fullmatch(page + "#DLM229803"))
        for bad in (page.replace(".nz/", ".nz.invalid/"), page + "#", page + "#a b", page + "?q=1"):
            self.assertFalse(site.PCO.fullmatch(bad))

    def test_screen_includes_escaped_markup(self):
        site.screen("law, citation, title", data=True)
        for bad in ("&lt;prov&gt;", r"\u003cheading>", "token" + "=example", "<?xml version"):
            with self.assertRaises(ValueError):
                site.screen(bad, data=True)

    def test_site_audit(self):
        data = site.read(ROOT / "results/astra/brief13/site.json")
        self.assertEqual(len(data["checks"]["visible_notices"]), 7)
        self.assertEqual(data["checks"]["markup_or_credential_flags"], 0)
        self.assertEqual(data["instruments_csv"]["outside_only"], 24)
        self.assertEqual(data["instruments_csv"]["column_sums"]["findings"] - data["findings"], 2)
        self.assertEqual(data["non_operative"]["files"], 66)
        js = data["javascript"]
        self.assertEqual(js["rows"], data["findings"] + data["unverified"])
        self.assertEqual(js["searches"]["Māori"], js["searches"]["maori"])
        self.assertGreater(js["searches"]["maori"], 0)
        self.assertEqual(js["evidence"], {"proved": 9032, "mechanical": 7658})
        self.assertEqual(js["runtime_errors"], 0)
        self.assertEqual(js["root_search_differences"], [
            dict(id="DLM229597", expected=2, observed=1, missing=[["below-section", 535]])])
