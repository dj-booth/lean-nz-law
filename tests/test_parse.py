"""Parser checks that do not need the whole fixture corpus."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from nzlaw.faults import corpus_indexes, defect_lists, resolve_instrument, statuses_agree  # noqa: E402
from nzlaw.parse_xml import parse_instrument  # noqa: E402
from nzlaw.generate import _header  # noqa: E402
from nzlaw.report import build_report, render_markdown  # noqa: E402


def parse(xml: str) -> dict:
    return parse_instrument(xml, "inline.xml", classification="synthetic")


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
        rows_i, rows_p = corpus_indexes([document])
        resolved = resolve_instrument(document, rows_i, rows_p)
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

    def test_unknown_deletion_status_counts_as_repealed(self):
        document = parse(
            """<?xml version="1.0"?>
            <act id="A" stage="in-force">
              <cover><title>Tiny</title></cover>
              <body>
                <prov id="P1" deletion-status="withdrawn"><label>1</label>
                  <prov.body><para><text>Gone.</text></para></prov.body>
                </prov>
              </body>
            </act>
            """
        )
        self.assertEqual(document["provisions"][0]["status"], "repealed")
        self.assertEqual(document["provisions"][0]["deletion_status"], "withdrawn")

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
        rows_i, rows_p = corpus_indexes([document])
        resolved = resolve_instrument(document, rows_i, rows_p)
        self.assertEqual([(ref["target"], ref["status"]) for ref in resolved["int_refs"]], [("", "absent")])
        self.assertEqual(
            [(ref["instr_status"], ref["prov_status"]) for ref in resolved["ext_refs"]],
            [("absent", "absent")],
        )
        faults = defect_lists([document])
        self.assertEqual([row["reason"] for row in faults["dangling_refs"]], ["absent"])
        self.assertEqual([row["reason"] for row in faults["external_unverified_refs"]], ["no-target-document"])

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
        rows_i, rows_p = corpus_indexes([document])
        resolved = resolve_instrument(document, rows_i, rows_p)
        self.assertTrue(statuses_agree(resolved, document, rows_i, rows_p))
        forged = {**resolved, "int_refs": [{**resolved["int_refs"][0], "position": 99, "status": "absent"}]}
        self.assertFalse(statuses_agree(forged, document, rows_i, rows_p))
        wrong_hint = {**resolved, "int_refs": [{**resolved["int_refs"][0], "position": 1, "status": "live"}]}
        self.assertTrue(statuses_agree(wrong_hint, document, rows_i, rows_p))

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
        self.assertEqual(
            [(row["target_id"], row["reason"]) for row in faults["dangling_refs"]],
            [("B-9", "provision-absent")],
        )
        self.assertEqual(
            [(row["target_id"], row["document"], row["reason"]) for row in faults["external_unverified_refs"]],
            [("RMA-5", "RMA", "instrument-not-in-corpus"), ("B-1", None, "no-target-document")],
        )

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


if __name__ == "__main__":
    unittest.main()
