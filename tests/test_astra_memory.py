import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from verify.memory import GUARD, TARGET, dependencies, passed, rss, signature


class MemoryTests(unittest.TestCase):
    def test_units(self):
        self.assertEqual(rss("   1024  maximum resident set size", True), 1024)
        self.assertEqual(rss("Maximum resident set size (kbytes): 1024", False), 1048576)
        with self.assertRaises(ValueError):
            rss("time: sysctl kern.clockrate: Operation not permitted", True)

    def test_thresholds(self):
        for size, ok, split_ok in [(TARGET, True, True), (TARGET+1, True, False),
                                  (GUARD, True, False), (GUARD+1, False, False)]:
            rows = {"a": dict(rc=0, peak_rss_bytes=size)}
            self.assertEqual(passed(rows, False), ok)
            self.assertEqual(passed(rows, True), split_ok)
        self.assertFalse(passed({"b": dict(rc=1, peak_rss_bytes=100)}, False))

    def test_equivalence_and_mutations(self):
        a = 'def first := [\n  IntRef.mk "A"\n]\n'
        b = 'theorem agrees : True := by\n  trivial\n'
        base = signature([a+b])
        self.assertEqual(base, signature([b, a]))
        self.assertNotEqual(base, signature([a]))
        self.assertNotEqual(base, signature([a.replace('"A"', '"B"'), b]))
        self.assertEqual(base["references"]["IntRef"], 1)
        with self.assertRaises(ValueError):
            signature([a, a])

    def test_shards_in_dependency_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "Gen/Check"
            folder.mkdir(parents=True)
            (folder / "A.lean").write_text("import Gen.Check.B\nimport Gen.Check.C\n")
            (folder / "B.lean").write_text("import Gen.Check.C\n")
            (folder / "C.lean").write_text("import Gen.Data.A\n")
            self.assertEqual([p.stem for p in dependencies(root, "A")], ["C", "B", "A"])
            (folder / "C.lean").write_text("import Gen.Check.A\n")
            with self.assertRaises(ValueError):
                dependencies(root, "A")

    def test_published_runs_have_full_pilot_and_guard(self):
        import json
        from verify.archives import PINS
        folder = Path(__file__).resolve().parents[1] / "results/astra"
        for key, external in (("bb6f038", 125), ("c88297e", 125), ("1edf99b", 168)):
            data = json.loads((folder / f"memory-{key}.json").read_bytes())
            self.assertEqual({r: PINS[r] for r in data["trees"]}, data["trees"])
            self.assertEqual((len(data["acts"]), data["successful"]), (25, 25))
            self.assertEqual(data["ita"]["references"], {"IntRef": 10786, "ExtRef": external})
            self.assertTrue(data["ita_equivalent"])
            self.assertTrue(passed(data["acts"], data["split_done"]))
            for row in data["acts"].values():
                modules = [row["data"], *row["checks"]]
                self.assertEqual({r["rc"] for r in modules}, {0})
                self.assertEqual(row["peak_rss_bytes"], max(r["peak_rss_bytes"] for r in modules))

    def test_unsplit_ita_contents_match(self):
        import json
        folder = Path(__file__).resolve().parents[1] / "results/astra"
        older, newer = [json.loads((folder / f"memory-{r}.json").read_bytes()) for r in ("bb6f038", "c88297e")]
        self.assertEqual(older["ita"], newer["ita"])
        self.assertEqual(older["unsplit"], newer["revision"])
        self.assertEqual(older["ita"]["declarations"], 136)

    def test_orphaned_part_is_not_coverage(self):
        from verify.memory import pilot_signature
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checks = root / "Gen/Check"
            checks.mkdir(parents=True)
            (root / "Gen/Data").mkdir()
            (root / "Gen/Data/A.lean").write_text("def a := 1")
            (checks / "A.lean").write_text("theorem ok : True := by\n  decide +kernel\n")
            stats, claims = pilot_signature(root, ["A"])
            self.assertEqual((stats["theorems"], stats["decide_kernel"], len(claims)), (1, 1, 1))
            (checks / "Part.lean").write_text("theorem lost : True := by trivial")
            with self.assertRaisesRegex(ValueError, "Unreachable"):
                pilot_signature(root, ["A"])

    def test_real_split_retains_the_entire_control(self):
        import json
        from verify.archives import PINS, revision
        folder = Path(__file__).resolve().parents[1] / "results/astra"
        report = json.loads((folder / "memory-79fb26a.json").read_bytes())
        baseline = json.loads((folder / "memory-1edf99b.json").read_bytes())
        self.assertEqual(report["trees"], {revision(k): PINS[revision(k)] for k in
                                          ("c88297e", "1edf99b", "79fb26a")})
        self.assertTrue(report["split_done"])
        self.assertEqual(report["unsplit"], baseline["revision"])
        self.assertEqual(report["ita"], baseline["ita"])
        self.assertEqual(report["ita_check_modules"], 5)
        self.assertEqual(len(report["acts"]), 25)
        self.assertTrue(passed(report["acts"], True))
        self.assertEqual(sum(len(v["checks"])-1 for v in report["acts"].values()), 6)
        for row in report["acts"].values():
            modules = [row["data"], *row["checks"]]
            self.assertEqual({r["rc"] for r in modules}, {0})
            self.assertEqual(row["peak_rss_bytes"], max(r["peak_rss_bytes"] for r in modules))
        pilot = report["pilot"]
        self.assertEqual(pilot["data_sha256"], pilot["previous"]["data_sha256"])
        self.assertEqual(pilot["references"], {"IntRef": 29645, "ExtRef": 2085})
        self.assertEqual([pilot["previous"]["theorems"], pilot["theorems"], pilot["decide_kernel"]],
                         [384, 386, 336])
        self.assertEqual(len(pilot["added_theorems"]), 2)

    def test_linux_audit_evidence_and_cross_platform_check(self):
        import json
        from copy import deepcopy
        from verify.memory import ITA, check_report, series_path
        folder = Path(__file__).resolve().parents[1] / "results/astra"
        for rev, peak in [("1edf99b", 6116368384), ("79fb26a", 1867550720)]:
            mac, linux = [json.loads(series_path(folder, rev, system).read_bytes())
                          for system in ("darwin", "linux")]
            self.assertEqual(linux["ita_peak_rss_bytes"], peak)
            self.assertEqual(linux["over_target"], [ITA] if peak > TARGET else [])
            self.assertLess(peak, GUARD)
            check_report(mac, linux)
            for field in ("modules", "ita_equivalent", "ita"):
                bad = deepcopy(linux)
                if field == "modules":
                    bad[field][ITA].pop()
                elif field == "ita":
                    bad[field]["sha256"] = "0" * 64
                else:
                    bad[field] = False
                with self.assertRaisesRegex(ValueError, "Changed"):
                    check_report(mac, bad)
            local = deepcopy(mac)
            local["over_target"] = [ITA]
            with self.assertRaisesRegex(ValueError, "Local"):
                check_report(mac, local)
            mac["acts"][ITA]["peak_rss_bytes"] = GUARD + 1
            with self.assertRaisesRegex(ValueError, "limit"):
                check_report(mac, linux)
