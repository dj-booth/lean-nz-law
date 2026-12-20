import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.recount import census_diff, recount, report_diff

# The pilot folder is the checkout's name plus "-context", under the home folder; NZW_PILOT_DIR overrides it.
PILOT = Path(os.getenv("NZW_PILOT_DIR", Path.home() / (ROOT.name + "-context") / "pilot")) / "xml"


class RecountTests(unittest.TestCase):
    def setUp(self):
        self.result, issues = recount([ROOT / "fixtures/astra/recount/sites.xml"])
        self.assertFalse(issues)

    def test_raw_and_lexical(self):
        counts = self.result["totals"]
        for key, value in {"term": 2, "term@href": 1, "intref": 4, "extref": 2,
                           "nonhost.intref": 2, "host.intref": 2, "quoted.extref": 1,
                           "amending.intref": 2, "unlabelled.extref": 1,
                           "xml:lang.mi-NZ": 1, "id.prov": 2, "history-note": 1,
                           "amending-provision@href": 1, "quote_attr.2": 1, "pageref@href": 1,
                           "repealed_provision_refs": 1, "dangling_refs": 1}.items():
            self.assertEqual(counts[key], value, key)

    def test_mismatches_are_not_short_circuited(self):
        problems = census_diff(self.result["totals"], {"files": 2, "ids": 3,
                                                        "quote_attr": {"0": 1, "2": 2}})
        self.assertEqual(len(problems), 3)
        checked, diff = report_diff(self.result, {"counts": {"by_element": {"intref": 5}},
                                  "per_act": {"R": {"refs": {"extref": {"host": 2}}}},
                                  "dangling_refs": [], "unknown": 99})
        self.assertEqual(len(checked), 3)
        self.assertEqual(len(diff), 4)

    @unittest.skipUnless(list(PILOT.glob("act_public_1961_43_*.xml")), "pilot absent. Set NZW_PILOT_DIR to the directory containing xml/")
    def test_crimes_recount(self):
        result, issues = recount(sorted(PILOT.glob("act_public_1961_43_*.xml")))
        self.assertFalse(issues)
        self.assertGreater(result["totals"]["unlabelled.intref"], 0)
