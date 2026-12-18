"""Portable checks independent of any installed pilot or CI runner."""
import json
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class HygieneTests(unittest.TestCase):
    def test_pilot_override(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, NZW_PILOT_DIR=folder):
            directory = Path(folder) / "xml"
            directory.mkdir()
            sentinel = directory / "act_public_1961_43_test.xml"
            sentinel.touch()
            # Import afresh so the test also catches defaults bound too early.
            run = runpy.run_path(str(ROOT / "tools/mutation/run.py"))
            if run["default_xml"]() != sentinel:
                self.fail("mutation did not honour NZW_PILOT_DIR")
            for name in ("amend", "parity", "recount"):
                test = runpy.run_path(str(ROOT / "tests" / f"test_astra_{name}.py"))
                if test["PILOT"] != directory:
                    self.fail(name + " did not honour NZW_PILOT_DIR")

    def test_bounded_values_and_exact_local_export(self):
        from verify.census import Vocabulary, decode, difference
        pilot, full = Vocabulary(), Vocabulary()
        pilot.attributes["href"]["known"] = 1
        changes = {f"ref{i:03}": 1 for i in range(110)}
        changes["ref100"] = 8
        full.attributes["href"].update(changes)
        full.attributes["href"]["known"] = 12
        report = difference(pilot, full)
        info = report["large_values"]["href"]
        self.assertEqual((info["distinct"], info["occurrences"]), (110, 117))
        self.assertEqual(len(info["top_10"]), 10)
        self.assertEqual(info["top_10"][:2], [["ref100", 8], ["ref000", 1]])
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(report, difference(pilot, full, Path(folder)))
            rows = json.loads((Path(folder) / "values-001.json").read_bytes())["rows"]
            self.assertEqual({x for _, entry in rows for x in decode(entry)}, set(changes))

    def test_review_file_is_separate_from_corpus_reports(self):
        from verify.scale import corpus_reports
        with tempfile.TemporaryDirectory() as folder:
            files = {"scale.json", "review-claude-bad.json", "stale.json"}
            for name in files | {"review-claude-bb6f038.json", "b12-crosscheck.json",
                                 "second-reader-sample.json"}:
                (Path(folder) / name).touch()
            self.assertEqual(corpus_reports(Path(folder)), files)

    def test_summary_reproduces_hand_check_windows(self):
        from html import escape
        rows = json.loads((ROOT / "results/astra/extref-sample.json").read_bytes())["rows"]
        summary = (ROOT / "docs/astra/SUMMARY.md").read_text(encoding="utf-8")
        self.assertEqual(len(rows), 30)
        for i, row in enumerate(rows, 1):
            lines = "<br>".join(escape(s, quote=False) for s in row["excerpt"])
            self.assertIn(f'| {i} | `{row["file"]}` | {row["ordinal"]} | `{row["href"]}` | '
                          f'<code>{lines}</code> |', summary)
