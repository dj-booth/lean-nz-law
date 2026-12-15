"""Amendment-chain checks on history notes (AUDIT-5 item 6, ``nzlaw.chains``).

Dates (a commencement date, not before the amending instrument's assent),
deletions (a deleted provision has a note recording it, and the converse)
and versions (one provision's amendment dates are monotone; none after the
version's as-at date). Structural checks only, not legal advice.
"""

from __future__ import annotations

import datetime
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from nzlaw.chains import (chain_checks, designation, in_range, named_path, note_date, note_path,  # noqa: E402
                          note_targets)
from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.faults import defect_lists  # noqa: E402
from nzlaw.parse_xml import parse_instrument  # noqa: E402


def note(ident: str, provision: str, operation: str, date: str | None, number: str = "3", tail: str = "") -> str:
    """A PCO-shaped history note; ``date`` None leaves the date out."""

    on = f", on <amendment-date>{date}</amendment-date>" if date else ""
    return (f'<history-note id="{ident}"><amended-provision>{provision}</amended-provision>{tail}: '
            f"<amending-operation>{operation}</amending-operation>{on}, by "
            f'<amending-provision href="DLM6{number}">section {number}</amending-provision> of the '
            f"<amending-leg>Amending Act 2015</amending-leg> (2015 No 9).</history-note>")


def prov(label: str, notes: list[str], body: str = "", deleted: str = "") -> str:
    status = f' deletion-status="{deleted}"' if deleted else ""
    history = f"<notes><history>{''.join(notes)}</history></notes>" if notes else ""
    return (f'<prov id="DLM5{label}0"{status}><label>{label}</label><prov.body>'
            f"{body or '<subprov><para><text>Text.</text></para></subprov>'}</prov.body>{history}</prov>")


def subprov(label: str, deleted: str = "") -> str:
    status = f' deletion-status="{deleted}"' if deleted else ""
    return f"<subprov{status}><label>{label}</label><para><text>Text.</text></para></subprov>"


PRINCIPAL = f"""<?xml version="1.0"?>
<act id="DLM500" stage="in-force" act.no="1" year="2010" date.assent="2010-03-01" date.as.at="2020-06-30">
<cover><title>Principal Act 2010</title></cover><body>
{prov("1", [note("N11", "Section 1", "inserted", "1 July 2015"),
            note("N12", "Section 1(1)", "amended", "1 March 2019"),
            note("N13", "Section 1(1)", "amended", "1 January 2016"),
            note("N14", "Section 1(1)", "amended", "1 May 2018"),
            note("N15", "Section 1(2)", "amended", "1 March 2019"),
            note("N16", "Section 1(2)", "amended", "1 January 2016")],
      subprov("1") + subprov("2"))}
{prov("2", [note("N21", "Section 2", "repealed", "1 July 2016")], deleted="repealed")}
{prov("3", [], deleted="repealed")}
{prov("4", [note("N41", "Section 4(2)", "repealed", "1 July 2016"),
            note("N42", "Section 4(1)", "repealed", "1 July 2016"),
            note("N43", "Section 4(3)", "repealed", "1 July 2016")],
      subprov("1") + subprov("2", deleted="repealed"))}
{prov("5", [note("N51", "Section 5", "amended", None)])}
{prov("6", [note("N61", "Section 6", "amended", "1 January 2014")])}
{prov("7", [note("N71", "Section 7", "amended", "1 July 2021")])}
{prov("8", [note("N81", "Section 8(1)", "repealed", "1 July 2016", tail=" gadget")], subprov("1"))}
{prov("9", [note("N91", "Section 9(2)", "repealed", "1 July 2016"),
            note("N92", "Section 9(2)", "inserted", "1 July 2018")],
      subprov("1") + subprov("2"))}
</body></act>
"""

