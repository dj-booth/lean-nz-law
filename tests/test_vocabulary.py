"""The vocabulary decided over the whole corpus (AUDIT-5 item 2).

One test per decided element and per decided attribute, each on a minimal
synthetic fixture. An element test puts a probe reference inside the
element and checks how it is read: host or not, its block, its site. An
attribute test checks that a metadata attribute changes nothing in the
normalized output, and that a checked attribute refuses a value nobody has
looked at. The fixtures are invented; no PCO text is used.
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.parse_xml import (  # noqa: E402
    DECIDED_ATTRIBUTES,
    DECIDED_ELEMENTS,
    LINK_METADATA_ONLY,
    NON_HOST_TAGS,
    NON_OPERATIVE_BLOCKS,
    UnknownMarkup,
    non_operative,
    parse_instrument,
    readable_name,
)

NS = ('xmlns:atidlm="http://www.arbortext.com/namespace/atidlm" '
      'xmlns:atict="http://www.arbortext.com/namespace/atict"')
PROBE = '<citation><extref href="DLM999">section 1</extref></citation>'


def regulation(body: str = "", front: str = "", end: str = "", cover: str = "", head: str = "",
               root: str = "", tag: str = "regulation") -> str:
    """A minimal instrument. ``head`` goes before the cover, under the root."""

    if not body:
        body = '<prov id="R2"><label>1</label><prov.body><para><text>Text.</text></para></prov.body></prov>'
    return (f'<?xml version="1.0"?>\n<!-- SYNTHETIC vocabulary fixture -->\n'
            f'<{tag} id="R1" year="2020" {root} {NS}>{head}'
            f"<cover><title>Test Regulations 2020</title>{cover}</cover><front>{front}</front>"
            f"<body>{body}</body><end>{end}</end></{tag}>")


def in_prov(inner: str) -> str:
    return f'<prov id="R2"><label>1</label><prov.body><para><text>{inner}</text></para></prov.body></prov>'


def in_schedule(inner: str) -> str:
    return f'<schedule id="S1"><label>1</label>{inner}</schedule>'


def link(kind: str = "extref", target: str = "DLM555", text: str = "section 5", pair_extra: str = "",
         extra: str = "") -> str:
    return (f'<atidlm:link atidlm:xmlId="L1" atidlm:key="1" atidlm:branchLabel="_NOVERSION_" '
            f'atidlm:name="link" atidlm:state="UNCHANGED">'
            f"<atidlm:linkcontent>{text}</atidlm:linkcontent>"
            f'<atidlm:resourcepair atidlm:markupType="{kind}" atidlm:targetXmlId="{target}" '
            f'atidlm:sourceXmlId="L1" atidlm:isIncludeOrRef="1" atidlm:seqNum="7" atidlm:targetKey="9" '
            f'atidlm:state="UNCHANGED"{pair_extra}>'
            f'<atidlm:metadata atidlm:name="Element_Type" atidlm:value="prov" atidlm:locale="xx_XX" '
            f'atidlm:state="UNCHANGED"/></atidlm:resourcepair>{extra}</atidlm:link>')


def unplaced(value):
    """``value`` without the records' document positions (``order``, for the
    canonical extract): an element added to a fixture moves every later
    position, and these tests are about how markup is read, not where."""

    if isinstance(value, dict):
        return {key: unplaced(item) for key, item in value.items() if key != "order"}
    if isinstance(value, list):
        return [unplaced(item) for item in value]
    return value


def parse(xml: str) -> dict:
    return unplaced(parse_instrument(xml, "fixture.xml", "synthetic"))


def probe_of(document: dict) -> dict:
    found = [ref for ref in document["refs"] if ref["href"] == "DLM999"]
    assert len(found) == 1, found
    return found[0]


def where(ref: dict) -> tuple:
    return ref["host"], ref["block"], ref["site"]


HOST_FRONT = (True, "operative", "front")
HOST_END = (True, "operative", "end")

# name -> (fixture with the probe inside the element, (host, block, site) of the probe)
ELEMENT_CASES = {
    "regulation": (regulation(in_prov(PROBE)), (True, "operative", "body:1")),
    "pursuant": (regulation(front=f'<pursuant><para><text>Pursuant to {PROBE}, these are made:</text>'
                                  '<label-para><label>a</label><para><text>x</text></para></label-para>'
                                  '</para></pursuant>'), (True, "operative", "body#pursuant")),
    "promulgation": (regulation(end=f"<promulgation>{PROBE}</promulgation>"), (False, "promulgation", "end")),
    "gazette-date": (regulation(end=f"<promulgation><gazette-date>{PROBE}</gazette-date></promulgation>"),
                     (False, "promulgation", "end")),
    "issue-authority": (regulation(end=f"<promulgation><issue-authority>{PROBE}</issue-authority></promulgation>"),
                        (False, "promulgation", "end")),
    "explnote": (regulation(end=f"<explnote><heading>Explanatory note</heading><para><text>{PROBE}</text></para>"
                                "</explnote>"), (False, "explnote", "end")),
    "gg": (regulation(cover=f"<gg>{PROBE}</gg>"), (False, "cover", "cover")),
    "made": (regulation(cover=f"<made>{PROBE}</made>"), (False, "cover", "cover")),
    "made.at": (regulation(cover=f"<made><made.at>{PROBE}</made.at></made>"), (False, "cover", "cover")),
    "made.present": (regulation(cover=f"<made><made.present>{PROBE}</made.present></made>"),
                     (False, "cover", "cover")),
    "title.former": (regulation(cover=f"<title.former>{PROBE}</title.former>"), (False, "cover", "cover")),
    # A signature block is non-operative matter (parent decision of
    # 2026-12-15, queue 06 addendum A6 item 4): NonOperativeMatterTests.
    "sig.officer": (regulation(end=f"<signature-block><sig.officer>{PROBE}</sig.officer></signature-block>"),
                    (False, "signature-block", "end")),
    "sig.separator": (regulation(end=f"<signature-block><sig.separator>{PROBE}</sig.separator></signature-block>"),
                      (False, "signature-block", "end")),
    "authorisation": (regulation(in_schedule(f'<schedule.forms><form id="F1"><label>1</label>'
                                             f"<authorisation>{PROBE}</authorisation></form></schedule.forms>")),
                      (True, "operative", "sch1#form:1")),
    "proclamation": (regulation(end=f"<proclamation>{PROBE}</proclamation>"), HOST_END),
    "pcnote": (regulation(head=f"<pcnote><para><text>{PROBE}</text></para></pcnote>"),
               (False, "pco-note", "body")),
    "skeleton.reg": (regulation(end=f"<skeleton.reg>{PROBE}</skeleton.reg>"), (False, "skeleton", "end")),
    "conv.front": (regulation(in_schedule(f'<conv><conv.front><preamble id="P1"><para><text>{PROBE}</text></para>'
                                          "</preamble></conv.front></conv>")),
                   (True, "operative", "sch1#preamble")),
    "preamble.headlev2": (regulation(front=f'<preamble id="P1"><preamble-block id="P2"><preamble.headlev2>{PROBE}'
                                           "</preamble.headlev2></preamble-block></preamble>"),
                          (True, "operative", "body#preamble")),
    "preamble.headlev3": (regulation(front=f'<preamble id="P1"><preamble-block id="P2"><preamble.headlev3>{PROBE}'
                                           "</preamble.headlev3></preamble-block></preamble>"),
                          (True, "operative", "body#preamble")),
    "quoted-heading": (regulation(in_prov(f'<quote><quoted-heading><heading>{PROBE}</heading></quoted-heading>'
                                          "</quote>")), (False, "quote", "body:1")),
    "date.text": (regulation(in_prov(f"<history><history-item><date.text>{PROBE}</date.text></history-item>"
                                     "</history>")), (False, "history", "body:1")),
    "changeable": (regulation(in_schedule(f"<empowering-prov><changeable>{PROBE}</changeable> of the Test Act 2001"
                                          "</empowering-prov>")), (True, "operative", "sch1#empowering-prov")),
    "subscript": (regulation(in_prov(f"CO<subscript>{PROBE}</subscript>")), (True, "operative", "body:1")),
    "leader": (regulation(in_prov(f"<leader>{PROBE}</leader>")), (True, "operative", "body:1")),
    "fraction": (regulation(in_prov(f"<fraction>{PROBE}<numerator>1</numerator><denominator>2</denominator>"
                                    "</fraction>")), (True, "operative", "body:1")),
    "numerator": (regulation(in_prov(f"<fraction><numerator>{PROBE}</numerator><denominator>2</denominator>"
                                     "</fraction>")), (True, "operative", "body:1")),
    "denominator": (regulation(in_prov(f"<fraction><numerator>1</numerator><denominator>{PROBE}</denominator>"
                                       "</fraction>")), (True, "operative", "body:1")),
    "graphic-text": (regulation(in_prov(f"<graphic><graphic-text><para><text>{PROBE}</text></para></graphic-text>"
                                        "</graphic>")), (True, "operative", "body:1")),
}
for _name in ("explnote.group", "explnote.subhead1", "explnote.subhead2", "explnote.crosshead", "explnote.part",
              "explnote.ris"):
    ELEMENT_CASES[_name] = (regulation(end=f"<explnote><{_name}>{PROBE}</{_name}></explnote>"),
                            (False, "explnote", "end"))
for _name in ("skeleton.reg.cover", "skeleton.reg.front", "skeleton.reg.body", "skeleton.reg.end"):
    ELEMENT_CASES[_name] = (regulation(end=f"<skeletons><skeleton.reg><{_name}>{PROBE}</{_name}></skeleton.reg>"
                                           "</skeletons>"), (False, "skeleton", "end"))

# Elements that hold no text the parser reads: each parses, adds nothing.
METADATA_ELEMENT_CASES = {
    "external-document": '<external-document fileref="instrument.pdf"/>',
    "info": '<info ref="0" tracking="off"/>',
    "user": '<user fullname="A" user="a" color="c"/>',
    "{http://www.arbortext.com/namespace/atict}info": '<atict:info ref="0" tracking="off"/>',
    "{http://www.arbortext.com/namespace/atict}user": '<atict:user fullname="A" user="a" color="c"/>',
}


def make_element_test(name: str):
    xml, expected = ELEMENT_CASES[name]

    def test(self):
        document = parse(xml)
        self.assertEqual(where(probe_of(document)), expected)
        self.assertEqual(expected[0], name not in NON_HOST_TAGS and expected[1] == "operative")
    return test


def make_metadata_element_test(name: str):
    snippet = METADATA_ELEMENT_CASES[name]

    def test(self):
        self.assertEqual(DECIDED_ELEMENTS[name][0], "metadata")
        self.assertEqual(parse(regulation(head=snippet)), parse(regulation()))
    return test


class ElementDecisionTests(unittest.TestCase):
    """One test per decided element (link metadata: LinkMetadataTests)."""

    def test_every_decided_element_has_a_test(self):
        tested = set(ELEMENT_CASES) | set(METADATA_ELEMENT_CASES) | set(LINK_ELEMENT_TESTS)
        self.assertEqual(tested, set(DECIDED_ELEMENTS))

    def test_regulation_has_act_status_rules_and_its_root_is_a_target(self):
        live = parse(regulation(root='date.terminated="nulldate" stage="in-force"'))
        self.assertEqual((live["kind"], live["status"]), ("regulation", "in-force"))
        self.assertEqual(live["targets"][0]["id"], "R1")
        self.assertEqual((live["targets"][0]["kind"], live["targets"][0]["host"]), ("regulation", True))
        self.assertEqual(parse(regulation(root='stage="not-in-force"'))["status"], "not-in-force")
        self.assertEqual(parse(regulation(root='date.terminated="2021-01-01"'))["status"], "repealed")
        act = parse(regulation(root='stage="not-in-force"', tag="act"))
        self.assertEqual(act["status"], "not-in-force")

    def test_pursuant_numbers_its_own_list(self):
        document = parse(ELEMENT_CASES["pursuant"][0])
        (record,) = [row for row in document["provisions"] if row["label"] == "a"]
        self.assertEqual(len(record["scope"]), 2)
        self.assertTrue(record["scope"][0].startswith("pursuant:"))

    def test_explnote_provisions_are_not_the_host(self):
        xml = regulation(end='<explnote><label-para id="E1"><label>a</label><para><text>x</text></para>'
                             "</label-para></explnote>")
        document = parse(xml)
        self.assertEqual([row["id"] for row in document["non_host_provisions"]], ["E1"])
        self.assertNotIn("E1", [row["id"] for row in document["provisions"]])

    def test_changeable_lets_the_citation_run_on(self):
        ref = probe_of(parse(ELEMENT_CASES["changeable"][0]))
        self.assertEqual(ref["cited_act"]["name"], "Test Act 2001")

    def test_struck_out_words_are_not_the_host(self):
        # AUDIT-5 item 3: words an amendment struck out are not the current
        # text (the corpus's one case is SR 1999/238 form EA 4). Inserted
        # words stay host text, and an empty marker changes nothing.
        struck = parse(regulation(in_prov(f"within the meaning of <struckoutwords>{PROBE}</struckoutwords>.")))
        self.assertEqual(where(probe_of(struck))[:2], (False, "struck-out"))
        inserted = parse(regulation(in_prov(f"within the meaning of <insertwords>{PROBE}</insertwords>.")))
        self.assertEqual(where(probe_of(inserted)), (True, "operative", "body:1"))
        marker = parse(regulation(in_prov(f"the <struckoutwords/>meaning of {PROBE}.")))
        plain = parse(regulation(in_prov(f"the meaning of {PROBE}.")))
        self.assertEqual(where(probe_of(marker)), where(probe_of(plain)))
        self.assertEqual(NON_HOST_TAGS["struckoutwords"], "struck-out")


for _name in ELEMENT_CASES:
    setattr(ElementDecisionTests, "test_element_" + re.sub(r"\W", "_", readable_name(_name)),
            make_element_test(_name))
for _name in METADATA_ELEMENT_CASES:
    setattr(ElementDecisionTests, "test_element_" + re.sub(r"\W", "_", readable_name(_name)),
            make_metadata_element_test(_name))


def text(inner: str) -> str:
    return f"<text>{inner}</text>"


def clause(ident: str, para: str = "<text>Text.</text>", label: str = "1", attrs: str = "", notes: str = "",
           tag: str = "prov") -> str:
    """A provision: ``para`` is its paragraph's content."""

    id_attr = f' id="{ident}"' if ident else ""
    if tag == "prov":
        return f"<prov{id_attr}{attrs}><label>{label}</label><prov.body><para>{para}</para></prov.body>{notes}</prov>"
    return f"<{tag}{id_attr}{attrs}><label>{label}</label><para>{para}</para>{notes}</{tag}>"


