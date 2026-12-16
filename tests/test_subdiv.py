"""References below section level, read from link text (brief 2 item 3).

``nzlaw.subdiv`` reads the designation after the target's own label in a
link's words (``section 14(2)(b) and (c)``) and looks it up in the target
provision's label tree. Mechanical, not a Lean claim. Structural checks of
published text, not legal advice.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from nzlaw.faults import defect_lists  # noqa: E402
from nzlaw.instruments import InstrumentStore, instruments_with  # noqa: E402
from nzlaw.parse_xml import parse_instrument  # noqa: E402
from nzlaw.report import render_markdown  # noqa: E402
from nzlaw.subdiv import designations, kinds, label_trees, look_up  # noqa: E402


def paths(text: str, label: str) -> list[tuple[tuple[str, ...], str]]:
    got = designations(text, label)
    return [(item["path"], item["form"]) for item in got["items"]]


class ReadingTests(unittest.TestCase):
    """Link texts of the forms the pilot Acts use."""

    def test_single(self):
        self.assertEqual(paths("section 14(2)(b)", "14"), [(("2", "b"), "single")])
        self.assertEqual(paths("s 14(4)", "14"), [(("4",), "single")])
        self.assertEqual(paths("section EE 50(5)(b)(ii)", "EE 50"), [(("5", "b", "ii"), "single")])

    def test_list_replaces_the_part_its_kind_fits(self):
        self.assertEqual(paths("section 14(2)(b) and (c)", "14"), [(("2", "b"), "list"), (("2", "c"), "list")])
        self.assertEqual(paths("RD 51(3)(a) or (4)(a)", "RD 51"), [(("3", "a"), "list"), (("4", "a"), "list")])
        self.assertEqual(paths("section 245(5)(a)(ii) or (5)(b)(ii)", "245"),
                         [(("5", "a", "ii"), "list"), (("5", "b", "ii"), "list")])
        self.assertEqual(paths("section 12(2)(b)(ii) and (iii)", "12"),
                         [(("2", "b", "ii"), "list"), (("2", "b", "iii"), "list")])
        self.assertEqual(paths("Section 19A(3)(c), (4), and (5)", "19A"),
                         [(("3", "c"), "list"), (("4",), "list"), (("5",), "list")])

    def test_range_then_list(self):
        self.assertEqual(paths("sections OA 2(1)(a) to (d), and (f)", "OA 2"),
                         [(("1", "a"), "range"), (("1", "d"), "range"), (("1", "f"), "list")])

    def test_labels_of_unusual_kinds(self):
        # A paragraph inserted after (i), a subparagraph inserted after (ii),
        # and numbered paragraphs inside a subsection (NEA 2026 s 321(1)(12)).
        self.assertEqual(paths("Section 103(2)(ia)", "103"), [(("2", "ia"), "single")])
        self.assertEqual(paths("section EW 15I(1)(b)(iib)", "EW 15I"), [(("1", "b", "iib"), "single")])
        self.assertEqual(paths("section 321(1)﻿(12)", "321"), [(("1", "12"), "single")])
        self.assertEqual(paths("section 321(1)(8) and (9)", "321"), [(("1", "8"), "list"), (("1", "9"), "list")])
        self.assertEqual(kinds("ia"), {1, 2})
        self.assertEqual(kinds("cba"), {1})
        self.assertEqual(kinds("2A"), {0})

    def test_invisible_characters_are_removed(self):
        self.assertEqual(paths("section 106(1)﻿(a)", "106"), [(("1", "a"), "single")])
        self.assertEqual(paths("section 14(1)", "14"), [(("1",), "single")])

    def test_what_is_not_read(self):
        self.assertEqual(designations("section 99", "99")["status"], "no designation")
        self.assertEqual(designations("section EZ 80", "EZ 82")["status"], "label not in text")
        self.assertEqual(designations("section 140(1)", "14")["status"], "label not in text")
        self.assertEqual(designations("section FE 5(1BB", "FE 5")["status"], "not read")
        self.assertEqual(designations("subsection (2)", "14")["status"], "label not in text")


class LookUpTests(unittest.TestCase):
    TREE = {
        "subdivisions": {
            ("1",): ["live"], ("1", "a"): ["live"], ("1", "bb"): ["live"], ("2",): ["repealed"],
            ("3",): ["live"], ("3", "a"): ["live"], ("3", "a", "i"): ["live"],
        },
        "first_level": {"1", "2", "3"},
    }

    def test_present(self):
        self.assertEqual(look_up(self.TREE, ("1", "a")), {"outcome": "present", "subdivision_status": "live"})
        self.assertEqual(look_up(self.TREE, ("2",)), {"outcome": "present", "subdivision_status": "repealed"})

    def test_absent_says_where_it_stops(self):
        self.assertEqual(look_up(self.TREE, ("1", "c"))["reason"], "no (c) in (1)")
        self.assertEqual(look_up(self.TREE, ("3", "a", "ii"))["reason"], "no (ii) in (3)(a)")
        self.assertEqual(look_up(self.TREE, ("5",))["reason"], "no (5) at the provision's first level")

    def test_under_one_subsection_only(self):
        self.assertEqual(look_up(self.TREE, ("bb",)),
                         {"outcome": "under (N)", "under": "1", "subdivision_status": "live"})
        # (a) is in (1) and (3): no single home, so absent.
        self.assertEqual(look_up(self.TREE, ("a",))["outcome"], "absent")

    def test_implicit_first_subsection(self):
        tree = {"subdivisions": {("a",): ["live"], ("b",): ["live"]}, "first_level": {"a", "b"}}
        self.assertEqual(look_up(tree, ("1", "b")), {"outcome": "implicit (1)", "subdivision_status": "live"})
        self.assertEqual(look_up(tree, ("2",))["reason"], "no (2) at the provision's first level")
        bare = {"subdivisions": {}, "first_level": set()}
        self.assertEqual(look_up(bare, ("2",))["reason"], "the provision has no labelled subdivisions")


def prov(ident: str, label: str, body: str, deleted: str = "") -> str:
    status = f' deletion-status="{deleted}"' if deleted else ""
    return f'<prov id="{ident}"{status}><label>{label}</label><prov.body>{body}</prov.body></prov>'


def subprov(label: str, inner: str = "", deleted: str = "") -> str:
    status = f' deletion-status="{deleted}"' if deleted else ""
    head = f"<label>{label}</label>" if label else ""
    return f"<subprov{status}>{head}<para><text>Text.</text>{inner}</para></subprov>"


def para(label: str, deleted: str = "") -> str:
    status = f' deletion-status="{deleted}"' if deleted else ""
    return f"<label-para{status}><label>{label}</label><para><text>Text.</text></para></label-para>"


def refs(*links: str) -> str:
    return subprov("", "".join(f"<citation>{link}</citation>; " for link in links))


TARGET = f"""<?xml version="1.0"?>
<act id="T" stage="in-force"><cover><title>Target Act 2001</title></cover><body>
{prov("T-1", "1", subprov("1", para("a") + para("b")) + subprov("2", deleted="repealed"))}
{prov("T-2", "2", subprov("", para("a") + para("b")))}
{prov("T-3", "3", subprov("1", para("a") + para("(bb)")) + subprov("2"))}
{prov("T-4", "4", refs('<intref href="T-1">section 1(1)(b)</intref>',
                       '<intref href="T-1">section 1(1)(c)</intref>',
                       '<intref href="T-1">section 1(2)</intref>',
                       '<intref href="T-2">section 2(1)(a)</intref>',
                       '<intref href="T-3">section 3(bb)</intref>',
                       '<intref href="T-3">section 3(1)(bb)</intref>',
                       '<intref href="T-1">sections 1(1)(a) to (c)</intref>',
                       '<intref href="T-1">section 1</intref>'))}
