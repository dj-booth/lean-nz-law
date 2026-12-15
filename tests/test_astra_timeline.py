"""Controls for history dates, deletion scope and pilot joins."""
import json
import sys
import unittest
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.amend import deletion_result, work_dates
from verify.timeline import scan, timing, describe


def instrument(contents):
    return ET.fromstring('<act date.assent="2024-02-28" date.first.valid="2025-01-01">'
                         '<body>' + contents + '</body></act>')


def commencement(clause):
    return f'<prov><heading>Commencement</heading><prov.body>{clause}</prov.body></prov>'


class Timelines(unittest.TestCase):
    def test_dates_are_independent(self):
        root = instrument(commencement("This Act comes into force on the day after royal assent."))
        dates, evidence = work_dates(root)
        self.assertEqual(evidence, {"2024-02-29": ["assent clause"]})
        self.assertEqual(timing("2024-02-29", dates), ("after", "unknown", "before", "same"))
        self.assertEqual(timing(None, dates), "no single date")
        self.assertEqual(timing("2024-02-29", None), "no work")

    def test_quoted_clause_and_staged_or_conflicting_days(self):
        a = commencement("This Act comes into force on 1 May 2025.")
        b = commencement("This Act comes into force on 1 April 2025.")
        self.assertEqual(work_dates(instrument(a + "<amend>" + b + "</amend>"))[0]["commencement"],
                         "2025-05-01")
        for clause in [a + b, commencement("This Act comes into force on 1 May 2025 except section 4."),
                       commencement("This Act comes into force on a date appointed by Order in Council.")]:
            self.assertIsNone(work_dates(instrument(clause))[0]["commencement"])

    def test_repeal_applies_only_to_unique_named_level(self):
        sub = '<subprov deletion-status="repealed"><label>2</label></subprov>'
        note = ('<history-note><amended-provision>Section 1(2)</amended-provision>: '
                '<amending-operation>repealed</amending-operation></history-note>')
        for body, status, missing in [(sub, "same status", 0), (sub+sub, "unresolved address", 2)]:
            events, _, unlinked, _ = scan(instrument('<prov><label>1</label>' + body + note + '</prov>'))
            self.assertEqual(events[0]["deletion"], status)
            self.assertEqual(len(unlinked), missing)

    def test_legacy_address_and_reused_number_in_another_provision(self):
        note = ('<history-note>Section <amended-provision>6</amended-provision> was '
                '<amending-operation>repealed</amending-operation></history-note>')
        a = '<prov deletion-status="repealed"><label>6</label>'
        events, _, unlinked, _ = scan(instrument(a + note + '</prov>' + a + '</prov>'))
        self.assertEqual(events[0]["deletion"], "same status")
        self.assertEqual(len(unlinked), 1)

    def test_qualifications_and_replacement(self):
        node = ET.Element("prov")
        for inherited, as_at, later, expected in [(True, None, [], "inherited"),
                                                 (False, "2021-01-01", [], "after as-at"),
                                                 (False, None, ["2023-01-01"], "possible reuse"),
                                                 (False, None, ["2021-01-01"], "unmarked")]:
            self.assertEqual(deletion_result("revoked", node, inherited, "2022-01-01", as_at, later), expected)

    def test_retrospective_wording_and_address(self):
        note = ET.fromstring('<history-note><amended-provision>Heading</amended-provision>: amended, '
                             'on <amendment-date>1 May 2020</amendment-date> (with effect '
                             '<emphasis>on</emphasis> 1 April 2019)</history-note>')
        schedule = ET.Element("schedule")
        self.assertEqual(describe(note, "heading", [schedule]), (True, "heading", True))
        root = instrument("")
        root.append(note)
        self.assertEqual(scan(root)[0][0]["day"], "2020-05-01")
        note = ET.fromstring("<history-note>applying for this period</history-note>")
        self.assertEqual(describe(note, "clause 3", [schedule]), (True, "schedule", False))
        note.text = "with effect from yesterday"
        self.assertEqual(describe(note, "section 3", []), (False, "section", True))

    def test_published_join(self):
        directory = ROOT / "results/astra"
        report = json.loads((directory / "timeline.json").read_bytes())
        self.assertEqual(report["coverage"], {"compared": 172110, "no work": 15517, "no single date": 325})
        self.assertEqual(report["earlier_than"]["assent"], 331)
        self.assertEqual(sum(sum(c.values()) for c in report["by_wording_and_address"]["assent review"].values()),
                         299)
        examples = json.loads((directory / "timeline-examples-001.json").read_bytes())["rows"]
        tagged, = [r for r in examples if r[1] == "DLM388110"]
        self.assertIn("with effect on 1 July 1989), on 26 July 1989", tagged[5])
        self.assertEqual(tagged[-3:], [True, "section", False])
        pilot = report["pilot"]
        self.assertEqual((pilot["links"], pilot["faults"], pilot["undetermined"]), (30371, 7, 1))
        self.assertEqual(pilot["provision_links"], 28206)
        self.assertEqual(pilot["by_identifier"], {"match": 27740, "mismatch": 7, "nowhere": 292,
                                                "without exactly one identifier": 167})
        self.assertEqual([r["site"] for r in pilot["exceptions"] if r["claude"] == "undetermined"], ["body:IQ 3"])
        keys = {(r["work"], r["note_id"], r["href"]) for r in pilot["exceptions"]}
        self.assertEqual(len(keys), 8)
        dates, counts, seen = [], Counter(), set()
        observed = Counter()
        manual = (ROOT / "docs/astra/TIMELINE-CHECKS.md").read_text()
        checked = {line.split("|")[2].strip() for line in manual.splitlines() if line.startswith("| 1")}
        self.assertEqual(len(checked), 20)
        for name in ("dates", "rows", "missing", "examples"):
            table = report[name + "_table"]
            count = 0
            for page in table["pages"]:
                path = directory / page
                self.assertLess(path.stat().st_size, 1000000)
                data = json.loads(path.read_bytes())["rows"]
                count += len(data)
                for r in data:
                    self.assertEqual(len(r), len(table["columns"]))
                    if name == "dates":
                        dates.append(r)
                    elif name == "rows":
                        seen.add(tuple(r[:4]))
                        keys.discard(tuple(r[:3]))
                        counts.update(r[-1])
                        group = "retrospective" if r[-3] else "other"
                        for key in r[-1]:
                            observed[key, group, r[-2]] += 1
                        if r[7] and r[3] == 1:
                            observed["date inversion", group, r[-2]] += 1
                        if r[1] in checked:
                            self.assertFalse(r[-3])
                            self.assertIn("assent", r[-1])
                            self.assertIn(f"| {r[1]} | {r[4]} |", manual)
                            checked.remove(r[1])
                        if r[5] is not None:
                            self.assertIn(r[5], range(len(dates)))
                    elif name == "examples" and r[-1]:
                        observed["assent review", "retrospective" if r[-3] else "other", r[-2]] += 1
            self.assertEqual(count, table["count"])
        self.assertFalse(checked)
        for name, groups in report["by_wording_and_address"].items():
            for group, kinds in groups.items():
                for kind, total in kinds.items():
                    self.assertEqual(observed[name, group, kind], total)
        self.assertEqual(len(dates), 8890)
        self.assertEqual(len(seen), report["rows"])
        self.assertEqual(counts, report["earlier_than"])
        self.assertEqual(keys, set())
        self.assertEqual((report["chronology"]["mixed"], report["totals"]["turns"]), (934, 1254))
