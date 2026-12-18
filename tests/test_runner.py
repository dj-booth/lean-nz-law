"""The incremental corpus runner (backlog B9): tools/corpus_run.py and nzlaw.runner.

On the three synthetic fixtures, copied to a temporary folder: the runner's
JSON is what tools/ingest.py writes; a second run does nothing again; a
change re-does only what it touches (a comment: one file parsed, the Lean
modules left alone); a removed file's JSON and modules go; a second file
with a root id already seen is refused, and kept once the first is gone;
unknown reference-like markup is refused and logged; a batch stops and the
next run goes on; the manifest has version_id, sha256, code commit and
counts; the corpus manifest's works with no XML are logged as metadata; and
a stage's code key covers every nzlaw module Python loads for it. With
``lake`` on the path, ``LeanRunnerTests`` also proves the modules.

Structural checks of published text, not legal advice. Not an official version.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import corpus_run  # noqa: E402
from nzlaw import runner as R  # noqa: E402
from nzlaw.ingest import ingest_files  # noqa: E402

SYNTHETIC = ROOT / "fixtures" / "synthetic"
NAMES = ("synth-host-act", "synth-other-act", "synth-repealed-act")
UNKNOWN = """<?xml version="1.0" encoding="UTF-8"?>
<act id="DLM-SYN-UNKNOWN" year="2011" act.no="9004" act.type="public" stage="in-force" xml:lang="en-NZ">
  <cover><title>Synthetic Unknown Markup Act 2011</title></cover>
  <body><prov id="DLM-U-1"><label>1</label><prov.body><para>
    <text>See <crossref target="DLM-C-9">section 9</crossref>.</text>
  </para></prov.body></prov></body>