def convention(article: str = "", annex: str = "", end_extra: str = "") -> str:
    """A schedule setting out a convention: an article in its body, then
    its end matter (``end_extra``, and an annexed schedule C3)."""

    article = article or clause("C2", text("Article text."))
    annex = annex or clause("C4", text("Annex text."))
    return in_schedule(f'<conv id="C1"><conv.body>{article}</conv.body><conv.end>{end_extra}'
                       f'<schedule.group><schedule id="C3"><label>A</label><schedule.provisions>{annex}'
                       "</schedule.provisions></schedule></schedule.group></conv.end></conv>")


def by_id(rows: list[dict], ident: str) -> dict:
    (row,) = [row for row in rows if row["id"] == ident]
    return row


class NonOperativeMatterTests(unittest.TestCase):
    """Non-operative matter (parent decision of 2026-12-15, queue 06
    addendum A6 item 4): a convention's end matter, a signature block, a
    provision marked ``skeleton="yes"`` and struck-out words are not host
    text, and each count gives them apart (``NON_OPERATIVE_BLOCKS``)."""

    def test_the_four_blocks(self):
        self.assertEqual(NON_OPERATIVE_BLOCKS, {"convention-end", "signature-block", "skeletonised", "struck-out"})
        self.assertEqual([NON_HOST_TAGS[tag] for tag in ("conv.end", "signature-block", "struckoutwords")],
                         ["convention-end", "signature-block", "struck-out"])
        self.assertTrue(non_operative({"block": "skeletonised"}))
        for block in ("operative", "quote", "amend", "history", "explnote", "skeleton"):
            self.assertFalse(non_operative({"block": block}), block)

    def test_a_conventions_end_matter_is_non_operative(self):
        document = parse(regulation(convention(annex=clause("C4", text(PROBE)))))
        probe = probe_of(document)
        self.assertEqual(where(probe)[:2], (False, "convention-end"))
        self.assertTrue(non_operative(probe))
        # The convention's articles stay host text.
        self.assertTrue(by_id(document["provisions"], "C2")["host"])
        self.assertNotIn("C4", [row["id"] for row in document["provisions"]])
        annex = by_id(document["non_host_provisions"], "C4")
        self.assertEqual((annex["host"], annex["block"], non_operative(annex)), (False, "convention-end", True))
        # Its elements stay targets a host reference may land on.
        for ident in ("C3", "C4"):
            target = by_id(document["targets"], ident)
            self.assertEqual((target["host"], target["block"]), (True, "convention-end"), ident)

    def test_a_host_reference_into_it_resolves(self):
        from nzlaw.faults import QUOTED_TARGET, defect_lists
        into_annex = parse(regulation(in_prov('See <intref href="C4">clause 1 of Annex A</intref>.') + convention()))
        self.assertEqual(defect_lists([into_annex])["dangling_refs"], [])
        # Control: a target in quoted text is not one.
        quoted = clause("R3", '<text>Insert:</text><quote>' + clause("Q2", text("x"), label="2") + "</quote>",
                        label="2")
        into_quote = parse(regulation(in_prov('See <intref href="Q2">clause 2</intref>.') + quoted))
        self.assertEqual([row["reason"] for row in defect_lists([into_quote])["dangling_refs"]], [QUOTED_TARGET])

    def test_a_signature_block_is_non_operative(self):
        document = parse(regulation(end="<signature-block><sig.para>Signed by the parties:</sig.para>"
                                        "<para><text>Witnesses:</text>"
                                        + clause("G1", text(PROBE), label="a", tag="label-para")
                                        + "</para></signature-block>"))
        self.assertEqual(where(probe_of(document))[:2], (False, "signature-block"))
        record = by_id(document["non_host_provisions"], "G1")
        self.assertEqual((record["block"], non_operative(record)), ("signature-block", True))

    def test_skeleton_yes_is_non_operative(self):
        def marked(value: str | None) -> str:
            attrs = f' skeleton="{value}"' if value is not None else ""
            return regulation(clause("R2", '<text>Text.</text>' + clause(
                "R3", '<text>Text.</text>' + clause("R4", text(PROBE), label="a", attrs=attrs, tag="label-para"),
                tag="subprov")))

        document = parse(marked("yes"))
        self.assertEqual(where(probe_of(document))[:2], (False, "skeletonised"))
        record = by_id(document["non_host_provisions"], "R4")
        self.assertEqual((record["block"], non_operative(record)), ("skeletonised", True))
        self.assertTrue(by_id(document["provisions"], "R3")["host"])
        self.assertEqual((by_id(document["targets"], "R4")["host"], by_id(document["targets"], "R4")["block"]),
                         (True, "skeletonised"))
        # "no" is the DTD's default; a value nobody has looked at refuses the file.
        self.assertEqual(parse(marked("no")), parse(marked(None)))
        with self.assertRaises(UnknownMarkup) as caught:
            parse(marked("maybe"))
        self.assertEqual((caught.exception.reason, caught.exception.attributes), ("unseen-value", ["skeleton=maybe"]))

    def test_struck_out_words_are_non_operative(self):
        probe = probe_of(parse(regulation(in_prov(f"within the meaning of <struckoutwords>{PROBE}</struckoutwords>."))))
        self.assertEqual((probe["block"], non_operative(probe)), ("struck-out", True))

    def test_a_block_of_another_kind_wins(self):
        amending = '<text>Insert:</text><amend>' + clause("A1", text(PROBE), label="9") + "</amend>"
        noted = clause("C4", text("x"), notes=f'<notes><history><history-note id="H1">Clause 1 amended by {PROBE}.'
                                              "</history-note></history></notes>")
        skeleton_in_quote = clause("R3", "<text>Insert:</text><quote>" + clause(
            "Q2", text(PROBE), label="2", attrs=' skeleton="yes"') + "</quote>", label="2")
        cases = {
            # Amending text in a convention's end matter is amending text.
            "amend in conv.end": (regulation(convention(annex=clause("C4", amending))), "amend"),
            "conv.end in amend": (regulation(clause("R2", "<text>Insert:</text><amend>"
                                                    + convention(annex=clause("C4", text(PROBE))) + "</amend>")),
                                  "amend"),
            "history note in conv.end": (regulation(convention(annex=noted)), "history"),
            "quote in struckoutwords": (regulation(in_prov(f"<struckoutwords><quote>{PROBE}</quote>"
                                                           "</struckoutwords>")), "quote"),
            "skeleton in quote": (regulation(in_prov("x") + skeleton_in_quote), "quote"),
            "quote and skeleton on one element": (regulation(in_prov("x") + clause(
                "R3", text(PROBE), label="2", attrs=' quote="1" skeleton="yes"')), "quote"),
            # Between two non-operative blocks the outer one decides.
            "struckoutwords in conv.end": (regulation(convention(annex=clause(
                "C4", text(f"<struckoutwords>{PROBE}</struckoutwords>")))), "convention-end"),
        }
        for name, (xml, block) in cases.items():
            with self.subTest(name):
                probe = probe_of(parse(xml))
                self.assertEqual((probe["host"], probe["block"]), (False, block))
                self.assertEqual(non_operative(probe), block in NON_OPERATIVE_BLOCKS)

    def test_a_non_operative_provision_keeps_its_history_notes(self):
        note = ('<notes><history><history-note id="H1">Clause 1 amended, on <amendment-date>1 July 2021'
                "</amendment-date>, by (SR 2021/5).</history-note></history></notes>")
        document = parse(regulation(convention(annex=clause("C4", text("x"), notes=note))))
        self.assertEqual(len(by_id(document["non_host_provisions"], "C4")["history"]), 1)

    def test_every_count_gives_the_class_apart(self):
        from nzlaw.faults import defect_lists, provision_counts, reference_counts
        from nzlaw.report import build_report, render_markdown
        document = parse(regulation(in_prov('See <intref href="C4">clause 1 of Annex A</intref>.') + convention(
            annex=clause("C4", text('See <intref href="C404">clause 404</intref>.')))))
        refs = reference_counts([document])
        intref = refs["by_kind"]["intref"]
        self.assertEqual((intref["host"], intref["non_operative"], intref["all"]), (1, 1, 2))
        self.assertEqual((refs["host_cross_references"], refs["non_operative_cross_references"]), (1, 1))
        self.assertEqual(refs["non_operative_by_block"],
                         {"convention-end": 1, "signature-block": 0, "skeletonised": 0, "struck-out": 0})
        provisions = provision_counts([document])
        self.assertEqual(provisions["by_kind"]["prov"], {"host": 2, "non_operative": 1, "other_non_host": 0, "all": 3})
        lists = defect_lists([document])
        # The host reference resolves; the one in the annex is not a finding,
        # but it is counted: read as host text, it would dangle.
        self.assertEqual(lists["dangling_refs"], [])
        apart = lists["non_operative"]
        self.assertEqual((apart["instruments"], apart["provisions"], apart["references"]), (1, 1, 1))
        self.assertEqual(apart["if_read_as_host"]["checks"]["dangling_refs"], 1)
        markdown = render_markdown(build_report([document]))
        self.assertIn("## Non-operative matter", markdown)
        self.assertIn("| `convention-end` | 1 | 1 |", markdown)


