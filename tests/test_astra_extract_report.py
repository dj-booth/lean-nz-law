"""Independent scope, target and numbering tests for the v2 report."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.extract import build
from verify.extract_context import duplicate_kind
from verify.extract_io import digest, encode, read_rows
from verify.extract_report import recount, resolve


def sample(folder, documents):
    (folder / "xml").mkdir()
    with (folder / "manifest.jsonl").open("w") as stream:
        for work, data in documents.items():
            path = folder / "xml" / (work + ".xml")
            path.write_text(data, encoding="utf-8")
            print(json.dumps(dict(xml_path=path.name, version_id=work, work_id=work,
                                  sha256=digest(path.read_bytes()))), file=stream)
    build(folder, folder / "out")
    return folder / "out"


class ExtractReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_forward_owners_scope_and_inactive_sites(self):
        out = sample(self.folder, {
            "a": """<act id="A"><intref href="X"/><extref href="X"/>
            <intref href="A"/><leg-title href="X"/><extref href="A"/>
            <extref href="DLM111"/><term href="Z"/><intref/>
            <conv.end><intref href="A"/></conv.end><quote><intref href="Z"/></quote>
            <prov deletion-status="spent"><extref href="Y"/></prov></act>""",
            "b": """<act id="B"><conv.end><prov id="X" deletion-status="revoked"/></conv.end>
                <prov id="Y" deletion-status="spent"/></act>"""})
        counts = recount(out)["extract"]
        host = counts["host"]
        self.assertEqual(host["dangling"], {"internal": 2})
        self.assertEqual(host["type_mismatch"], {"act-citation": 1, "external": 1})
        self.assertEqual(host["unverified"], {"external": 1})
        self.assertEqual(host["repealed"], {"external": 1, "act-citation": 1})
        self.assertEqual(host["expired"], {"external": 1})
        self.assertEqual(sum(host["live_sites"].values()), 7)
        self.assertEqual(sum(host["cross_references"].values()), 8)
        self.assertEqual(counts["non_operative"]["cross_references"], {"internal": 1})
        self.assertEqual(counts["nonhost"]["dangling"], {"internal": 1})

    def test_unobserved_status_citation_and_amendment_target(self):
        out = sample(self.folder, {
            "a": """<act id="A"><citation><leg-title href="B"/><extref href="DLM1"/></citation>
                <extref href="DLM2"/><extref href="DLM3"/><intref href="DLM4"/>
                <amend><part id="DLM2"/></amend>
                <schedule.amendments><schedule.amendments.group1 id="DLM4"/></schedule.amendments>
                </act>""",
            "b": """<act id="B"><part id="DLM2" deletion-status="repealed"/>
                <quote><schedule id="DLM3"/></quote></act>"""})
        report = recount(out, self.folder)
        self.assertEqual(recount(out)["extract"], report["extract"])
        self.assertEqual(report["extract"]["host"]["unverified"], {"external": 2})
        fixed = report["with_xml"]["host"]
        self.assertEqual(fixed["repealed"], {"external": 1})
        self.assertEqual(fixed["dangling"], {"external": 2})
        self.assertFalse(fixed["unverified"])

    def test_duplicate_scopes_and_cascades(self):
        one = "<prov><label>1</label><subprov><label>a</label></subprov></prov>"
        out = sample(self.folder, {"a": "<act>" + one * 2 + "<schedule>" + one + "</schedule>"
                      + "<conv.end><form>" + one + "<text>or</text>" + one + "</form></conv.end></act>"})
        data = recount(out, self.folder)
        self.assertEqual(data["duplicate_labels_with_xml"], {"host": {"live": 1}, "non_operative": {"alternatives": 1}})
        self.assertEqual(duplicate_kind([("1", "expired", 0, False), ("1", "repealed", 1, False)]),
                         "parallel-text")

    def test_section_runs_use_effective_container_status_at_73b17bf(self):
        sections = "<prov><label>1</label></prov><prov><label>2</label></prov>"
        live = f"<subpart>{sections}</subpart>"
        repealed = f'<subpart deletion-status="repealed">{sections}</subpart>'
        inherited = f'<part deletion-status="revoked">{live}</part>'
        # Child deletions do not change the status of their enclosing subpart.
        deleted_children = live.replace("<prov>", '<prov deletion-status="repealed">')
        out = sample(self.folder, {
            "a": f"<act>{live}{repealed}</act>",
            "b": f"<act>{inherited}{live}</act>",
            "c": f"<act>{live}{live}</act>",
            "d": f"<act>{repealed}{inherited}</act>",
            "e": f"<act><part>{sections}{sections}</part></act>",
            "f": f"<act>{live}{deleted_children}</act>",
            "g": f'<act>{repealed}<subpart deletion-status="expired">{sections}</subpart></act>',
        })
        original = recount(out, self.folder)
        self.assertEqual(original, recount(out, self.folder, revision="6094348"))
        self.assertEqual(original["duplicate_labels_with_xml"]["host"], {"parallel-text": 14})
        updated = recount(out, self.folder, revision="73b17bf")
        self.assertEqual(updated, recount(out, self.folder, revision="d8a75be"))
        self.assertEqual(updated["duplicate_labels_with_xml"]["host"],
                         {"reused-after-repeal": 4, "parallel-text": 8, "all-repealed": 2})
        with self.assertRaisesRegex(ValueError, "revision"):
            recount(out, self.folder, revision="unknown")

    def test_ambiguous_external_and_local_copy(self):
        index = {"X": ((1, "live", False), (2, "repealed", False)), "Z": ()}
        self.assertEqual(resolve(index, 1, "external", "X"), ("unverified",))
        self.assertEqual(resolve(index, 2, "internal", "X"), ("repealed",))
        self.assertEqual(resolve(index, 3, "internal", "X"), ("dangling",))
        self.assertEqual(resolve(index, 1, "external", "Z"), ("dangling",))
        self.assertEqual(resolve(index, 1, "external", "https://example.invalid"), ("unverified",))

    def test_unsupported_or_incomplete_stream(self):
        rows = list(read_rows(sample(self.folder, {"a": "<act><intref/></act>"})))
        for i, fields in [(0, dict(version=1)), (0, dict(corpus_files=2)),
                          (1, dict(accepted=False)), (2, dict(ordinal=2))]:
            broken = rows.copy()
            broken[i] = dict(rows[i], **fields)
            stream = self.folder / "bad.jsonl"
            stream.write_bytes(b"".join(map(encode, broken)))
            with self.assertRaises(ValueError):
                recount(stream)

    def test_full_recount(self):
        folder = ROOT / "results/astra/brief10"
        saved = json.loads((folder / "extract-report.json").read_bytes())
        pure = json.loads((folder / "extract-only.json").read_bytes())
        self.assertEqual({k: saved[k] for k in pure}, pure)
        self.assertEqual(sum(pure["rows"].values()), 3998343)
        self.assertEqual(sum(pure["extract"]["host"]["dangling"].values()), 296)
        host = saved["with_xml"]["host"]
        self.assertEqual(host["dangling"], {"internal": 269, "external": 61, "act-citation": 12})
        self.assertEqual({k: sum(c.values()) for k, c in host.items()},
                         dict(dangling=342, expired=109, repealed=8582, unverified=13608, type_mismatch=294,
                              cross_references=414195, live_sites=413333))
        self.assertEqual(sum(saved["with_xml"]["non_operative"]["cross_references"].values()), 383)
        old = saved["duplicate_labels_with_xml"]["host"]
        self.assertEqual(old, {"live": 141, "reused-after-repeal": 466, "all-repealed": 49,
                               "parallel-text": 213, "alternatives": 2, "note-mark": 146, "unlabelled": 35})
        updated = json.loads((folder.parent / "brief11/extract-report-73b17bf.json").read_bytes())
        self.assertEqual(sum(old.values()), 1052)
        saved["duplicate_labels_with_xml"]["host"] = {
            **old, "reused-after-repeal": 477, "parallel-text": 202,
        }
        self.assertEqual(updated, saved)