</body></act>
"""
CITING = f"""<?xml version="1.0"?>
<act id="C" stage="in-force"><cover><title>Citing Act 2002</title></cover><body>
{prov("C-1", "1", refs('<extref href="T-1">section 1(3)</extref>', '<extref href="T-3">section 3(2)</extref>'))}
</body></act>
"""


class CorpusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.target = parse_instrument(TARGET, "inline.xml", classification="synthetic")
        cls.citing = parse_instrument(CITING, "inline.xml", classification="synthetic")
        cls.lists = defect_lists([cls.target, cls.citing])

    def test_label_tree_reads_the_parser_rows(self):
        trees = label_trees(self.target)
        self.assertEqual(set(trees["T-1"]["subdivisions"]), {("1",), ("1", "a"), ("1", "b"), ("2",)})
        self.assertEqual(trees["T-1"]["subdivisions"][("2",)], ["repealed"])
        # An unlabelled subsection has no row: its paragraphs are the first level.
        self.assertEqual(trees["T-2"]["first_level"], {"a", "b"})
        self.assertEqual(label_trees(self.target, {"T-3"}).keys(), {"T-3"})
        # The bracketed label (bb) is taken without its brackets.
        self.assertIn(("1", "bb"), trees["T-3"]["subdivisions"])

    def test_label_tree_reads_non_host_rows_too(self):
        # A convention's end matter (the Takeovers Code in the Takeovers
        # Regulations 2000): host targets whose rows the parser keeps non-host.
        instrument = {"provisions": [{"kind": "prov", "path": ["1"], "ctx": "body", "status": "live", "id": "A-1"}],
                      "non_host_provisions": [
                          {"kind": "prov", "path": ["6"], "ctx": "sch1", "status": "live", "id": "C-6"},
                          {"kind": "subprov", "path": ["6", "1"], "ctx": "sch1", "status": "live", "id": ""},
                          {"kind": "label-para", "path": ["6", "1", "e"], "ctx": "sch1", "status": "repealed",
                           "id": ""}]}
        trees = label_trees(instrument, {"C-6"})
        self.assertEqual(trees["C-6"]["subdivisions"], {("1",): ["live"], ("1", "e"): ["repealed"]})

    def test_findings_and_readings(self):
        found = [(row["instrument_id"], row["text"], row["designation"], row["outcome"],
                  row.get("subdivision_status") or row.get("reason"), row["scope"], row["evidence"])
                 for row in self.lists["subdivision_refs"]]
        self.assertEqual(found, [
            ("C", "section 1(3)", "(3)", "absent", "no (3) at the provision's first level", "external", "mechanical"),
            ("T", "section 1(1)(c)", "(1)(c)", "absent", "no (c) in (1)", "internal", "mechanical"),
            ("T", "section 1(2)", "(2)", "present", "repealed", "internal", "mechanical"),
            ("T", "sections 1(1)(a) to (c)", "(1)(c)", "absent", "no (c) in (1)", "internal", "mechanical"),
        ])
        self.assertEqual(self.lists["subdivision_refs"][0]["holder"], "T")
        self.assertNotIn("holder", self.lists["subdivision_refs"][1])
        readings = [(row["text"], row["outcome"], row.get("under")) for row in self.lists["subdivision_readings"]]
        self.assertEqual(readings, [("section 2(1)(a)", "implicit (1)", None), ("section 3(bb)", "under (N)", "1")])

    def test_counts(self):
        counts = self.lists["subdivision_counts"]
        self.assertEqual(counts["references_read"]["internal"],
                         {"read": 7, "no designation": 1, "label not in text": 0, "not read": 0})
        self.assertEqual(counts["references_read"]["external"],
                         {"read": 2, "no designation": 0, "label not in text": 0, "not read": 0})
        self.assertEqual(counts["designations"]["single"],
                         {"absent": 2, "implicit (1), live": 1, "present, live": 3, "present, repealed": 1,
                          "under (N), live": 1})
        self.assertEqual(counts["designations"]["range"], {"absent": 1, "present, live": 1})
        self.assertEqual(counts["findings"], 4)
        self.assertEqual(counts["references_with_findings"], 4)
        self.assertEqual(self.lists["summary"]["subdivision_refs"], 4)
        self.assertEqual(self.lists["summary"]["live_sites"]["subdivision_refs"], 4)
        self.assertEqual(self.lists["summary"]["by_reference_kind"]["subdivision_refs"], {"external": 1, "internal": 3})

    def test_a_store_gives_the_same_lists(self):
        store = InstrumentStore([self.target, self.citing])
        self.assertEqual([item["id"] for item in instruments_with(store, {"T"})], ["T"])
        lists = defect_lists(store)
        for name in ("subdivision_refs", "subdivision_readings", "subdivision_counts"):
            self.assertEqual(lists[name], self.lists[name], name)

    def test_markdown_section(self):
        report = {**self.lists, "disclaimer": "D", "notice": "N",
                  "amendment_chains": {**self.lists["amendment_chains"], "todo": "T"},
                  "te_reo_parity": {"status": "not run", "note": "P"}}
        text = render_markdown(report)
        self.assertIn("## References below section level", text)
        self.assertIn("“section 1(1)(c)”: (1)(c) (single) absent: no (c) in (1)", text)
        self.assertIn("“section 3(bb)”: (bb) (single) under (1), live", text)


if __name__ == "__main__":
    unittest.main()
