"""docs/review/dup_corpus.py: each duplicate row's member positions.

Astra asked for one-based XML element positions beside member ids
(docs/astra/REQUESTS.md, "ASTRA8 · Duplicate group positions"), because
members with no id cannot be joined by id. On the synthetic host Act, which
numbers section 8 twice: each position, taken as ``list(root.iter())[p - 1]``,
is that member's element, with or without an id.

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "docs" / "review"))

import dup_corpus  # noqa: E402
from nzlaw import faults  # noqa: E402
from nzlaw.parse_xml import parse_instrument  # noqa: E402

HOST = ROOT / "fixtures" / "synthetic" / "synth-host-act.xml"


def rows_with_positions(raw: str) -> list[dict]:
    document = parse_instrument(raw, HOST.name, "synthetic")
    rows = faults.duplicate_labels([document])
    dup_corpus.member_positions(document, rows)
    return rows


def label_of(element: ET.Element) -> str:
    label = element.find("label")
    return "" if label is None else "".join(label.itertext()).strip()


class MemberPositionTests(unittest.TestCase):
    def test_each_position_is_its_members_element(self):
        raw = HOST.read_text(encoding="utf-8")
        [row] = rows_with_positions(raw)
        self.assertEqual(row["ids"], ["DLM-H-8", "DLM-H-8-DUP"])
        everything = list(ET.fromstring(raw.encode("utf-8")).iter())
        members = [everything[p - 1] for p in row["positions"]]
        self.assertEqual([element.get("id") for element in members], row["ids"])
        self.assertEqual([label_of(element) for element in members], ["8", "8"])

    def test_a_member_with_no_id_still_has_its_position(self):
        raw = HOST.read_text(encoding="utf-8").replace(' id="DLM-H-8-DUP"', "")
        self.assertNotIn("DLM-H-8-DUP", raw)
        [row] = rows_with_positions(raw)
        self.assertEqual(row["ids"][0], "DLM-H-8")
        self.assertFalse(row["ids"][1])
        everything = list(ET.fromstring(raw.encode("utf-8")).iter())
        second = everything[row["positions"][1] - 1]
        self.assertEqual((second.tag, second.get("id"), label_of(second)), ("prov", None, "8"))

    def test_a_row_whose_members_cannot_be_found_again_stops(self):
        raw = HOST.read_text(encoding="utf-8")
        document = parse_instrument(raw, HOST.name, "synthetic")
        rows = faults.duplicate_labels([document])
        rows[0]["ids"] = ["DLM-H-8"]
        with self.assertRaisesRegex(ValueError, "not the row's"):
            dup_corpus.member_positions(document, rows)


if __name__ == "__main__":
    unittest.main()
