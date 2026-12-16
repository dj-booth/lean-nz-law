"""Te reo parity (AUDIT-5 item 7, ``nzlaw.tereo`` and tools/tereo_parity.py).

The pairs are Astra's (recorded anchors); these tests cover what is built on
them: the labels of each run, the comparison, the Lean claims and the report
section. Synthetic XML only. Structural checks only, not legal advice.
"""

from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import tereo_parity  # noqa: E402
from nzlaw import DISCLAIMER  # noqa: E402
from nzlaw import tereo as T  # noqa: E402
from nzlaw.generate import load_instruments  # noqa: E402
from nzlaw.ingest import ingest_files  # noqa: E402
from nzlaw.report import _parity_lines, build_report, parity_section, render_markdown  # noqa: E402

XML = """<act id="DLM-SYN-TEREO" xml:lang="en-NZ"><body>
<part id="MI-P1" xml:lang="mi-NZ"><label>Te Wāhanga 1</label>
 <prov id="MI-S1"><label>1</label><prov.body>
  <subprov id="MI-SS1"><label>1</label><para><text>Kupu</text>
   <label-para><label>a</label><para><text>tahi</text></para></label-para></para></subprov>
  <subprov><para><def-para><para><text>beta</text>
   <label-para><label>a</label><para><text>i</text></para></label-para></para></def-para>
   <def-para><para><text>alpha</text></para></def-para></para></subprov>
 </prov.body><notes><history><history-note><label>9</label></history-note></history></notes></prov>
</part>
<part id="EN-P1"><label>Part  1</label>
 <prov id="EN-S1"><label>1</label><prov.body>
  <subprov id="EN-SS1"><label>1</label><para><text>Words</text>
   <label-para><label>a</label><para><text>one</text></para></label-para></para></subprov>
  <subprov><para><def-para><para><text>alpha</text></para></def-para>
   <def-para><para><text>beta</text>
   <label-para><label>a</label><para><text>i</text></para></label-para></para></def-para></para></subprov>
 </prov.body></prov>
</part>
<part id="MI-P2" xml:lang="mi-NZ"><label>Whakaritenga ki te reo Māori</label>
 <prov id="MI-S2"><label>2</label><prov.body><subprov><label>1</label><para>
  <label-para><label>a</label></label-para><label-para><label>b</label></label-para></para></subprov></prov.body></prov>
</part>
<part id="EN-P2"><label>Provisions in English</label>
 <prov id="EN-S2"><label>2</label><prov.body><subprov><label>1</label><para>
  <label-para><label>a</label></label-para><label-para><label denominator="no">(b)</label></label-para></para></subprov></prov.body></prov>
</part>
<prov id="MI-S3" xml:lang="mi-NZ"><label>3</label><prov.body><subprov><label>1</label></subprov><subprov><label>2</label></subprov></prov.body></prov>
<prov id="EN-S3"><label>3</label><prov.body><subprov><label>2</label></subprov><subprov><label denominator="yes">(1)</label></subprov></prov.body></prov>
<para><text>Kupu anake</text></para>
<para><text>Words only</text></para>
</body></act>
"""
UNDETERMINED = '<act id="DLM-SYN-OTHER-TEREO" xml:lang="en-NZ"><body><prov><label>1</label></prov></body></act>'
COMMIT = "8600dd4cdfd788a252f3afd573c1480e14389afe"


def para_anchors(root) -> list[str]:
    """Astra's anchors (``tag#n``) of the two unlabelled body paragraphs."""

    body = root.find("body")
    found = [f"{n.tag}#{i}" for i, n in enumerate(root.iter(), 1) if n.tag == "para" and n in list(body)]
    assert len(found) == 2
    return found


def pair(number, mi, en, same=True, classes=None, differences=None) -> dict:
    return {"number": number, "site": "body#2", "basis": "number restart", "starts": [mi[0], en[0]],
            "astra_same_structure": same, "astra_classes": classes or {}, "astra_differences": differences or [],
            "mi": mi, "en": en}


