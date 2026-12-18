"""The copyright and disclaimer wording, everywhere in the repository (backlog B8).

* Every statement that New Zealand legislation has no copyright is the
  backlog's sentence, word for word.
* "Crown copyright" and "CC BY" appear only where a line is about something
  other than legislation (the PCO's DTD, the site's other content), or where
  this project's notes say the wording was removed.
* Every report header starts with the disclaimer, and the disclaimer starts
  with the backlog's three sentences.
"""

from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw import COPYRIGHT_NOTE, DISCLAIMER  # noqa: E402

COPYRIGHT = ("New Zealand legislation is not subject to copyright under section 27 of the Copyright Act 1994. "
             "Source: legislation.govt.nz (Parliamentary Counsel Office). This project is not an official version.")
HEADER = "Structural checks of published text. Not legal advice. Not an official version"
TEXT_SUFFIXES = {".md", ".py", ".lean", ".xml", ".json", ".txt", ".toml", ".jsonl"}
# The backlog's two phrases no file may hold, not even negated, and the
# licence words; tests/test_build_site.py checks the generated site with them.
LAW_PHRASES = re.compile(r"law is wrong|error in the law", re.IGNORECASE)
LICENCE_WORDS = re.compile(r"crown copyright|\bcc[ -]by\b", re.IGNORECASE)
# Files with a line naming Crown copyright or CC BY, and why each may.
LICENCE_LINES = {
    "docs/review/PCO-MARKUP-SPEC.md": "the PCO's DTD and the site's material other than legislation",
    "docs/PILOT-claude.md": "the PCO's DTD",
    "docs/astra/ASTRA7.md": "the PCO's DTD and the site's other material",
    "docs/BACKLOG-claude.md": "records that the wording was removed",
    "docs/REPORT-POLISH.md": "records that the wording was removed, and the proposal for the plan",
    "tests/test_astra_wording.py": "the test that the README and design notes have none",
    "tests/test_wording.py": "this test",
}


def tracked_text_files() -> list[str]:
    """Committed files, and new ones git does not ignore."""

    try:
        listed = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                                capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return []
    return [name for name in listed.stdout.splitlines() if Path(name).suffix in TEXT_SUFFIXES]


def joined(text: str) -> str:
    """Text with Python's adjacent string literals and all line breaks and
    runs of spaces (and a Markdown quote's ``>``) folded, so a sentence split
    across lines reads as one."""

    text = re.sub(r"\"\s*\n\s*\"", "", text)
    text = re.sub(r"\n\s*>?\s*", " ", text)
    return re.sub(r"[ \t]+", " ", text)


class WordingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = tracked_text_files()
        if not cls.files:
            raise unittest.SkipTest("not a git checkout")

    def test_the_constants(self):
        self.assertEqual(COPYRIGHT_NOTE, COPYRIGHT)
        self.assertTrue(DISCLAIMER.startswith(HEADER))

    def test_every_copyright_statement_is_the_backlog_sentence(self):
        found, wrong = 0, []
        for name in self.files:
            text = joined((ROOT / name).read_text(encoding="utf-8", errors="replace"))
            for match in re.finditer(r"not subject to copyright", text):
                found += 1
                start = text.rfind("New Zealand legislation is", 0, match.start())
                sentence = text[start:start + len(COPYRIGHT)] if start >= 0 else ""
                if sentence != COPYRIGHT:
                    wrong.append(f"{name}: …{text[max(0, match.start() - 60):match.end() + 120]}…")
        self.assertGreater(found, 5)
        self.assertEqual(wrong, [])

    def test_crown_copyright_and_cc_by_only_where_not_about_legislation(self):
        stray = []
        for name in self.files:
            text = (ROOT / name).read_text(encoding="utf-8", errors="replace")
            if LICENCE_WORDS.search(text) and name not in LICENCE_LINES:
                stray.append(name)
        self.assertEqual(stray, [])

    def test_no_file_says_the_law_is_wrong(self):
        # The backlog's rule: never write either phrase, not even negated.
        # Only the tests that look for them may hold them.
        allowed = {"tests/test_wording.py", "tests/test_coverage.py"}
        found = [name for name in self.files if name not in allowed and LAW_PHRASES.search(
            (ROOT / name).read_text(encoding="utf-8", errors="replace"))]
        self.assertEqual(found, [])

    def test_report_headers(self):
        for name in self.files:
            if not name.startswith("results/fixtures/"):
                continue
            text = (ROOT / name).read_text(encoding="utf-8")
            if name.endswith(".md"):
                self.assertEqual(text.splitlines()[2], f"**{DISCLAIMER}**", name)
            elif name.endswith(".json"):
                self.assertIn(f'"disclaimer": "{DISCLAIMER}"', text, name)


if __name__ == "__main__":
    unittest.main()
