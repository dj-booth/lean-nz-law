"""History-free replay, selection, and failure reporting."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify import run_all
from verify.archives import PINS, extract, revision, tree_hash


class OfflineSuiteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)

    def test_all_checks_and_pins_listed(self):
        names = [name for group in run_all.GROUPS for name in group]
        tools = {p.stem for p in (ROOT / "tools/verify").glob("*.py")
                 if 'add_argument("--check"' in p.read_text()}
        self.assertEqual((set(names), len(names)), (tools, 19))
        self.assertEqual({revision(r) for group in run_all.NEEDS.values() for r in group}, set(PINS))

    def test_full_sha_without_git_or_sidecars(self):
        rev = revision("79fb26a")
        src = self.path / rev
        src.mkdir()
        file = src / "README.md"
        file.write_text("verified")
        with patch.dict(PINS, {rev: tree_hash(src).hex()}), patch("subprocess.run", side_effect=AssertionError):
            self.assertEqual(run_all.availability(None, self.path, rev), "available")
            folder = self.path / "scratch"
            extract(None, folder, [rev], self.path)
            (folder / rev[:7] / file.name).write_text("changed")
            self.assertEqual(file.read_text(), "verified")
            file.write_text("tampered")
            self.assertEqual(run_all.availability(None, self.path, rev), "invalid")
            with self.assertRaisesRegex(ValueError, "Tree mismatch"):
                extract(None, self.path / "other", [rev], self.path)

    def test_skips_only_for_missing_inputs(self):
        empty = ["--archives", str(self.path)]
        for flags, expected in [([], 0), (["--strict"], 1), (empty, 0), ([*empty, "--strict"], 1)]:
            log = StringIO()
            with self.subTest(flags=flags), patch.object(sys, "argv", ["run_all.py", ".", *flags]), \
                    patch.object(run_all, "ROOT", self.path), patch.object(run_all, "check") as check, \
                    redirect_stdout(log):
                self.assertEqual(run_all.main(), expected)
                self.assertEqual(check.call_count, 6)
            for name, keys in run_all.NEEDS.items():
                self.assertIn(f'SKIPPED {name} needs pinned tree {", ".join(keys)}', log.getvalue())
            self.assertIn("6 of 19 passed, 0 failed, 13 skipped", log.getvalue())

    def test_strict_complete_suite(self):
        with patch.object(run_all, "availability", return_value="available"), \
                patch.object(run_all, "check") as check, redirect_stdout(StringIO()) as log:
            self.assertEqual(run_all.suite(None, None, self.path, strict=True), 0)
        self.assertEqual(check.call_count, 19)
        self.assertIn("19 of 19 passed, 0 failed, 0 skipped", log.getvalue())

    def test_bad_tree_and_child_failure_cannot_skip(self):
        (self.path / revision("79fb26a")).mkdir()
        log = StringIO()

        def check(name, *args):
            if name == "scale":
                raise RuntimeError("bad\nrelease")

        with patch.object(run_all, "check", check), redirect_stdout(log):
            self.assertEqual(run_all.suite(None, None, self.path, jobs=2), 1)
        lines = log.getvalue().splitlines()
        self.assertEqual(len(lines), 20)
        self.assertIn("FAIL scale bad release", lines)
        self.assertIn("FAIL timeline invalid pinned tree 79fb26a", lines)
        self.assertIn("PASS reuse", lines)

    def test_plain_review_explains_absent_shards(self):
        (self.path / "xml").mkdir()
        (self.path / "xml/sample.xml").write_text("<act/>")
        proc = subprocess.run([sys.executable, "-B", ROOT / "tools/verify/extract_review.py",
                               self.path, "--check"], capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--diff-stream", proc.stderr)
        self.assertIn("missing diff-00000", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