A = "{http://www.arbortext.com/namespace/atidlm}"


class LinkMetadataTests(unittest.TestCase):
    """Arbortext link metadata: links without an href."""

    def links(self, xml: str) -> list[dict]:
        return [ref for ref in parse(xml)["refs"] if ref["ref_kind"] == LINK_METADATA_ONLY]

    def test_element_atidlm_link(self):
        (ref,) = self.links(regulation(in_prov(f"See {link()} of the Test Act 2001.")))
        self.assertEqual((ref["kind"], ref["link_kind"], ref["href"], ref["text"]),
                         ("atidlm:link", "extref", "DLM555", "section 5"))
        self.assertEqual((ref["link_source"], ref["link_id"]), ("L1", "L1"))
        self.assertEqual(where(ref), (True, "operative", "body:1"))

    def test_element_atidlm_link_in_a_history_note(self):
        xml = regulation(in_prov(f'</text></para><history><history-note id="H1">Amended by {link("amending-provision")}'
                                 " of the Test Amendment Regulations 2021 (SR 2021/5).</history-note></history>"
                                 "<para><text>x"))
        (ref,) = self.links(xml)
        self.assertEqual((ref["link_kind"], ref["host"], ref["block"]), ("amending-provision", False, "history"))
        self.assertEqual(ref["note_identifiers"], ["SR 2021/5"])

    def test_element_atidlm_linkcontent(self):
        xml = regulation(in_prov(link(text='section <insertwords><extref href="DLM999">5</extref></insertwords>')))
        document = parse(xml)
        (ref,) = [row for row in document["refs"] if row["ref_kind"] == LINK_METADATA_ONLY]
        self.assertEqual(ref["text"], "section 5")
        # The visible text is walked: a reference inside it is read.
        self.assertEqual(where(probe_of(document)), (True, "operative", "body:1"))

    def test_element_atidlm_resourcepair(self):
        two = link().replace("</atidlm:link>", '<atidlm:resourcepair atidlm:markupType="intref" '
                                               'atidlm:targetXmlId="R2"/></atidlm:link>')
        for bad in (two, link(kind="pageref"), link(target=""), link(extra="loose text")):
            with self.subTest(bad=bad[-80:]), self.assertRaises(UnknownMarkup) as caught:
                parse(regulation(in_prov(bad)))
            self.assertEqual(caught.exception.reason, "unclassified-link")

    def test_element_atidlm_metadata(self):
        nested = link().replace('atidlm:state="UNCHANGED"/>', 'atidlm:state="UNCHANGED"><emphasis>x</emphasis>'
                                                              "</atidlm:metadata>", 1)
        with self.assertRaises(UnknownMarkup) as caught:
            parse(regulation(in_prov(nested)))
        self.assertEqual(caught.exception.reason, "unclassified-link")
        stray = '<atidlm:metadata atidlm:name="x" atidlm:value="y"/>'
        with self.assertRaises(UnknownMarkup):
            parse(regulation(in_prov(stray)))

    def test_element_atidlm_delete(self):
        marker = '<atidlm:delete atidlm:key="3" atidlm:branchLabel="_NOVERSION_"/>'
        document = parse(regulation(in_prov(f"Before {marker}after {PROBE}")))
        self.assertEqual(where(probe_of(document)), (True, "operative", "body:1"))
        with self.assertRaises(UnknownMarkup) as caught:
            parse(regulation(in_prov(marker.replace("/>", ">deleted words</atidlm:delete>"))))
        self.assertEqual(caught.exception.reason, "unclassified-link")

    def test_element_resourcepair(self):
        pair = ('<resourcepair atidlm:markupType="extref" atidlm:targetXmlId="DLM777" atidlm:sourceXmlId="Z1" '
                'atidlm:state="ADDED"><metadata atidlm:name="Parent_id" atidlm:value="Z0" atidlm:locale="xx_XX" '
                'atidlm:state="ADDED"/></resourcepair>')
        xml = regulation(f'<prov id="R2"><label>1</label><prov.body>{pair}</prov.body></prov>')
        (ref,) = self.links(xml)
        self.assertEqual((ref["kind"], ref["link_kind"], ref["href"], ref["text"], ref["site"]),
                         ("resourcepair", "extref", "DLM777", "", "body:1"))

    def test_element_metadata(self):
        with self.assertRaises(UnknownMarkup) as caught:
            parse(regulation(in_prov('<metadata atidlm:name="x" atidlm:value="y"/>')))
        self.assertEqual(caught.exception.reason, "unclassified-link")

    def test_element_delete(self):
        marker = '<delete atidlm:key="4" atidlm:branchLabel="_NOVERSION_"/>'
        self.assertEqual(where(probe_of(parse(regulation(in_prov(f"{marker}{PROBE}"))))),
                         (True, "operative", "body:1"))
        with self.assertRaises(UnknownMarkup):
            parse(regulation(in_prov(marker.replace("/>", "><emphasis>x</emphasis></delete>"))))

    def test_links_are_not_cross_references(self):
        from nzlaw.faults import defect_lists, reference_counts
        document = parse(regulation(in_prov(link(kind="intref", target="R404"))))
        self.assertEqual(reference_counts([document])["host_cross_references"], 0)
        lists = defect_lists([document])
        self.assertEqual(lists["dangling_refs"], [])


