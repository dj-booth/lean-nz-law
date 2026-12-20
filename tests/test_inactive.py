"""Classes of references to repealed, expired and revoked targets (backlog B4).

Each rule of nzlaw.inactive.RULES fires on a small piece of PCO-style XML,
and the first rule that fires decides. Structural checks only, not legal
advice.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.inactive import (CLASSES, RULE_CLASS, RULES, LabelIndex, classify, context_of,  # noqa: E402
                            is_list, names_title, repealed_titles, same_title_other_year)


def link_context(xml, site="body:1"):
    """The context of the one element with id "L" in ``xml``."""

    root = ET.fromstring(xml)
    parents = {child: parent for parent in root.iter() for child in parent}
    link = next(el for el in root.iter() if el.get("id") == "L")
    context = context_of(link, parents)
    context.site = site
    return context


def prov(heading, text, label="5", crosshead=None, container=None):
    body = f'<prov><label>{label}</label><heading>{heading}</heading><prov.body><subprov><para>' \
           f'<text>{text}</text></para></subprov></prov.body></prov>'
    if crosshead:
        body = f"<crosshead>{crosshead}</crosshead>" + body
    if container:
        body = f"<part><label>2</label><heading>{container}</heading>{body}</part>"
    return f"<act><body>{body}</body></act>"


LINK = '<intref href="DLM9" id="L">section 9</intref>'


class RuleTests(unittest.TestCase):
    def rule(self, xml, site_status="live", target_status="repealed", label_live=False, target_title=None,
             citing_title=None, site="body:1"):
        cls, rule, cue = classify(link_context(xml, site), site_status, target_status, label_live, target_title,
                                  citing_title)
        self.assertEqual(RULE_CLASS[rule], cls)
        return rule, cue

    def test_every_rule_has_a_class_and_the_classes_are_five(self):
        self.assertEqual(list(CLASSES), ["a", "b", "c", "d", "e"])
        self.assertEqual({cls for _, cls, _ in RULES}, set(CLASSES))
        self.assertEqual(RULES[0][0], "site-inactive")
        self.assertEqual(RULES[-1][0], "no-cue")

    def test_site_inactive_wins(self):
        xml = prov("Transitional provisions", f"Despite the repeal of {LINK}, it applies.")
        self.assertEqual(self.rule(xml, site_status="repealed"), ("site-inactive", "repealed"))
        self.assertEqual(self.rule(xml, site_status="not-in-force")[0], "site-inactive")

    def test_amendment_instructions(self):
        self.assertEqual(self.rule(prov("Section 9 repealed (Fees)", f"Repeal {LINK}."))[0], "amending-words")
        self.assertEqual(self.rule(prov("Section 9 amended (Fees)", f"After {LINK}, insert:"))[0],
                         "amending-words")
        self.assertEqual(self.rule(prov("Fees", f"This paragraph amended s {LINK} of the principal Act."))[0],
                         "amending-words")
        self.assertEqual(self.rule(prov("Fees", f"In {LINK}, replace “a” with “b”.",
                                        container="Amendments to Income Tax Act 2007"))[0], "amending-words")
        # "Assessment may be amended" is not an amending heading
        self.assertEqual(self.rule(prov("Assessment may be amended", f"The amount under {LINK} is paid."))[0],
                         "no-cue")

    def test_acknowledged_words(self):
        for text, cue in ((f"Despite the repeal of {LINK}, the policy remains.", "repeal"),
                          (f"{LINK}, as it read immediately before its commencement, applies.", "as it read"),
                          (f"{LINK} (as in force before 1 July 2008) applies.", "as in force"),
                          (f"under {LINK} while in force", "while in force"),
                          (f"under {LINK} or the corresponding provision of the 1994 Act", "corresponding provision"),
                          (f"Ka whakakorengia te {LINK}.", "whakakorengia")):
            with self.subTest(text=text):
                self.assertEqual(self.rule(prov("Fees", text)), ("acknowledged", cue))

    def test_acknowledgement_is_case_sensitive_and_leaves_out_the_link(self):
        # "Repeal" in a title is not the operative word
        title_link = '<extref href="DLM9" id="L">Water Services Acts Repeal Act 2024</extref>'
        self.assertEqual(self.rule(prov("Fees", f"to comply with the {title_link}."))[0], "no-cue")
        self.assertEqual(self.rule(prov("Fees", f"under {LINK} of the Companies Act Repeal Act 1993"))[0],
                         "no-cue")
        # "as if it were" is a deeming, not "as it was"
        self.assertEqual(self.rule(prov("Fees", f"the order is treated as if it were made under {LINK}."))[0],
                         "no-cue")

    def test_expiry_and_revocation_words_follow_the_target_status(self):
        xml = prov("Fees", f"until the expiry of {LINK}")
        self.assertEqual(self.rule(xml, target_status="expired")[0], "acknowledged")
        self.assertEqual(self.rule(xml, target_status="repealed")[0], "no-cue")

    def test_repeal_heading(self):
        self.assertEqual(self.rule(prov("Repeals and revocations", f"{LINK}:"))[0], "repeal-heading")
        self.assertEqual(self.rule(prov("Expiration of provisions relating to Authority", f"{LINK}; and"))[0],
                         "repeal-heading")

    def test_commencement(self):
        self.assertEqual(self.rule(prov("Commencement", f"Sections 5, 6, and {LINK} come into force on 1 May."))[0],
                         "commencement")
        self.assertEqual(self.rule(prov("Fees", f"Sections 5 and {LINK} come into force on 1 May."))[0],
                         "commencement")
        # "Commencement of liquidation" is not a commencement provision, and
        # a mortgage that "comes into operation" is not the link's list
        self.assertEqual(self.rule(prov("Commencement of liquidation", f"A notice under {LINK} is given."))[0],
                         "no-cue")
        self.assertEqual(self.rule(prov("Fees", f"Section 95 applies to a mortgage under {LINK} that comes into "
                                                f"operation before 2008."))[0], "no-cue")
        self.assertTrue(is_list("Sections 5, 6, and 7, subparts 1 to 3 of Part 6, and"))
        self.assertFalse(is_list("An order made under"))

    def test_enacting_words(self):
        xml = f"<regulation><body><pursuant><text>Pursuant to {LINK} of the Act, the Governor-General makes the " \
              f"following regulations.</text></pursuant></body></regulation>"
        self.assertEqual(self.rule(xml, site="body#pursuant")[0], "enacting-words")
        self.assertEqual(self.rule(prov("Title", f"These regulations are made under {LINK} of the Act."))[0],
                         "enacting-words")

    def test_transitional_heading(self):
        for xml in (prov("Transitional provision relating to levies", f"A levy under {LINK} is payable."),
                    prov("Levies", f"A levy under {LINK} is payable.", crosshead="Savings"),
                    prov("Levies", f"A levy under {LINK} is payable.", container="Terminating provisions")):
            with self.subTest(xml=xml[:80]):
                self.assertEqual(self.rule(xml)[0], "transitional-heading")
        # an ITA status, not a transitional provision
        self.assertEqual(self.rule(prov("Transitional residents", f"under {LINK}"))[0], "no-cue")

    def test_a_crosshead_does_not_govern_a_following_part(self):
        xml = "<act><body><crosshead>Transitional matters</crosshead><prov><label>1</label><heading>Short</heading>" \
              "</prov><part><label>2</label><heading>Fees</heading><prov><label>5</label><heading>Levy</heading>" \
              f"<prov.body><subprov><para><text>under {LINK}</text></para></subprov></prov.body></prov></part>" \
              "</body></act>"
        self.assertEqual(self.rule(xml)[0], "no-cue")

    def test_savings_words(self):
        self.assertEqual(self.rule(prov("Levies", f"{LINK} continues to apply to the levy."))[0], "savings-words")
        self.assertEqual(self.rule(prov("Board", f"The Board established by {LINK} is continued."))[0],
                         "savings-words")

    def test_same_title_another_year(self):
        title_link = '<extref href="DLM9" id="L">Incorporated Societies Act 1908</extref>'
        xml = prov("Interpretation", f"a society registered under the {title_link} or the Incorporated Societies Act "
                                     f"2022")
        self.assertEqual(self.rule(xml, target_title="Incorporated Societies Act 1908")[0], "alternative-act")
        # another Act in a list is not another version of the target
        xml = prov("Interpretation", f"the Financial Markets Authority Act 2011, the {title_link}, or the Banking Act "
                                     f"1989")
        self.assertEqual(self.rule(xml, target_title="Incorporated Societies Act 1908")[0], "no-cue")
        xml = prov("Offences", f"an offence against {LINK} of the Arms Act 1983")
        self.assertEqual(self.rule(xml, target_title="Arms Act 1983", citing_title="Arms Act 2026")[0],
                         "successor-act")
        self.assertTrue(same_title_other_year("the Insolvency Act 2006", "Insolvency Act 1967"))
        self.assertFalse(same_title_other_year("Insolvency Act 1967", "Insolvency Act 1967"))
        self.assertTrue(same_title_other_year("Road User Charges Act (No 2) 2012", "Road User Charges Act 1977"))
        self.assertTrue(same_title_other_year("section 9 of the Fisheries Act 1996", "Fisheries Act 1983"))
        # not a version of the target: a longer title, or a yearly series
        self.assertFalse(same_title_other_year("Maritime Crimes Act 1999", "Crimes Act 1961"))
        self.assertFalse(same_title_other_year("Finance Act (No 2) 1952", "Finance Act 1950"))
        self.assertFalse(same_title_other_year("Maori Purposes Act 1974", "Maori Purposes Act 1969"))
        self.assertFalse(same_title_other_year("Misuse of Drugs Amendment Act 1998", "Misuse of Drugs Amendment Act "
                                                                                      "1978"))

    def test_the_old_law_named_in_the_same_list(self):
        xml = "<act><body><prov><label>5</label><heading>Application</heading><prov.body><subprov><para>" \
              "<text>if the land is—</text><label-para><label>e</label><para><text>held under an agreement for " \
              f"sale under {LINK} of the Local Government Act 1974; or</text></para></label-para><label-para>" \
              "<label>f</label><para><text>held under an agreement for sale under the Local Government Act 2002." \
              "</text></para></label-para></para></subprov></prov.body></prov></body></act>"
        self.assertEqual(self.rule(xml, target_title="Local Government Act 1974"),
                         ("alternative-act", "Local Government Act 2002"))
        self.assertEqual(self.rule(xml, target_title="Housing Act 1955")[0], "no-cue")

    def test_successor_is_later(self):
        xml = prov("Offences", f"an offence against {LINK}")
        self.assertEqual(self.rule(xml, target_title="Arms Act 2026", citing_title="Arms Act 1983")[0], "no-cue")

    def test_recital(self):
        xml = prov("State forests", f"And whereas {LINK} of the Forests Act 1949 prohibits the revocation: Be it "
                                    f"therefore enacted as follows:")
        self.assertEqual(self.rule(xml), ("recital", "whereas"))

    def test_transition_words(self):
        for text, cue in ((f"Groups in existence under {LINK} immediately before the commencement of this Act "
                           "continue.", "immediately before the commencement"),
                          (f"a society continued by {LINK} and existing at the commencement of this section",
                           "commencement of this"),
                          (f"the salary that, immediately before 8 August 1990, was payable under {LINK}",
                           "immediately before 8 August 1990")):
            with self.subTest(text=text):
                self.assertEqual(self.rule(prov("Salaries", text)), ("transition-words", cue))
        # "immediately before the hearing" is not a transition
        self.assertEqual(self.rule(prov("Hearings", f"immediately before the hearing under {LINK}"))[0], "no-cue")

    def test_commencement_headings_and_notes(self):
        self.assertEqual(self.rule(prov("Commencement of Legislation Act 2019", f"The Act (other than {LINK}) comes "
                                                                                f"into force on 28 October 2021."))[0],
                         "commencement")
        self.assertEqual(self.rule(prov("Short Title, commencement, etc", f"Part 9—Crimes ({LINK} to 216)"))[0],
                         "commencement")
        self.assertEqual(self.rule(prov("Fees", "Amendment(s) incorporated in the "
                                                '<extref href="DLM9" id="L">Act(s)</extref>.'))[0], "amending-words")
        self.assertEqual(self.rule(prov("Fees", f"In {LINK}, omit “a”.", container="Minor amendments to Acts"))[0],
                         "amending-words")

    def test_background_and_table_headings(self):
        self.assertEqual(self.rule(prov("Background", f"the restriction on its sale under {LINK}."))[0],
                         "transitional-heading")
        self.assertEqual(self.rule(prov("Application of these regulations for transitional purposes",
                                        f"under {LINK}"))[0], "transitional-heading")

    def test_repealed_here(self):
        xml = prov("Grants", f"a motor vehicle loan under {LINK} may be taken into account")
        cls, rule, _ = classify(link_context(xml), "live", "repealed", True, "War Pensions Act 1954",
                                "Veterans' Support Act 2014", repealed_here=True)
        self.assertEqual((cls, rule), ("b", "repealed-here"))  # before label-live

    def test_repealed_titles_and_names_title(self):
        root = ET.fromstring(
            "<act><body><prov><label>100</label><heading>Orakei Act 1991 repealed</heading><prov.body><subprov>"
            "<para><text>The Orakei Act 1991 (1991 No 122) is repealed.</text></para></subprov></prov.body></prov>"
            "<prov><label>101</label><heading>Repeals</heading><prov.body><subprov><para><text>The following "
            "enactments are repealed: the War Pensions Act 1954.</text></para></subprov></prov.body></prov>"
            "<prov><label>102</label><heading>Section repealed</heading><prov.body><subprov><para><text>Section 5 "
            "of the Land Act 1948 is repealed.</text></para></subprov></prov.body></prov></body></act>")
        titles = repealed_titles(root)
        self.assertTrue(names_title(titles, "Orakei Act 1991"))
        self.assertTrue(names_title(titles, "War Pensions Act 1954"))
        self.assertFalse(names_title(titles, "Land Act 1948"))  # one section, not the Act

    def test_label_live_then_no_cue(self):
        xml = prov("Deductions", f"The deduction must be calculated in accordance with {LINK}.")
        self.assertEqual(self.rule(xml, label_live=True)[0], "label-live")
        self.assertEqual(self.rule(xml), ("no-cue", ""))

    def test_excerpt_marks_the_link(self):
        context = link_context(prov("Fees", f"A levy under {LINK} is payable."))
        self.assertEqual(context.excerpt, "A levy under «section 9» is payable.")
        self.assertEqual(context.window, "A levy under «» is payable")
        self.assertEqual(context.headings[0], ("prov", "5", "Fees"))


class LabelIndexTests(unittest.TestCase):
    def test_a_live_provision_with_the_same_label_and_container(self):
        index = LabelIndex({"provisions": [
            {"id": "OLD", "kind": "prov", "label": "95A", "status": "repealed", "ctx": "body", "path": ["95A"]},
            {"id": "NEW", "kind": "prov", "label": "95A", "status": "live", "ctx": "body", "path": ["95A"]},
            {"id": "SCH", "kind": "prov", "label": "40", "status": "repealed", "ctx": "sch12", "path": ["40"]},
            {"id": "B40", "kind": "prov", "label": "40", "status": "live", "ctx": "body", "path": ["40"]},
        ]})
        self.assertTrue(index.label_live("OLD"))
        self.assertFalse(index.label_live("NEW"))
        self.assertFalse(index.label_live("SCH"))  # the live 40 is in another context
        self.assertFalse(index.label_live("MISSING"))

    def test_the_outline_of_an_old_act_holds_no_place(self):
        # the outline of an earlier Act in a skeleton block is listed among
        # the targets, but it is not a live provision of the instrument
        index = LabelIndex({"provisions": [
            {"id": "OLD", "kind": "prov", "label": "2", "status": "repealed", "ctx": "body", "path": ["2"],
             "host": True},
        ], "targets": [
            {"id": "SKEL", "kind": "prov", "label": "2", "status": "live", "ctx": "body", "path": ["2"],
             "host": False, "block": "skeleton"},
        ]})
        self.assertFalse(index.label_live("OLD"))

    def test_ended_by(self):
        index = LabelIndex({"title": "Ngā Mana Whenua Act 2014", "provisions": [
            {"id": "SELF", "kind": "prov", "label": "34", "status": "repealed", "history": [
                {"amending_operation": "repealed", "amending_leg": None}]},
            {"id": "OTHER", "kind": "prov", "label": "61", "status": "repealed", "history": [
                {"amending_operation": "inserted", "amending_leg": "A Act 2001"},
                {"amending_operation": "repealed", "amending_leg": "Dairy Industry Restructuring Amendment Act 2020"}]},
            {"id": "NONE", "kind": "prov", "label": "7", "status": "repealed"},
        ]})
        self.assertEqual(index.ended_by("SELF"), "")
        self.assertTrue(index.repealed_by("SELF", "Ngā Mana Whenua Act 2014", internal=True))
        self.assertFalse(index.repealed_by("SELF", "Another Act 2015", internal=False))
        self.assertTrue(index.repealed_by("OTHER", "Dairy Industry Restructuring Amendment Act 2020", internal=False))
        self.assertFalse(index.repealed_by("OTHER", "A Act 2001", internal=False))
        self.assertIsNone(index.ended_by("NONE"))


class NamingTests(unittest.TestCase):
    """How tools/inactive_refs.py names the instrument of an external
    reference whose target id is nowhere in the corpus."""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import inactive_refs
        self.tool = inactive_refs
        self.works = {}
        for work_id, title, status in (("act_public_1937_36", "Finance Act (No 2)", "repealed"),
                                       ("act_public_1941_27", "Finance Act (No 2) 1941", "repealed"),
                                       ("act_public_1989_1", "Finance Act (No 2) 1989", "in_force")):
            self.works.setdefault(self.tool.fold(title), []).append({"work_id": work_id, "title": title,
                                                                     "status": status})

    def name(self, cited_name, rest):
        ref = {"kind": "extref", "cited_act": {"kind": "name", "name": cited_name, "rest": rest}}
        return self.tool.name_instrument({}, ref, self.works)

    def test_the_year_after_no_2_is_kept(self):
        how, work = self.name("Finance Act (No 2)", "Finance Act (No 2) 1941 in relation to any officer")
        self.assertEqual((how, work["work_id"]), ("citation words", "act_public_1941_27"))
        how, work = self.name("Finance Act (No 2)", "Finance Act (No 2) 1989, Her Excellency")
        self.assertEqual(work["work_id"], "act_public_1989_1")

    def test_a_name_without_a_year_names_nothing(self):
        self.assertEqual(self.name("Finance Act (No 2)", "Finance Act (No 2), the Board"),
                         ("citation words: no year", None))


class CommandTests(unittest.TestCase):
    """The command on the committed synthetic fixtures."""

    def test_fixture_rows_are_labelled_and_reconcile(self):
        norm = ROOT / "fixtures" / "synthetic" / "normalized"
        report = ROOT / "results" / "fixtures" / "report.json"
        xml = ROOT / "fixtures" / "synthetic"
        self.assertTrue(norm.is_dir() and report.exists() and (xml / "synth-host-act.xml").exists())
        with tempfile.TemporaryDirectory() as out:
            done = subprocess.run([sys.executable, str(ROOT / "tools" / "inactive_refs.py"), str(report), "--norm",
                                   str(norm), "--xml", str(xml), "--excerpts", "-o", out],
                                  capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            summary = json.loads((Path(out) / "inactive.json").read_text(encoding="utf-8"))
            rows = [json.loads(line) for line in (Path(out) / "inactive-rows.jsonl").read_text(
                encoding="utf-8").splitlines()]
        with open(report, encoding="utf-8") as handle:
            fixture = json.load(handle)
        expected = len(fixture["repealed_provision_refs"]) + len(fixture["expired_provision_refs"]) + \
            len(fixture["repealed_instrument_refs"])
        self.assertEqual(len(rows), expected)
        self.assertEqual(summary["summary"]["rows"], expected)
        self.assertEqual(summary["problems"], [])
        for row in rows:
            self.assertEqual(row["evidence"], "mechanical")
            self.assertEqual(RULE_CLASS[row["rule"]], row["class"])
            self.assertIn("«", row["excerpt"])


if __name__ == "__main__":
    unittest.main()
