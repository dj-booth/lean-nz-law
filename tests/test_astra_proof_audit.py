"""Ledger integrity, raw token and report checks independent of local proof artifacts."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify import proof_audit as proof


class ProofAuditTests(unittest.TestCase):
    def test_raw_and_quoted_tokens(self):
        source = ('  "notice to admit facts",\n'
                  '  "an escaped \\"sorry\\" heading",\n'
                  '  "end", by admit\n'
                  'by native_decide\nby decide\n  +native\nby sorry\n'
                  'def sorryName := "admitted"\n')
        hits = list(proof.search(source, "Gen/Data/Example.lean"))
        self.assertEqual([x["line"] for x in hits], [1, 2, 3, 4, 5, 7])
        self.assertEqual([bool(x["literal"]) for x in hits], [True, True, False, False, False, False])
        self.assertIsNone(next(proof.search('"sorry"', "Gen/Check/Example.lean"))["literal"])

    def test_duplicate_ledger_entry_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "proofs.jsonl"
            path.write_text('{"path":"Gen/Data/A","rc":0}\n' * 2)
            with self.assertRaisesRegex(ValueError, "Repeated"):
                proof.journal(path, "path")

    def test_module_verification_requires_dependency_keys_and_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory)
            run, other = tree / "run", tree / "separate"
            proj = run / "proj"

            def write(path, text):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")

            for name in proof.CONFIG:
                for base in (tree, proj):
                    write(base / name, name)
            tool = proof.key([(x, proof.sha(x.encode())) for x in proof.CONFIG], "test")
            data, check = "Gen/Data/A", "Gen/Check/A"
            sources = {data: "IntRef.mk a\n", check: "import Gen.Data.A\n"}
            rows, digests = [], []
            for name, source in sources.items():
                for base in (proj, other / "bench/proj"):
                    write(base / (name + ".lean"), source)
                compiled = proj / ".lake/build/lib/lean" / (name + ".olean")
                write(compiled, "ok")
                digest = proof.sha(source.encode())
                digests.append((name + ".lean", digest))
                deps = [] if name == data else [(data, rows[0]["key"])]
                rows.append(dict(path=name, id="a", kind="data" if name == data else "check",
                                 bytes=len(source), key=proof.key(tool, digest, deps), rc=0,
                                 errors=[], killed=False, peak_rss_mb=1))
            write(run / "modules.json", json.dumps([dict(id="a", module="A", int_refs=1, ext_refs=0, check_parts=[])]))
            stages = dict(generate=dict(files_digest=proof.key(sorted(digests))),
                          prove=dict(toolchain_key=tool, lean="test", limit_mb=2))
            write(run / "run.json", json.dumps(dict(stages=stages)))

            def audit():
                write(run / "proofs.jsonl", "\n".join(map(json.dumps, rows)))
                return proof.verify_modules(tree, run, other, {"IntRef": 1})

            self.assertEqual(audit()["rc_zero"], 2)
            write(compiled, "")
            with self.assertRaisesRegex(ValueError, "Empty build"):
                audit()
            write(compiled, "ok")
            rows[1]["key"] = proof.key(tool, digests[1][1], [])
            with self.assertRaisesRegex(ValueError, "Module record differs"):
                audit()

    def test_pilot_transcription(self):
        header = "|Act|prov|host|internal|ext refs into pilot corpus|outside|dangling|deleted|dup|\n|---|\n"
        line = "|A|2|6|1|2|3|0|0|0|\n"
        result = proof.historical_total(header + line * 25, "51 resolved by global id")
        self.assertEqual(result["excess"], 1)
        with self.assertRaisesRegex(ValueError, "subtotal"):
            proof.historical_total(header + line.replace("|6|", "|7|") * 25, "50 resolved by global id")

    def test_bad_headline_and_evidence(self):
        self.assertEqual(proof.number("dangling references 1,023, more", "dangling references"), 1023)
        with self.assertRaisesRegex(ValueError, "Missing"):
            proof.number("other 342", "dangling references")
        summary = dict(dangling_refs=342, evidence=dict(dangling_refs=dict(proved=341, mechanical=1)))
        with self.assertRaisesRegex(ValueError, "Headline differs"):
            proof.headlines("dangling references 343", summary, {}, {})
        summary["evidence"]["dangling_refs"]["proved"] = 342
        with self.assertRaisesRegex(ValueError, "Headline differs"):
            proof.headlines("dangling references 342", summary, {}, {})

    def test_saved_report(self):
        report = proof.read(ROOT / "results/astra/brief12/proof-audit.json")
        corpus = report["corpus"]
        self.assertEqual(report["commit"], proof.TIP)
        self.assertEqual((len(report["repository"]), report["repo_hits"]), (10, []))
        self.assertEqual(corpus["rc_zero"], sum(corpus["counts"].values()))
        self.assertEqual(corpus["rc_zero"], 17796)
        self.assertEqual(corpus["claims"], {"IntRef": 208621, "ExtRef": 191965})
        self.assertEqual([(m["token"], m["line"]) for m in corpus["hits"]], [("admit", 1170), ("admit", 1171)])
        self.assertTrue(all(m["literal"] for m in corpus["hits"]))
        self.assertFalse(report["equivalence"]["compressed_index_identical"])
        self.assertTrue(report["equivalence"]["equal_except_gzip_time"])
        self.assertEqual(report["sample_rows_missing_from_final"], [[1, 25], [1, 29], [1, 31]])
        self.assertEqual(report["missing_external_occurrences"], 13410)
        self.assertEqual(report["distinct_missing_external_ids"], 5578)
        self.assertEqual(report["pilot"]["patch"]["excess"], 10)
