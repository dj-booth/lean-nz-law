"""docs/review/corpus_run_summary.py, on a runner work folder of the three synthetic fixtures.

The summary counts the runner's invocations from runs.jsonl, adds up a
stage's time only where it did the work, counts the Lean modules by kind and
an instrument as fully checked only when its data module, check module and
every part were proved, measures the work folder's parts, extrapolates
(a folder against itself predicts itself), joins a ledger module by module
and reads the last line run_logged.py wrote. No Lean is run: the proof
journal is written by the test.

Structural checks of published text, not legal advice. Not an official version.
"""

from __future__ import annotations

import io
import json
import shutil
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "docs" / "review"))

import corpus_run  # noqa: E402
import corpus_run_summary as S  # noqa: E402
from nzlaw import runner as R  # noqa: E402

SYNTHETIC = ROOT / "fixtures" / "synthetic"
NAMES = ("synth-host-act", "synth-other-act", "synth-repealed-act")


def cli(*args: str) -> int:
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return corpus_run.main([*args, "--classification", "synthetic"])


class SummaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TemporaryDirectory()
        base = Path(self.tmp.name)
        self.xml, self.work = base / "xml", base / "work"
        self.xml.mkdir()
        for name in NAMES:
            shutil.copy(SYNTHETIC / f"{name}.xml", self.xml / f"{name}.xml")
        self.assertEqual(cli(str(self.xml), str(self.work)), 0)  # cold: ingest and index
        self.assertEqual(cli(str(self.xml), str(self.work)), 0)  # warm: nothing to do
        runner = R.Runner(self.xml, self.work, "synthetic", log=lambda *_: None)
        runner.ingest()
        runner.index()
        runner.generate()
        runner.run["stages"]["prove"] = {"limit_mb": 1000, "lean": "test"}
        runner.finish()
        self.modules = json.loads((self.work / "modules.json").read_text(encoding="utf-8"))
        self.proofs = []
        for number, row in enumerate(self.modules):
            for kind, path in (("data", f"Gen/Data/{row['module']}"), ("check", f"Gen/Check/{row['module']}")):
                self.proofs.append({"path": path, "kind": kind, "id": row["id"], "title": row["title"], "rc": 0,
                                    "killed": None, "bytes": 100 + number, "wall_s": 0.5 + number,
                                    "cpu_s": 0.4 + number, "peak_rss_mb": 300 + 300 * number})
        self.write_proofs()
        out = self.work / "proj" / ".lake" / "build" / "lib" / "lean"
        for number, record in enumerate(self.proofs):  # stand-in .olean files, 1,000 to 6,000 bytes
            (out / f"{record['path']}.olean").parent.mkdir(parents=True, exist_ok=True)
            (out / f"{record['path']}.olean").write_bytes(b"o" * (1000 * (number + 1)))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_proofs(self) -> None:
        (self.work / "proofs.jsonl").write_text("".join(json.dumps(record) + "\n" for record in self.proofs),
                                                encoding="utf-8")

    def test_invocations_and_the_cold_time_of_each_stage(self):
        summary = S.summarize(self.work)
        self.assertEqual((summary["files"], summary["normalized"], summary["refused"]), (3, 3, 0))
        rows = summary["invocations"]
        self.assertEqual(len(rows), 2)  # the two CLI runs; runs.jsonl is the CLI's record
        self.assertEqual((rows[0]["ingest"]["parsed"], rows[0]["index"]["rebuilt"]), (3, True))
        self.assertEqual((rows[1]["ingest"]["cached"], rows[1]["index"]["rebuilt"]), (3, False))
        cold = S.cold_seconds(summary)
        self.assertEqual(cold["ingest"], rows[0]["ingest"]["seconds"])
        self.assertEqual(cold["index"], rows[0]["index"]["seconds"])

    def test_lean_modules_by_kind_and_fully_checked_instruments(self):
        lean = S.summarize(self.work)["lean_modules"]
        self.assertEqual((lean["modules_recorded"], lean["rc_0"]), (6, 6))
        self.assertEqual({kind: row["modules"] for kind, row in lean["by_kind"].items()}, {"check": 3, "data": 3})
        self.assertEqual(lean["peak_rss_mb"]["max"], 900)
        self.assertEqual(lean["above_half_the_limit"], 4)  # 600 and 900 MB, twice each, over 500 MB
        self.assertEqual(lean["largest_peak_rss"][0]["peak_rss_mb"], 900)
        self.assertEqual(S.summarize(self.work)["instruments"]["fully_checked"], 3)
        self.proofs[1]["rc"] = 1  # one check module not proved
        self.write_proofs()
        found = S.summarize(self.work)
        self.assertEqual(found["instruments"]["fully_checked"], 2)
        self.assertEqual(found["lean_modules"]["rc_other"], ["1"])

    def test_disk_parts_add_up(self):
        summary = S.summarize(self.work)
        manifest = [json.loads(line) for line in (self.work / "manifest.jsonl").read_text().splitlines()]
        self.assertEqual(summary["disk"]["xml"]["bytes"], sum(path.stat().st_size for path in self.xml.iterdir()))
        self.assertEqual(summary["disk"]["normalized_json"]["bytes"], sum(row["json_bytes"] for row in manifest))
        self.assertEqual(summary["disk"]["lean_sources"]["files"], 6)
        parts = sum(part["bytes"] for name, part in summary["disk"].items()
                    if isinstance(part, dict) and name != "xml")
        self.assertEqual(summary["disk"]["work_folder_total_bytes"], parts)
        self.assertEqual(summary["disk"]["smallest_module_olean_bytes"], 1000)

    def test_a_folder_extrapolated_from_itself_predicts_itself(self):
        summary = S.summarize(self.work)
        summary["cold_seconds"] = S.cold_seconds(summary)
        found = S.extrapolate(summary, summary)
        self.assertEqual((found["scale_by_xml_bytes"], found["scale_by_file_count"]), (1.0, 1.0))
        for name, row in found["figures"].items():
            if row["pilot"]:
                self.assertEqual(row["measured_over_bytes_prediction"], 1.0, name)
                self.assertEqual(row["measured_over_files_prediction"], 1.0, name)
        # Two modules a file at the smallest, plus the rest scaled: itself again.
        self.assertEqual(found["two_term_rule"]["lean_wall_s_sum"]["fixed_per_module"], 0.5)
        self.assertEqual(found["two_term_rule"]["olean_bytes"]["fixed_per_module"], 1000)
        for name, row in found["two_term_rule"].items():
            self.assertEqual(row["modules_assumed"], 6, name)
            self.assertEqual(row["measured_over_predicted"], 1.0, name)

    def test_the_most_imported_data_modules_and_their_importers_proof_time(self):
        found = S.summarize(self.work)["instruments"]["most_imported"]
        importers = {}
        for row in self.modules:
            for ident in row["imports"]:
                importers.setdefault(ident, []).append(row)
        self.assertTrue(importers, "the fixtures cite each other")
        self.assertEqual({row["id"]: row["imported_by"] for row in found},
                         {ident: len(rows) for ident, rows in importers.items()})
        walls = {record["path"]: record["wall_s"] for record in self.proofs}
        for row in found:
            self.assertEqual(row["importers_check_wall_s"],
                             round(sum(walls[f"Gen/Check/{r['module']}"] for r in importers[row["id"]]), 1))

    def test_a_ledger_joined_with_itself_has_no_differences(self):
        found = S.compare_ledger(self.work, self.work / "proofs.jsonl")
        self.assertEqual((found["paths_in_both"], found["rc_0_in_both"]), (6, 6))
        self.assertEqual(found["wall_s_sum"]["here"], found["wall_s_sum"]["there"])
        self.assertEqual(found["peak_rss_mb_difference"]["abs_over_50_mb"], 0)
        self.assertEqual(found["wall_ratio_here_over_there_modules_of_1_s_or_more"]["p50"], 1.0)
        split = found["wall_s_by_this_runs_module_time"]
        self.assertEqual((split["under_1_s_here"]["modules"], split["1_s_or_more_here"]["modules"]), (2, 4))
        self.assertEqual(split["under_1_s_here"]["wall_s_here"], split["under_1_s_here"]["wall_s_there"])

    def test_the_last_run_logged_line_is_read(self):
        log = Path(self.tmp.name) / "run.log"
        log.write_text("[run_logged] rc=3 wall_s=1.0 peak_rss_mb=10\nmore output\n"
                       "[run_logged] rc=0 wall_s=12.5 peak_rss_mb=1234\n", encoding="utf-8")
        self.assertEqual(S.logged(log), {"rc": 0, "wall_s": 12.5, "peak_rss_mb": 1234})
        log.write_text("no line\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            S.logged(log)


if __name__ == "__main__":
    unittest.main()
