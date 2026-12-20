"""Regression checks for the independent XML replay and published evidence."""
import json
import os
import sys
import unittest
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.pilot_review import duplicate_groups, history_vote, host, resolve
from verify.review import DOC, REPORT, TIP
from verify.review_tables import render


# The pilot folder is the checkout's name plus "-context", under the home folder; NZW_PILOT_DIR overrides it.
PILOT = Path(os.getenv("NZW_PILOT_DIR", Path.home() / (ROOT.name + "-context") / "pilot")) / "xml"


class PilotReviewTests(unittest.TestCase):
    def test_host_and_amendment_containers(self):
        self.assertTrue(host([ET.Element("front"), ET.Element("insertwords")]))
        group = [ET.Element("schedule.amendments"), ET.Element("schedule.amendments.group1")]
        self.assertFalse(host(group))
        self.assertTrue(host(group, group=True))
        self.assertFalse(host([ET.Element("quote")] + group, group=True))

    def test_unloaded_host_and_external_split(self):
        ref = ET.Element("extref", href="DLM1")
        ids = {"DLM1": [("copy", "prov", "non-host", "live")]}
        self.assertEqual(resolve("source", ref, ids, {"copy"}, {}), ["dangling"])
        ids["DLM1"].append(("owner", "prov", "host", "expired"))
        self.assertEqual(resolve("source", ref, ids, {"copy"}, {}),
                         ["unverified", "unloaded", "unloaded_expired"])
        self.assertEqual(resolve("source", ref, ids, {"owner"}, {}), ["expired"])
        ids["DLM1"].append(("twin", "prov", "host", "live"))
        self.assertEqual(resolve("source", ref, ids, set(), {}), ["unverified", "clash"])
        self.assertEqual(resolve("source", ref, {}, set(), {"DLM1": "Act 1993 No 126"}),
                         ["unverified", "nowhere", "named"])
        self.assertEqual(resolve("source", ref, {}, set(), {}), ["unverified", "nowhere", "unresolved"])
        ref.set("href", "https://example.invalid/")
        self.assertEqual(resolve("source", ref, {}, set(), {}), ["unverified", "web"])

    def test_conflicting_history(self):
        note = ET.Element("history-note")
        note.text = "First (SR 2011/007)"
        self.assertEqual(history_vote(note), "SR 2011/7")
        note.text += " and (2010 No 1)"
        self.assertIsNone(history_vote(note))

    def test_scope_resets(self):
        root = ET.fromstring("""<body><prov><label>1</label></prov>
          <prov xml:lang="mi-NZ"><label>1</label></prov>
          <schedule><label>2</label><part id="a"><prov><label>1</label></prov></part>
          <part id="b"><prov><label>1</label></prov></part></schedule></body>""")
        groups = duplicate_groups(root)
        self.assertEqual(sorted(map(len, groups.values())), [1, 1, 2])
        self.assertEqual(len(groups["body", ("1",)]), 2)

    def test_published_differences_and_windows(self):
        data = json.loads(REPORT.read_bytes())
        self.assertEqual(data["tip"], TIP)
        self.assertLess(REPORT.stat().st_size, 1_000_000)
        self.assertEqual(len(data["acts"]), 25)
        self.assertEqual(DOC.read_text().split("<!-- generated tables -->\n\n")[1], render(data))
        for act in data["acts"].values():
            self.assertEqual(act["claude"], act["reproduced"])
            self.assertEqual(len(act["live_groups"]), act["astra"]["duplicate_labels"])
            differences = {d["metric"]: d for d in act["differences"]}
            self.assertEqual(set(differences), {k for k, v in act["claude"].items() if v != act["astra"][k]})
            for key, row in differences.items():
                self.assertEqual(row["claude"] - row["astra"], sum(row["reasons"].values()))
                self.assertEqual(len(set(row["examples"])), len(row["examples"]))
                self.assertGreaterEqual(len(row["examples"]), min(3, row["claude"] - row["astra"]))
                for pos in row["examples"]:
                    x = act["examples"][str(pos)]
                    self.assertTrue(x["anchor"])
                    self.assertEqual(len(x["excerpt"]), 3)
                    self.assertTrue(x["excerpt"][1].startswith("<" + x["element"]))
                    if x["id"]:
                        self.assertIn(x["id"], x["excerpt"][1])
        for field, totals in data["totals"].items():
            sums = Counter()
            for act in data["acts"].values():
                sums.update(act[field])
            self.assertEqual(dict(sums), totals)

    def test_mutation_coverage(self):
        rows = json.loads(REPORT.read_bytes())["mutations"]
        self.assertEqual([r["id"] for r in rows], [f"M{i}" for i in range(1, 35)])
        for row in rows:
            self.assertGreater(row["injected"], 0)
            self.assertEqual(row["caught"] + row["missed"], row["injected"])
        self.assertEqual([r["id"] for r in rows if r["missed"]],
                         ["M6", "M12", "M13", "M20", "M21", "M27", "M29", "M30", "M33"])

    @unittest.skipUnless(len(list(PILOT.glob("*.xml"))) == 25,
                         "Set NZW_PILOT_DIR to the directory containing the pilot xml/ files")
    def test_live_paragraph_groups_against_source(self):
        different_parents, same_parent = 0, []
        for act in json.loads(REPORT.read_bytes())["acts"].values():
            if not act["live_groups"]:
                continue
            nodes = list(ET.parse(PILOT / act["file"]).iter())
            parents = {n: p for p in nodes for n in p}
            for group in act["live_groups"]:
                left, right = [nodes[i - 1] for i in group["positions"]]
                self.assertEqual([left.tag, right.tag], ["label-para", "label-para"])
                self.assertEqual([parents[left].tag, parents[right].tag], ["para", "para"])
                if parents[left] is not parents[right]:
                    different_parents += 1
                    continue
                siblings = list(parents[left])
                heads = [next(n.get("id") for n in reversed(siblings[:siblings.index(node)])
                              if n.tag == "def-para") for node in (left, right)]
                self.assertEqual(heads, ["DLM2533840", "DLM2885843"])
                same_parent.append(group["scope"])
        self.assertEqual(different_parents, 19)
        self.assertEqual(same_parent, [["YA 1", "a"], ["YA 1", "b"]])

    def test_all_live_and_front_are_comparable(self):
        from verify.pilot_review import SITE_METRICS
        data = json.loads(REPORT.read_bytes())
        for a in [*data["acts"].values(), data["totals"]]:
            for key in SITE_METRICS:
                self.assertEqual(a["claude"][key], a["astra_all"][key] + a["front"][key])
                self.assertEqual(a["live"][key], a["astra"][key] + a["front_live"][key])
                self.assertLessEqual(a["front_live"][key], a["front"][key])
                self.assertLessEqual(a["live"][key], a["claude"][key])
        counts = data["totals"]
        self.assertEqual([counts[k]["unverified"] for k in ("claude", "live")], [5190, 5148])
        self.assertEqual(counts["front"]["extref"], 2)
        self.assertEqual(counts["astra"]["repealed"], 261)
