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