AMENDING = """<?xml version="1.0"?>
<act id="DLM600" stage="in-force" act.no="9" year="2015" date.assent="2015-06-01" date.as.at="2015-06-01">
<cover><title>Amending Act 2015</title></cover><body>
<prov id="DLM63"><label>3</label><prov.body><subprov><para><text>Amends.</text></para></subprov></prov.body></prov>
</body></act>
"""


def corpus_of(*documents: tuple[str, str]) -> CorpusIds:
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, text in documents:
            (root / name).write_text(text, encoding="utf-8")
        return CorpusIds.build(sorted(root.glob("*.xml")), root=root)


class ChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.principal = parse_instrument(PRINCIPAL, "act_public_2010_1_en_x.xml", "pco")
        cls.corpus = corpus_of(("act_public_2010_1_en_x.xml", PRINCIPAL), ("act_public_2015_9_en_x.xml", AMENDING))
        cls.rows, cls.summary = chain_checks([cls.principal], cls.corpus)

    def found(self, check: str) -> list[dict]:
        return [row for row in self.rows if row["check"] == check]

    def test_the_index_records_root_dates(self):
        entry, = [entry for entry in self.corpus.files if entry["root_id"] == "DLM600"]
        self.assertEqual(entry["dates"], {"assent": "2015-06-01", "as_at": "2015-06-01"})

    def test_a_note_without_a_commencement_date(self):
        row, = self.found("commencement")
        self.assertEqual((row["note_id"], row["holder_path"], row["note_date"]), ("N51", "body:5", None))
        self.assertIn("Section 5: amended, by section 3", row["excerpt"])

    def test_a_note_dated_before_the_amending_acts_assent(self):
        # Section 6 was amended "on 1 January 2014" by the Amending Act 2015,
        # assented to on 1 June 2015: listed (usually a retrospective provision).
        row, = self.found("assent")
        self.assertEqual((row["note_id"], row["note_date"], row["amending_assent_date"], row["amending_work_id"],
                          row["amending_found_by"]),
                         ("N61", "2014-01-01", "2015-06-01", "act_public_2015_9", "identifier"))
        assent = self.summary["checks"]["assent"]
        # 16 notes, 15 of them dated: each dated note is checked.
        self.assertEqual((assent["checked"], assent["before"]), (15, 1))
        # Without an index, or with one that has no dates, nothing is checked.
        _, summary = chain_checks([self.principal])
        self.assertEqual(summary["checks"]["assent"]["not_checked"], {"no corpus index": 15})
        undated = CorpusIds([{key: value for key, value in entry.items() if key != "dates"}
                             for entry in self.corpus.files], self.corpus.ids, self.corpus.history)
        _, summary = chain_checks([self.principal], undated)
        self.assertEqual(summary["checks"]["assent"]["not_checked"], {"the corpus index has no dates": 15})

    def test_an_act_form_number_in_a_regulation_finds_the_regulation(self):
        # Queue 06 item 5: a regulation's note gives "(2015 No 9)", and its
        # link's one host holder is SR 2015/9. The date check binds to that
        # regulation's signature date ("format variant"), as the amendment
        # link does. In an Act's note the same text names the public Act
        # 2015 No 9, which this corpus does not hold.
        signed = (AMENDING.replace("<act ", "<regulation ").replace("</act>", "</regulation>")
                  .replace('date.assent="2015-06-01"', 'date.signed="2015-06-01"'))
        corpus = corpus_of(("secondary-legislation_pco-drafted_2010_1_en_x.xml", PRINCIPAL),
                           ("secondary-legislation_pco-drafted_2015_9_en_x.xml", signed))
        regulation = parse_instrument(PRINCIPAL, "secondary-legislation_pco-drafted_2010_1_en_x.xml", "pco")
        rows, summary = chain_checks([regulation], corpus)
        assent = summary["checks"]["assent"]
        self.assertEqual((assent["checked"], assent["found_by"], assent["checked_against"]),
                         (15, {"identifier": 0, "format variant": 15, "link holder": 0},
                          {"assent": 0, "signature": 15}))
        row, = [row for row in rows if row["check"] == "signature"]
        self.assertEqual((row["note_id"], row["amending_work_id"], row["amending_found_by"],
                          row["amending_signature_date"]),
                         ("N61", "secondary-legislation_pco-drafted_2015_9", "format variant", "2015-06-01"))
        act = parse_instrument(PRINCIPAL, "act_public_2010_1_en_x.xml", "pco")
        _, summary = chain_checks([act], corpus)
        self.assertEqual(summary["checks"]["assent"]["not_checked"], {"identifier outside the corpus": 15})

    def test_a_deleted_provision_needs_a_note_recording_its_deletion(self):
        row, = self.found("deleted-unrecorded")
        self.assertEqual((row["holder_path"], row["deletion_status"], row["notes_above"]), ("body:3", "repealed", 0))
        # Section 2 (its own note) and section 4(2) (a note on section 4) are recorded.
        self.assertEqual(self.summary["checks"]["deletions"],
                         {"deleted_provisions": 3, "recorded": 2, "recorded_on_it_or_above": 2,
                          "recorded_elsewhere": 0, "not_checked_inside_a_deleted_part_or_schedule": 0,
                          "unrecorded": 1, "unrecorded_with_no_note_above": 1,
                          "unrecorded_with_a_deletion_note_not_read": 0})

    def test_a_note_recording_a_deletion_names_a_deleted_provision(self):
        live, = self.found("deletion-live")
        self.assertEqual((live["note_id"], live["named_path"], live["named_status"]), ("N42", "body:4/1", "live"))
        missing, = self.found("deletion-missing")
        self.assertEqual((missing["note_id"], missing["named_path"]), ("N43", "body:4/3"))
        group = self.summary["checks"]["deletion_notes"]
        # N21 and N41 name deleted provisions; N91 is followed by a later
        # "inserted" note for 9(2); N81 repeals a definition ("Section 8(1)
        # gadget"), which is not a label path.
        self.assertEqual((group["notes"], group["deleted_in_text"], group["restored_later"], group["live"],
                          group["not_in_text"]), (6, 2, 1, 1, 1))
        self.assertEqual(group["not_checked"], {"the amended provision is not a label path": 1})

    def test_amendment_dates_are_monotone_either_way(self):
        # Section 1(1): 2019, 2016, 2018 after its "inserted" note: neither
        # rising nor falling. Section 1(2): 2019, 2016, newest first: fine.
        row, = self.found("not-monotone")
        self.assertEqual(row["amended_provision"], "Section 1(1)")
        self.assertEqual([item["note_date"] for item in row["notes"]], ["2019-03-01", "2016-01-01", "2018-05-01"])
        versions = self.summary["checks"]["versions"]
        self.assertEqual((versions["sequences"], versions["falling"], versions["not_monotone"]), (2, 1, 1))

    def test_a_note_dated_after_the_versions_as_at_date(self):
        row, = self.found("after-version")
        self.assertEqual((row["note_id"], row["note_date"], row["version_as_at"]), ("N71", "2021-07-01", "2020-06-30"))

    def test_the_report_lists_the_rows_and_counts_them(self):
        lists = defect_lists([self.principal], self.corpus)
        self.assertEqual(lists["amendment_chain_findings"], self.rows)
        self.assertEqual(lists["amendment_chains"]["chain_checks"]["findings"], 7)
        self.assertEqual(lists["summary"]["amendment_chain_findings_by_check"],
                         {"after-version": 1, "assent": 1, "commencement": 1, "deleted-unrecorded": 1,
                          "deletion-live": 1, "deletion-missing": 1, "not-monotone": 1})


