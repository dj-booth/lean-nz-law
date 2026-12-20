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

from nzlaw.chains import (_Dates, chain_checks, deleting, designation, event_dates, in_range,  # noqa: E402
                          name_key, named_path, note_date, note_dates, note_events, note_path, note_targets,
                          removing_words, subject_events, title_key)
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
                         {"deleted_provisions": 3, "marked_on_its_body": 0, "recorded": 2,
                          "recorded_on_it_or_above": 2, "recorded_elsewhere": 0,
                          "recorded_by_an_editorial_change": 0,
                          "not_checked_inside_a_deleted_part_or_schedule": 0,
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
        # The report's rows are the check's rows with their evidence label.
        self.assertEqual(lists["amendment_chain_findings"], [{**row, "evidence": "mechanical"} for row in self.rows])
        self.assertEqual(lists["amendment_chains"]["chain_checks"]["findings"], 7)
        self.assertEqual(lists["summary"]["amendment_chain_findings_by_check"],
                         {"after-version": 1, "assent": 1, "commencement": 1, "deleted-unrecorded": 1,
                          "deletion-live": 1, "deletion-missing": 1, "not-monotone": 1})


def bound_note(ident: str, provision: str, date: str, href: str, leg: str, identifier: str) -> str:
    """A dated note whose link, amending-leg and identifier are chosen apart."""

    return (f'<history-note id="{ident}"><amended-provision>{provision}</amended-provision>: '
            f"<amending-operation>amended</amending-operation>, on <amendment-date>{date}</amendment-date>, by "
            f'<amending-provision href="{href}">section 3</amending-provision> of the '
            f"<amending-leg>{leg}</amending-leg> ({identifier}).</history-note>")


def small_act(root: str, number: str, year: str, title: str, made: str, kind: str = "act") -> str:
    date = "date.assent" if kind == "act" else "date.signed"
    number_attr = "act.no" if kind == "act" else "sr.no"
    return (f'<?xml version="1.0"?>\n<{kind} id="{root}" stage="in-force" {number_attr}="{number}" year="{year}" '
            f'{date}="{made}" date.as.at="{made}"><cover><title>{title}</title></cover><body>'
            f'<prov id="{root}1"><label>3</label><prov.body><subprov><para><text>Amends.</text></para></subprov>'
            f"</prov.body></prov></body></{kind}>\n")


# Queue 09 item 1, bug 1: an assent date bound by the identifier alone. The
# Charities Amendment Act 2023 is 2023 No 34; one note writes "(2024 No 34)",
# the number of another Act, while its link and its amending-leg name the
# Charities Amendment Act. A regulation's "(2017 No 29)" is the Act-form number
# of SR 2017/29, not the Outer Space and High-altitude Activities Act 2017.
BINDING = f"""<?xml version="1.0"?>
<act id="DLM800" stage="in-force" act.no="1" year="2010" date.assent="2010-03-01" date.as.at="2026-06-30">
<cover><title>Binding Act 2010</title></cover><body>
{prov("1", [bound_note("B11", "Section 1", "5 July 2024", "DLM8341", "Charities Amendment Act 2023", "2024 No 34")])}
{prov("2", [bound_note("B21", "Section 2", "1 March 2024", "DLM9999",
                       "Firearms Prohibition Orders Legislation Amendment Act 2024", "2024 No 34")])}
{prov("3", [bound_note("B31", "Section 3", "1 March 2023", "DLM8341", "Charity Amendment Act 2023", "2023 No 34")])}
{prov("4", [bound_note("B41", "Section 4", "1 March 2005", "DLM9998", "Prisoners’ and Victims’ Claims Act 2005",
                       "2005 No 74")])}
</body></act>
"""

REGULATION = f"""<?xml version="1.0"?>
<regulation id="DLM900" stage="in-force" sr.no="3" year="2017" date.signed="2017-01-10" date.as.at="2020-01-01">
<cover><title>Health Entitlement Cards Regulations 2017</title></cover><body>
{prov("6", [bound_note("R61", "Regulation 6(3)", "1 April 2017", "DLM9997",
                       "Health Entitlement Cards Amendment Regulations 2017", "2017 No 29")])}
{prov("7", [bound_note("R71", "Regulation 7", "1 March 2017", "DLM9996",
                       "Outer Space and High-altitude Activities Act 2017", "2017 No 29")])}
{prov("8", [bound_note("R81", "Regulation 8", "1 February 2017", "DLM9995",
                       "Health Entitlement Cards Amendment Regulations (No 2) 2017", "2017 No 5")])}
</body></regulation>
"""

BINDING_CORPUS = (
    ("act_public_2010_1_en_x.xml", BINDING),
    ("secondary-legislation_pco-drafted_2017_3_en_x.xml", REGULATION),
    ("act_public_2023_34_en_x.xml", small_act("DLM834", "34", "2023", "Charities Amendment Act 2023", "2023-08-01")),
    ("act_public_2024_34_en_x.xml", small_act("DLM835", "34", "2024",
                                              "Firearms Prohibition Orders Legislation Amendment Act 2024",
                                              "2024-09-02")),
    ("act_public_2005_74_en_x.xml", small_act("DLM836", "74", "2005", "Prisoners' and Victims' Claims Act 2005",
                                              "2005-06-01")),
    ("act_public_2017_29_en_x.xml", small_act("DLM837", "29", "2017",
                                              "Outer Space and High-altitude Activities Act 2017", "2017-07-21")),
    ("secondary-legislation_pco-drafted_2017_5_en_x.xml",
     small_act("DLM838", "5", "2017", "Health Entitlement Cards Amendment Regulations (No 2) 2017", "2017-03-01",
               kind="regulation")),
)


class IdentifierBindingTests(unittest.TestCase):
    """Bug 1: a date is compared only with the instrument the note's own
    evidence names. Its one identifier binds when its link's holder or its
    text (the instrument's title) names the same instrument."""

    @classmethod
    def setUpClass(cls):
        cls.corpus = corpus_of(*BINDING_CORPUS)
        cls.act = parse_instrument(BINDING, "act_public_2010_1_en_x.xml", "pco")
        cls.regulation = parse_instrument(REGULATION, "secondary-legislation_pco-drafted_2017_3_en_x.xml", "pco")
        cls.rows, cls.summary = chain_checks([cls.act, cls.regulation], cls.corpus)

    def by_note(self) -> dict:
        return {row["note_id"]: row for row in self.rows if row.get("note_id")}

    def test_an_identifier_the_notes_link_and_title_contradict_is_reported_not_bound(self):
        # B11: "(2024 No 34)" names the Firearms Act (assented 2 September
        # 2024), but the link is in the Charities Amendment Act 2023 and the
        # amending-leg names it. Before the fix the note was "before assent".
        row = self.by_note()["B11"]
        self.assertEqual(row["check"], "identifier-mismatch")
        self.assertEqual((row["note_identifier"], row["identifier_work_id"], row["identifier_title"],
                          row["link_holder_work_id"], row["amending_leg"]),
                         ("Act 2024 No 34", "act_public_2024_34",
                          "Firearms Prohibition Orders Legislation Amendment Act 2024", "act_public_2023_34",
                          "Charities Amendment Act 2023"))
        self.assertNotIn("amending_assent_date", row)

    def test_an_act_form_number_in_a_regulation_that_names_no_act_is_the_regulation(self):
        # R61: "(2017 No 29)" in a regulation whose text names no Act of
        # that number and whose link nothing holds is SR 2017/29, which the
        # corpus lacks: not compared (it was compared with the Outer Space
        # Act's assent before the fix). R81: "(2017 No 5)" names SR 2017/5 by
        # its title: compared with its signature, a format variant.
        rows = self.by_note()
        self.assertNotIn("R61", rows)
        self.assertEqual((rows["R81"]["check"], rows["R81"]["amending_work_id"], rows["R81"]["amending_found_by"],
                          rows["R81"]["amending_confirmed_by"], rows["R81"]["amending_signature_date"]),
                         ("signature", "secondary-legislation_pco-drafted_2017_5", "format variant", "title",
                          "2017-03-01"))
        assent = self.summary["checks"]["assent"]
        self.assertEqual(assent["not_checked"],
                         {"identifier-mismatch: the note's identifier names a corpus instrument that neither its link "
                          "nor its text names": 1,
                          "format variant: the secondary legislation of the note's Act-form number is outside the "
                          "corpus": 1})

    def test_the_identifier_binds_when_the_link_or_the_title_agrees(self):
        # B21: identifier and title agree, the link is nowhere. B31: the
        # link agrees, the title is written differently. B41: the title
        # differs only by its apostrophes. R71: a regulation's note naming
        # the Act by its title. Each is compared with that instrument.
        rows = self.by_note()
        self.assertEqual({note: (rows[note]["check"], rows[note]["amending_work_id"],
                                 rows[note]["amending_confirmed_by"]) for note in ("B21", "B31", "B41", "R71")},
                         {"B21": ("assent", "act_public_2024_34", "title"),
                          "B31": ("assent", "act_public_2023_34", "link"),
                          "B41": ("assent", "act_public_2005_74", "title"),
                          "R71": ("assent", "act_public_2017_29", "title")})
        assent = self.summary["checks"]["assent"]
        self.assertEqual((assent["checked"], assent["found_by"], assent["confirmed_by"]),
                         (5, {"identifier": 4, "format variant": 1, "link holder": 0}, {"link": 1, "title": 4}))
        self.assertEqual(self.summary["findings_by_check"],
                         {"assent": 4, "identifier-mismatch": 1, "signature": 1})


# Queue 10 item 4: a stray letter after the year of the title. Shaped like
# four notes of act_public_1922_50: T1 is DLM196187 ("Decimal Currency Act
# 1964x (1964 No 27)") and T3 is DLM195799 ("... Empowering Act 1924x (1924
# No 55)"), each the Act its identifier names. T2 is DLM196705, whose
# identifier, 1924 No 55, names another Act than its title. T4 has two letters
# after the year.
TYPO_RESERVES = "Reserves and other Lands Disposal and Public Bodies Empowering Act"
TYPOS = f"""<?xml version="1.0"?>
<act id="DLM700" stage="in-force" act.no="50" year="1922" date.assent="1922-11-08" date.as.at="2026-06-30">
<cover><title>{TYPO_RESERVES} 1922</title></cover><body>
{prov("101", [bound_note("T1", "Subsection (2)", "10 July 1967", "DLM9990", "Decimal Currency Act 1964x", "1964 No 27")])}
{prov("110", [bound_note("T2", "Subsection (1)", "10 July 1967", "DLM9991", "Decimal Currency Act 1964x", "1924 No 55")])}
{prov("47", [bound_note("T3", "Subsection (1A)", "6 November 1924", "DLM9992", f"{TYPO_RESERVES} 1924x",
                        "1924 No 55")])}
{prov("48", [bound_note("T4", "Section 48", "10 July 1967", "DLM9993", "Decimal Currency Act 1964xy", "1964 No 27")])}
</body></act>
"""

TYPO_CORPUS = (
    ("act_public_1922_50_en_x.xml", TYPOS),
    ("act_public_1964_27_en_x.xml", small_act("DLM701", "27", "1964", "Decimal Currency Act 1964", "1964-10-30")),
    ("act_public_1924_55_en_x.xml", small_act("DLM702", "55", "1924", f"{TYPO_RESERVES} 1924", "1924-11-06")),
)


class YearLetterTests(unittest.TestCase):
    """Queue 10 item 4: one letter straight after a year is dropped when a
    note's text is compared with a title, so a stray "x" does not turn the
    note's own Act into an identifier mismatch."""

    def test_a_letter_after_the_year_is_dropped_for_titles_only(self):
        self.assertEqual(title_key("Decimal Currency Act 1964x"), title_key("Decimal Currency Act 1964"))
        self.assertNotEqual(title_key("Decimal Currency Act 1964xy"), title_key("Decimal Currency Act 1964"))
        self.assertNotEqual(title_key("Decimal Currency Act 19645"), title_key("Decimal Currency Act 1964"))
        self.assertEqual(title_key("section 12A of the Land Act 1948"), " section 12a of the land act 1948 ")
        # Provision designations keep the letter.
        self.assertNotEqual(name_key("Section 2001A"), name_key("Section 2001B"))

    def test_the_typos_bind_and_a_real_disagreement_stays_a_mismatch(self):
        corpus = corpus_of(*TYPO_CORPUS)
        act = parse_instrument(TYPOS, "act_public_1922_50_en_x.xml", "pco")
        rows, summary = chain_checks([act], corpus)
        mismatches = {row["note_id"]: row["note_identifier"] for row in rows if row["check"] == "identifier-mismatch"}
        self.assertEqual(mismatches, {"T2": "Act 1924 No 55", "T4": "Act 1964 No 27"})
        assent = summary["checks"]["assent"]
        self.assertEqual((assent["checked"], assent["found_by"]["identifier"], assent["confirmed_by"]),
                         (2, 2, {"link": 0, "title": 2}))
        # T1 (1967, after the 1964 Act's assent) and T3 (the day of the 1924
        # Act's assent) are compared and are not before it.
        self.assertEqual([row for row in rows if row["check"] in {"assent", "signature"}], [])


# Queue 09 item 1, bug 2: every amendment date of a note is read, event by
# event. C1 is the Cook Islands Amendment Act 1957 note DLM316987 (inserted in
# 1960 and repealed in 1967, each by its own Act). U1 is shaped like the University of
# Otago Amendment Act 1961 note DLM334259: the inserting Act has no number,
# so the note's one identifier is the repealing Act's. G1 is the Geneva
# Conventions Act 1958 note DLM318067, whose first amendment-date holds
# "Section 9".
EVENTS = f"""<?xml version="1.0"?>
<act id="DLM310" stage="in-force" act.no="103" year="1957" date.assent="1957-10-25" date.as.at="2007-09-20">
<cover><title>Cook Islands Amendment Act 1957</title></cover><body>
{prov("85B", ['<history-note id="C1">Section <amended-provision>85B</amended-provision> was '
              '<amending-operation>inserted</amending-operation>, as from <amendment-date>17 October 1960'
              '</amendment-date>, by section 29 <amending-leg>Cook Islands Amendment Act 1960</amending-leg> '
              '(1960 No 32) and <amending-operation>repealed</amending-operation>, as from <amendment-date>1 '
              'January 1967</amendment-date>, by section 2(2) <amending-leg>Cook Islands Amendment Act 1966'
              '</amending-leg> (1966 No 39).</history-note>'], deleted="repealed")}
{prov("17A", ['<history-note id="U1">Section <amended-provision>17A</amended-provision> was '
              '<amending-operation>inserted</amending-operation>, as from <amendment-date>12 October 1977'
              '</amendment-date>, by section 7 <amending-leg>University of Otago Amendment Act 1977</amending-leg>, '
              'and <amending-operation>repealed</amending-operation>, as from <amendment-date>1 January 1991'
              '</amendment-date>, by section <amending-provision href="DLM2121">50(4)</amending-provision> '
              '<amending-leg>Education Amendment Act 1990</amending-leg> (1990 No 60).</history-note>'],
      deleted="repealed")}
{prov("9", ['<history-note id="G1"><amendment-date>Section 9</amendment-date>: <amending-operation>replaced'
            '</amending-operation>, on <amendment-date>10 July 1987</amendment-date>, by section 6 of the '
            '<amending-leg>Geneva Conventions Amendment Act 1987</amending-leg> (1987 No 144).</history-note>'])}
{prov("20", ['<history-note id="P1">Paragraphs <amended-provision>(a), (b), (c)</amended-provision> were '
             '<amending-operation>substituted</amending-operation>, and paragraph (d) was <amending-operation>repealed'
             '</amending-operation>, as from <amendment-date>30 November 1927</amendment-date>, by section 4(1) '
             '<amending-leg>Ashley River Improvement Amendment Act 1927</amending-leg> (1927 No 59).</history-note>'],
      subprov("a") + subprov("b") + subprov("c"))}
{prov("21", ['<history-note id="S1">Subsection <amended-provision>(1)</amended-provision> was <amending-operation>'
             'amended</amending-operation>, as from <amendment-date>1 January 1967</amendment-date>, by section 3 '
             '<amending-leg>Cook Islands Amendment Act 1966</amending-leg> (1966 No 39). Subsection (2) was '
             '<amending-operation>amended</amending-operation>, as from <amendment-date>1 January 1967'
             '</amendment-date>, by section 4 <amending-leg>Cook Islands Amendment Act 1966</amending-leg> (1966 No '
             '39).</history-note>'], subprov("1") + subprov("2"))}
{prov("84A", ['<history-note id="K1">Section <amended-provision>84A</amended-provision> was '
              '<amending-operation>inserted</amending-operation>, as from <amendment-date>4 August 1965'
              '</amendment-date>, by section 55 <amending-leg>Cook Islands Amendment Act 1964</amending-leg>. See '
              'regulation 2 Cook Islands Constitution Act Commencement Order 1965 (SR 1965/128). Section 84A was '
              '<amending-operation>repealed</amending-operation>, as from <amendment-date>1 January 1967'
              '</amendment-date>, by section 3(2)(a) <amending-leg>Cook Islands Amendment Act 1966</amending-leg> '
              '(1966 No 39).</history-note>'], deleted="repealed")}
{prov("30", ['<history-note id="D1"><amended-provision>Section 30</amended-provision>: <amending-operation>inserted'
             '</amending-operation>, on <amending-operation>5 December 1951</amending-operation>, by section 11 of '
             'the <amending-leg>Land Amendment Act 1951</amending-leg> (1951 No 60).</history-note>'])}
</body></act>
"""

EVENTS_CORPUS = (
    ("act_public_1957_103_en_x.xml", EVENTS),
    ("act_public_1960_32_en_x.xml", small_act("DLM311", "32", "1960", "Cook Islands Amendment Act 1960",
                                              "1960-10-14")),
    ("act_public_1966_39_en_x.xml", small_act("DLM312", "39", "1966", "Cook Islands Amendment Act 1966",
                                              "1966-10-28")),
    ("act_public_1990_60_en_x.xml", small_act("DLM212", "60", "1990", "Education Amendment Act 1990",
                                              "1990-07-25")),
    ("act_public_1987_144_en_x.xml", small_act("DLM313", "144", "1987", "Geneva Conventions Amendment Act 1987",
                                               "1987-07-09")),
)


class EveryEventTests(unittest.TestCase):
    """Bug 2: a note's every amendment-date is read, and each event (its
    operation, dates and amending instrument) is checked on its own."""

    @classmethod
    def setUpClass(cls):
        cls.corpus = corpus_of(*EVENTS_CORPUS)
        cls.act = parse_instrument(EVENTS, "act_public_1957_103_en_x.xml", "pco")
        cls.rows, cls.summary = chain_checks([cls.act], cls.corpus)
        cls.notes = {note["id"]: note for record in cls.act["provisions"] for note in record["history"]}

    def test_a_note_with_two_events_is_read_event_by_event(self):
        # C1: before the fix only "inserted, as from 17 October 1960" was
        # read. Section 85B's repeal went unrecorded (a deleted-unrecorded
        # row), and the note's two identifiers kept it from any comparison.
        # K1 (Cook Islands Amendment Act 1957 s 84A, DLM316965) names its section again
        # for the repeal: "... (SR 1965/128). Section 84A was repealed".
        self.assertEqual([row for row in self.rows if row["check"] == "deleted-unrecorded"], [])
        deletions = self.summary["checks"]["deletions"]
        self.assertEqual((deletions["deleted_provisions"], deletions["recorded_on_it_or_above"]), (3, 3))
        days = [[day.isoformat() for day in event_days] for _, event_days in note_dates(self.notes["C1"])]
        self.assertEqual(days, [["1960-10-17"], ["1967-01-01"]])
        self.assertEqual([event["amending_operation"] for event in self.notes["C1"]["events"]],
                         ["inserted", "repealed"])
        self.assertEqual(note_date(self.notes["C1"]), datetime.date(1960, 10, 17))

    def test_cook_islands_note_dlm316987_inserted_in_1960_and_repealed_in_1967(self):
        # Queue 10 item 1 names this note. C1 is DLM316987 (section 85B): two
        # events, both about section 85B ("... (1960 No 32) and repealed"),
        # each dated and each bound to its own Act, borne out by that Act's
        # title. Neither date is before its Act's assent, and the repeal
        # records section 85B's deletion, so the note gives no row at all.
        note = self.notes["C1"]
        events = note_events(note)
        self.assertEqual([(event["amending_operation"], [day.isoformat() for day in event_dates(event)])
                          for event in events],
                         [("inserted", ["1960-10-17"]), ("repealed", ["1967-01-01"])])
        self.assertEqual(subject_events(note), events)
        dates = _Dates(self.corpus)
        bound = [dates.amending(event, "act_public_1957_103") for event in events]
        self.assertEqual([(found["entry"]["work_id"], found["how"], found["confirmed_by"]) for found in bound],
                         [("act_public_1960_32", "identifier", "title"),
                          ("act_public_1966_39", "identifier", "title")])
        self.assertTrue(deleting(note))
        self.assertEqual([row for row in self.rows if row.get("note_id") == "C1"], [])

    def test_each_event_is_compared_with_its_own_amending_act(self):
        # C1's events: 1960 No 32 (assent 14 October 1960) and 1966 No 39
        # (assent 28 October 1966), each borne out by its title. U1: the
        # insertion names no number and has no link, so only the repeal is
        # compared, with the Education Amendment Act 1990. Before the fix U1's
        # first date (1977) was compared with that Act's assent (1990): an
        # "assent" row.
        # S1's two events are both by 1966 No 39: compared once. P1's and
        # D1's Acts, and the order K1's first event cites, are outside this
        # corpus; K1's repeal is compared with 1966 No 39.
        assent = self.summary["checks"]["assent"]
        self.assertEqual([row for row in self.rows if row["check"] in {"assent", "signature"}], [])
        self.assertEqual((assent["checked"], assent["found_by"]["identifier"], assent["confirmed_by"]),
                         (6, 6, {"link": 1, "title": 5}))
        self.assertEqual(assent["not_checked"],
                         {"no identifier and no link": 1, "identifier outside the corpus": 3,
                          "an earlier event of the note has the same amending instrument (compared once)": 1})
        self.assertEqual(self.summary["checks"]["commencement"],
                         {"dated": 7, "undated": 0, "dated_events": 11, "notes_with_several_dates": 4})

    def test_a_first_date_element_without_a_date_does_not_hide_the_next(self):
        # G1: "Section 9" is marked as an amendment-date; 10 July 1987 is the
        # note's date. Before the fix the note was undated (a commencement row).
        self.assertEqual(note_date(self.notes["G1"]), datetime.date(1987, 7, 10))
        self.assertEqual([row for row in self.rows if row["check"] == "commencement"], [])

    def test_a_later_event_with_a_subject_of_its_own_is_not_about_the_note(self):
        # P1: "Paragraphs (a), (b), (c) were substituted, and paragraph (d)
        # was repealed": the repeal is (d)'s, not that of the paragraphs the
        # note names, which stay in force. Read as the note's own, it would
        # give a deletion-live row.
        self.assertEqual([row for row in self.rows if row["check"] in {"deletion-live", "deletion-missing"}], [])
        self.assertEqual(self.summary["checks"]["deletion_notes"]["notes"], 3)

    def test_a_date_marked_as_an_operation_is_the_events_date(self):
        # D1: "inserted, on <amending-operation>5 December 1951
        # </amending-operation>" is one event, dated from its text.
        self.assertNotIn("events", self.notes["D1"])
        self.assertEqual(note_date(self.notes["D1"]), datetime.date(1951, 12, 5))


# Queue 10 item 1: the hand check of bug 2's rows. An assent row of a note
# with several events compares one event's date, not the note's first date.
# I1 is shaped like the Industrial and Provident Societies Act 1908 note
# DLM144651: three events, by the Public Revenues Amendment Act 1963, the
# Public Finance Act 1977 (both outside this corpus) and the Public Finance
# Act 1989, whose event is dated 1 July 1989, before that Act's assent on 26
# July 1989. M1 has two events by one Act; the later event has the earlier
# date, and the Act is compared once, at that date.
COMPARED = f"""<?xml version="1.0"?>
<act id="DLM144405" stage="in-force" act.no="81" year="1908" date.assent="1908-10-10" date.as.at="2025-03-30">
<cover><title>Industrial and Provident Societies Act 1908</title></cover><body>
{prov("20", ['<history-note id="I1">The words Consolidated Revenue Account were <amending-operation>substituted'
             '</amending-operation> for the words Consolidated Fund, as from <amendment-date>1 April 1964'
             '</amendment-date>, pursuant to section 4(4) <amending-leg>Public Revenues Amendment Act 1963'
             '</amending-leg> (1963 No 46). These words were in turn <amending-operation>substituted'
             '</amending-operation> by the words Consolidated Account, as from <amendment-date>1 April 1978'
             '</amendment-date>, pursuant to section 114(6) <amending-leg>Public Finance Act 1977</amending-leg> '
             '(1977 No 65). The words Public Account and Consolidated Account were in turn <amending-operation>'
             'substituted</amending-operation> by the words Crown Bank Account, as from <amendment-date>1 July 1989'
             '</amendment-date>, pursuant to section <amending-provision href="DLM1631">83(7)</amending-provision> '
             '<amending-leg>Public Finance Act 1989</amending-leg> (1989 No 44).</history-note>'])}
{prov("21", ['<history-note id="M1">Subsection <amended-provision>(1)</amended-provision> was <amending-operation>'
             'amended</amending-operation>, as from <amendment-date>1 May 1980</amendment-date>, by section 3 '
             '<amending-leg>Societies Amendment Act 1980</amending-leg> (1980 No 5). Subsection (2) was '
             '<amending-operation>amended</amending-operation>, as from <amendment-date>1 March 1980'
             '</amendment-date>, by section 4 <amending-leg>Societies Amendment Act 1980</amending-leg> (1980 No 5).'
             '</history-note>'], subprov("1") + subprov("2"))}
</body></act>
"""


class ComparedDateTests(unittest.TestCase):
    """An assent or signature row gives the date it compared
    (``compared_date``), and its reason says whose date that is."""

    @classmethod
    def setUpClass(cls):
        cls.corpus = corpus_of(
            ("act_public_1908_81_en_x.xml", COMPARED),
            ("act_public_1989_44_en_x.xml", small_act("DLM1631", "44", "1989", "Public Finance Act 1989",
                                                      "1989-07-26")),
            ("act_public_1980_5_en_x.xml", small_act("DLM1980", "5", "1980", "Societies Amendment Act 1980",
                                                     "1980-06-01")))
        act = parse_instrument(COMPARED, "act_public_1908_81_en_x.xml", "pco")
        cls.rows, cls.summary = chain_checks([act], cls.corpus)
        cls.by_note = {row["note_id"]: row for row in cls.rows if row["check"] == "assent"}

    def test_a_later_event_gives_the_date_compared(self):
        # Before this change the row gave only the note's first date (1 April
        # 1964), under a reason about "the note's commencement date"; the date
        # compared (1 July 1989) was left to be found in its events.
        row = self.by_note["I1"]
        self.assertEqual((row["event"], row["note_date"], row["compared_date"], row["amending_assent_date"],
                          row["amending_work_id"]),
                         (3, "1964-04-01", "1989-07-01", "1989-07-26", "act_public_1989_44"))
        self.assertEqual(row["reason"], "the earliest date of the note's events by the amending Act is before "
                                        "that Act's assent")

    def test_events_by_one_act_are_compared_at_their_earliest_date(self):
        # M1's events are both by 1980 No 5: compared once, at 1 March 1980
        # (event 2's date), which the row could not show before.
        row = self.by_note["M1"]
        self.assertEqual((row["event"], row["note_date"], row["compared_date"]), (1, "1980-05-01", "1980-03-01"))
        self.assertEqual(sorted(self.by_note), ["I1", "M1"])
        self.assertEqual(self.summary["check_text"]["signature"],
                         "the earliest date of the note's events by the amending instrument is before it was "
                         "signed")


def old_note(ident: str, text: str) -> str:
    return f'<history-note id="{ident}">{text}</history-note>'


# Queue 09 item 1, bug 3: words omitted from a provision are a partial
# deletion. W1 is the Rural Intermediate Credit Amendment Act 1931 note
# DLM209573 (its two operations, "omitted" and "substituted", are two
# events); W2 is shaped like the Government Superannuation Fund Amendment Act
# 1972 note DLM406591, W3 like the Declaratory Judgments Act 1908 note
# DLM176500. X4 repeals a subsection that the text has in force; X5 repeals
# subsection (3) and words of subsection (2) together.
WORDS = f"""<?xml version="1.0"?>
<act id="DLM400" stage="in-force" act.no="24" year="1931" date.assent="1931-10-01" date.as.at="2007-09-03">
<cover><title>Words Amendment Act 1931</title></cover><body>
{prov("3", [old_note("W1", "In subsection <amended-provision>(1)</amended-provision> the words <quote.in>the "
                           "Corporation or</quote.in> (as amended by section 11 of the Rural Intermediate Credit "
                           "Amendment Act 1946) were <amending-operation>omitted</amending-operation> by section "
                           '<amending-provision href="DLM692448">45(2)</amending-provision> of the <amending-leg>State '
                           "Advances Corporation Act 1965</amending-leg>; and the word <quote.in>association</quote.in>"
                           " was <amending-operation>substituted</amending-operation> for the words <quote.in>"
                           "Corporation or association, as the case may be</quote.in> by section "
                           '<amending-provision href="DLM692449">45(2)</amending-provision> of the <amending-leg>State '
                           "Advances Corporation Act 1965</amending-leg>.")],
      subprov("1") + subprov("2"))}
{prov("6", [old_note("W2", "In subsection <amended-provision>(4)</amended-provision> the expression <quote.in>or "
                           "section 46</quote.in> was <amending-operation>omitted</amending-operation> by section "
                           "22(2) of the Government Superannuation Fund Amendment Act 1985.")],
      subprov("4"))}
{prov("7", [old_note("W3", "The words <quote.in>returnable in the said Court</quote.in> were <amending-operation>"
                           "omitted</amending-operation> by section 2 Declaratory Judgments Amendment Act 1966 (1966 "
                           "No 57).")])}
{prov("4", [old_note("X4", "Subsection (1) was <amending-operation>repealed</amending-operation>, as from "
                           "<amendment-date>1 April 1966</amendment-date>, by section 2 X Act 1966 (1966 No 2).")],
      subprov("1"))}
{prov("5", [old_note("X5", "Subsection (3), and the words <quote.in>subject to subsection (3)</quote.in> in "
                           "subsection (2), were <amending-operation>repealed</amending-operation>, as from "
                           "<amendment-date>1 April 1966</amendment-date>, by section 3 X Act 1966 (1966 No 2).")],
      subprov("2") + subprov("3", deleted="repealed"))}
</body></act>
"""


class PartialDeletionTests(unittest.TestCase):
    """Bug 3: a note that omits words from a provision records a partial
    deletion. The provision stays in the text, so the note is not a
    deletion note, and the text having the provision in force is no
    finding."""

    @classmethod
    def setUpClass(cls):
        cls.act = parse_instrument(WORDS, "act_public_1931_24_en_x.xml", "pco")
        cls.rows, cls.summary = chain_checks([cls.act])
        cls.notes = {note["id"]: note for record in cls.act["provisions"] for note in record["history"]}

    def test_words_omitted_from_a_subsection_are_a_partial_deletion(self):
        # W1: before the fix the note named subsection (1) of section 3, in
        # force, as deleted: a deletion-live row (body:3/1). W2 and W3 were
        # deletion notes whose name is not a label path.
        self.assertEqual([event["amending_operation"] for event in self.notes["W1"]["events"]],
                         ["omitted", "substituted"])
        self.assertEqual({note: (removing_words(self.notes[note]), deleting(self.notes[note]))
                          for note in ("W1", "W2", "W3", "X4", "X5")},
                         {"W1": (True, False), "W2": (True, False), "W3": (True, False), "X4": (False, True),
                          "X5": (False, True)})
        self.assertEqual([(row["note_id"], row["check"]) for row in self.rows
                          if row.get("note_id") in {"W1", "W2", "W3"}],
                         [("W1", "commencement"), ("W2", "commencement"), ("W3", "commencement")])
        group = self.summary["checks"]["deletion_notes"]
        self.assertEqual((group["notes"], group["partial_deletions_words_removed"], group["not_checked"]),
                         (2, 3, {}))

    def test_a_subsection_repealed_with_words_is_still_a_deletion(self):
        # X4 deletes subsection (1) of section 4, in force: a deletion-live
        # row, as before. X5's subject names subsection (3) before the words:
        # its repeal is read, so the repealed subsection is recorded.
        live, = [row for row in self.rows if row["check"] == "deletion-live"]
        self.assertEqual((live["note_id"], live["named_path"]), ("X4", "body:4/1"))
        self.assertEqual([row for row in self.rows if row["check"] == "deleted-unrecorded"], [])
        deletions = self.summary["checks"]["deletions"]
        self.assertEqual((deletions["deleted_provisions"], deletions["recorded_on_it_or_above"]), (1, 1))
        group = self.summary["checks"]["deletion_notes"]
        self.assertEqual((group["deleted_in_text"], group["live"]), (1, 1))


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
                         {"deleted_provisions": 13, "marked_on_its_body": 0, "recorded": 9,
                          "recorded_on_it_or_above": 8, "recorded_elsewhere": 1,
                          "recorded_by_an_editorial_change": 0,
                          "not_checked_inside_a_deleted_part_or_schedule": 1,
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


# Queue 09 item 1, bug 4: a repeal marked on a provision's body. M1 is the
# Income Tax Act 2007 s MB 14 note DLM7225562: the section has no
# deletion-status, and its one unlabelled subsection is repealed. Section 18's
# one unlabelled subsection is in force; section 19's one subsection is
# labelled; section 20 is marked on its body and no note records it.
UNLABELLED = '<subprov deletion-status="repealed"><label denominator="yes"/><para><text/></para></subprov>'
BODY = f"""<?xml version="1.0"?>
<act id="DLM450" stage="in-force" act.no="97" year="2007" date.assent="2007-11-01" date.as.at="2026-09-04">
<cover><title>Body Act 2007</title></cover><body>
{prov("17", [note("M0", "Section 17", "inserted", "30 March 2017"), note("M1", "Section 17", "repealed",
                                                                          "30 March 2017")], UNLABELLED)}
{prov("18", [note("M2", "Section 18", "repealed", "30 March 2017")],
      "<subprov><label/><para><text>Text.</text></para></subprov>")}
{prov("19", [note("M3", "Section 19", "repealed", "30 March 2017")], subprov("1", deleted="repealed"))}
{prov("20", [], UNLABELLED)}
</body></act>
"""


class BodyDeletionTests(unittest.TestCase):
    """Bug 4: a provision whose only, unlabelled subsection is marked deleted
    is deleted in the text, though it carries no status itself."""

    @classmethod
    def setUpClass(cls):
        cls.act = parse_instrument(BODY, "act_public_2007_97_en_x.xml", "pco")
        cls.rows, cls.summary = chain_checks([cls.act])

    def test_a_repeal_marked_on_the_only_unlabelled_subsection_deletes_the_provision(self):
        # M1: before the fix section 17 was read as in force: a
        # deletion-live row. Now its repeal is in the text.
        records = {"/".join(record["path"]): record for record in self.act["provisions"]}
        self.assertEqual({path: (record["status"], record["deletion_status"], record.get("body_deletion_status"))
                          for path, record in records.items()},
                         {"17": ("live", None, "repealed"), "18": ("live", None, None), "19": ("live", None, None),
                          "19/1": ("repealed", "repealed", None), "20": ("live", None, "repealed")})
        self.assertNotIn("M1", [row.get("note_id") for row in self.rows])
        group = self.summary["checks"]["deletion_notes"]
        self.assertEqual((group["notes"], group["deleted_in_text"], group["live"]), (3, 1, 2))

    def test_a_provision_deleted_on_its_body_needs_a_note_recording_it(self):
        # Sections 17 and 20 are deleted provisions, marked on their bodies;
        # section 17's note records the repeal, section 20 has none. Section
        # 19's labelled subsection is its own record, recorded by M3.
        unrecorded, = [row for row in self.rows if row["check"] == "deleted-unrecorded"]
        self.assertEqual((unrecorded["holder_path"], unrecorded["deletion_status"]), ("body:20", "repealed"))
        deletions = self.summary["checks"]["deletions"]
        self.assertEqual((deletions["deleted_provisions"], deletions["marked_on_its_body"], deletions["recorded"],
                          deletions["unrecorded"]), (3, 2, 2, 1))

    def test_an_unlabelled_subsection_in_force_or_a_labelled_one_does_not(self):
        # M2: section 18's one unlabelled subsection is in force; M3: section
        # 19's one subsection is labelled (19(1), repealed), and section 19
        # stays in force. Both notes name an in-force section, as before the
        # fix (a control).
        live = sorted((row["note_id"], row["named_path"]) for row in self.rows
                      if row["check"] == "deletion-live" and row["note_id"] in {"M2", "M3"})
        self.assertEqual(live, [("M2", "body:18"), ("M3", "body:19")])


# Queue 09 item 3 (AUDIT-7 section 5, item 5): a Part's and a schedule's notes
# make no provision record, so the chain checks do not read them. P1 is on
# section 1 and is read; P2 is the Part's, P3 the schedule's.
OUTSIDE = f"""<?xml version="1.0"?>
<act id="DLM470" stage="in-force" act.no="5" year="2010" date.assent="2010-03-01" date.as.at="2020-06-30">
<cover><title>Outside Act 2010</title></cover><body>
<part id="DLM471"><label>1</label><heading>Part one</heading>
{prov("1", [note("P1", "Section 1", "amended", "1 July 2015")])}
<notes><history>{note("P2", "Part 1 heading", "replaced", "1 July 2015")}</history></notes></part>
</body>
<schedule.group><schedule id="DLM472"><label>1</label><heading>A list</heading><schedule.misc>
<para><text>An item.</text></para></schedule.misc>
<notes><history>{note("P3", "Schedule 1", "amended", "1 July 2016")}</history></notes></schedule></schedule.group>
</act>
"""


class NotesOutsideProvisionsTests(unittest.TestCase):
    def test_notes_outside_every_provision_are_counted_and_not_read(self):
        act = parse_instrument(OUTSIDE, "act_public_2010_5_en_x.xml", "pco")
        rows, summary = chain_checks([act])
        self.assertEqual(summary["notes"], 1)
        outside = summary["notes_outside_provisions"]
        self.assertEqual({key: outside[key] for key in ("history_notes", "on_provisions", "outside_provisions",
                                                         "instruments_without_a_notes_list")},
                         {"history_notes": 3, "on_provisions": 1, "outside_provisions": 2,
                          "instruments_without_a_notes_list": 0})
        self.assertFalse({row.get("note_id") for row in rows} & {"P2", "P3"})
        # Normalized JSON written before the notes list existed is counted
        # apart, not read as having no notes outside provisions.
        older = {key: value for key, value in act.items() if key != "notes"}
        _, summary = chain_checks([older])
        self.assertEqual({key: summary["notes_outside_provisions"][key]
                          for key in ("history_notes", "instruments_without_a_notes_list")},
                         {"history_notes": 0, "instruments_without_a_notes_list": 1})


def editorial(ident: str, provision: str, paragraph: str) -> str:
    """An editorial-change note shaped like the Accident Compensation Act 2001
    s 329(1)(m) note (LMS1595078), made under section 86(1) and ``paragraph``
    of section 87 of the Legislation Act 2019."""

    return (f'<history-note id="{ident}"><amended-provision>{provision}</amended-provision>: '
            f"<amending-operation>editorial change</amending-operation> made by the PCO, on "
            f"<amendment-date>29 April 2026</amendment-date>, under "
            f'<amending-provision href="DLM7298378" id="{ident}A">sections 86(1)</amending-provision> and '
            f'<amending-provision href="DLM7298379" id="{ident}B">{paragraph}</amending-provision> of the '
            f"<amending-leg>Legislation Act 2019</amending-leg> (2019 No 58).</history-note>")


def editorial_act(paragraph: str) -> str:
    """Section 1(2) is marked repealed; the one note names it and records an
    editorial change under ``paragraph``."""

    return f"""<?xml version="1.0"?>
<act id="DLM480" stage="in-force" act.no="49" year="2001" date.assent="2001-09-19" date.as.at="2026-07-10">
<cover><title>Editorial Act 2001</title></cover><body>
{prov("1", [editorial("E1", "Section 1(2)", paragraph)], subprov("1") + subprov("2", deleted="repealed"))}
</body></act>
"""


class EditorialChangeTests(unittest.TestCase):
    """Backlog B7: a provision marked deleted whose note records an editorial
    change under section 87(o) of the Legislation Act 2019 ("changes may be
    made to show the effect of any amendment or repeal") is recorded."""

    def test_an_editorial_change_to_show_a_repeal_records_the_deletion(self):
        act = parse_instrument(editorial_act("87(o)"), "act_public_2001_49_en_x.xml", "pco")
        rows, summary = chain_checks([act])
        self.assertEqual([row for row in rows if row["check"] in {"deleted-unrecorded", "deletion-live",
                                                                   "deletion-missing"}], [])
        deletions = summary["checks"]["deletions"]
        self.assertEqual((deletions["deleted_provisions"], deletions["recorded"],
                          deletions["recorded_by_an_editorial_change"], deletions["unrecorded"]), (1, 1, 1, 0))
        # The note is not a deletion note: the converse check reads none.
        self.assertEqual(summary["checks"]["deletion_notes"]["notes"], 0)

    def test_an_editorial_change_under_another_paragraph_does_not(self):
        # Section 87(l) is another power; without it, or under another Act,
        # the repeal of section 1(2) has no note recording it.
        for paragraph, act_text in (("87(l)", editorial_act("87(l)")),
                                    ("87(o)", editorial_act("87(o)").replace("Legislation Act 2019",
                                                                             "Other Act 2019"))):
            with self.subTest(paragraph=paragraph, act=act_text.count("Legislation Act 2019")):
                act = parse_instrument(act_text, "act_public_2001_49_en_x.xml", "pco")
                rows, summary = chain_checks([act])
                unrecorded, = [row for row in rows if row["check"] == "deleted-unrecorded"]
                self.assertEqual(unrecorded["holder_path"], "body:1/2")
                deletions = summary["checks"]["deletions"]
                self.assertEqual((deletions["recorded"], deletions["recorded_by_an_editorial_change"],
                                  deletions["unrecorded"]), (0, 0, 1))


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
