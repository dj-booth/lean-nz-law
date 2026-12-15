"""Regression tests for starred choices and reused numbering."""
import json
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.labels import internal_hint


class ReuseTests(unittest.TestCase):
    def test_starred_form_markers(self):
        rows = json.loads((ROOT / "results/astra/review-claude-fcf050a.json").read_bytes())["duplicates"]["live"]
        markers = [r for r in rows if r["path"] == "*1" and "assessment" in r]
        self.assertEqual({r["positions"][0] for r in markers}, {3429, 1789})
        self.assertEqual({r["assessment"] for r in markers}, {"tool error"})

    def test_unique_child_does_not_identify_reused_parent(self):
        root = ET.fromstring("""<act><schedule deletion-status="repealed" id="old"><label>12</label></schedule>
            <schedule id="new"><label>12</label><part id="p"><label>3</label></part></schedule>
            <intref>Part 3 of Schedule 12</intref></act>""")
        hint = internal_hint(root, root[-1], [root])
        self.assertEqual(hint["status"], "ambiguous")
        self.assertEqual([m["id"] for m in hint["matches"]], ["p"])
        self.assertEqual([m["deleted"] for m in hint["label_reuse"][0]["candidates"]], [True, False])
        root[0][0].text = "13"
        self.assertEqual(internal_hint(root, root[-1], [root])["status"], "label_match")

    def test_summary_proceedings(self):
        rows = json.loads((ROOT / "results/astra/absent-001.json").read_bytes())["rows"]
        matches = [r for r in rows if r["scope"] == "host" and r["kind"] == "extref"
                   and r["label_hint"].get("label_reuse")]
        self.assertEqual([r["ordinal"] for r in matches], [7, 14])
        for r in matches:
            self.assertEqual(r["label_hint"]["status"], "ambiguous")
            self.assertEqual({c["id"] for c in r["label_hint"]["label_reuse"][0]["candidates"]},
                             {"LMS135258", "LMS136062"})


class ContainerTests(unittest.TestCase):
    def test_siblings_only_and_all_deleted(self):
        from verify.reuse import collect
        node = '<part deletion-status="repealed"><label>A</label></part>'
        root = ET.fromstring(f'<act><schedule><label>1</label>{node}</schedule>'
                             f'<schedule><label>2</label>{node}{node}</schedule>'
                             f'<quote><schedule><label>2</label>{node}</schedule></quote></act>')
        group, = collect(root, "test")
        self.assertEqual((group["kind"], group["label"], group["scope"]["label"]), ("part", "A", "2"))
        self.assertEqual(len(group["candidates"]), 2)

    def test_deleted_parent_and_child_notes(self):
        from verify.reuse import collect
        root = ET.fromstring("""<act><schedule id="s" deletion-status="revoked"><label>1</label>
            <notes><history><history-note id="a">Revocation</history-note></history></notes>
            <head1><label>Part 1</label></head1><part><label>1</label>
            <notes><history><history-note id="b">Insertion</history-note></history></notes></part>
            </schedule></act>""")
        group, = collect(root, "test")
        first, second = group["candidates"]
        self.assertEqual(first["inherited_from"]["history"][0]["id"], "a")
        self.assertEqual(second["history"][0]["id"], "b")
        self.assertEqual(first["status"], "revoked")

    def test_no_deleted_or_empty_label(self):
        from verify.reuse import collect
        self.assertFalse(collect(ET.fromstring('<act><part><label>1</label></part><part><label>1</label></part>'
                                               '<schedule/><schedule deletion-status="expired"/></act>'), "test"))

    def test_split_reference_and_scope(self):
        from verify.reuse import mentioned, matches
        cite = ET.fromstring('<citation>Part <extref>3</extref> of Schedule 4</citation>')
        keys = mentioned(cite[0], [cite])
        self.assertEqual(keys, {("part", "3"), ("schedule", "4")})
        group = dict(kind="part", label="3", scope=dict(kind="schedule", label="4"))
        self.assertTrue(matches(group, keys, [], True))
        group["scope"]["label"] = "5"
        self.assertFalse(matches(group, keys, [], True))
        group["scope"] = dict(kind="work")
        self.assertFalse(matches(group, keys, [], True))

    def test_label_ambiguity_does_not_change_id(self):
        from types import SimpleNamespace
        from verify.reuse import findings
        root = ET.fromstring('<act><intref href="live">Schedule 1</intref><intref href="gone">Sch 1</intref></act>')
        def resolve(w, n, s):
            return ("structural", w, "id") if n.get("href") == "live" else ("truly_absent", w, "local")
        index = SimpleNamespace(resolve=resolve)
        groups = {"A": [(3, dict(kind="schedule", label="1", scope=dict(kind="work")))]}
        rows = list(findings(index, "A", root, groups))
        self.assertEqual([r["mode"] for r in rows], ["ID present", "label only"])
        self.assertEqual({r["label_status"] for r in rows}, {"ambiguous"})
        self.assertEqual([r["href"] for r in rows], ["live", "gone"])

    def test_plural_mentions_and_no_invented_range_interiors(self):
        from verify.reuse import mentioned
        ref = ET.fromstring("<extref>Parts 2, 3 and 4 of Schedules 1 to 5</extref>")
        self.assertEqual(mentioned(ref, []), {("part", "2"), ("part", "3"), ("part", "4"),
                                            ("schedule", "1"), ("schedule", "5")})

    def test_reused_groups_link_back_to_source_history(self):
        from collections import Counter
        folder = ROOT / "results/astra"
        data = json.loads((folder / "reuse.json").read_bytes())
        def rows(k):
            return [r for page in data[k] for r in json.loads((folder / page).read_bytes())["rows"]]
        groups = {row["group"]: row for row in rows("containers")}
        self.assertEqual(data["files"], 8890)
        self.assertEqual(data["groups"], Counter(r["kind"] for r in groups.values()))
        for row in groups.values():
            self.assertGreaterEqual(len(row["candidates"]), 2)
            self.assertTrue(any(c["status"] in {"repealed", "revoked", "expired", "spent"}
                                for c in row["candidates"]))
        refs = rows("references")
        self.assertTrue(all(r["label_status"] == "ambiguous" and r["group"] in groups for r in refs))
        selected = [r for r in refs if r["source"] == "act_public_2010_121" and r["href"] == "DLM314307"]
        self.assertEqual([r["ordinal"] for r in selected], [7, 14])
        for row in selected:
            self.assertEqual(row["mode"], "label only")
            self.assertEqual(row["label_matches"], ["LMS136061"])
            old, new = groups[row["group"]]["candidates"]
            self.assertEqual((old["id"], new["id"]), ("LMS135258", "LMS136062"))
            self.assertIn("1 July 2013", old["history"][0]["excerpt"])
            self.assertIn("14 November 2018", new["history"][0]["excerpt"])
