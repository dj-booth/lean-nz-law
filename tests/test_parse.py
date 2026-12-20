"""Parser checks that do not need the whole fixture corpus."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from nzlaw.faults import CorpusIndex, defect_lists, lean_faults, resolve_instrument, statuses_agree  # noqa: E402
from nzlaw.parse_xml import UnknownMarkup, parse_instrument  # noqa: E402
from nzlaw.generate import _header  # noqa: E402
from nzlaw.report import build_report, render_markdown  # noqa: E402


def parse(xml: str) -> dict:
    return parse_instrument(xml, "inline.xml", classification="synthetic")


def astra_numbering_cases() -> list[tuple[str, list]]:
    """Astra's numbering probes M35-M50, in order, as (body, expected rows).

    The same documents as ``numbering_cases`` in codex/astra-tooling
    ``tools/mutation/review.py`` (added in e6e5922, unchanged at 35b8fd4).
    Each goes in ``<act id="DLM4"><body>...</body></act>``. An expected
    row is ``(kind, ids)``. Eight pairs: in the first six, a boundary keeps
    two items numbered alike apart, and the control is the same document
    without it, where they collide. In the last two, the run 1, 2 is given
    twice (parallel text), in one parent or across Parts, and the control
    ends the second run at 3, which leaves one live collision.
    """

    def prov(number: int, label: str = "1") -> str:
        return f'<prov id="DLM{number}"><label>{label}</label></prov>'

    def item(number: int, label: str = "a") -> str:
        return f'<label-para id="DLM{number}"><label>{label}</label></label-para>'

    a, b = prov(41), prov(42)
    one = [("live", ["DLM41", "DLM42"])]
    cases: list[tuple[str, list]] = []
    # M35/M36: two head6 headings, then one. M37/M38: the same with id-less head3s.
    for left, right in [('<head6 id="DLM81"/>', '<head6 id="DLM82"/>'), ("<head3/>", "<head3/>")]:
        cases += [(left + a + right + b, []), (left + a + b, one)]
    # M39/M40: a preamble recital 1 and section 1, then two recitals 1 in one preamble.
    x, y = item(41, "1"), item(42, "1")
    cases += [("<preamble>" + x + "</preamble>" + b, []), ("<preamble>" + x + y + "</preamble>", one)]
    # M41/M42: two preamble blocks, then one.
    cases += [
        ("<preamble><preamble-block>" + x + "</preamble-block><preamble-block>" + y + "</preamble-block></preamble>", []),
        ("<preamble><preamble-block>" + x + y + "</preamble-block></preamble>", one),
    ]
    # M43/M44: an (a) after each of two definitions, then two after one.
    x, y = item(41), item(42)
    first_def = '<def-para id="DLM71"><def-term>first</def-term></def-para>'
    second_def = '<def-para id="DLM72"><def-term>second</def-term></def-para>'
    cases += [("<para>" + first_def + x + second_def + y + "</para>", []),
              ("<para>" + first_def + x + y + "</para>", one)]
    # M45/M46: a later block with a lead-in of its own, then one with only whitespace.
    first = "<para><text>First—</text>" + x + "</para>"
    cases += [(first + "<para><text>Next—</text>" + y + "</para>", []),
              (first + "<para>   " + y + "</para>", one)]
    # M47/M48: the run 1, 2 twice in one parent, then 1, 2 and 1, 3.
    # M49/M50: the same, each run in its own Part.
    parallel = [("parallel-text", ["DLM41", "DLM42"]), ("parallel-text", ["DLM43", "DLM44"])]
    for in_parts in (False, True):
        for last, expected in (("2", parallel), ("3", one)):
            runs = [a + prov(43, "2"), b + prov(44, last)]
            if in_parts:
                runs = [f"<part>{run}</part>" for run in runs]
            cases.append(("".join(runs), expected))
    return cases


class ParseTests(unittest.TestCase):
    def test_revoked_target_is_repealed_and_not_in_force_is_not(self):
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force" xml:lang="en-NZ">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="P1"><label>1</label>
                  <prov.body><para><text>
                    See <intref href="P2">section 2</intref>
                    and <intref href="P3">section 3</intref>.
                  </text></para></prov.body>
                </prov>
                <prov id="P2" deletion-status="revoked"><label>2</label>
                  <prov.body><para><text>Revoked.</text></para></prov.body>
                </prov>
                <prov id="P3" deletion-status="not-in-force"><label>3</label>
                  <prov.body><para><text>Later.</text></para></prov.body>
                </prov>
              </body>
            </act>
            """
        )
        self.assertEqual([prov["status"] for prov in document["provisions"]], ["live", "repealed", "not-in-force"])
        index = CorpusIndex.build([document])
        resolved = resolve_instrument(document, index)
        by_target = {ref["target"]: ref["status"] for ref in resolved["int_refs"]}
        self.assertEqual(by_target, {"P2": "repealed", "P3": "not-in-force"})
        faults = defect_lists([document])
        self.assertEqual([row["target_id"] for row in faults["repealed_provision_refs"]], ["P2"])
        self.assertEqual(faults["dangling_refs"], [])

    def test_quote_attribute_and_in_amend_are_not_host_refs(self):
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="P1" quote="1"><label>1</label>
                  <prov.body><para><text>
                    <intref href="MISSING-QUOTE">x</intref>
                  </text></para></prov.body>
                </prov>
                <prov id="P2" in.amend="yes"><label>2</label>
                  <prov.body><para><text>
                    <intref href="MISSING-AMEND">y</intref>
                  </text></para></prov.body>
                </prov>
              </body>
            </act>
            """
        )
        self.assertEqual(document["provisions"], [])
        self.assertEqual({ref["href"] for ref in document["refs"]}, {"MISSING-QUOTE", "MISSING-AMEND"})
        self.assertTrue(all(ref["host"] is False for ref in document["refs"]))
        self.assertEqual(defect_lists([document])["dangling_refs"], [])

    def test_empty_subprov_label_does_not_add_a_path_step(self):
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="P1"><label>6AA</label>
                  <prov.body>
                    <subprov>
                      <para><text>See <intref href="P1">this section</intref>.</text></para>
                    </subprov>
                  </prov.body>
                </prov>
              </body>
            </act>
            """
        )
        self.assertEqual([prov["path"] for prov in document["provisions"]], [["6AA"]])
        self.assertEqual(document["refs"][0]["site"], "body:6AA")

    def test_unknown_deletion_status_fails_loudly(self):
        # Review N16: unseen values are refused, not guessed. (PR #2 pinned
        # "any unknown value means repealed"; the real data has only
        # repealed, expired and not-in-force.)
        xml = """<?xml version="1.0"?>
            <act id="A" stage="in-force">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="P1" deletion-status="withdrawn"><label>1</label>
                  <prov.body><para><text>Gone.</text></para></prov.body>
                </prov>
              </body>
            </act>
            """
        with self.assertRaises(UnknownMarkup):
            parse(xml)

    def test_expired_is_its_own_status_and_unseen_quote_values_fail(self):
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="P1"><label>1</label>
                  <prov.body><para><text>See <intref href="P2">section 2</intref>
                    and <intref href="P3">section 3</intref>.</text></para></prov.body>
                </prov>
                <prov id="P2" deletion-status="expired"><label>2</label>
                  <prov.body><para><text>Expired.</text></para></prov.body>
                </prov>
                <prov id="P3" deletion-status="spent"><label>3</label>
                  <prov.body><para><text>Spent.</text></para></prov.body>
                </prov>
                <prov id="P4" quote="2"><label>4</label>
                  <prov.body><para><text><intref href="NOPE">x</intref></text></para></prov.body>
                </prov>
              </body>
            </act>
            """
        )
        self.assertEqual([p["status"] for p in document["provisions"]], ["live", "expired", "expired"])
        faults = defect_lists([document])
        self.assertEqual(faults["repealed_provision_refs"], [])
        self.assertEqual([row["target_id"] for row in faults["expired_provision_refs"]], ["P2", "P3"])
        # quote="2" (seen 20 times in the Income Tax Act) is quoted text, not host text.
        self.assertEqual(faults["dangling_refs"], [])
        with self.assertRaises(UnknownMarkup):
            parse('<act id="A"><body><prov id="P" quote="maybe"><label>1</label></prov></body></act>')
        with self.assertRaises(UnknownMarkup):
            parse('<act id="A"><body><prov id="P"><label>1</label><link href="X">s 2</link></prov></body></act>')

    def test_paragraphs_of_different_definitions_are_not_duplicates(self):
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="S4"><label>4</label>
                  <prov.body>
                    <subprov id="S4-1"><label>1</label>
                      <para><text>In this Act,—</text>
                        <def-para id="D-EE"><para><text><def-term>employee</def-term> means—</text>
                          <label-para id="D-EE-a"><label>a</label><para><text>one; and</text></para></label-para>
                          <label-para id="D-EE-b"><label>b</label><para><text>two</text></para></label-para>
                        </para></def-para>
                        <def-para><para><text><def-term>employer</def-term> means—</text>
                          <label-para id="D-ER-a"><label>a</label><para><text>one; and</text>
                            <label-para id="D-ER-a-i"><label>i</label><para><text>sub</text></para></label-para>
                          </para></label-para>
                          <label-para id="D-ER-b"><label>b</label><para><text>two</text></para></label-para>
                        </para></def-para>
                        <def-para id="D-BAD"><para><text><def-term>worker</def-term> means—</text>
                          <label-para id="D-BAD-a1"><label>a</label><para><text>one</text></para></label-para>
                          <label-para id="D-BAD-a2"><label>a</label><para><text>repeated</text></para></label-para>
                        </para></def-para>
                      </para>
                    </subprov>
                  </prov.body>
                </prov>
              </body>
            </act>
            """
        )
        paths = {prov["id"]: "/".join(prov["path"]) for prov in document["provisions"]}
        self.assertEqual(paths["D-EE-a"], "4/1/a")
        self.assertEqual(paths["D-ER-a"], "4/1/a")
        duplicates = defect_lists([document])["duplicate_labels"]
        self.assertEqual([row["ids"] for row in duplicates], [["D-BAD-a1", "D-BAD-a2"]])
        self.assertEqual(duplicates[0]["scope"], "4/1/def:D-BAD/a")

    def test_empty_target_never_resolves_to_an_id_less_element(self):
        document = parse(
            """<?xml version="1.0"?>
            <act stage="in-force">
              <cover><title>No root id</title></cover>
              <body>
                <prov><label>1</label>
                  <prov.body><para><text>A provision with no id.</text></para></prov.body>
                </prov>
                <prov id="P2"><label>2</label>
                  <prov.body><para><text>
                    See <intref>section 9</intref> and <extref href="">an Act</extref>.
                  </text></para></prov.body>
                </prov>
              </body>
            </act>
            """
        )
        self.assertEqual(document["id"], "")
        index = CorpusIndex.build([document])
        resolved = resolve_instrument(document, index)
        self.assertEqual([(ref["target"], ref["status"]) for ref in resolved["int_refs"]], [("", "absent")])
        self.assertEqual(
            [(ref["instr_status"], ref["prov_status"]) for ref in resolved["ext_refs"]],
            [("absent", "absent")],
        )
        faults = defect_lists([document])
        # A link with an empty href points nowhere: dangling, not unverified,
        # and the reason is the same for both element types.
        self.assertEqual([row["reason"] for row in faults["dangling_refs"]], ["empty-href", "empty-href"])
        self.assertEqual(faults["external_unverified_refs"], [])

    def test_structural_elements_are_reference_targets(self):
        # Review N09 / AUDIT-1 A2: real intrefs point at Parts (694), subparts
        # (1,006), schedules (785), schedule head1 groups (86), amendment
        # groups (19), forms (8) and preambles (2). All must resolve. An
        # amendment group ("Part 2 of Schedule 12") is the host Act's own
        # structure, so it is a host target (AUDIT-2 item 1).
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force">
              <cover><title>Targets</title></cover>
              <front><preamble id="PRE"><heading>Preamble</heading></preamble></front>
              <body>
                <part id="PT1"><label>1</label><heading>One</heading>
                  <subpart id="SP1"><label>1</label><heading>Sub</heading>
                    <prov id="S1"><label>1</label><prov.body><para><text>
                      See <intref href="PT1">Part 1</intref>, <intref href="SP1">subpart 1</intref>,
                      <intref href="SCH1">Schedule 1</intref>, <intref href="H1">Part 1 of Schedule 1</intref>,
                      <intref href="G1">the amendments</intref>, <intref href="F1">form 1</intref>,
                      <intref href="PRE">the preamble</intref>, <intref href="PT2">Part 2</intref>
                      and <intref href="NOPE">nothing</intref>.
                    </text></para></prov.body></prov>
                  </subpart>
                </part>
                <part id="PT2" deletion-status="repealed"><label>2</label><heading>Two</heading></part>
              </body>
              <schedule.group>
                <schedule id="SCH1"><label>1</label><heading>Sch</heading>
                  <schedule.misc><head1 id="H1"><label>Part 1</label><heading>H</heading></head1></schedule.misc>
                </schedule>
                <schedule id="SCH2"><label>2</label><heading>Amendments</heading>
                  <schedule.amendments><schedule.amendments.group1 id="G1"><heading>G</heading>
                  </schedule.amendments.group1></schedule.amendments>
                </schedule>
                <schedule id="SCH3"><label>3</label><heading>Forms</heading>
                  <schedule.forms><form id="F1"><label>1</label><heading>Form</heading></form></schedule.forms>
                </schedule>
              </schedule.group>
            </act>
            """
        )
        index = CorpusIndex.build([document])
        resolved = resolve_instrument(document, index)
        self.assertEqual(
            [(ref["target"], ref["status"]) for ref in resolved["int_refs"]],
            [("PT1", "live"), ("SP1", "live"), ("SCH1", "live"), ("H1", "live"), ("G1", "live"),
             ("F1", "live"), ("PRE", "live"), ("PT2", "repealed"), ("NOPE", "absent")],
        )
        kinds = {target["id"]: target["kind"] for target in document["targets"]}
        self.assertEqual(kinds["H1"], "head1")
        self.assertEqual(kinds["G1"], "schedule.amendments.group1")
        self.assertTrue(next(t for t in document["targets"] if t["id"] == "G1")["host"])
        self.assertTrue(statuses_agree(resolved, document, index))

    def test_links_to_non_targets_and_quoted_text_are_findings_not_live(self):
        # AUDIT-2 item 1 (mutations M7-M10, and M9 for quoted and amending
        # text): indexing every id made these links resolve as live.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force">
              <cover><title>Targets</title></cover>
              <body>
                <prov id="S1"><label>1</label><prov.body><subprov><label>1</label><para><text>
                  See <intref href="R9" id="R1">a reference element</intref>,
                  <intref href="HN1" id="R2">a history note</intref>,
                  <intref href="DT1" id="R3">a defined term</intref>,
                  <intref href="Q5" id="R4">a quoted section</intref>,
                  <intref href="AM5" id="R5">an amending section</intref>,
                  <intref href="AG1" id="R6">an amendment group</intref>
                  and <intref href="S2" id="R9">section 2</intref>.
                </text></para></subprov>
                <subprov><label>2</label><para><text>
                  <def-para id="D1"><para><text><def-term id="DT1">thing</def-term> means a thing.</text></para></def-para>
                </text></para></subprov></prov.body>
                <history><history-note id="HN1"><amending-operation>inserted</amending-operation></history-note></history>
                </prov>
                <prov id="S2"><label>2</label><prov.body><para><text>Replace section 5 of the Other Act with:
                  <amend id="AMD"><prov id="AM5"><label>5</label><prov.body><para><text>New.</text></para></prov.body></prov></amend>
                </text></para></prov.body></prov>
                <prov id="S3"><label>3</label><prov.body><para><text>It read:</text>
                  <prov id="Q5" quote="1"><label>5</label><prov.body><para><text>Old.</text></para></prov.body></prov>
                </para></prov.body></prov>
              </body>
              <schedule.group><schedule id="SCH1"><label>1</label><heading>Amendments</heading>
                <schedule.amendments><schedule.amendments.group1 id="AG1"><heading>Part 1</heading>
                  <schedule.amendments.group2 id="AG2"><heading>Other Act</heading></schedule.amendments.group2>
                </schedule.amendments.group1></schedule.amendments>
              </schedule></schedule.group>
            </act>
            """
        )
        target_ids = {target["id"] for target in document["targets"]}
        self.assertTrue({"S1", "S2", "S3", "D1", "AM5", "Q5", "AG1", "AG2", "SCH1", "A"} <= target_ids)
        self.assertFalse({"R1", "R9", "HN1", "DT1", "AMD"} & target_ids)
        self.assertTrue({"R1", "R9", "HN1", "DT1", "AMD"} <= {item["id"] for item in document["non_targets"]})
        hosts = {target["id"]: target["host"] for target in document["targets"]}
        self.assertEqual((hosts["AM5"], hosts["Q5"], hosts["AG1"], hosts["AG2"]), (False, False, True, True))
        faults = defect_lists([document])
        self.assertEqual(
            [(row["target_id"], row["reason"]) for row in faults["dangling_refs"]],
            [
                ("R9", "href points at a non-target element (kind intref)"),
                ("HN1", "href points at a non-target element (kind history-note)"),
                ("DT1", "href points at a non-target element (kind def-term)"),
                ("Q5", "target is quoted/amending text"),
                ("AM5", "target is quoted/amending text"),
            ],
        )
        index = CorpusIndex.build([document])
        resolved = resolve_instrument(document, index)
        statuses = {ref["target"]: ref["status"] for ref in resolved["int_refs"]}
        self.assertEqual(statuses["AG1"], "live")
        self.assertEqual(statuses["S2"], "live")
        # The kernel's lists say the same: these ids are not host targets.
        self.assertEqual(
            [target for _, target in lean_faults(resolved)["int_dangling"]], ["R9", "HN1", "DT1", "Q5", "AM5"]
        )
        self.assertTrue(statuses_agree(resolved, document, index))
        # The same ids reached from another instrument by extref are findings too.
        other = parse(
            """<?xml version="1.0"?>
            <act id="B" stage="in-force"><cover><title>Other</title></cover><body>
              <prov id="B1"><label>1</label><prov.body><para><text>
                <extref href="HN1">a history note</extref>, <extref href="Q5">quoted text</extref>,
                <extref href="S2">section 2 of the Targets Act</extref>.
              </text></para></prov.body></prov></body></act>
            """
        )
        faults = defect_lists([document, other])
        external = [(row["target_id"], row["reason"], row["holder"])
                    for row in faults["dangling_refs"] if row["instrument_id"] == "B"]
        self.assertEqual(
            external,
            [
                ("HN1", "href points at a non-target element (kind history-note)", "A"),
                ("Q5", "target is quoted/amending text", "A"),
            ],
        )

    def test_references_nested_inside_a_reference_are_read(self):
        # Income Tax Act 2007 s CD 41(5) (real markup, ids kept): an intref
        # wraps inserted words that hold two more intrefs. Every version of
        # the parser before this one stopped at the outer element and lost
        # the reference to section RM 4.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force"><cover><title>Nested</title></cover><body>
            <prov id="DLM1512670"><label>CD 41</label><prov.body><subprov><label>5</label><para>
            <text>The refund is made despite <citation jurisdiction="nz"><intref href="DLM1520416"
            id="DLM1527141">sections <insertwords><citation jurisdiction="nz"><intref href="DLM1520416"
            id="LMS1591874">RM 2</intref> and <intref href="DLM1520420" id="LMS1591875">RM 4</intref>
            </citation></insertwords></intref></citation> (which relate to refunds of excess tax).</text>
            </para></subprov></prov.body></prov></body></act>
            """
        )
        self.assertEqual(
            [(ref["ref_id"], ref["href"]) for ref in document["refs"]],
            [("DLM1527141", "DLM1520416"), ("LMS1591874", "DLM1520416"), ("LMS1591875", "DLM1520420")],
        )
        # The reference elements' own ids are recorded, but they are not
        # reference targets (AUDIT-2 item 1).
        self.assertFalse({t["id"] for t in document["targets"]} & {"LMS1591874", "LMS1591875"})
        self.assertTrue({t["id"] for t in document["non_targets"]} >= {"LMS1591874", "LMS1591875"})

    def test_a_false_absent_claim_is_rejected_whatever_the_position(self):
        # AUDIT-1 A7: target S1 exists at index 0 but is claimed absent at an
        # out-of-range index. The check must search, not trust the position.
        document = parse(
            """<?xml version="1.0"?>
            <act id="P" stage="in-force">
              <cover><title>Probe</title></cover>
              <body>
                <prov id="S1"><label>1</label>
                  <prov.body><para><text>Text.</text></para></prov.body>
                </prov>
                <prov id="S2"><label>2</label>
                  <prov.body><para><text>See <intref href="S1">section 1</intref>.</text></para></prov.body>
                </prov>
              </body>
            </act>
            """
        )
        index = CorpusIndex.build([document])
        resolved = resolve_instrument(document, index)
        self.assertTrue(statuses_agree(resolved, document, index))
        forged = {**resolved, "int_refs": [{**resolved["int_refs"][0], "position": 99, "status": "absent"}]}
        self.assertFalse(statuses_agree(forged, document, index))
        wrong_hint = {**resolved, "int_refs": [{**resolved["int_refs"][0], "position": 1, "status": "live"}]}
        self.assertTrue(statuses_agree(wrong_hint, document, index))

    def test_reference_outside_the_corpus_is_unverified_not_dangling(self):
        host = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force">
              <cover><title>Host</title></cover>
              <body>
                <prov id="P1"><label>1</label>
                  <prov.body><para><text>
                    See <extref href="RMA-5" document="RMA">section 5 of an Act not in the corpus</extref>,
                    <extref href="B-1">a reference with no target document</extref>,
                    <extref href="X-7">a reference to an id no loaded Act holds</extref>,
                    and <extref href="B-9" document="B">a missing section of an Act in the corpus</extref>.
                  </text></para></prov.body>
                </prov>
              </body>
            </act>
            """
        )
        other = parse(
            """<?xml version="1.0"?>
            <act id="B" stage="in-force">
              <cover><title>Other</title></cover>
              <body>
                <prov id="B-1"><label>1</label>
                  <prov.body><para><text>Text.</text></para></prov.body>
                </prov>
              </body>
            </act>
            """
        )
        faults = defect_lists([host, other])
        # B-1 carries no document attribute (no real extref does): it is
        # found by its id in B and is not a fault (AUDIT-1 A3).
        self.assertEqual(
            [(row["target_id"], row["reason"], row["basis"]) for row in faults["dangling_refs"]],
            [("B-9", "absent-from-named-instrument", "document-attribute")],
        )
        # Without a corpus index the loaded instruments are the corpus, so
        # both ids are nowhere in it. RMA-5's instrument is named by its
        # document attribute; X-7's by nothing, so it is unresolved
        # (AUDIT-3 item 2).
        self.assertEqual(
            [(row["target_id"], row["document"], row["reason"], (row["named_instrument"] or {}).get("identifier"),
              row.get("unresolved", False)) for row in faults["external_unverified_refs"]],
            [
                ("RMA-5", "RMA", "target id nowhere in the corpus", "RMA", False),
                ("X-7", None, "target id nowhere in the corpus", None, True),
            ],
        )
        self.assertEqual(faults["summary"]["unresolved_external"], 1)
        self.assertIsNone(faults["corpus"]["index"])

    def test_a_title_word_does_not_make_real_legislation_synthetic(self):
        body = '<body><prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov></body>'
        real = (
            '<?xml version="1.0"?><act id="R" stage="in-force">'
            f"<cover><title>Synthetic Drugs (Control) Act 2030</title></cover>{body}</act>"
        )
        fixture = (
            '<?xml version="1.0"?>\n<!-- SYNTHETIC fixture. Not PCO output. -->\n'
            f'<act id="F" stage="in-force"><cover><title>Fixture</title></cover>{body}</act>'
        )
        self.assertEqual(parse_instrument(real, "r.xml")["classification"], "pco")
        self.assertEqual(parse_instrument(fixture, "f.xml")["classification"], "synthetic")

    def test_mixed_corpus_report_names_its_synthetic_instruments(self):
        def act(ident: str) -> str:
            return (
                f'<?xml version="1.0"?><act id="{ident}" stage="in-force"><cover><title>{ident}</title></cover>'
                '<body><prov id="S1"><label>1</label><prov.body><para><text>'
                '<intref href="NOPE">s 9</intref></text></para></prov.body></prov></body></act>'
            )

        real = parse_instrument(act("REAL"), "r.xml", classification="pco")
        fixture = parse_instrument(act("FIXTURE"), "f.xml", classification="synthetic")
        report = build_report([real, fixture])
        self.assertEqual(report["classification"], "mixed")
        self.assertEqual(report["synthetic_instruments"], ["FIXTURE"])
        self.assertIn("mixes synthetic fixtures with PCO data", report["notice"])
        self.assertIn("FIXTURE", report["notice"])
        self.assertIn("mixes synthetic fixtures with PCO data", render_markdown(report))
        self.assertEqual(build_report([real])["synthetic_instruments"], [])
        self.assertNotIn("synthetic", build_report([real])["notice"])
        self.assertIn("mixes synthetic fixtures with PCO data", _header([real, fixture]))
        self.assertNotIn("synthetic", _header([real]))

    def test_terminated_instrument_is_repealed(self):
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="reprint" terminated="spent">
              <cover><title>Old</title></cover>
              <body>
                <prov id="P1"><label>1</label>
                  <prov.body><para><text>Text.</text></para></prov.body>
                </prov>
              </body>
            </act>
            """
        )
        self.assertEqual(document["status"], "repealed")
        self.assertEqual(document["terminated"], "spent")
        self.assertEqual(document["provisions"][0]["status"], "live")

    def test_duplicate_labels_are_keyed_by_language_and_cascades_are_one_finding(self):
        # AUDIT-3 item 4, AUDIT-A2 addendum 5. Parallel Māori and English
        # texts number in parallel: not duplicates. A duplicated section
        # number makes its subsections collide too: one finding, with the
        # subsections under "cascade". A number reused after a repeal, and
        # paragraphs numbered afresh after a head6 "Alternative B", are told
        # apart.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force" xml:lang="en-NZ">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="M1" xml:lang="mi-NZ"><label>1</label><prov.body>
                  <subprov><label>1</label><para><text>Kupu.</text></para></subprov></prov.body></prov>
                <prov id="E1"><label>1</label><prov.body>
                  <subprov><label>1</label><para><text>Words.</text></para></subprov></prov.body></prov>
                <prov id="S5"><label>5</label><prov.body>
                  <subprov><label>1</label><para><text>A.</text>
                    <label-para><label>a</label><para><text>x</text></para></label-para></para></subprov>
                  <subprov><label>2</label><para><text>B.</text></para></subprov></prov.body></prov>
                <prov id="S5-DUP"><label>5</label><prov.body>
                  <subprov><label>1</label><para><text>C.</text>
                    <label-para><label>a</label><para><text>y</text></para></label-para></para></subprov>
                  <subprov><label>2</label><para><text>D.</text></para></subprov></prov.body></prov>
                <prov id="S7-OLD" deletion-status="repealed"><label>7</label><prov.body/></prov>
                <prov id="S7"><label>7</label><prov.body><para><text>New.</text></para></prov.body></prov>
              </body>
              <schedule.group><schedule id="SCH"><label>1</label><schedule.misc>
                <head2 id="ART"><label>Article XI</label></head2>
                <prov id="A1"><label>1.</label><prov.body><para><text>a</text></para></prov.body></prov>
                <head6 id="ALT-A"><heading>Alternative A</heading></head6>
                <prov id="A2"><label>2.</label><prov.body><para><text>b</text></para></prov.body></prov>
                <head6 id="ALT-B"><heading>Alternative B</heading></head6>
                <prov id="B2"><label>2.</label><prov.body><para><text>c</text></para></prov.body></prov>
              </schedule.misc></schedule></schedule.group>
            </act>
            """
        )
        rows = defect_lists([document])["duplicate_labels"]
        self.assertEqual(
            [(row["path"], row["lang"], row["ids"], row["kind"], row["cascade"]) for row in rows],
            [
                ("5", "en-NZ", ["S5", "S5-DUP"], "live", ["5/1", "5/1/a", "5/2"]),
                ("7", "en-NZ", ["S7-OLD", "S7"], "reused-after-repeal", []),
            ],
        )
        summary = defect_lists([document])["summary"]
        self.assertEqual(summary["duplicate_labels"], 2)
        self.assertEqual(summary["duplicate_labels_by_kind"],
                         {"live": 1, "reused-after-repeal": 1, "all-repealed": 0, "parallel-text": 0,
                          "alternatives": 0, "note-mark": 0, "unlabelled": 0})
        # head6 is a structural target like head1-head5.
        self.assertIn("ALT-B", {target["id"] for target in document["targets"]})

    def test_lists_restart_after_a_definition_and_under_a_new_lead_in(self):
        # AUDIT-3 item 4: the 21 "live" duplicate labels left in the pilot.
        # Income Tax Act 2007 s YA 1 puts a definition's (a), (b) after its
        # def-para, as siblings; the next definition's (a), (b) are a new
        # list. A later block with its own lead-in ("Policy 5: ...", RMA
        # Sch 3B) starts a new list; a block with no lead-in continues the
        # list before it (Privacy Act 2020 Sch 2), so an (a) repeated there
        # is still a duplicate.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force" xml:lang="en-NZ">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="D"><label>2</label><prov.body><subprov><para>
                  <text>In this Act,&#8212;</text>
                  <def-para id="T1"><para><text><def-term>alpha</def-term> means&#8212;</text></para></def-para>
                  <label-para><label>a</label><para><text>one</text></para></label-para>
                  <label-para><label>b</label><para><text>two</text></para></label-para>
                  <def-para id="T2"><para><text><def-term>beta</def-term> means&#8212;</text></para></def-para>
                  <label-para><label>a</label><para><text>three</text></para></label-para>
                  <label-para><label>b</label><para><text>four</text></para></label-para>
                </para></subprov></prov.body></prov>
              </body>
              <schedule.group><schedule id="SCH"><label>1</label><schedule.misc>
                <para><text>Policy 3:</text>
                  <label-para><label>a</label><para><text>x</text></para></label-para>
                  <label-para><label>b</label><para><text>y</text></para></label-para></para>
                <para><text>Policy 5:</text>
                  <label-para><label>a</label><para><text>z</text></para></label-para></para>
                <para><text/>
                  <label-para><label>b</label><para><text>w</text></para></label-para></para>
                <para><text/>
                  <label-para><label>a</label><para><text>again</text></para></label-para></para>
              </schedule.misc></schedule></schedule.group>
            </act>
            """
        )
        rows = defect_lists([document])["duplicate_labels"]
        # Only the (a) that a lead-in-less block repeats in the "Policy 5" list.
        self.assertEqual([(row["ctx"], row["path"]) for row in rows], [("sch1", "a")])
        self.assertEqual(len({tuple(p["scope"]) for p in document["provisions"] if p["ctx"] == "body" and p["label"] == "a"}), 2)

    def test_preamble_recitals_are_not_sections(self):
        # A preamble's recitals (1), (2) are not sections 1 and 2, and each
        # preamble-block numbers afresh (parallel English and Māori
        # versions, some without xml:lang: Mokomoko Act 2013). A section
        # number used twice in the body is still found.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force" xml:lang="en-NZ">
              <cover><title>Tiny</title></cover>
              <front><preamble id="PRE">
                <preamble-block id="PB1">
                  <subprov><label>1</label><para><text>Whereas.</text></para></subprov>
                  <subprov><label>2</label><para><text>And whereas.</text></para></subprov></preamble-block>
                <preamble-block id="PB2">
                  <subprov><label>1</label><para><text>I te mea.</text></para></subprov></preamble-block>
              </preamble></front>
              <body>
                <prov id="S1"><label>1</label><prov.body><para><text>Title.</text></para></prov.body></prov>
                <prov id="S2"><label>2</label><prov.body><para><text>Commencement.</text></para></prov.body></prov>
                <prov id="S2-AGAIN"><label>2</label><prov.body><para><text>Again.</text></para></prov.body></prov>
              </body>
            </act>
            """
        )
        rows = defect_lists([document])["duplicate_labels"]
        self.assertEqual([(row["path"], row["ids"]) for row in rows], [("2", ["S2", "S2-AGAIN"])])

    def test_untagged_parallel_text_is_reported_as_such(self):
        # AUDIT-A2 section 4: a Māori and an English text without xml:lang
        # number in parallel (Mokomoko Act 2013 ss 1-7, Ngati Porou Claims
        # Settlement Act 2012 s 7). Labels that run S then S again in one
        # container are "parallel-text", not live duplicates. A single
        # repeated number is not that shape.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force" xml:lang="en-NZ">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="T1"><label>1</label><prov.body><para><text>Taitara.</text></para></prov.body></prov>
                <prov id="T2"><label>2</label><prov.body><para><text>T&#299;matatanga.</text></para></prov.body></prov>
                <prov id="E1"><label>1</label><prov.body><para><text>Title.</text></para></prov.body></prov>
                <prov id="E2"><label>2</label><prov.body><para><text>Commencement.</text></para></prov.body></prov>
                <part id="P1"><label>1</label>
                <prov id="S7"><label>7</label><prov.body>
                  <subprov><label>1</label><para><text>A.</text></para></subprov>
                  <subprov><label>2</label><para><text>B.</text></para></subprov>
                  <subprov><label>2</label><para><text>C.</text></para></subprov></prov.body></prov>
                </part>
              </body>
            </act>
            """
        )
        lists = defect_lists([document])
        self.assertEqual(
            [(row["path"], row["ids"], row["kind"]) for row in lists["duplicate_labels"]],
            [("1", ["T1", "E1"], "parallel-text"), ("2", ["T2", "E2"], "parallel-text"), ("7/2", ["", ""], "live")],
        )
        self.assertEqual(lists["summary"]["duplicate_labels_by_kind"]["parallel-text"], 2)

    def test_parallel_text_needs_two_containers_of_one_status(self):
        # Queue 09 item 2 (cross-review of Astra 35b8fd4, bug 6). Two
        # containers that hold sections with the same run of labels are
        # possible parallel text only when their statuses are equal. Fisheries
        # Act 1996 Part 9A has a repealed subpart 1A beside a later live one,
        # with sections 186JA to 186JI in each: a repealed section beside a
        # later live section with the same label, so reused-after-repeal.
        # Controls: two live containers with one run (Mokomoko Act 2013 ss
        # 3-7) stay parallel text, and so do two repealed ones.
        def kinds(first: str, second: str) -> list[tuple[str, list[str], str]]:
            parts = []
            for number, status in enumerate((first, second)):
                attribute = f' deletion-status="{status}"' if status else ""
                sections = "".join(
                    f'<prov id="DLM{number}{label}"><label>186J{label}</label><prov.body><para><text>'
                    f"Text.</text></para></prov.body></prov>" for label in "AB")
                parts.append(f'<subpart id="DLM9{number}"{attribute}><label>1A</label>{sections}</subpart>')
            document = parse_instrument(f'<act id="DLM4"><body><part id="DLM8"><label>9A</label>{"".join(parts)}'
                                        "</part></body></act>", "4.xml", classification="pco")
            return [(row["path"], row["ids"], row["kind"]) for row in defect_lists([document])["duplicate_labels"]]

        def rows(kind: str) -> list[tuple[str, list[str], str]]:
            return [("186JA", ["DLM0A", "DLM1A"], kind), ("186JB", ["DLM0B", "DLM1B"], kind)]

        self.assertEqual(kinds("repealed", ""), rows("reused-after-repeal"))
        self.assertEqual(kinds("", "repealed"), rows("reused-after-repeal"))
        self.assertEqual(kinds("", ""), rows("parallel-text"))
        self.assertEqual(kinds("repealed", "repealed"), rows("parallel-text"))

    def test_two_versions_of_a_clause_with_or_between_are_alternatives(self):
        # Cross-review of Astra 9a9b678: Public Bodies Leases Act 1969 Sch 1
        # cl 17 is given twice, with a line reading only "or" between the
        # versions. That is a choice, not a duplicate number. "or" between
        # different numbers marks nothing, and a third copy with no "or"
        # before it keeps the group a live duplicate.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force" xml:lang="en-NZ">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="S1"><label>1</label><prov.body><para><text>A.</text>
                  <label-para><label>a</label><para><text>x</text></para></label-para>
                  <para><text>or</text></para>
                  <label-para><label>b</label><para><text>y</text></para></label-para></para></prov.body></prov>
                <prov id="S2"><label>2</label><prov.body><para><text>B.</text></para></prov.body></prov>
                <prov id="S2-DUP"><label>2</label><prov.body><para><text>C.</text></para></prov.body></prov>
                <para><text>or</text></para>
                <prov id="S2-ALT"><label>2</label><prov.body><para><text>D.</text></para></prov.body></prov>
              </body>
              <schedule.group><schedule id="SCH"><label>1</label><schedule.misc>
                <prov id="C17"><label>17</label><prov.body><para><text>Revert.</text></para></prov.body></prov>
                <para><text><emphasis style="italic"><emphasis style="bold">or</emphasis></emphasis></text></para>
                <prov id="C17-ALT"><label>17</label><prov.body><para><text>Compensate.</text></para></prov.body></prov>
              </schedule.misc></schedule></schedule.group>
            </act>
            """
        )
        marked = {prov["id"] for prov in document["provisions"] if prov.get("alternative")}
        self.assertEqual(marked, {"S2-ALT", "C17-ALT"})
        lists = defect_lists([document])
        self.assertEqual(
            [(row["ctx"], row["path"], row["ids"], row["kind"]) for row in lists["duplicate_labels"]],
            [("body", "2", ["S2", "S2-DUP", "S2-ALT"], "live"), ("sch1", "17", ["C17", "C17-ALT"], "alternatives")],
        )
        self.assertEqual(lists["summary"]["duplicate_labels_by_kind"]["alternatives"], 1)

    def test_astra_m27_to_m30_language_and_cascade(self):
        # The same documents as Astra's probes M27-M30 (codex/astra-tooling
        # tools/mutation/review.py): sections labelled 1 in English (en-NZ)
        # and Māori (mi-NZ), in the order given, run through the parser and
        # the duplicate check.
        def labels(languages, child=""):
            body = "".join(
                f'<prov id="DLM{number}" xml:lang="{lang}"><label>1</label>{child}</prov>'
                for number, lang in enumerate(languages, 41)
            )
            document = parse_instrument(f'<act id="DLM4"><body>{body}</body></act>', "4.xml", classification="pco")
            return defect_lists([document])["duplicate_labels"]

        en, mi = "en-NZ", "mi-NZ"
        # M27: a bilingual pair is not a duplicate.
        self.assertEqual(labels([en, mi]), [])
        self.assertEqual(labels([mi, en]), [])
        # M28: a same-language collision survives.
        self.assertEqual([row["ids"] for row in labels([mi, mi])], [["DLM41", "DLM42"]])
        self.assertEqual([row["ids"] for row in labels([en, en])], [["DLM41", "DLM42"]])
        # M29: a mixed triple isolates the two ids of one language, in any order.
        self.assertEqual([(row["ids"], row["lang"]) for row in labels([en, mi, en])], [(["DLM41", "DLM43"], en)])
        self.assertEqual([(row["ids"], row["lang"]) for row in labels([mi, en, mi])], [(["DLM41", "DLM43"], mi)])
        self.assertEqual([(row["ids"], row["lang"]) for row in labels([mi, en, en])], [(["DLM42", "DLM43"], en)])
        # M30: one parent collision with matching children counts once; the
        # children are its cascade.
        rows = labels([en, en], "<subprov><label>1</label></subprov>")
        self.assertEqual([(row["path"], row["kind"], row["cascade"]) for row in rows], [("1", "live", ["1/1"])])
        rows = labels([en, mi, en], "<subprov><label>1</label></subprov>")
        self.assertEqual([(row["ids"], row["cascade"]) for row in rows], [(["DLM41", "DLM43"], ["1/1"])])

    def test_astra_m35_to_m50_numbering_scope_controls(self):
        # Queue-04 addendum: Astra's numbering probes M35-M50 passed against
        # this pipeline, but its own suite did not have them. Each boundary
        # (head6, id-less heading, preamble, preamble block, definition,
        # lead-in) must keep alike labels apart, and its control, the same
        # document without the boundary, must still find the collision; the
        # parallel-text shape must hold in one parent and across Parts, and
        # break when one label differs. A scope change that drops a boundary,
        # or swallows a real collision, fails here.
        cases = astra_numbering_cases()
        self.assertEqual(len(cases), 16)
        for number, (body, expected) in enumerate(cases, 35):
            with self.subTest(probe=f"M{number}"):
                document = parse_instrument(f'<act id="DLM4"><body>{body}</body></act>', "4.xml", classification="pco")
                rows = defect_lists([document])["duplicate_labels"]
                self.assertEqual([(row["kind"], row["ids"]) for row in rows], expected)

    def test_note_marks_and_unlabelled_wrappers_are_not_list_numbers(self):
        # AUDIT-4 item 1, Astra's request 2 at fcf050a. A note mark ("*1",
        # "†3") or a checkbox used twice is not a number used twice, and nor
        # are two id-bearing wrappers with no label. Their groups stay listed,
        # under their own kinds, and are not live. A quoted number ("“1") is
        # still a number.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force" xml:lang="en-NZ">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="S1"><label>1</label><prov.body><para><text>Tick one:</text>
                  <label-para id="C1"><label>&#9633;</label><para><text>the patient</text></para></label-para>
                  <label-para id="C2"><label>&#9633;</label><para><text>the guardian</text></para></label-para>
                  <label-para id="N1"><label>*1</label><para><text>A notice is filed.</text></para></label-para>
                  <label-para id="N2"><label>*1</label><para><text>The time has expired.</text></para></label-para>
                  <label-para id="D1"><label>&#8224;3</label><para><text>x</text></para></label-para>
                  <label-para id="D2"><label>&#8224;3</label><para><text>y</text></para></label-para>
                  <label-para id="Q1"><label>&#8220;1</label><para><text>quoted</text></para></label-para>
                  <label-para id="Q2"><label>&#8220;1</label><para><text>quoted again</text></para></label-para>
                </para></prov.body></prov>
                <prov id="W1"><label/><prov.body><para><text>Wrapper.</text></para></prov.body></prov>
                <prov id="W2"><label/><prov.body><para><text>Wrapper.</text></para></prov.body></prov>
                <prov id="S2"><label>2</label><prov.body><para><text>A.</text></para></prov.body></prov>
                <prov id="S2-DUP"><label>2</label><prov.body><para><text>B.</text></para></prov.body></prov>
              </body>
            </act>
            """
        )
        lists = defect_lists([document])
        self.assertEqual(
            [(row["path"], row["ids"], row["kind"]) for row in lists["duplicate_labels"]],
            [
                ("1/□", ["C1", "C2"], "note-mark"),
                ("1/*1", ["N1", "N2"], "note-mark"),
                ("1/†3", ["D1", "D2"], "note-mark"),
                ("1/“1", ["Q1", "Q2"], "live"),
                ("", ["W1", "W2"], "unlabelled"),
                ("2", ["S2", "S2-DUP"], "live"),
            ],
        )
        by_kind = lists["summary"]["duplicate_labels_by_kind"]
        self.assertEqual((by_kind["live"], by_kind["note-mark"], by_kind["unlabelled"]), (2, 3, 1))
        # The wrappers are still reference targets.
        self.assertTrue({"W1", "W2"} <= {target["id"] for target in document["targets"]})

    def test_true_lower_level_collisions_stay_live_defects(self):
        # AUDIT-4 item 1 (queue-04 addendum): the note-mark and unlabelled
        # rules must not lose the true duplicates Astra confirmed by hand.
        # The shapes are copied from the corpus: Summary Proceedings Act
        # 1957 s 2(1), two paragraphs (jn) in one definition, inserted by two
        # different Acts; Family Court Act 1980 s 11(1)(gd); Charities Act
        # 2005 s 31(5), two subsections 5. Controls: the same label once in
        # each of two subsections, a single (jm), and a note mark used twice
        # at the same level, which is not live.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force" xml:lang="en-NZ">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="S2"><label>2</label><prov.body>
                  <subprov><label>1</label><para><text>In this Act,—</text>
                    <def-para id="DEF1"><para><text><def-term id="DT1">enactment</def-term> means—</text>
                      <label-para><label denominator="yes">jm</label><para><text>section 272 of the A Act; or</text></para></label-para>
                      <label-para><label denominator="yes">jn</label><para><text>section 279 of the B Act; or</text></para></label-para>
                      <label-para><label denominator="yes">jn</label><para><text>section 38C of the C Act; or</text></para></label-para>
                    </para></def-para>
                  </para></subprov>
                </prov.body></prov>
                <prov id="S11"><label>11</label><prov.body>
                  <subprov><label>1</label><para><text>The court may—</text>
                    <label-para><label>gd</label><para><text>make one order; or</text></para></label-para>
                    <label-para><label>gd</label><para><text>make another order.</text></para></label-para>
                  </para></subprov>
                  <subprov><label>2</label><para><text>It may also—</text>
                    <label-para><label>gd</label><para><text>adjourn.</text></para></label-para>
                    <label-para><label>*1</label><para><text>note one</text></para></label-para>
                    <label-para><label>*1</label><para><text>note two</text></para></label-para>
                  </para></subprov>
                </prov.body></prov>
                <prov id="S31"><label>31</label><prov.body>
                  <subprov><label>4</label><para><text>A.</text></para></subprov>
                  <subprov><label>5</label><para><text>B.</text></para></subprov>
                  <subprov><label>5</label><para><text>C.</text></para></subprov>
                </prov.body></prov>
              </body>
            </act>
            """
        )
        rows = defect_lists([document])["duplicate_labels"]
        self.assertEqual(
            [(row["path"], row["kind"]) for row in rows],
            [("2/1/jn", "live"), ("11/1/gd", "live"), ("11/2/*1", "note-mark"), ("31/5", "live")],
        )
        self.assertNotIn("2/1/jm", {row["path"] for row in rows})
        self.assertNotIn("11/2/gd", {row["path"] for row in rows})

    def test_lists_under_separate_unnumbered_subprovisions_are_separate(self):
        # Astra's request 3 at fcf050a, the negative control: two unnumbered
        # subprovisions that introduce separate (a), (b) lists ("Loans:",
        # "Powers:") are two lists, not one list numbered twice; so are the
        # subclauses of an unnumbered clause and the clauses after it. A
        # label repeated inside one unnumbered subprovision is still a
        # duplicate.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force" xml:lang="en-NZ">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="S5"><label>5</label><prov.body>
                  <subprov><label/><para><text>Loans:</text>
                    <label-para><label>a</label><para><text>one</text></para></label-para>
                    <label-para><label>b</label><para><text>two</text></para></label-para>
                  </para></subprov>
                  <subprov><label/><para><text>Powers:</text>
                    <label-para><label>a</label><para><text>three</text></para></label-para>
                    <label-para><label>b</label><para><text>four</text></para></label-para>
                    <label-para><label>b</label><para><text>five</text></para></label-para>
                  </para></subprov>
                </prov.body></prov>
                <prov id="S3"><label/><prov.body>
                  <subprov><label>2(1)</label><para><text>Old instruments.</text></para></subprov>
                  <subprov><label>2</label><para><text>Instrument includes an award.</text></para></subprov>
                </prov.body></prov>
                <prov id="S4"><label>2</label><prov.body><para><text>Intestacy.</text></para></prov.body></prov>
              </body>
            </act>
            """
        )
        rows = defect_lists([document])["duplicate_labels"]
        self.assertEqual([(row["path"], row["kind"]) for row in rows], [("5/b", "live")])
        self.assertEqual(rows[0]["cascade"], [])

    def test_insertwords_in_live_text_is_host_text(self):
        # AUDIT-4 item 6. In a consolidation, <insertwords> marks words a past
        # amendment inserted into live text: a reference in them is the
        # host's, checked and a Lean claim (9,204 of the 9,217 insertwords in
        # the 25 pilot Acts sit outside amend and quote). Astra's tooling at
        # 9a9b678 left them out; that was its bug. Inside <amend> the same
        # element is the amending text's words, not the host's.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="P1"><label>1</label><prov.body><para><text>
                  See <insertwords><intref href="P2">section 2</intref> and
                  <extref href="DLM999">section 9 of the Other Act</extref></insertwords>.
                </text></para></prov.body></prov>
                <prov id="P2"><label>2</label><prov.body><subprov><label>1</label><para>
                  <text>Section 5 of the Other Act is amended by inserting:</text>
                  <amend><para><text><insertwords><intref href="AMEND-ONLY">section 6</intref></insertwords></text></para></amend>
                </para></subprov></prov.body></prov>
              </body>
            </act>
            """
        )
        self.assertEqual(
            [(ref["kind"], ref["href"], ref["site"], ref["host"]) for ref in document["refs"]],
            [("intref", "P2", "body:1", True), ("extref", "DLM999", "body:1", True),
             ("intref", "AMEND-ONLY", "body:2/1", False)],
        )
        resolved = resolve_instrument(document)
        self.assertEqual([(ref["target"], ref["status"]) for ref in resolved["int_refs"]], [("P2", "live")])
        faults = defect_lists([document])
        self.assertEqual(faults["dangling_refs"], [])
        self.assertEqual([row["target_id"] for row in faults["external_unverified_refs"]], ["DLM999"])
        intrefs = faults["reference_counts"]["by_kind"]["intref"]
        self.assertEqual((intrefs["host"], intrefs["all"]), (1, 2))

    def test_references_outside_labelled_provisions_are_host_at_their_container(self):
        # Review N02, AUDIT-1 A6, AUDIT-3 item 1: a reference in a schedule's
        # empowering provision, a table cell or a heading is host text, sited
        # at that container; one inside quoted text there is not. A pageref
        # (a page link in a contents table) is counted on its own line, not
        # as a cross-reference.
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="P1"><label>1</label>
                  <prov.body><para><text>Text.</text></para></prov.body>
                </prov>
                <prov id="P2" deletion-status="repealed"><label>2</label>
                  <prov.body/>
                </prov>
              </body>
              <schedule.group>
                <schedule id="S1">
                  <label>1</label>
                  <empowering-prov><citation><intref href="P2">s 2</intref></citation></empowering-prov>
                  <heading>Things</heading>
                  <schedule.misc>
                    <head1 id="H1"><label>Part A</label>
                      <para><text><citation><intref href="P1">s 1</intref></citation></text></para>
                    </head1>
                    <para><table id="T1"><tgroup><tbody><row>
                      <entry><intref href="GONE">s 9</intref></entry>
                      <entry><pageref href="H1" id="PG1"/></entry>
                    </row></tbody></tgroup></table></para>
                    <para quote="1"><text><intref href="QUOTED-GONE">s 8</intref></text></para>
                  </schedule.misc>
                </schedule>
                <schedule id="S2" deletion-status="repealed">
                  <label>2</label>
                  <empowering-prov><citation><intref href="P2">s 2</intref></citation></empowering-prov>
                  <heading>Repealed with section 2</heading>
                </schedule>
              </schedule.group>
            </act>
            """
        )
        sites = [(ref["kind"], ref["href"], ref["site"], ref["host"]) for ref in document["refs"]]
        self.assertEqual(
            sites,
            [
                ("intref", "P2", "sch1#empowering-prov", True),
                ("intref", "P1", "sch1#head1", True),
                ("intref", "GONE", "sch1#entry", True),
                ("pageref", "H1", "sch1#entry", True),
                ("intref", "QUOTED-GONE", "sch1#schedule.misc", False),
                ("intref", "P2", "sch2#empowering-prov", True),
            ],
        )
        faults = defect_lists([document])
        # AUDIT-A2 addendum 2: each row says whether it cites from live text
        # or from inside a repealed provision or schedule.
        self.assertEqual(
            [(row["site"], row["target_id"], row["site_status"]) for row in faults["repealed_provision_refs"]],
            [("sch1#empowering-prov", "P2", "live"), ("sch2#empowering-prov", "P2", "repealed")],
        )
        self.assertEqual(faults["summary"]["by_site_status"]["repealed_provision_refs"], {"live": 1, "repealed": 1})
        self.assertEqual([(row["site"], row["target_id"], row["reason"]) for row in faults["dangling_refs"]],
                         [("sch1#entry", "GONE", "absent")])
        counts = faults["reference_counts"]
        self.assertEqual(counts["by_kind"]["intref"]["host"], 4)
        self.assertEqual(counts["by_kind"]["intref"]["all"], 5)
        self.assertEqual(counts["by_kind"]["pageref"]["host"], 1)
        self.assertEqual(counts["by_kind"]["pageref"]["role"], "navigation")
        self.assertEqual(counts["host_cross_references"], 4)
        # AUDIT-4 item 7: every count also over live sites only. Schedule 2
        # is repealed, so its empowering provision's intref is left out.
        self.assertEqual(counts["by_kind"]["intref"]["host_live_site"], 3)
        self.assertEqual(counts["host_cross_references_live_site"], 3)
        live = faults["summary"]["live_sites"]
        self.assertEqual((live["repealed_provision_refs"], faults["summary"]["repealed_provision_refs"]), (1, 2))
        self.assertEqual(live["dangling_refs"], 1)
        self.assertEqual(live["references_with_findings"], 2)
        self.assertEqual(live["by_reference_kind"]["repealed_provision_refs"], {"internal": 1})


if __name__ == "__main__":
    unittest.main()
