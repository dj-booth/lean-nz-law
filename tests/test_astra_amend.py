import io
import json
import os
import sys
import unittest
import tempfile
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "fixtures/astra/amend"
# The pilot folder is the checkout's name plus "-context", under the home folder; NZW_PILOT_DIR overrides it.
PILOT = Path(os.getenv("NZW_PILOT_DIR", Path.home() / (ROOT.name + "-context") / "pilot")) / "xml"
CRIMES = next(PILOT.glob("act_public_1961_43_*.xml"), None)
CONSTITUTION = next(PILOT.glob("act_public_1986_114_*.xml"), None)
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.amend import date_forms, note_dates, run, parse_day


def mutations(path, other):
    for action in ("control", "fake href", "remove repeal", "before assent"):
        root = ET.parse(path).getroot()
        note = next(node for node in root.iter("history-note")
                    if node.findtext("amending-leg") in ("Constitution Act 1986", "Other Act 2020")
                    and node.find("amending-provision") is not None)
        if action == "fake href":
            note.find("amending-provision").set("href", "LMS999999999")
        elif action == "before assent":
            note.find("amendment-date").text = "1 January 1900"
        elif action == "remove repeal":
            parents = {c: n for n in root.iter() for c in n}
            prov = root.find(".//prov[@deletion-status='repealed']")
            for n in list(prov.iter("history-note")):
                if n.findtext("amending-operation", "").startswith("repealed"):
                    parents[n].remove(n)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / path.name
            ET.ElementTree(root).write(target, encoding="utf-8")
            data = run([target, other])
            yield action, [r["reason"] for r in data["findings"]]