def old_note(ident: str, text: str) -> str:
    return f'<history-note id="{ident}">{text}</history-note>'


REPEALED_PART = ("Part <amended-provision>1</amended-provision> (sections 2 to 3) was <amending-operation>repealed"
                 "</amending-operation>, as from <amendment-date>1 April 2005</amendment-date>, by section YA 2 "
                 "Income Tax Act 2004 (2004 No 35).")

# Older notes, as PCO kept them for Acts reprinted in 2007: a Part's repeal
# copied to each of its sections, ranges, "This section", subsection
# ranges, and an unlabelled schedule.
OLD = f"""<?xml version="1.0"?>
<act id="DLM700" stage="in-force" act.no="2" year="1950" date.assent="1950-01-01" date.as.at="2007-09-03">
<cover><title>Old Act 1950</title></cover><body>
<part id="DLM701"><label>1</label><heading>One</heading>
{prov("2", [old_note("O21", REPEALED_PART)], deleted="repealed")}
{prov("3", [old_note("O31", REPEALED_PART)], deleted="repealed")}
</part>
{prov("4", [old_note("O41", "Sections 4 to 6 were repealed, as from <amendment-date>1 July 2003</amendment-date>, "
                            "by section 262 Local Government Act 2002 (2002 No 84).")], deleted="repealed")}
{prov("5", [], deleted="repealed")}
{prov("6", [])}
{prov("7", [old_note("O71", "This section was <amending-operation>repealed</amending-operation>, as from "
                            "<amendment-date>30 June 1998</amendment-date>, by section 3(2) X Act 1998 (1998 No 77).")],
      deleted="repealed")}
{prov("8", [old_note("O81", "Subsections (1)-(2) were <amending-operation>repealed</amending-operation>, as from "
                            "<amendment-date>1 May 1982</amendment-date>, by section 37 Juries Act 1981 (1981 No 23).")],
      subprov("1", deleted="repealed") + subprov("2", deleted="repealed") + subprov("3"))}
{prov("11", [note("O111", "Clause 11.2", "revoked", "1 April 2005")],
      subprov("11.1") + subprov("11.2", deleted="revoked"))}
{prov("12", [old_note("O121", "Part <amended-provision>2</amended-provision> of this Act was <amending-operation>"
                              "repealed</amending-operation>, as from <amendment-date>1 July 1993</amendment-date>, by "
                              "section 362 Te Ture Whenua Maori Act 1993 (1993 No 4).")], deleted="repealed")}
{prov("13", [], deleted="repealed")}
{prov("14", [old_note("O141", "Subsection (2) was <amending-operation>repealed</amending-operation>, as from "
                              "<amendment-date>1 May 1982</amendment-date>, by section 37 Juries Act 1981 (1981 No 23).")],
      deleted="repealed", body="")}
<part id="DLM703" deletion-status="repealed"><label>3</label><heading>Three</heading>
{prov("15", [], deleted="repealed")}
</part>
</body>
<schedule.group><schedule id="DLM790"><heading>Schedule</heading><schedule.provisions>
{prov("9", [note("O91", "Schedule clause 9", "repealed", "25 January 2005")], deleted="repealed")}
</schedule.provisions></schedule></schedule.group>
</act>
"""


class OlderNoteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = parse_instrument(OLD, "act_public_1950_2_en_x.xml", "pco")
        cls.rows, cls.summary = chain_checks([cls.old])

    def test_parts_ranges_and_this_section_record_deletions(self):
        # Sections 2 and 3 (the Part's note), 4 (a range on it), 5 (the
        # range on section 4: recorded elsewhere), 7 ("This section"), 8(1)
        # and 8(2) (a subsection range), 11.2 ("Clause 11.2") and the
        # unlabelled schedule's clause 9 are recorded. Section 12's note
        # names a Part without its sections; section 13 has none; section
        # 14's note records only the repeal of its subsection (2). Section
        # 15 is in a repealed Part, whose own notes the parser does not keep.
        self.assertEqual(self.summary["checks"]["deletions"],
                         {"deleted_provisions": 13, "recorded": 9, "recorded_on_it_or_above": 8,
                          "recorded_elsewhere": 1, "not_checked_inside_a_deleted_part_or_schedule": 1,
                          "unrecorded": 3, "unrecorded_with_no_note_above": 1,
                          "unrecorded_with_a_deletion_note_not_read": 1})
        unrecorded = {row["holder_path"]: row["deletion_notes_not_read"]
                      for row in self.rows if row["check"] == "deleted-unrecorded"}
        self.assertEqual(unrecorded, {"body:12": 1, "body:13": 0, "body:14": 0})

    def test_a_range_note_names_each_provision_in_it(self):
        # "Sections 4 to 6": section 6 is in force.
        live, = [row for row in self.rows if row["check"] == "deletion-live"]
        self.assertEqual((live["note_id"], live["named_path"]), ("O41", "body:6"))
        group = self.summary["checks"]["deletion_notes"]
        # O21, O31, O71, O81, O111, O91 name deleted provisions; O141 a
        # subsection of a repealed section (not in the text); O121 a Part.
        self.assertEqual((group["notes"], group["deleted_in_text"], group["missing_in_a_deleted_provision"],
                          group["live"], group["not_in_text"]), (9, 7, 1, 1, 0))
        self.assertEqual(group["not_checked"], {"the amended provision is not a label path": 1})


