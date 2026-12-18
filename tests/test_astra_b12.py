"""Checks on the pinned B12 report and its comparison logic."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify import b12


class B12Tests(unittest.TestCase):
    def test_population_and_controls(self):
        data = b12.read(b12.SAVED)
        self.assertEqual(data["commit"], b12.TIP)
        self.assertEqual(data["tree"], b12.PINS[b12.TIP])
        diff = data["comparison"]
        self.assertEqual(diff["agreement"]["representation"], 8890)
        self.assertEqual(sum(diff["both_matched_keys"].values()), 3998342)
        self.assertFalse(any(diff["counts_all"].values()))
        self.assertEqual(data["recount"]["discrepancies"], {})
        observations = data["observations"]
        self.assertTrue(all(0 < rss < 2**30 for rss in observations["peak_rss_bytes"].values()))
        self.assertEqual(observations["validator_problems"], {"astra": 0, "claude": 0})
        rows = data["mutations"]
        self.assertEqual(len(rows), 50)
        self.assertEqual([r["id"] for r in rows if r["missed"]], ["M13"])
        self.assertEqual([row["amending-leg title"] for row in
                          (data["title_controls"][k] for k in ("no_manifest", "unique", "shared"))], [0, 1, 0])
        self.assertEqual(data["scope_control"]["astra_failed"],
                         ["M35", "M37", "M39", "M41", "M43", "M45"])

    def test_discrepancies_include_offsetting_kind_and_scope_errors(self):
        data = b12.read(b12.RESULTS / "brief11/extract-report-73b17bf.json")
        host = data["with_xml"]["host"]
        labels = data["duplicate_labels_with_xml"]["host"]
        summary = {v: sum(host[k].values()) for k, v in b12.FINDINGS.items()}
        summary.update(duplicate_labels=sum(labels.values()), duplicate_labels_by_kind=labels,
                       by_reference_kind={v: host[k] for k, v in b12.FINDINGS.items()})
        nonop = data["with_xml"]["non_operative"]["cross_references"]
        refs = dict(host_cross_references=414195, host_cross_references_live_site=413333,
                    non_operative_cross_references=383, by_kind={})
        for tag, kind in (("intref", "internal"), ("extref", "external"), ("leg-title", "act-citation")):
            refs["by_kind"][tag] = dict(host=host["cross_references"][kind],
                                        host_live_site=host["live_sites"][kind], non_operative=nonop[kind])
        other = dict(corpus=dict(loaded=8890), summary=summary, reference_counts=refs)
        self.assertFalse(b12.observed(data, other)["discrepancies"])
        summary["by_reference_kind"]["dangling_refs"] = {"internal": 268, "external": 62, "act-citation": 12}
        refs["by_kind"]["intref"]["non_operative"] += 1
        summary["duplicate_labels"] -= 1
        self.assertEqual(set(b12.observed(data, other)["discrepancies"]),
                         {"dangling_refs_by_kind", "non_operative_cross_references_by_kind", "duplicate_labels"})