class AmendTests(unittest.TestCase):
    def verify(self, source, other):
        results = dict(mutations(source, other))
        self.assertEqual(results["control"], [])
        self.assertEqual(results["fake href"], ["provision missing from named Act"])
        self.assertEqual(results["remove repeal"], ["repeal history missing"])
        self.assertEqual(results["before assent"], ["amendment before assent"])

    def test_mutations(self):
        self.verify(FIX / "original.xml", FIX / "other.xml")

    @unittest.skipUnless(CRIMES and CONSTITUTION, "pilot unavailable. Set NZW_PILOT_DIR to the directory containing xml/")
    def test_real_mutations(self):
        self.verify(CRIMES, CONSTITUTION)

    def test_calendar(self):
        for raw in ("3 June 2020", "the close of 3 June 2020", "close of 3\xa0June 2020",
                    "3 June 2020 (applying in relation to a proceeding)", "2020-06-03"):
            self.assertEqual(parse_day(raw)[0], date(2020, 6, 3))
        for raw in ("", "30 February 2020", "summer 2018"):
            self.assertIsNone(parse_day(raw)[0])

    def test_mixed_date_text_is_retained(self):
        values = {
            "on 1 July 2001": "2001-07-01",
            "1 April 1995 (applying with respect to the tax on income derived in 1995–96)": "1995-04-01",
            "1 April 2008 (effective for 2008–09 income year and later income years)": "2008-04-01",
            "29 August 2011 (applying for a dispute after 29 August 2011)": "2011-08-29",
            "1 July 1989)": "1989-07-01",
            "19 October 1974,": "1974-10-19",
            "at 11 pm on 19 October 1974": "1974-10-19",
            "at 4 pm on 29 April 2009": "2009-04-29",
        }
        note = ET.Element("history-note")
        for raw, iso in values.items():
            ET.SubElement(note, "amendment-date").text = raw.replace(" ", "\xa0")
            row, = date_forms({raw: 1})
            self.assertEqual(row, dict(text=raw, day=iso, mode="qualified", count=1))
        self.assertEqual(note_dates(note), list(values.values()))
        for raw in ("5 October 20212", "April 1949", "on 31 April 2000", "from 1 May 2001",
                    "1 January 2001 to 2 February 2002", "at 20 pm on 1 January 2000"):
            self.assertEqual(parse_day(raw), (None, "unparsed"))

    def test_corpus_date_filter(self):
        data = json.loads((ROOT / "results/astra/amend.json").read_bytes())
        self.assertEqual(data["amendment_date_elements"], 186902)
        rows = data["date_forms"]
        self.assertEqual(list(date_forms({r["text"]: r["count"] for r in rows})), rows)
        counts = {}
        for row in rows:
            key = row["mode"]
            if key == "qualified" and row["text"].startswith(("close of ", "the close of ")):
                key = "close"
            counts[key] = counts.get(key, 0) + row["count"]
        self.assertEqual(counts, dict(qualified=46, close=458, empty=12, unparsed=6))
        self.assertEqual(data["totals"]["undated"], 213)
        self.assertEqual(data["totals"]["date_comparisons"], 21755)

    def test_metadata_only_and_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text(json.dumps([{"title": "Other Act 2020", "work_id": "B",
                                             "date.assent": "2020-06-01"}]))
            events = io.StringIO()
            data = run([FIX / "original.xml"], manifest, events)
            self.assertEqual(data["totals"]["named Act metadata only"], 1)
            self.assertEqual(data["totals"]["target not in loaded corpus"], 1)
            self.assertEqual(data["findings"], [])
            for event in events.getvalue().splitlines():
                self.assertEqual(json.loads(event)["evidence"], "mechanical")

    def test_multiple_links_and_staging(self):
        root = ET.parse(FIX / "original.xml")
        note = root.find(".//history-note")
        note.find("amendment-date").text = "1 January 2030"
        ET.SubElement(note, "amending-provision", href="Y2")
        ET.SubElement(note, "amending-provision", href="X1")
        data = self.changed(root)
        self.assertEqual(data["totals"]["after as-at"], 1)
        self.assertEqual(data["totals"]["host provision resolved"], 1)
        self.assertEqual({f["reason"] for f in data["findings"]},
                         {"target is not a host provision", "target belongs to another Act"})

    def changed(self, tree):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.xml"
            tree.write(path)
            return run([path, FIX / "other.xml"])

    def test_reverse_repeal_and_as_at(self):
        root = ET.parse(FIX / "original.xml")
        del root.find(".//prov").attrib["deletion-status"]
        root.find("cover/reprint-date").text = "2020-12-31"
        self.assertEqual({f["reason"] for f in self.changed(root)["findings"]},
                         {"cover differs from as-at", "repeal note on unmarked provision"})
        root.find("body").set("deletion-status", "repealed")
        self.assertEqual(self.changed(root)["totals"]["repeal inherited from ancestor"], 1)

    def test_schedule_part_and_partial_repeal(self):
        root = ET.parse(FIX / "original.xml")
        body = root.find("body")
        prov = body.find("prov")
        body.remove(prov)
        schedule = ET.SubElement(body, "schedule")
        ET.SubElement(schedule, "label").text = "1"
        head = ET.SubElement(schedule, "head1")
        ET.SubElement(head, "label").text = "Part D"
        head.append(prov)
        pin = root.find(".//amended-provision")
        pin.text = "Schedule 1 part D clause 1"
        self.assertFalse(self.changed(root)["findings"])
        pin.text += "(a)"
        self.assertEqual(self.changed(root)["totals"]["repeal history missing"], 1)

    def test_standalone_repeal_and_missing_target(self):
        root = ET.parse(FIX / "original.xml")
        prov = root.find(".//prov")
        notes = prov.find("notes")
        prov.remove(notes)
        root.find("body").append(notes)
        self.assertFalse(self.changed(root)["findings"])
        notes.find(".//amended-provision").text = "Section 400"
        self.assertEqual(self.changed(root)["totals"]["repeal address missing"], 1)

    def test_versions_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for year, as_at in ((2020, "2021-01-01"), (2021, "2020-06-01")):
                path = Path(tmp) / f"work_en_{year}-01-01B.xml"
                tree = ET.parse(FIX / "other.xml")
                tree.getroot().set("date.as.at", as_at)
                tree.write(path)
                paths.append(path)
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text(json.dumps([{"version_id": p.stem, "work_id": "W",
                                             "date_as_at": "2021-01-01"} for p in paths]))
            data = run(paths, manifest)
            self.assertEqual(data["totals"]["as-at sequence reversed"], 1)
            self.assertEqual(data["totals"]["version differs from as-at"], 2)
            self.assertEqual(data["totals"]["metadata differs from as-at"], 1)

    def test_schedule_item_with_note_on_parent(self):
        root = ET.parse(FIX / "original.xml")
        body = root.find("body")
        prov = body.find("prov")
        body.remove(prov)
        schedule = ET.SubElement(body, "schedule")
        ET.SubElement(schedule, "label").text = "21"
        part = ET.SubElement(schedule, "part")
        ET.SubElement(part, "label").text = "A"
        para = ET.SubElement(part, "para")
        item = ET.SubElement(para, "item", {"deletion-status": "repealed"})
        ET.SubElement(item, "label").text = "5"
        para.append(prov.find("notes"))
        para.find(".//amended-provision").text = "Schedule 21 Part A clause 5"
        result = self.changed(root)
        self.assertFalse(result["findings"])
        self.assertEqual(result["totals"]["schedule item repeal notes"], 1)