LINK_ELEMENT_TESTS = {
    A + "link", A + "linkcontent", A + "resourcepair", A + "metadata", A + "delete",
    "resourcepair", "metadata", "delete",
}


# Attribute tests. Each case: (fixture with {attr} where the attribute goes,
# the value seen in the corpus). Metadata: the output with the attribute
# equals the output without it.
def on_part(attr_slot: str) -> str:
    return regulation(f'<part id="P1"{attr_slot}><label>1</label>'
                      f'<prov id="R2"><label>1</label><prov.body><para><text>{PROBE}</text></para></prov.body></prov>'
                      "</part>")


def on_root(attr_slot: str) -> str:
    return regulation(in_prov(PROBE), root=attr_slot)


def on_explnote(attr_slot: str) -> str:
    return regulation(in_prov(PROBE), end=f"<explnote{attr_slot}><para><text>{PROBE.replace('DLM999', 'DLM998')}"
                                         "</text></para></explnote>")


def on_label(attr_slot: str) -> str:
    return regulation('<prov id="R2"><label>1</label><prov.body>'
                      f'<subprov id="R3"><label{attr_slot}></label><para><text>{PROBE}</text></para></subprov>'
                      "</prov.body></prov>")


def on_table(attr_slot: str) -> str:
    return regulation(in_prov(f'<table><tgroup cols="1"><colspec colname="c1"{attr_slot}/><tbody><row>'
                              f'<entry{attr_slot}>{PROBE}</entry></row></tbody></tgroup></table>'))