def runs(root) -> dict:
    mi_para, en_para = para_anchors(root)
    heading = {"category": "headings", "path": "/", "mi": [[0, "crosshead"]], "en": []}
    numbered = {"category": "numbered_structure", "path": "/prov 3#1", "reason": "label sequence",
                "mi": ["subprov 1", "subprov 2"], "en": ["subprov 2", "subprov 1"]}
    return {"astra_commit": COMMIT, "per_instrument": [
        {"work_id": "act_synthetic_tereo", "title": "Synthetic Te Reo Act", "file": "xml/synth-tereo.xml",
         "outcome": "differences", "undetermined": 0, "pairs": [
             pair(1, ["MI-P1"], ["EN-P1"]),
             pair(2, ["MI-P2"], ["EN-P2"], same=False, classes={"headings": 1}, differences=[heading]),
             pair(3, [mi_para], [en_para]),
             pair(4, ["MI-SS1"], ["EN-SS1"]),
             pair(5, ["MI-S3"], ["EN-S3"], same=False, classes={"numbered_structure": 1}, differences=[numbered]),
         ]},
        {"work_id": "act_synthetic_undetermined", "title": "Synthetic Undetermined Act",
         "file": "xml/synth-other.xml", "outcome": "undetermined", "undetermined": 1, "pairs": []},
    ]}


