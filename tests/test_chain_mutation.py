"""Backlog B5: the amendment-chain mutation script on a synthetic pair.

docs/review/chain_mutation.py mutates real corpus XML. Here it runs on two
synthetic Acts in PCO markup (fixtures/chain-mutation): the host, and the
Act that amends it, with a corpus id index built from both. Every mutation
must be caught with no other change, and the round trip must change
nothing. A check switched off must show as missed, so the table cannot pass
by default.

Structural checks only, not legal advice.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "docs" / "review"))

import chain_mutation as M  # noqa: E402
from nzlaw.corpus import CorpusIds  # noqa: E402

FIXTURES = ROOT / "fixtures" / "chain-mutation"
HOST = FIXTURES / "act_public_2010_5_en_2020-01-01.xml"


class ChainMutationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = CorpusIds.build(sorted(FIXTURES.glob("*.xml")), root=FIXTURES)
        cls.result = M.run_instrument(HOST, cls.corpus, 1, 2, M.fake_ids)

    def runs(self, case: str) -> list[dict]:
        return [run for run in self.result["runs"] if run["case"] == case]

    def test_each_case_finds_its_candidates(self):
        # Both notes carry one link and "(2019 No 4)", whose Act holds the
        # link target; section 3 is the one repealed provision; both notes
        # are dated after the amending Act's assent (1 May 2019).
        self.assertEqual(self.result["candidates"], {"C1": 2, "C2": 1, "C3": 2})
        self.assertTrue(self.result["control_unchanged"])

    def test_every_mutation_is_caught_with_no_other_change(self):
        self.assertEqual(sorted(run["case"] for run in self.result["runs"]),
                         ["C0", "C1", "C1", "C2", "C3", "C3", "C3=", "C3="])
        for run in self.result["runs"]:
            self.assertTrue(run["caught"], run)
            self.assertTrue(run["exact"], run)

    def test_the_fake_link_is_in_no_corpus_file_and_dangles(self):
        for run in self.runs("C1"):
            self.assertNotIn(run["fake_id"], self.corpus)
            self.assertEqual(run["expected_reason"], "dangling: the instrument the note names is in the corpus and "
                                                     "carries no element with this id")
            self.assertEqual(run["new"], 1)

    def test_the_removed_note_takes_its_own_rows_and_adds_the_unrecorded_deletion(self):
        (run,) = self.runs("C2")
        self.assertEqual((run["provision_id"], run["note_id"]), ("DLM9130", "DLM9131"))
        self.assertTrue(run["history_element_removed"])
        self.assertEqual(run["new"], 1)

    def test_the_day_before_assent_is_flagged_and_the_assent_day_is_not(self):
        self.assertEqual({run["set_to"] for run in self.runs("C3")}, {"2019-04-30"})
        self.assertEqual({run["set_to"] for run in self.runs("C3=")}, {"2019-05-01"})
        self.assertEqual({run["kind"] for run in self.runs("C3")}, {"assent"})

    def test_a_check_switched_off_shows_as_missed(self):
        real = M.defect_lists

        def without_deletions(*args, **kwargs):
            lists = real(*args, **kwargs)
            lists["amendment_chain_findings"] = [row for row in lists["amendment_chain_findings"]
                                                 if row["check"] != "deleted-unrecorded"]
            return lists

        with mock.patch.object(M, "defect_lists", without_deletions):
            result = M.run_instrument(HOST, self.corpus, 1, 2, M.fake_ids)
        self.assertEqual([run["caught"] for run in result["runs"] if run["case"] == "C2"], [False])
        self.assertTrue(all(run["caught"] for run in result["runs"] if run["case"] != "C2"))


if __name__ == "__main__":
    unittest.main()
