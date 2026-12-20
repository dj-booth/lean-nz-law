"""Archive checks do not require a Git repository."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from verify.archives import PINS, extract, tree_hash


class ArchiveTests(unittest.TestCase):
    def test_known_git_objects_and_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self.assertEqual(tree_hash(d).hex(), "4b825dc642cb6eb9a060e54bf8d69288fbee4904")
            f = d / "file"
            f.write_bytes(b"")
            f.chmod(0o644)
            regular = tree_hash(d)
            f.chmod(0o755)
            executable = tree_hash(d)
            f.unlink()
            f.symlink_to("missing")
            self.assertEqual(len({regular, executable, tree_hash(d)}), 3)

    def test_replayed_history_needs_no_git_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp, patch("subprocess.run", side_effect=AssertionError):
            d = Path(tmp)
            rev = "1234567" + "0" * 33
            src = d / rev[:7]
            src.mkdir()
            file = src / "README.md"
            file.write_text("review")
            tree = tree_hash(src).hex()
            declaration = src.with_suffix(".tree")
            with patch.dict(PINS, {rev: tree}):
                declaration.write_text("0" * 40)
                with self.assertRaisesRegex(ValueError, "Wrong declared tree"):
                    extract(None, d / "bad", [rev], d)
                declaration.write_text(tree + "\n")
                self.assertEqual(extract(None, d / "ok", [rev], d), {rev: tree})
                (d / "ok" / src.name / file.name).write_text("scratch")
                self.assertEqual(file.read_text(), "review")
                file.write_text("changed")
                with self.assertRaisesRegex(ValueError, "Tree mismatch"):
                    extract(None, d / "changed", [rev], d)