class NameAndDateTests(unittest.TestCase):
    def test_names_read_as_label_paths(self):
        self.assertEqual(named_path("Section 24(2)(ka)", "body", "24"), ("body", ("24", "2", "ka")))
        self.assertEqual(named_path("DB 55(3)", "body", "DB 55"), ("body", ("DB 55", "3")))
        self.assertEqual(named_path("Subsection (2)", "body", "7"), ("body", ("7", "2")))
        self.assertEqual(named_path("(2)(a)", "body", "7"), ("body", ("7", "2", "a")))
        self.assertEqual(named_path("Schedule 1 clause 3(2)", "sch1", "3"), ("sch1", ("3", "2")))
        self.assertEqual(named_path("Schedule 1 part D clause 2", "sch1", "2"), ("sch1", ("2",)))
        for name in ("Section 2(1) colour of right", "Section 35 heading", "Part 3", "Schedule 2"):
            with self.subTest(name=name):
                self.assertIsNone(named_path(name, "body", "2"))

    def test_the_designation_keeps_a_defined_term_after_the_element(self):
        item = {"amended_provision": "Section 2(1)", "raw": "Section 2(1) colour of right: repealed, on 1 May 2003."}
        self.assertEqual(designation(item), "Section 2(1) colour of right")
        self.assertIsNone(note_path(item, "body", "2"))
        paragraph = {"amended_provision": "Section CF 1(2)",
                     "raw": "Section CF 1(2) accident compensation payment paragraph (i): repealed, on 31 March 2015."}
        self.assertEqual(note_path(paragraph, "body", "CF 1"), ("body", ("CF 1", "2", "i")))

    def test_lists_ranges_and_parts_are_read_as_targets(self):
        def targets(raw: str, element: str | None = None, holder: str = "48") -> list[tuple] | None:
            return note_targets({"amended_provision": element, "raw": raw}, "body", holder)

        self.assertEqual(targets("Sections 14, 15, 48 and Schedule 11 were repealed, as from 31 March 1910."),
                         [("body", ("14",), None), ("body", ("15",), None), ("body", ("48",), None)])
        self.assertEqual(targets("Sections 2-6 and 12 were repealed, as from 14 July 1988."),
                         [("body", ("2",), "6"), ("body", ("12",), None)])
        self.assertEqual(targets("Subsections 2(3) and (4) were repealed, as from 1 April 1987.", holder="2"),
                         [("body", ("2", "3"), None), ("body", ("2", "4"), None)])
        self.assertEqual(targets("Subsections (1)-(4) were repealed, as from 25 October 1963.", holder="29"),
                         [("body", ("29", "1"), "4")])
        self.assertEqual(targets("Part 2, comprising sections 15-29, was repealed, as from 1 May 2002.", "2"),
                         [("body", ("15",), "29")])
        self.assertEqual(targets("This section was repealed, as from 30 June 1998.", holder="7"),
                         [("body", ("7",), None)])
        self.assertIsNone(targets("Part 1 of this Act was repealed, as from 1 July 1993.", "1"))
        # Older and irregular forms.
        self.assertEqual(targets("Sections 2 to 3 repealed, as from 1 January 1995, by section 22.", "2 to 3"),
                         [("body", ("2",), "3")])
        self.assertEqual(targets("Section 12 and 13 were repealed, as from 29 March 1985."),
                         [("body", ("12",), None), ("body", ("13",), None)])
        self.assertEqual(targets("Section 40, which amended section 84(f) of the principal Act, was repealed, as "
                                 "from 27 July 1996."), [("body", ("40",), None)])
        self.assertEqual(targets("Clause 4: revoked, on 5 March 1998.", "Clause 4:"), [("body", ("4",), None)])
        bare = {"amended_provision": None, "raw": "Repealed, as from 29 June 1988 by section 209(1) X Act 1988."}
        self.assertEqual(note_targets(bare, "body", "2", ("2", "1")), [("body", ("2", "1"), None)])
        self.assertIsNone(note_targets(bare, "body", "2"))
        self.assertEqual(named_path("Subsection 6", "body", "31"), ("body", ("31", "6")))
        self.assertEqual(named_path("Subsection 2(1)", "body", "2"), ("body", ("2", "1")))
        self.assertEqual(named_path("Regulation (2)(c)", "body", "10"), ("body", ("10", "2", "c")))
        self.assertEqual(named_path("Section 18(1) proviso paragraph (b)", "body", "18"), ("body", ("18", "1", "b")))
        # The element holds only "1": the note names Part 1, not section 1.
        part = {"amended_provision": "1", "raw": "Part 1 (sections 2 to 60) was repealed, as from 1 April 2005."}
        self.assertEqual(designation(part), "Part 1 (sections 2 to 60)")
        self.assertIsNone(note_path(part, "body", "36"))
        self.assertTrue(in_range("54A", "53", "55"))
        self.assertFalse(in_range("55A", "53", "55"))
        self.assertTrue(in_range("aa", "a", "d"))
        self.assertTrue(in_range("CX 17", "CX 16", "CX 18"))
        self.assertFalse(in_range("CY 17", "CX 16", "CX 18"))

    def test_the_commencement_date_is_never_the_retrospective_one(self):
        element = {"amendment_date": "2 July 1987", "raw": "Section 2(1) ship: substituted (with effect on 1 April "
                                                           "1987), on 2 July 1987, by section 11(1) of the X Act."}
        self.assertEqual(note_date(element), datetime.date(1987, 7, 2))
        text_only = {"amendment_date": None, "raw": "Section 57(1): substituted (with effect on 1 April 1987), on "
                                                    "10 April 1990, by section 30(1) of the Y Act."}
        self.assertEqual(note_date(text_only), datetime.date(1990, 4, 10))
        self.assertEqual(note_date({"amendment_date": "on 1 January 1987", "raw": ""}), datetime.date(1987, 1, 1))
        # The element marks the retrospective date: the text's "on" date is used.
        marked = {"amendment_date": "25 October 1989", "raw": "Section 29A: inserted (with effect on 25 October "
                                                              "1989), on 19 December 1995, by section 3 of the Z Act."}
        self.assertEqual(note_date(marked), datetime.date(1995, 12, 19))
        self.assertIsNone(note_date({"amendment_date": None, "raw": "Subsection (1) was repealed by section 57(2)."}))


if __name__ == "__main__":
    unittest.main()