def on_editor(attr_slot: str) -> str:
    return regulation(in_prov(PROBE), head=f"<info{attr_slot}/><user{attr_slot}/><atict:user{attr_slot}/>")


METADATA_ATTRIBUTE_CASES = {
    "series": (on_part, "secondary-legislation"),
    "gazette-only": (on_part, "no"),
    "imperial": (on_part, "no"),
    "sr.type": (on_part, "regulation"),
    "date.gazetted": (on_part, "2020-01-01"),
    "date.signed": (on_part, "2019-12-20"),
    "rule-after": (on_explnote, "yes"),
    "rule-before": (on_explnote, "yes"),
    "auto.number": (on_label, "yes"),
    "date.instructed": (on_part, "2019-06-01"),
    "instructing.office": (on_part, "Ministry of Tests"),
    "hard.copy.reprint": (on_part, "nulldate"),
    "sonz": (on_part, ""),
    "description": (on_part, ""),
    "footer": (on_part, "draft-consultation"),
    "charoff": (on_table, "50"),
    "char": (on_table, "."),
    "ref": (on_editor, "0"),
    "tracking": (on_editor, "off"),
    "fullname": (on_editor, "A"),
    "user": (on_editor, "a"),
    "color": (on_editor, "c"),
}
# Checked: (fixture, a value seen, a value never seen).
CHECKED_ATTRIBUTE_CASES = {
    "prospective.consolidation": (on_root, "F", "T"),
    "prospective.consolidation.based.on": (on_root, "", "DLM1"),
    "prospective.consolidation.base.version": (on_root, "", "2019-01-01"),
}


