"""Vocabulary mutations independent of the archived parser."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from verify.failclosed import Audit, LEGACY, PROBE, compare


class GateTests(unittest.TestCase):
    def audit(self, strict=False):
        return Audit((set(), {"intref"}, {"act", "intref", "summary"} if strict else set(), {"href", "id"}))

    def test_unknown_href_is_a_refusal_even_without_name_gate(self):
        for strict in (True, False):
            row = self.audit(strict).scan(PROBE, "mutation")
            self.assertIn("unknown-astra", row[3])
            self.assertIsNone(self.audit(strict).scan(b'<act><intref href="ok"/></act>', "control"))

    def test_ignored_elements_cannot_hide_structure(self):
        self.assertIsNone(self.audit().scan(b"<summary/>", "empty"))
        for attr in ("href", "id", "label"):
            self.assertTrue(self.audit().scan(f'<summary {attr}=""/>'.encode(), "mutation"))
        self.assertTrue(self.audit().scan(b"<summary><label>1</label></summary>", "child"))

    def test_all_unknown_names_and_first_anchor(self):
        data = b'<act id="a"><x foo="1"/><y id="b" bar="2"/></act>'
        self.assertEqual(self.audit(True).scan(data, "raw"),
                         ("raw", "a", "unseen-markup", ("x", "y"), ("bar", "foo")))

    def test_new_attribute_and_href_alias(self):
        for attr in ("mystery", "x:href"):
            self.assertTrue(self.audit().scan(f'<intref {attr}="x"/>'.encode(), "mutation"))

    def test_refusal_identity_and_multiplicity(self):
        compare([LEGACY], [LEGACY])
        for rows in ([], [LEGACY, LEGACY], [("different", *LEGACY[1:])]):
            with self.assertRaises(ValueError):
                compare(rows, [LEGACY])


class VocabularyChecks(unittest.TestCase):
    def setup_coverage(self, admitted=()):
        from verify.vocabulary import Coverage
        old = (set(), {"intref"}, {"act", "intref"}, {"id", "href"})
        return Coverage(old, (*old[:2], old[2] | set(admitted), old[3]))

    def test_masked_under_gate(self):
        audit = GateTests().audit(True)
        row = audit.scan(b'<act><quote.in id="DLM6955623" href="lost"/></act>', LEGACY[0])
        self.assertEqual(row[2], "unseen-markup")
        self.assertEqual(audit.legacy, LEGACY)
        audit.scan(b"<act/>", "next")
        self.assertIsNone(audit.legacy)

    def test_below_root_nested_once_and_siblings_reset(self):
        coverage = self.setup_coverage()
        GateTests().audit(True).scan(
            b'<act odd=""><x><x><intref id="i" href="a"/></x></x><intref href="b"/></act>',
            "nested", coverage)
        counts = coverage.report()
        self.assertEqual(counts["below_root"]["citation_hrefs"], 1)
        self.assertEqual(counts["by_name"]["x"]["ids"], 1)
        self.assertEqual(counts["by_name"]["@odd"]["intref"], 2)

    def test_arbortext_target_is_required_even_for_repeated_hrefs(self):
        from collections import Counter
        from verify.vocabulary import compare_output
        data = dict(targets=[dict(id="i")], non_targets=[],
                    refs=[dict(kind="intref", href="A", ref_id="i")])
        args = ("test", Counter(i=1), Counter({("intref", "i", "A"): 1}), Counter({("intref", "A"): 2}))
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "atidlm"):
                compare_output(*args, data)
            data["refs"].append(dict(kind="intref", href="A"))
        compare_output(*args, data)
        data["targets"] = []
        with self.assertRaisesRegex(ValueError, "ID"):
            compare_output(*args, data)

    def test_no_admission_without_output(self):
        coverage = self.setup_coverage(["summary"])
        with self.assertRaisesRegex(ValueError, "normalized"):
            GateTests().audit(True).scan(b'<act><summary/></act>', "raw", coverage)
        coverage = self.setup_coverage()
        with self.assertRaisesRegex(ValueError, "resource pair"):
            GateTests().audit(True).scan(b'<act><atidlm:link/></act>', "raw", coverage)

    def test_pinned_denominators(self):
        import json
        results = Path(__file__).resolve().parents[1] / "results/astra"
        for key in ("1edf99b", "79fb26a"):
            data = json.loads((results / f"failclosed-{key}.json").read_bytes())
            self.assertEqual(data["strict"], dict(files_read=8890, normalized=1281, refused=7609,
                             refused_by_reason={"unseen-markup": 7609}, elements=52,
                             attributes=44, signatures=384))
            self.assertEqual(data["legacy"]["accepted"], 8889)
            self.assertEqual(data["legacy"]["masked"], json.loads(json.dumps([LEGACY])))
            self.assertEqual(data["coverage"]["below_root"]["citation_hrefs"], 115112)
            self.assertEqual(sum(data["coverage"]["target_kinds"].values()), 51609)
            self.assertEqual(len(data["coverage"]["by_name"]), 96)
