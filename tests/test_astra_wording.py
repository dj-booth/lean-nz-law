from pathlib import Path
import unittest


class WordingTests(unittest.TestCase):
    def test_provenance_and_scope(self):
        root = Path(__file__).resolve().parents[1]
        # Backlog B8's wording, word for word.
        notice = ("New Zealand legislation is not subject to copyright under section 27 "
                  "of the Copyright Act 1994. Source: legislation.govt.nz "
                  "(Parliamentary Counsel Office). This project is not an official "
                  "version.")
        for path in ("README.md", "docs/DESIGN.md"):
            text = (root / path).read_text(encoding="utf-8")
            self.assertIn(notice, text)
            self.assertIn("Structural checks of published text. Not legal advice. Not an official version.", text)
            self.assertNotRegex(text.lower(), r"crown copyright|cc[ -]by")
        self.assertIn("What the kernel proves and what it does not",
                      (root / "README.md").read_text(encoding="utf-8"))