def make_metadata_attribute_test(name: str):
    fixture, value = METADATA_ATTRIBUTE_CASES[name]

    def test(self):
        self.assertEqual(DECIDED_ATTRIBUTES[name][0], "metadata")
        without = parse(fixture(""))
        with_attr = parse(fixture(f' {name}="{value}"'))
        self.assertEqual(json.dumps(with_attr, sort_keys=True), json.dumps(without, sort_keys=True))
        # Also on the root, where most of them start.
        self.assertEqual(parse(on_root(f' {name}="{value}"')), parse(on_root("")))
    return test


def make_checked_attribute_test(name: str):
    fixture, seen, unseen = CHECKED_ATTRIBUTE_CASES[name]

    def test(self):
        self.assertEqual(DECIDED_ATTRIBUTES[name][0], "checked")
        self.assertEqual(parse(fixture(f' {name}="{seen}"')), parse(fixture("")))
        with self.assertRaises(UnknownMarkup) as caught:
            parse(fixture(f' {name}="{unseen}"'))
        self.assertEqual((caught.exception.reason, caught.exception.attributes),
                         ("unseen-value", [f"{name}={unseen}"]))
    return test


class AttributeDecisionTests(unittest.TestCase):
    def test_every_decided_attribute_has_a_test(self):
        tested = (set(METADATA_ATTRIBUTE_CASES) | set(CHECKED_ATTRIBUTE_CASES) | {"amend.level1"}
                  | {name for name in DECIDED_ATTRIBUTES if name.startswith(A)})
        self.assertEqual(tested, set(DECIDED_ATTRIBUTES))

    def test_attribute_amend_level1(self):
        empty = regulation(in_prov('<table><tgroup cols="1"><tbody><row><entry{a}/></row></tbody></tgroup></table>'
                                   f"{PROBE}"))
        self.assertEqual(parse(empty.format(a=' amend.level1="struckout-cowh"')), parse(empty.format(a="")))
        full = empty.replace("<entry{a}/>", "<entry{a}>struck words</entry>")
        with self.assertRaises(UnknownMarkup) as caught:
            parse(full.format(a=' amend.level1="struckout-cowh"'))
        self.assertEqual(caught.exception.reason, "unseen-value")

    def test_link_attributes_are_read_only_on_links(self):
        # markupType and targetXmlId decide the link; sourceXmlId and xmlId
        # are recorded; every other link attribute changes nothing.
        base = regulation(in_prov(link()))
        (ref,) = [row for row in parse(base)["refs"] if row["ref_kind"] == LINK_METADATA_ONLY]
        self.assertEqual((ref["link_kind"], ref["href"], ref["link_source"], ref["link_id"]),
                         ("extref", "DLM555", "L1", "L1"))
        for name in ("key", "branchLabel", "name", "state", "isIncludeOrRef", "seqNum", "targetKey"):
            with self.subTest(attribute=name):
                stripped = re.sub(rf' atidlm:{name}="[^"]*"', "", base)
                self.assertEqual(parse(stripped), parse(base))
        for name in ("targetName", "sourceName", "targetLocator", "sourceLocator", "parentFolderId"):
            with self.subTest(attribute=name):
                added = base.replace("<atidlm:resourcepair ", f'<atidlm:resourcepair atidlm:{name}="x" ', 1)
                added = added.replace("<atidlm:link ", f'<atidlm:link atidlm:{name}="x" ', 1)
                self.assertEqual(parse(added), parse(base))
        for name in ("value", "locale"):
            with self.subTest(attribute=name):
                stripped = re.sub(rf' atidlm:{name}="[^"]*"', "", base)
                self.assertEqual(parse(stripped), parse(base))
        for name in ("markupType", "targetXmlId"):
            with self.subTest(attribute=name), self.assertRaises(UnknownMarkup):
                parse(re.sub(rf' atidlm:{name}="[^"]*"', "", base))


for _name in METADATA_ATTRIBUTE_CASES:
    setattr(AttributeDecisionTests, "test_attribute_" + re.sub(r"\W", "_", _name),
            make_metadata_attribute_test(_name))
for _name in CHECKED_ATTRIBUTE_CASES:
    setattr(AttributeDecisionTests, "test_attribute_" + re.sub(r"\W", "_", _name),
            make_checked_attribute_test(_name))


if __name__ == "__main__":
    unittest.main()
