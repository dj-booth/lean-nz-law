"""The report's instrument store and loader (queue 09 item 4, queue 10 item 3).

tools/report.py reads the instruments through ``nzlaw.instruments``: each
slimmed to the fields a check reads, held compressed, and read back one at
a time. The report must be the same, byte for byte, as from every full
instrument held in memory at once.
"""

from __future__ import annotations

import io
import json
import re
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "docs" / "review"))

import report_memory  # noqa: E402
from nzlaw.generate import load_instruments  # noqa: E402
from nzlaw.instruments import (  # noqa: E402
    RECORD_LISTS,
    UNREAD_FIELDS,
    UNREAD_TOP,
    InstrumentStore,
    for_report,
    in_id_order,
    notes_count,
)
from nzlaw.report import build_report, write_report  # noqa: E402

NORMALIZED = ROOT / "fixtures" / "synthetic" / "normalized"
COMMITTED = ROOT / "results" / "fixtures"
# The modules whose checks read the instruments for the report.
REPORT_MODULES = ("faults.py", "chains.py", "report.py", "corpus.py", "cite.py")


def dump(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)


def records(rows: list) -> list[dict]:
    """Every record of a record list, tree nodes' children included."""

    out = []
    for row in rows:
        if isinstance(row, dict):
            out.append(row)
            out.extend(records(row.get("children") or []))
    return out


class StoreTests(unittest.TestCase):
    def test_the_store_gives_the_loaders_order_on_every_pass(self):
        listed = [item["id"] for item in load_instruments(NORMALIZED)]
        store = InstrumentStore.load(NORMALIZED)
        self.assertEqual(len(store), len(listed))
        self.assertEqual([item["id"] for item in store], listed)
        self.assertEqual([item["id"] for item in store], listed)
        # Already in id order: the checks do not sort (and load) it.
        self.assertIs(in_id_order(store), store)

    def test_equal_ids_keep_their_order(self):
        # load_instruments sorts paths, then sorts by id, stably.
        documents = [{"id": "B", "n": 1}, {"id": "A", "n": 2}, {"id": "B", "n": 3}]
        self.assertEqual([item["n"] for item in InstrumentStore(documents)], [2, 1, 3])
        self.assertEqual([item["n"] for item in in_id_order(documents)], [2, 1, 3])

    def test_each_pass_reads_new_dicts(self):
        store = InstrumentStore(load_instruments(NORMALIZED))
        first = next(iter(store))
        first["title"] = "changed"
        first["refs"].clear()
        again = next(iter(store))
        self.assertNotEqual(again["title"], "changed")
        self.assertEqual(again, load_instruments(NORMALIZED)[0])

    def test_the_report_from_the_store_is_the_committed_report(self):
        with TemporaryDirectory() as tmp:
            json_path, md_path = write_report(InstrumentStore.load(NORMALIZED), Path(tmp))
            self.assertEqual(json_path.read_bytes(), (COMMITTED / "report.json").read_bytes())
            self.assertEqual(md_path.read_bytes(), (COMMITTED / "report.md").read_bytes())

    def test_full_slimmed_and_stored_instruments_give_one_report(self):
        full = dump(build_report(load_instruments(NORMALIZED)))
        slimmed = dump(build_report([for_report(item) for item in load_instruments(NORMALIZED)]))
        stored = dump(build_report(InstrumentStore.load(NORMALIZED)))
        self.assertEqual(slimmed, full)
        self.assertEqual(stored, full)


class SlimTests(unittest.TestCase):
    def test_for_report_drops_only_what_no_check_reads(self):
        for document in load_instruments(NORMALIZED):
            notes = len(document["notes"])
            slim = for_report(json.loads(json.dumps(document)))
            self.assertNotIn("notes", slim)
            self.assertEqual((slim["notes_count"], notes_count(slim), notes_count(document)), (notes,) * 3)
            self.assertFalse(set(UNREAD_TOP) & slim.keys())
            for key in RECORD_LISTS:
                before = records(document[key])
                after = records(slim[key])
                self.assertEqual(len(after), len(before))
                for old, new in zip(before, after):
                    self.assertFalse(UNREAD_FIELDS & new.keys())
                    kept = {name: value for name, value in old.items() if name not in UNREAD_FIELDS}
                    if "children" in kept:
                        kept["children"] = new["children"]
                    self.assertEqual(new, kept)
            # Everything else is as it was.
            rest = {key: value for key, value in document.items()
                    if key not in UNREAD_TOP and key not in RECORD_LISTS and key != "notes"}
            self.assertEqual({key: slim[key] for key in rest}, rest)
        self.assertIsNone(notes_count({"id": "X"}))

    def test_no_check_names_a_field_the_loader_drops(self):
        # A check that starts reading one of these fields must stop the
        # loader dropping it, or the report would silently lose it.
        for name in REPORT_MODULES:
            text = (ROOT / "tools" / "nzlaw" / name).read_text(encoding="utf-8")
            for field in sorted(UNREAD_FIELDS | set(UNREAD_TOP)):
                with self.subTest(module=name, field=field):
                    self.assertIsNone(re.search(r"""["']""" + re.escape(field) + r"""["']""", text))


class MemoryCheckTests(unittest.TestCase):
    def test_more_than_ten_percent_above_the_record_fails(self):
        self.assertFalse(report_memory.over_limit(110, 100))
        self.assertTrue(report_memory.over_limit(111, 100))
        self.assertFalse(report_memory.over_limit(50, 100))

    def test_the_check_script_exits_by_the_record(self):
        run = {"rc": 0, "peak_bytes": 1000, "peak_gib": 0.0, "wall_seconds": 1.0, "report_json_sha256": "x"}

        def check(args: list[str], **changes) -> int:
            with mock.patch.object(report_memory, "measure", return_value={**run, **changes}), \
                    mock.patch.object(report_memory, "revision", return_value="abc1234"), \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                return report_memory.main(args)

        with TemporaryDirectory() as tmp:
            norm = Path(tmp) / "norm"
            norm.mkdir()
            (norm / "A.json").write_text("{}", encoding="utf-8")
            args = [str(norm), "ids", "parity", str(Path(tmp) / "out"), "--record", str(Path(tmp) / "record.json")]
            self.assertEqual(check(args), 2)  # nothing recorded yet
            self.assertEqual(check(args + ["--write"]), 0)
            self.assertEqual(check(args), 0)
            self.assertEqual(check(args, peak_bytes=1100), 0)  # 10% above: still within
            self.assertEqual(check(args, peak_bytes=1101), 1)
            self.assertEqual(check(args, rc=1), 1)  # the report failed
            (norm / "B.json").write_text("{}", encoding="utf-8")
            self.assertEqual(check(args), 2)  # another corpus: not comparable

    def test_the_recorded_peak_is_within_four_gib_and_the_report_unchanged(self):
        record = json.loads((ROOT / "results" / "corpus" / "report-memory.json").read_text(encoding="utf-8"))
        self.assertEqual(record["tolerance"], report_memory.TOLERANCE)
        self.assertTrue(record["runs"])
        before = record["before"]["runs"][0]
        for run in record["runs"].values():
            self.assertEqual(run["files"], 8890)
            self.assertLessEqual(run["peak_bytes"], 4 * 2**30)
            self.assertLess(run["peak_gib"], min(before["peak_gib"]))
            self.assertEqual(run["report_json_sha256"], before["report_json_sha256"])


if __name__ == "__main__":
    unittest.main()