</act>
"""


def quiet(*_args) -> None:
    pass


def stages(xml: Path, work: Path, manifest: Path | None = None, keys: dict | None = None) -> dict:
    """Ingest, index and generate (no Lean), as tools/corpus_run.py --lean does before proving."""

    runner = R.Runner(xml, work, "synthetic", manifest, log=quiet)
    runner.keys.update(keys or {})
    runner.ingest()
    runner.index()
    runner.generate()
    runner.finish()
    return runner.run["stages"]


def cli(*args: str) -> int:
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return corpus_run.main([*args, "--classification", "synthetic"])


class RunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TemporaryDirectory()
        self.xml = Path(self.tmp.name) / "xml"
        self.work = Path(self.tmp.name) / "work"
        self.xml.mkdir()
        for name in NAMES:
            shutil.copy(SYNTHETIC / f"{name}.xml", self.xml / f"{name}.xml")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def manifest(self) -> list[dict]:
        return [json.loads(line) for line in (self.work / "manifest.jsonl").read_text(encoding="utf-8").splitlines()]

    def lean_texts(self) -> dict[str, bytes]:
        gen = self.work / "proj" / "Gen"
        return {path.relative_to(gen).as_posix(): path.read_bytes() for path in sorted(gen.rglob("*.lean"))}

    def test_cold_run_writes_what_the_ingest_tool_writes(self):
        found = stages(self.xml, self.work)
        self.assertEqual({key: found["ingest"][key] for key in ("files", "parsed", "cached", "normalized", "refused")},
                         {"files": 3, "parsed": 3, "cached": 0, "normalized": 3, "refused": 0})
        self.assertEqual(sorted(path.name for path in (self.work / "norm").glob("*.json")),
                         [f"{name}.json" for name in NAMES])
        out = Path(self.tmp.name) / "ingest-tool"
        refusals: list[dict] = []
        ingest_files([self.xml], out, "synthetic", refusals=refusals)
        self.assertEqual(refusals, [])
        self.assertEqual(sorted(path.read_bytes() for path in (self.work / "norm").glob("*.json")),
                         sorted(path.read_bytes() for path in out.glob("*.json")))
        self.assertTrue(found["index"]["rebuilt"])
        self.assertEqual(found["index"]["uniqueness"]["root_ids"], 3)
        self.assertEqual(found["index"]["uniqueness"]["root_ids_in_more_than_one_file"], 0)
        self.assertTrue(found["generate"]["regenerated"])
        self.assertEqual(found["generate"]["instruments"], 3)
        self.assertEqual(sorted(self.lean_texts()), ["Check/DlmSynHost.lean", "Check/DlmSynOther.lean",
                                                     "Check/DlmSynRepealed.lean", "Data/DlmSynHost.lean",
                                                     "Data/DlmSynOther.lean", "Data/DlmSynRepealed.lean"])

    def test_manifest_and_refusal_file(self):
        stages(self.xml, self.work)
        rows = self.manifest()
        self.assertEqual([row["version_id"] for row in rows], list(NAMES))
        commit = R.code_commit()["commit"]
        for row in rows:
            data = (self.xml / row["file"]).read_bytes()
            self.assertEqual(row["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(row["bytes"], len(data))
            self.assertEqual(row["code_commit"], commit)
            self.assertEqual(row["status"], "normalized")
            self.assertEqual(row["json_sha256"], hashlib.sha256((self.work / "norm" / row["json"]).read_bytes())
                             .hexdigest())
            self.assertEqual(set(row["counts"]), {"provisions", "non_host_provisions", "targets", "non_targets",
                                                  "references", "host_references", "history_notes"})
        self.assertEqual(rows[0]["root_id"], "DLM-SYN-HOST")
        self.assertEqual(rows[0]["corpus_manifest"], "no manifest")
        refusals = json.loads((self.work / "norm.refusals.json").read_text(encoding="utf-8"))
        self.assertEqual(refusals["kind"], "ingest-refusals")
        self.assertEqual(refusals["refusals"], [])
        self.assertEqual(refusals["summary"]["files_read"], 3)
        self.assertEqual(refusals["summary"]["normalized"], 3)
        run = json.loads((self.work / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run["code"]["commit"], commit)
        self.assertEqual(set(run["keys"]), {"ingest", "index", "generate"})
        self.assertIn("Not legal advice", run["disclaimer"])

    def test_second_run_does_nothing_again(self):
        stages(self.xml, self.work)
        texts = self.lean_texts()
        found = stages(self.xml, self.work)
        self.assertEqual((found["ingest"]["parsed"], found["ingest"]["cached"]), (0, 3))
        self.assertFalse(found["index"]["rebuilt"])
        self.assertFalse(found["generate"]["regenerated"])
        self.assertEqual(self.lean_texts(), texts)

    def test_a_comment_reparses_one_file_and_leaves_the_lean_modules(self):
        stages(self.xml, self.work)
        norm = {path.name: path.read_bytes() for path in (self.work / "norm").glob("*.json")}
        path = self.xml / "synth-other-act.xml"
        path.write_bytes(path.read_bytes().replace(b"?>", b"?><!-- a comment -->", 1))
        found = stages(self.xml, self.work)
        self.assertEqual((found["ingest"]["parsed"], found["ingest"]["cached"]), (1, 2))
        self.assertTrue(found["index"]["rebuilt"])
        self.assertFalse(found["generate"]["regenerated"])
        self.assertEqual({path.name: path.read_bytes() for path in (self.work / "norm").glob("*.json")}, norm)

    def test_a_changed_provision_rewrites_only_the_modules_it_touches(self):
        stages(self.xml, self.work)
        texts = self.lean_texts()
        path = self.xml / "synth-other-act.xml"
        path.write_bytes(path.read_bytes().replace(b'<prov id="DLM-C-9">',
                                                   b'<prov id="DLM-C-9" deletion-status="repealed">'))
        found = stages(self.xml, self.work)
        self.assertEqual((found["ingest"]["parsed"], found["ingest"]["cached"]), (1, 2))
        self.assertTrue(found["generate"]["regenerated"])
        after = self.lean_texts()
        changed = sorted(name for name in after if after[name] != texts[name])
        self.assertIn("Data/DlmSynOther.lean", changed)
        self.assertNotIn("Data/DlmSynHost.lean", changed)
        self.assertNotIn("Data/DlmSynRepealed.lean", changed)
        self.assertEqual(found["generate"]["written"], len(changed))
        self.assertEqual(found["generate"]["unchanged"], len(after) - len(changed))

    def test_a_module_deleted_by_hand_is_written_again(self):
        stages(self.xml, self.work)
        texts = self.lean_texts()
        (self.work / "proj" / "Gen" / "Check" / "DlmSynOther.lean").unlink()
        found = stages(self.xml, self.work)
        self.assertTrue(found["generate"]["regenerated"])
        self.assertEqual((found["generate"]["written"], found["generate"]["unchanged"]), (1, 5))
        self.assertEqual(self.lean_texts(), texts)

    def test_a_file_moved_to_a_subfolder_is_not_parsed_again(self):
        stages(self.xml, self.work)
        texts = self.lean_texts()
        (self.xml / "sub").mkdir()
        (self.xml / "synth-host-act.xml").rename(self.xml / "sub" / "synth-host-act.xml")
        found = stages(self.xml, self.work)
        self.assertEqual((found["ingest"]["parsed"], found["ingest"]["cached"]), (0, 3))
        self.assertEqual({row["version_id"]: row["file"] for row in self.manifest()}["synth-host-act"],
                         "sub/synth-host-act.xml")
        self.assertTrue(found["index"]["rebuilt"])  # the index records paths
        self.assertEqual(self.lean_texts(), texts)

    def test_a_removed_file_loses_its_json_and_modules(self):
        stages(self.xml, self.work)
        (self.xml / "synth-repealed-act.xml").unlink()
        found = stages(self.xml, self.work)
        self.assertEqual(found["ingest"]["removed_json"], 1)
        self.assertFalse((self.work / "norm" / "synth-repealed-act.json").exists())
        self.assertEqual([row["version_id"] for row in self.manifest()], list(NAMES[:2]))
        self.assertEqual(found["generate"]["removed"], 2)
        self.assertNotIn("Data/DlmSynRepealed.lean", self.lean_texts())

    def test_a_second_file_with_a_seen_root_id_is_refused_then_kept_when_the_first_goes(self):
        shutil.copy(self.xml / "synth-other-act.xml", self.xml / "zz-twin.xml")
        self.assertEqual(cli(str(self.xml), str(self.work)), 2)
        rows = {row["version_id"]: row for row in self.manifest()}
        self.assertEqual(rows["synth-other-act"]["status"], "normalized")
        self.assertEqual(rows["zz-twin"]["status"], "refused")
        refusals = json.loads((self.work / "norm.refusals.json").read_text(encoding="utf-8"))
        self.assertEqual([(row["file"], row["reason"]) for row in refusals["refusals"]],
                         [("zz-twin.xml", "collision")])
        self.assertFalse((self.work / "norm" / "zz-twin.json").exists())
        run = json.loads((self.work / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run["stages"]["index"]["uniqueness"]["root_ids_in_more_than_one_file"], 1)
        # The first goes: the second is kept, and nothing is refused.
        (self.xml / "synth-other-act.xml").unlink()
        self.assertEqual(cli(str(self.xml), str(self.work)), 0)
        rows = {row["version_id"]: row for row in self.manifest()}
        self.assertEqual(sorted(rows), ["synth-host-act", "synth-repealed-act", "zz-twin"])
        self.assertEqual(rows["zz-twin"]["status"], "normalized")
        self.assertTrue((self.work / "norm" / "zz-twin.json").exists())
        self.assertFalse((self.work / "norm" / "synth-other-act.json").exists())
        refusals = json.loads((self.work / "norm.refusals.json").read_text(encoding="utf-8"))
        self.assertEqual(refusals["refusals"], [])

    def test_unknown_reference_like_markup_is_refused_and_logged(self):
        (self.xml / "synth-unknown.xml").write_text(UNKNOWN, encoding="utf-8")
        found = stages(self.xml, self.work)
        self.assertEqual((found["ingest"]["normalized"], found["ingest"]["refused"]), (3, 1))
        refusals = json.loads((self.work / "norm.refusals.json").read_text(encoding="utf-8"))
        [refusal] = refusals["refusals"]
        self.assertEqual(refusal["file"], "synth-unknown.xml")
        self.assertIn("unseen-markup", {reason["reason"] for reason in refusal["reasons"]})
        self.assertIn("crossref", refusal["elements"])
        self.assertEqual((refusal["root"], refusal["root_id"]), ("act", "DLM-SYN-UNKNOWN"))
        rows = {row["version_id"]: row for row in self.manifest()}
        self.assertEqual(rows["synth-unknown"]["status"], "refused")
        self.assertFalse((self.work / "norm" / "synth-unknown.json").exists())
        self.assertEqual(found["generate"]["instruments"], 3)
        # Refused files are cached too: the next run does not parse it again.
        found = stages(self.xml, self.work)
        self.assertEqual((found["ingest"]["parsed"], found["ingest"]["refused"]), (0, 1))

    def test_a_root_element_other_than_act_or_regulation_is_refused(self):
        # The corpus has only <act> (2,992) and <regulation> (5,898) roots;
        # any other root is outside the checked vocabulary, so the file is
        # refused, not read as one of them.
        bill = UNKNOWN.replace("<act ", "<bill ").replace("</act>", "</bill>").replace(
            '<crossref target="DLM-C-9">section 9</crossref>', "section 9").replace("DLM-SYN-UNKNOWN", "DLM-SYN-BILL")
        (self.xml / "synth-bill.xml").write_text(bill, encoding="utf-8")
        found = stages(self.xml, self.work)
        self.assertEqual((found["ingest"]["normalized"], found["ingest"]["refused"]), (3, 1))
        self.assertEqual(found["ingest"]["root_elements"], {"act": 3, "bill": 1})
        [refusal] = json.loads((self.work / "norm.refusals.json").read_text(encoding="utf-8"))["refusals"]
        self.assertEqual((refusal["file"], refusal["reason"], refusal["elements"]),
                         ("synth-bill.xml", "unseen-markup", ["bill"]))
        self.assertEqual((refusal["root"], refusal["root_id"]), ("bill", "DLM-SYN-BILL"))
        self.assertEqual(cli(str(self.xml), str(self.work)), 2)

    def test_the_cli_exits_2_on_every_run_while_a_file_is_refused(self):
        # Fail loudly (N01), as tools/ingest.py does: the other files are
        # still ingested and indexed, and the exit code says one was not.
        (self.xml / "synth-unknown.xml").write_text(UNKNOWN, encoding="utf-8")
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            self.assertEqual(corpus_run.main([str(self.xml), str(self.work), "--classification", "synthetic"]), 2)
        self.assertIn("1 file(s) refused (unseen-markup 1)", err.getvalue())
        self.assertIn("norm.refusals.json", err.getvalue())
        run = json.loads((self.work / "run.json").read_text(encoding="utf-8"))
        self.assertEqual((run["stages"]["ingest"]["normalized"], run["stages"]["index"]["stats"]["files"]), (3, 4))
        # Cached, not parsed again, and still loud.
        self.assertEqual(cli(str(self.xml), str(self.work)), 2)
        run = json.loads((self.work / "run.json").read_text(encoding="utf-8"))
        self.assertEqual((run["stages"]["ingest"]["parsed"], run["stages"]["ingest"]["refused"]), (0, 1))
        # A batch that stops says so first: run again to go on.
        (self.xml / "synth-unknown.xml").write_text(UNKNOWN.replace("9004", "9005"), encoding="utf-8")
        self.assertEqual(cli(str(self.xml), str(self.work), "--batch", "0"), 3)
        (self.xml / "synth-unknown.xml").unlink()
        self.assertEqual(cli(str(self.xml), str(self.work)), 0)

    def test_a_batch_stops_and_the_next_run_goes_on(self):
        self.assertEqual(cli(str(self.xml), str(self.work), "--batch", "1"), 3)
        run = json.loads((self.work / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run["stages"]["ingest"]["parsed"], 1)
        self.assertEqual(run["stages"]["ingest"]["stopped_before"], "synth-other-act")
        self.assertNotIn("index", run["stages"])
        self.assertEqual(cli(str(self.xml), str(self.work), "--batch", "1"), 3)
        self.assertEqual(cli(str(self.xml), str(self.work)), 0)
        run = json.loads((self.work / "run.json").read_text(encoding="utf-8"))
        self.assertEqual((run["stages"]["ingest"]["parsed"], run["stages"]["ingest"]["cached"]), (1, 2))
        self.assertIsNone(run["stages"]["ingest"]["stopped_before"])
        self.assertEqual(len(self.manifest()), 3)
        # Every invocation is kept in runs.jsonl, run.json being the last.
        runs = [json.loads(line) for line in (self.work / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([item["stages"]["ingest"]["stopped_before"] for item in runs],
                         ["synth-other-act", "synth-repealed-act", None])
        self.assertEqual(runs[-1], run)

    def test_a_different_code_key_parses_every_file_again(self):
        stages(self.xml, self.work)
        found = stages(self.xml, self.work, keys={"ingest": "another ingest code"})
        self.assertEqual((found["ingest"]["parsed"], found["ingest"]["cached"]), (3, 0))
        found = stages(self.xml, self.work, keys={"ingest": "another ingest code", "generate": "another generator"})
        self.assertEqual(found["ingest"]["parsed"], 0)
        self.assertTrue(found["generate"]["regenerated"])
        self.assertEqual(found["generate"]["written"], 0)

    def test_the_corpus_manifest_is_compared_and_its_works_without_xml_logged(self):
        listing = Path(self.tmp.name) / "manifest.jsonl"
        host = hashlib.sha256((self.xml / "synth-host-act.xml").read_bytes()).hexdigest()
        rows = [
            {"version_id": "synth-host-act", "sha256": host, "group": "act-public", "status": "in_force"},
            {"version_id": "synth-other-act", "sha256": "0" * 64, "group": "act-public", "status": "in_force"},
            {"version_id": "agency_2020_1~a", "group": "secondary-legislation-agency-drafted", "status": "in_force"},
            {"version_id": "act_public_1900_1", "group": "act-public", "status": "repealed"},
            {"version_id": "pco_2001_7", "group": "secondary-legislation-pco-drafted", "status": "in_force",
             "title": "A Regulations 2001"},
        ]
        listing.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        found = stages(self.xml, self.work, manifest=listing)
        self.assertEqual(found["ingest"]["corpus_manifest"],
                         {"not listed": 1, "sha256 differs": 1, "sha256 matches": 1})
        scope = found["ingest"]["out_of_scope"]
        self.assertEqual((scope["works_listed"], scope["with_an_xml_file_here"]), (5, 2))
        self.assertEqual(scope["without_an_xml_file_here_by_group_and_status"], {
            "act-public": {"repealed": 1},
            "secondary-legislation-agency-drafted": {"in_force": 1},
            "secondary-legislation-pco-drafted": {"in_force": 1},
        })
        self.assertEqual(scope["version_ids_with_a_tilde"], 1)
        self.assertEqual(scope["in_force_without_xml_other_than_agency_drafted"],
                         [{"version_id": "pco_2001_7", "title": "A Regulations 2001",
                           "group": "secondary-legislation-pco-drafted"}])
        # The manifest is part of the index's key.
        listing.write_text("".join(json.dumps(row) + "\n" for row in rows[:2]), encoding="utf-8")
        self.assertTrue(stages(self.xml, self.work, manifest=listing)["index"]["rebuilt"])

    def test_a_stage_code_key_covers_every_nzlaw_module_python_loads_for_it(self):
        probe = ("import importlib, json, sys\n"
                 "for name in sys.argv[1:]:\n"
                 "    importlib.import_module('nzlaw.' + name)\n"
                 "print(json.dumps(sorted(m.split('.', 1)[1] if '.' in m else '__init__'"
                 " for m in sys.modules if m == 'nzlaw' or m.startswith('nzlaw.'))))\n")
        for stage, names in R.STAGE_MODULES.items():
            loaded = json.loads(subprocess.run([sys.executable, "-c", probe, *names], cwd=ROOT / "tools",
                                               capture_output=True, text=True, check=True).stdout)
            with self.subTest(stage=stage):
                self.assertLessEqual(set(loaded), set(R.module_closure(names)))
                self.assertIn("runner", R.stage_modules(stage))
        self.assertNotIn("generate", R.stage_modules("ingest"))
        self.assertIn("cite", R.stage_modules("ingest"))

    def test_imports_are_read_whatever_their_form(self):
        source = ("from nzlaw import SCHEMA_VERSION\nfrom nzlaw.cite import fold\nimport nzlaw.counts\n"
                  "from nzlaw import (\n    coverage as c,  # note\n    evidence,\n)\n"
                  "def f():\n    from nzlaw.faults import x\n    from . import subdiv\n    from .chains import y\n")
        self.assertEqual(R.nzlaw_imports(source), {"SCHEMA_VERSION", "cite", "counts", "coverage", "evidence",
                                                   "faults", "subdiv", "chains"})


class GuardTests(unittest.TestCase):
    """``guarded_run``, the memory and time guard around each Lean process,
    on small Python children (no Lean needed)."""

    def run_child(self, code: str, limit_mb: int = 4096, timeout: float = 60, poll: float = 1.0) -> tuple[dict, float]:
        with TemporaryDirectory() as tmp:
            started = time.monotonic()
            result = R.guarded_run([sys.executable, "-c", code], Path(tmp), None, Path(tmp) / "log.txt", limit_mb,
                                   timeout, poll=poll)
            return result, time.monotonic() - started

    def test_a_short_process_is_timed_and_returned_without_waiting_a_poll(self):
        # The guard used to sleep a whole poll before it saw the process end,
        # so every run took at least one poll (0.2 s, and 0.3 s or more on
        # macOS) and was recorded that long. With a 1 s poll, a process of a
        # few hundredths of a second must come back well inside it.
        result, elapsed = self.run_child("pass")
        self.assertEqual((result["rc"], result["killed"]), (0, None))
        self.assertLess(result["wall_s"], 0.9)
        self.assertLess(elapsed, 0.9)
        self.assertGreater(result["peak_rss_mb"], 0)

    def test_an_exit_code_is_passed_through(self):
        result, _ = self.run_child("import sys; sys.exit(3)")
        self.assertEqual((result["rc"], result["killed"]), (3, None))

    def need_a_memory_reading(self) -> None:
        try:
            R.rss_kb(os.getpid())
        except R.MonitorUnavailable as error:
            self.skipTest(f"no process memory can be read here, so there is no memory guard to test: {error}")

    def test_a_process_past_the_memory_limit_is_killed(self):
        self.need_a_memory_reading()
        # 300 MB written (so resident), against a 100 MB limit.
        result, elapsed = self.run_child("import time; data = b'x' * (300 << 20); time.sleep(30)", limit_mb=100,
                                         poll=0.05)
        self.assertEqual(result["killed"], "memory-guard")
        self.assertEqual(result["rc"], -9)
        self.assertGreater(result["peak_rss_mb"], 100)
        self.assertEqual(result["memory_guard"], "on")
        self.assertLess(elapsed, 20)

    def test_a_process_past_the_time_limit_is_killed(self):
        result, elapsed = self.run_child("import time; time.sleep(30)", timeout=0.5, poll=0.05)
        self.assertEqual((result["killed"], result["rc"]), ("timeout", -9))
        self.assertLess(elapsed, 20)

    # Astra 12 (docs/astra/B12-CROSSCHECK.md, REQUESTS.md): where a sandbox
    # denied ps, rss_kb raised PermissionError inside the guard thread, which
    # ended it, so neither the memory guard nor the timeout could kill, and
    # the two tests above failed there.

    DENIED = PermissionError(1, "Operation not permitted", "ps")

    def test_with_ps_denied_the_timeout_still_kills_and_the_result_says_the_memory_guard_was_off(self):
        with mock.patch.object(R.subprocess, "run", side_effect=self.DENIED):
            result, elapsed = self.run_child("import time; time.sleep(30)", timeout=0.5, poll=0.05)
        self.assertEqual((result["killed"], result["rc"]), ("timeout", -9))
        self.assertLess(elapsed, 20)
        self.assertEqual(result["memory_guard"], "unavailable")
        self.assertIn("PermissionError", result["memory_guard_error"])
        self.assertIsNone(result["peak_polled_mb"])

    def test_with_ps_denied_a_process_over_the_memory_limit_runs_on_and_the_result_says_so(self):
        # Nothing can kill it for its memory, and the record must not look
        # guarded: memory_guard is "unavailable", while wait4's peak (no ps
        # needed) still shows it went over the limit.
        with mock.patch.object(R.subprocess, "run", side_effect=self.DENIED):
            result, _ = self.run_child("import time; data = b'x' * (200 << 20); time.sleep(0.3)", limit_mb=100,
                                       poll=0.05)
        self.assertEqual((result["rc"], result["killed"], result["memory_guard"]), (0, None, "unavailable"))
        self.assertGreater(result["peak_rss_mb"], 100)

    def test_a_memory_reading_that_cannot_be_had_is_an_error_not_a_zero(self):
        with mock.patch.object(R.subprocess, "run", side_effect=FileNotFoundError(2, "No such file", "ps")):
            with self.assertRaisesRegex(R.MonitorUnavailable, "FileNotFoundError"):
                R.rss_kb(os.getpid())
        # ps runs but gives no figure, for this process as well: not "gone".
        failed = subprocess.CompletedProcess(["ps"], 1, "", "ps: not permitted\n")
        with mock.patch.object(R.subprocess, "run", return_value=failed):
            with self.assertRaisesRegex(R.MonitorUnavailable, "exit 1: ps: not permitted"):
                R.rss_kb(os.getpid() + 1)

    def test_a_process_that_is_gone_reads_zero(self):
        self.need_a_memory_reading()
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()
        self.assertEqual(R.rss_kb(child.pid), 0)
        self.assertGreater(R.rss_kb(os.getpid()), 0)


@unittest.skipUnless(shutil.which("lake") and shutil.which("lean"), "needs lake and lean")
class LeanRunnerTests(unittest.TestCase):
    def test_prove_once_then_cached_and_a_failed_import_holds_back_its_dependants(self):
        with TemporaryDirectory() as tmp:
            xml, work = Path(tmp) / "xml", Path(tmp) / "work"
            xml.mkdir()
            for name in NAMES:
                shutil.copy(SYNTHETIC / f"{name}.xml", xml / f"{name}.xml")
            self.assertEqual(cli(str(xml), str(work), "--lean", "--limit-mb", "4096", "--timeout", "600"), 0)
            run = json.loads((work / "run.json").read_text(encoding="utf-8"))
            prove = run["stages"]["prove"]
            self.assertEqual((prove["modules"], prove["proved_now"], prove["rc_0"], prove["not_proved"]),
                             (6, 6, 6, 0))
            self.assertLess(prove["max_peak_rss_mb"], 4096)
            self.assertEqual(prove["memory_guard_unavailable"], 0)
            self.assertEqual(cli(str(xml), str(work), "--lean"), 0)
            run = json.loads((work / "run.json").read_text(encoding="utf-8"))
            self.assertEqual((run["stages"]["prove"]["proved_now"], run["stages"]["prove"]["cached"]), (0, 6))
            # A data module that does not compile: it fails, and the check
            # modules that import it are not run.
            data = work / "proj" / "Gen" / "Data" / "DlmSynOther.lean"
            original = data.read_bytes()
            data.write_bytes(original + b"\ntheorem runnerTestBroken : (1 : Nat) = 2 := rfl\n")
            prove = R.Runner(xml, work, "synthetic", log=quiet).prove()
            self.assertEqual(prove["proved_now"], 1)
            self.assertGreaterEqual(prove["not_proved"], 2)
            journal = R.read_journal(work / "proofs.jsonl", "path")
            self.assertNotEqual(journal["Gen/Data/DlmSynOther"]["rc"], 0)
            # The next run writes the module again and proves what it touches.
            self.assertEqual(cli(str(xml), str(work), "--lean"), 0)
            self.assertEqual(data.read_bytes(), original)
            run = json.loads((work / "run.json").read_text(encoding="utf-8"))
            self.assertEqual(run["stages"]["prove"]["rc_0"], 6)
            self.assertGreaterEqual(run["stages"]["prove"]["proved_now"], 2)


if __name__ == "__main__":
    unittest.main()