class LabelTests(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(XML)
        self.anchors = T.anchors(self.root)

    def labels(self, *anchors):
        return T.run_labels([self.anchors[a] for a in anchors])

    def test_anchors_are_ids_or_tag_and_document_position(self):
        self.assertIs(self.anchors["MI-P1"], self.root.find("body/part"))
        self.assertIs(self.anchors["DLM-SYN-TEREO"], self.root)
        self.assertIs(self.anchors["body#2"], self.root.find("body"))
        self.assertNotIn("act#1", self.anchors)

    def test_numbers_drop_container_words_and_read_language_labels_alike(self):
        self.assertEqual(T.number_of("Te Wāhanga 1"), "1")
        self.assertEqual(T.number_of("Āpitihanga 2"), "2")
        self.assertEqual(T.number_of("Schedule 2"), "2")
        self.assertEqual(T.number_of("Whakaritenga ki te reo Māori"), T.number_of("Provisions in English"))
        self.assertEqual(T.number_of("Partial"), "Partial")
        # Brackets written in the label ("(b)", denominator="no") are the ones the
        # stylesheet adds to a bare "b"; only for subsections and paragraphs.
        self.assertEqual(T.number_of("(b)", "label-para", True), "b")
        self.assertEqual(T.number_of("(2)", "subprov", True), "2")
        self.assertEqual(T.number_of("(b)", "label-para", False), "(b)")
        self.assertEqual(T.number_of("(1)", "prov", True), "(1)")
        self.assertEqual(T.number_of("“(a)", "label-para", True), "“(a)")

    def test_run_labels_keep_depth_split_definitions_and_skip_notes(self):
        mi = self.labels("MI-P1")
        self.assertEqual(mi["main"], [[0, "part", "Te Wāhanga 1", False, "1"], [1, "prov", "1", False, "1"],
                                      [2, "subprov", "1", False, "1"], [3, "label-para", "a", False, "a"]])
        self.assertEqual(mi["defs"], [[4, [[2, "label-para", "a", False, "a"]]], [4, []]])
        en = self.labels("EN-P1")
        self.assertEqual(en["main"][0], [0, "part", "Part 1", False, "1"])  # spaces collapsed
        self.assertEqual(en["defs"], [[4, []], [4, [[2, "label-para", "a", False, "a"]]]])
        self.assertEqual(self.labels("EN-P2")["main"][-1], [3, "label-para", "(b)", True, "b"])
        self.assertEqual(T.rules_used(self.labels("EN-P2")), {T.LANGUAGE: 1, T.BRACKETS: 1})
        self.assertEqual(T.rules_used(self.labels("MI-P1")), {T.CONTAINER: 1})

    def test_compare_statuses(self):
        self.assertEqual(T.compare(self.labels("MI-SS1"), self.labels("EN-SS1")), {"status": T.MATCH})
        self.assertEqual(T.compare(self.labels("MI-P2"), self.labels("EN-P2")), {"status": T.MATCH})
        self.assertEqual(T.compare(self.labels("MI-P1"), self.labels("EN-P1")), {"status": T.REORDERED})
        mi_para, en_para = para_anchors(self.root)
        self.assertEqual(T.compare(self.labels(mi_para), self.labels(en_para)), {"status": T.NO_LABELS})
        differ = T.compare(self.labels("MI-S3"), self.labels("EN-S3"))
        self.assertEqual(differ["status"], T.DIFFER)
        self.assertEqual(differ["first_difference"], {"where": "outside definitions", "position": 1,
                                                      "mi": [1, "subprov", "1", False, "1"],
                                                      "en": [1, "subprov", "2", False, "2"]})

    def test_python_twin_agrees_with_the_lean_examples(self):
        # The synthetic theorems at the end of NzLaw/TeReo.lean.
        def run(main, defs=()):
            return {"main": [[d, t, r, w, T.number_of(r, t, w)] for d, t, r, w in main],
                    "defs": [[after, [[d, t, r, False, r] for d, t, r in labels]] for after, labels in defs]}
        self.assertTrue(T.labels_match(run([(0, "part", "Te Wāhanga 1", True), (1, "prov", "1", False)]),
                                       run([(0, "part", "Part 1", True), (1, "prov", "1", False)])))
        self.assertTrue(T.labels_match(run([(0, "prov", "2", False)], [(1, [(1, "label-para", "a")]), (1, [])]),
                                       run([(0, "prov", "2", False)], [(1, []), (1, [(1, "label-para", "a")])])))
        self.assertTrue(T.labels_match(run([(0, "label-para", "b", False)]), run([(0, "label-para", "(b)", True)])))
        self.assertFalse(T.labels_match(run([(0, "label-para", "b", False)]),
                                        run([(0, "label-para", "(b)", False)])))
        self.assertFalse(T.labels_match(run([(0, "prov", "1", False)]), run([(0, "prov", "(1)", True)])))
        self.assertFalse(T.labels_match(run([(0, "prov", "1", False), (0, "prov", "2", False)]),
                                        run([(0, "prov", "2", False), (0, "prov", "1", False)])))
        self.assertFalse(T.labels_match(run([(0, "prov", "2", False), (0, "prov", "3", False)], [(1, [])]),
                                        run([(0, "prov", "2", False), (0, "prov", "3", False)], [(2, [])])))

    def test_lean_module_claims_only_matching_pairs(self):
        instrument = runs(self.root)["per_instrument"][0]
        rows = T.check_instrument(self.root, instrument)
        module, text, names = T.lean_module(instrument, rows)
        self.assertEqual(module, "ActSyntheticTereo")
        self.assertEqual(names, ["pair1_labels_match", "pair2_labels_match", "pair4_labels_match"])
        self.assertIn(DISCLAIMER, text)
        self.assertIn("import NzLaw.TeReo", text)
        self.assertIn("theorem pair1_labels_match : labelsMatch pair1_mi pair1_en = true := by\n  decide +kernel",
                      text)
        self.assertNotIn("pair3_mi", text)
        self.assertNotIn("pair5_mi", text)
        self.assertIn('⟨0, "part", "Te Wāhanga 1", false, "1"⟩', text)
        self.assertIn('⟨3, "label-para", "(b)", true, "b"⟩', text)
        self.assertIn("defs := [⟨4, [⟨2, \"label-para\", \"a\", false, \"a\"⟩]⟩,\n   ⟨4, []⟩]", text)
        for word in ("sorry", "native_decide", "axiom"):
            self.assertNotIn(word, text)

    def test_long_runs_are_chunked(self):
        many = {"main": [[0, "prov", str(n), False, str(n)] for n in range(T.CHUNK + 3)], "defs": []}
        lines = "\n".join(T._run_lines("pair9_mi", many))
        self.assertIn("main := pair9_mi_main0 ++ pair9_mi_main1,", lines)


class ToolTests(unittest.TestCase):
    def check(self, tmp: Path, lean: Path | None = None) -> dict:
        (tmp / "xml").mkdir()
        (tmp / "xml" / "synth-tereo.xml").write_text(XML, encoding="utf-8")
        (tmp / "xml" / "synth-other.xml").write_text(UNDETERMINED, encoding="utf-8")
        return tereo_parity.check(runs(ET.fromstring(XML)), tmp, lean)

    def test_summary_findings_and_lean_files(self):
        with TemporaryDirectory() as tmp:
            result = self.check(Path(tmp), Path(tmp) / "lean")
            path = Path(tmp) / "lean" / "Gen" / "TeReo" / "ActSyntheticTereo.lean"
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
        s = result["summary"]
        self.assertEqual(s["pairs"], 5)
        self.assertEqual(s["pairs_by_astra_group"], {"same structure": 3, "differences in other classes only": 1,
                                                     "numbered-structure differences": 1})
        self.assertEqual(s["labels_by_astra_group"]["same structure"],
                         {T.MATCH: 1, T.REORDERED: 1, T.NO_LABELS: 1})
        self.assertEqual(s["labels_by_astra_group"]["differences in other classes only"], {T.MATCH: 1})
        self.assertEqual(s["labels_by_astra_group"]["numbered-structure differences"], {T.DIFFER: 1})
        self.assertEqual(s["lean_claims"], {"same structure": 2, "differences in other classes only": 1,
                                            "numbered-structure differences": 0, "total": 3})
        self.assertEqual(s["lean_modules"], 1)
        self.assertEqual(s["astra_classes"]["headings"], {"instruments": 1, "records": 1})
        self.assertEqual(s["astra_classes"]["numbered_structure"], {"instruments": 1, "records": 1})
        self.assertEqual(s["label_findings"], 1)
        self.assertEqual(s["labels_by_number_rule"], {"brackets written": 1, "container word": 2,
                                                      "language label": 2})
        self.assertEqual([u["work_id"] for u in s["undetermined_instruments"]], ["act_synthetic_undetermined"])
        self.assertEqual([(f["source"], f["category"], f["pair"]) for f in result["findings"]],
                         [("Astra 8600dd4", "headings", 2), ("Astra 8600dd4", "numbered_structure", 5),
                          ("labels", "label sequence", 5)])
        self.assertEqual(result["lean_modules"], [{"module": "Gen.TeReo.ActSyntheticTereo",
                                                   "work_id": "act_synthetic_tereo", "theorems": 3, "sha256": sha}])
        first = result["per_instrument"][0]
        self.assertEqual(first["root_id"], "DLM-SYN-TEREO")
        self.assertEqual([p.get("theorem") for p in first["pairs"]],
                         ["Gen.TeReo.ActSyntheticTereo.pair1_labels_match",
                          "Gen.TeReo.ActSyntheticTereo.pair2_labels_match", None,
                          "Gen.TeReo.ActSyntheticTereo.pair4_labels_match", None])
        self.assertEqual((first["pairs"][1]["mi_rules"], first["pairs"][1]["en_rules"]),
                         ({"language label": 1}, {"brackets written": 1, "language label": 1}))
        self.assertNotIn("labels", first["pairs"][0])
        self.assertNotIn(str(Path(tmp)), json.dumps(result))

    def test_report_section_keeps_the_loaded_instruments(self):
        with TemporaryDirectory() as tmp:
            result = self.check(Path(tmp))
        self.assertEqual(parity_section(None, [])["status"], "not run")
        section = parity_section(result, [{"id": "DLM-SYN-TEREO"}])
        self.assertEqual(section["status"], "checked")
        self.assertEqual((section["instruments"], section["instruments_in_parity_results"], section["pairs"]), (1, 2, 5))
        self.assertEqual(section["lean_claims"]["same structure"], 2)
        self.assertEqual(len(section["findings"]), 3)
        # Astra's records and label differences: mechanical, not Lean claims.
        self.assertEqual({row["evidence"] for row in section["findings"]}, {"mechanical"})
        self.assertEqual(section["undetermined"], [])
        none = parity_section(result, [{"id": "DLM-SYN-OTHER"}])
        self.assertEqual((none["instruments"], none["pairs"], none["findings"]), (0, 0, []))

    def test_report_renders_the_section(self):
        with TemporaryDirectory() as tmp:
            result = self.check(Path(tmp))
        with TemporaryDirectory() as tmp:
            ingest_files([ROOT / "fixtures" / "synthetic"], Path(tmp))
            documents = load_instruments(Path(tmp))
        report = build_report(documents, parity=result)
        self.assertEqual(report["te_reo_parity"]["instruments"], 0)
        self.assertEqual(report["summary"]["te_reo_parity_findings"], 0)
        text = render_markdown(report)
        self.assertIn("## Te reo parity", text)
        self.assertIn("| same structure | 0 | 0 | 0 | 0 | 0 |", text)
        self.assertIn("Te reo parity findings", text)
        section = parity_section(result, [{"id": "DLM-SYN-TEREO"}])
        lines = "\n".join(_parity_lines(section))
        self.assertIn("| same structure | 1 | 1 | 1 | 0 | 2 |", lines)
        self.assertIn("| differences in other classes only | 1 | 0 | 0 | 0 | 1 |", lines)
        self.assertIn("| numbered-structure differences | 0 | 0 | 0 | 1 | 0 |", lines)
        self.assertIn("headings at `/` (Astra): Māori [[0, \"crosshead\"]], English [] — mechanical", lines)
        self.assertIn("first difference at label 2: Māori subprov “1” at depth 1, English subprov “2” at depth 1",
                      lines)


if __name__ == "__main__":
    unittest.main()
