"""Act citations, defined-term links and amendment links (AUDIT-3 item 5).

M6: an Act citation (``leg-title``) whose href is no instrument.
M12: a defined-term link (``term``) whose href is no definition.
M13: a history note's amending-provision link that its note contradicts.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from nzlaw.corpus import CorpusIds, identifier_series, identifier_work_id  # noqa: E402
from nzlaw.faults import (  # noqa: E402
    AMEND_NAMED_OUTSIDE,
    AMEND_RESOLVED,
    AMEND_TITLE_OUTSIDE,
    AMEND_UNNAMED,
    IN_UNLOADED_INSTRUMENT,
    NOWHERE,
    TERM_IN_ANOTHER,
    CorpusIndex,
    defect_lists,
    lean_ext_refs,
    lean_faults,
    TITLE_ROUTE,
    resolve_instrument,
    statuses_agree,
)
from nzlaw.parse_xml import note_identifiers, parse_instrument  # noqa: E402

# A principal Act that cites other Acts by title, uses defined terms, and
# carries history notes.
CITING = """<?xml version="1.0"?>
<act id="DLM100" stage="in-force" act.no="3" year="2010"><cover><title>Citing Act 2010</title></cover><body>
  <prov id="DLM101"><label>1</label><prov.body><para><text>
    This Act is the <leg-title href="DLM100">Citing Act 2010</leg-title>. See the
    <leg-title href="DLM200">Other Act 2001</leg-title>, the <leg-title href="DLM300">Old Act 1990</leg-title>,
    the <leg-title href="DLM201">Other Act 2001</leg-title>, the <leg-title href="DLM999">Gone Act 1950</leg-title>
    and the <leg-title href="AUDITFAKE1">Fake Act</leg-title>.
  </text></para></prov.body>
    <notes><history>
      <history-note id="DLM150"><amended-provision>Section 1</amended-provision>: <amending-operation>amended</amending-operation>,
        on <amendment-date>1 May 2011</amendment-date>, by <amending-provision href="DLM201" id="DLM151">section 1</amending-provision>
        of the <amending-leg>Other Act 2001</amending-leg> (2001 No 7).</history-note>
      <history-note id="DLM152"><amended-provision>Section 1</amended-provision>: <amending-operation>amended</amending-operation>,
        on <amendment-date>1 May 2012</amendment-date>, by <amending-provision href="DLM209" id="DLM153">section 9</amending-provision>
        of the <amending-leg>Other Act 2001</amending-leg> (2001 No 7).</history-note>
      <history-note id="DLM154"><amended-provision>Section 1</amended-provision>: <amending-operation>amended</amending-operation>,
        on <amendment-date>1 May 2013</amendment-date>, by <amending-provision href="DLM201" id="DLM155">section 1</amending-provision>
        of the <amending-leg>Other Act 2001</amending-leg> (2002 No 1).</history-note>
      <history-note id="DLM156"><amended-provision>Section 1</amended-provision>: <amending-operation>amended</amending-operation>,
        on <amendment-date>1 May 2014</amendment-date>, by <amending-provision href="DLM888" id="DLM157">section 4</amending-provision>
        of the <amending-leg>Gone Amendment Act 1999</amending-leg> (1999 No 5).</history-note>
      <history-note id="DLM158"><amended-provision>Section 1</amended-provision>: <amending-operation>amended</amending-operation>,
        on <amendment-date>1 May 2015</amendment-date>, by <amending-provision href="DLM889" id="DLM159">section 5</amending-provision>
        of the <amending-leg>Mutation Act 2001</amending-leg>.</history-note>
    </history></notes>
  </prov>
  <prov id="DLM102"><label>2</label><prov.body><para><text>In this Act,—</text>
    <def-para id="DLM103"><para><text><def-term id="DLM104">widget</def-term> means a thing</text></para></def-para>
    <def-para id="DLM105" deletion-status="repealed"><para><text><def-term id="DLM106">gadget</def-term> means [Repealed]</text></para></def-para>
  </para></prov.body></prov>
  <prov id="DLM107"><label>3</label><prov.body><para><text>
    A <term href="DLM104">widget</term>, a <term href="DLM103">widget</term>, a <term href="DLM106">gadget</term>,
    a <term href="DLM777">sprocket</term>, a <term href="DLM101">section</term>
    and a <term href="DLM204">gizmo</term>.
  </text></para></prov.body></prov>
</body></act>
"""
OTHER = """<?xml version="1.0"?>
<act id="DLM200" stage="in-force" act.no="7" year="2001"><cover><title>Other Act 2001</title></cover><body>
  <prov id="DLM201"><label>1</label><prov.body><para><text>In this Act,—</text>
    <def-para id="DLM203"><para><text><def-term id="DLM204">gizmo</def-term> means a device</text></para></def-para>
  </para></prov.body></prov>
</body></act>
"""
OLD = """<?xml version="1.0"?>
<act id="DLM300" stage="in-force" date.terminated="2005-01-01"><cover><title>Old Act 1990</title></cover><body>
  <prov id="DLM301"><label>1</label><prov.body><para><text>Gone.</text></para></prov.body></prov>
</body></act>
"""
# An amending Act's "Principal Act" section, shaped like the Hazardous
# Substances and New Organisms Amendment Act 2011 s 3: its text and its
# amends-note each cite the enactment it amends in an amending-provision.
AMENDING = """<?xml version="1.0"?>
<act id="DLM500" stage="in-force" act.no="16" year="2011"><cover><title>Other Amendment Act 2011</title></cover><body>
  <prov id="DLM503"><label>3</label><heading>Principal Act</heading><prov.body><subprov><para><text>This Act
    amends the <citation><amending-provision href="DLM200">Other Act 2001</amending-provision></citation>.</text>
  </para></subprov></prov.body>
  <notes><amends-note><amends-effective><authority>OIC SR 2011/194</authority><date>2011-07-01</date>
    </amends-effective><amends-affect><citation><amending-provision href="DLM200">Other Act 2001</amending-provision>
    </citation></amends-affect></amends-note></notes></prov>
</body></act>
"""


def parse(text: str, name: str) -> dict:
    return parse_instrument(text, name, classification="pco")


def titled_act(root: str, title: str) -> str:
    """An Act with root id ``root``, one section ``root`` + "1", and ``title``."""

    return (OLD.replace('id="DLM300"', f'id="{root}"').replace('"DLM301"', f'"{root}1"')
            .replace("Old Act 1990", title).replace(' date.terminated="2005-01-01"', ""))


def work(work_id: str, title: str) -> dict:
    """A manifest row."""

    return {"work_id": work_id, "title": title, "status": "in force"}


BASE_WORKS = [work("act_public_2010_3", "Citing Act 2010"), work("act_public_2001_7", "Other Act 2001"),
              work("act_public_1990_9", "Old Act 1990")]


def corpus_of(files: list[tuple[str, str]], manifest: list[dict] | None) -> CorpusIds:
    """A corpus index of ``files`` (name, XML), built with ``manifest`` rows."""

    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for file_name, body in files:
            (root / file_name).write_text(body, encoding="utf-8")
        path = None
        if manifest is not None:
            path = root / "manifest.jsonl"
            path.write_text("".join(json.dumps(row) + "\n" for row in manifest), encoding="utf-8")
        return CorpusIds.build(sorted(root.glob("*.xml")), root=root, manifest=path)


class LinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.citing = parse(CITING, "act_public_2010_3_en_2020-01-01.xml")
        cls.other = parse(OTHER, "act_public_2001_7_en_2020-01-01.xml")
        cls.old = parse(OLD, "act_public_1990_9_en_2005-01-01.xml")
        cls.docs = [cls.citing, cls.other, cls.old]
        cls.lists = defect_lists(cls.docs)
        cls.index = CorpusIndex.build(cls.docs)
        cls.resolved = resolve_instrument(cls.citing, cls.index)

    def rows(self, name: str, scope: str) -> dict:
        return {row["target_id"]: row for row in self.lists[name] if row["scope"] == scope}

    def test_m6_act_citations_resolve_like_external_references(self):
        # A root id of a loaded instrument is a Lean claim, the citing Act's
        # own included; a repealed instrument is a finding.
        claims = {ref["href"]: ref for ref in lean_ext_refs(self.resolved) if ref["kind"] == "leg-title"}
        self.assertEqual(set(claims), {"DLM100", "DLM200", "DLM300", "DLM201"})
        self.assertEqual(claims["DLM300"]["instr_status"], "repealed")
        self.assertEqual(lean_faults(self.resolved)["ext_repealed_instr"], [["body:1", "DLM300"]])
        self.assertTrue(statuses_agree(self.resolved, self.citing, self.index))
        self.assertEqual(set(self.rows("repealed_instrument_refs", "act-citation")), {"DLM300"})
        # A citation whose href is a provision, not an instrument root.
        mismatch = self.rows("type_mismatch_refs", "act-citation")
        self.assertEqual(set(mismatch), {"DLM201"})
        self.assertEqual(mismatch["DLM201"]["reason"], "act citation points at a prov element, not an instrument")
        # Nowhere: unverified, not dangling. Without a corpus index, "nowhere"
        # only means "in no loaded instrument", so an href that is not
        # DLM/LMS-shaped is unverified too (a real root id can be
        # BILL-SCDRAFT-7242).
        unverified = self.rows("external_unverified_refs", "act-citation")
        self.assertEqual(unverified["DLM999"]["reason"], NOWHERE)
        self.assertEqual((unverified["AUDITFAKE1"]["reason"], unverified["AUDITFAKE1"]["id_shape"]), (NOWHERE, "other"))
        self.assertEqual(self.rows("dangling_refs", "act-citation"), {})
        # The self-citation is neither a type mismatch nor any other finding.
        for name in ("dangling_refs", "type_mismatch_refs", "repealed_instrument_refs", "external_unverified_refs"):
            self.assertNotIn("DLM100", self.rows(name, "act-citation"))
        self.assertEqual(self.lists["summary"]["by_reference_kind"]["external_unverified_refs"], {"act-citation": 2})

    def test_m6_with_a_corpus_index_a_malformed_href_is_dangling(self):
        # With the whole corpus indexed, an href that no corpus file carries
        # and that is not DLM/LMS-shaped is dangling (M6), while a corpus
        # Act whose root id really is BILL-SCDRAFT-7242 is found, not flagged.
        draft = OLD.replace('id="DLM300"', 'id="BILL-SCDRAFT-7242"').replace('"DLM301"', '"DLM311"')
        citing = CITING.replace('href="DLM999"', 'href="BILL-SCDRAFT-7242"')
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in (("act_public_2010_3_en_x.xml", citing), ("act_public_2001_7_en_x.xml", OTHER),
                               ("act_public_1990_9_en_x.xml", OLD), ("act_public_2009_8_en_x.xml", draft)):
                (root / name).write_text(text, encoding="utf-8")
            corpus = CorpusIds.build(sorted(root.glob("*.xml")), root=root)
        loaded = [parse(citing, "act_public_2010_3_en_x.xml"), self.other, self.old]
        lists = defect_lists(loaded, corpus)
        dangling = {row["target_id"]: row["reason"] for row in lists["dangling_refs"] if row["scope"] == "act-citation"}
        self.assertEqual(dangling, {"AUDITFAKE1": "malformed-href"})
        unverified = {row["target_id"]: row for row in lists["external_unverified_refs"]}
        self.assertEqual(unverified["BILL-SCDRAFT-7242"]["reason"], IN_UNLOADED_INSTRUMENT)
        self.assertEqual(unverified["BILL-SCDRAFT-7242"]["holder_element"]["kind"], "act")

    def test_m12_defined_term_links(self):
        rows = self.rows("defined_term_faults", "defined-term")
        self.assertEqual(
            {target: row["reason"] for target, row in rows.items()},
            {
                "DLM106": "repealed definition",
                "DLM777": "absent",
                "DLM101": "term link points at a prov element, not a definition",
                "DLM204": TERM_IN_ANOTHER,
            },
        )
        self.assertEqual(rows["DLM204"]["holder"], "DLM200")
        # A link to the def-term and a link to its def-para are both live.
        live = {ref["target"] for ref in self.resolved["term_refs"] if ref["status"] == "live"}
        self.assertEqual(live, {"DLM104", "DLM103"})
        self.assertEqual(self.lists["summary"]["defined_term_faults"], 4)

    def test_m13_amendment_links_are_checked_against_their_note(self):
        rows = {(row["target_id"], row["note_identifier"]): row["reason"] for row in self.lists["amendment_faults"]}
        self.assertEqual(
            rows,
            {
                ("DLM209", "Act 2001 No 7"):
                    "dangling: the instrument the note names is loaded and carries no element with this id",
                ("DLM201", "Act 2002 No 1"): "the note names Act 2002 No 1, but its link's target is in act_public_2001_7",
            },
        )
        outcomes = self.lists["amendment_chains"]["outcomes"]
        self.assertEqual(outcomes[AMEND_RESOLVED], 1)
        self.assertEqual(outcomes[AMEND_NAMED_OUTSIDE], 1)
        self.assertEqual(outcomes[AMEND_UNNAMED], 1)
        self.assertEqual(self.lists["amendment_chains"]["links"], 5)
        self.assertEqual(self.lists["summary"]["amendment_faults"], 2)

    def test_an_amends_note_link_is_not_read_as_a_history_link(self):
        # Queue 09 item 3 (AUDIT-7; queue 06 item 5's 24 links). The history
        # block also holds amends-notes, whose amending-provision cites the
        # enactment the instrument amends. It was read as a history note's
        # link that names nothing, and counted as resolved.
        amending = parse(AMENDING, "act_public_2011_16_en_2011-07-01.xml")
        refs = [(ref["block"], ref["in_history_note"]) for ref in amending["refs"]
                if ref["kind"] == "amending-provision"]
        self.assertEqual(refs, [("operative", False), ("history", False)])
        lists = defect_lists([amending, self.other])
        chains = lists["amendment_chains"]
        self.assertEqual((chains["links"], chains["outside_history_notes"]), (0, 1))
        self.assertEqual(chains["named_by"], {"identifier": 0, "cited root": 0, TITLE_ROUTE: 0, "nothing": 0})
        self.assertEqual(lists["amendment_faults"], [])
        # Control: a history note's link is marked and read as before.
        self.assertTrue(all(ref["in_history_note"] for ref in self.citing["refs"]
                            if ref["kind"] == "amending-provision"))
        self.assertEqual((self.lists["amendment_chains"]["links"],
                          self.lists["amendment_chains"]["outside_history_notes"]), (5, 0))

    def test_amendment_link_without_its_named_instrument_is_not_a_fault(self):
        # With the named Act not loaded and no corpus index, a link to an id
        # no loaded instrument carries cannot be checked.
        lists = defect_lists([self.citing, self.old])
        reasons = {row["target_id"]: row["reason"] for row in lists["amendment_faults"]}
        self.assertEqual(reasons, {})
        self.assertEqual(lists["amendment_chains"]["outcomes"][AMEND_NAMED_OUTSIDE], 4)

    def test_m13_a_note_with_no_identifier_is_named_by_structure_only(self):
        # AUDIT-5 item 5, Astra's M13 probe: the note DLM158 links DLM889
        # "of the Mutation Act 2001" and carries no "(2001 No N)". Without a
        # corpus index built with the manifest, the amending-leg's title names
        # nothing (the title route, queue 09 item 6, is tested below), and the
        # link is counted as unnamed.
        mutation = parse(OLD.replace('id="DLM300"', 'id="DLM400"').replace('"DLM301"', '"DLM401"')
                         .replace("Old Act 1990", "Mutation Act 2001").replace(' date.terminated="2005-01-01"', ""),
                         "act_public_2001_99_en_2020-01-01.xml")
        lists = defect_lists([self.citing, self.other, self.old, mutation])
        self.assertNotIn("DLM889", {row["target_id"] for row in lists["amendment_faults"]})
        chains = lists["amendment_chains"]
        self.assertEqual(chains["named_by"], {"identifier": 4, "cited root": 0, TITLE_ROUTE: 0, "nothing": 1})
        self.assertEqual(chains["outcomes"][AMEND_UNNAMED], 1)
        # A leg-title in the note whose href is the Mutation Act's root id
        # names it: structure. It has no element DLM889, so the link dangles.
        leg = "<amending-leg>Mutation Act 2001</amending-leg>."
        linked = CITING.replace(leg, '<amending-leg><leg-title href="DLM400">Mutation Act 2001</leg-title>'
                                     "</amending-leg>.")
        cited = parse(linked, "act_public_2010_3_en_2020-01-01.xml")
        lists = defect_lists([cited, self.other, self.old, mutation])
        row, = [row for row in lists["amendment_faults"] if row["target_id"] == "DLM889"]
        self.assertEqual(row["reason"],
                         "dangling: the instrument the note names is loaded and carries no element with this id")
        self.assertEqual((row["named_by"], row["note_cited_root"], row["note_identifier"], row["named_work_id"]),
                         ("cited root", "DLM400", None, "act_public_2001_99"))
        self.assertEqual(lists["amendment_chains"]["named_by"],
                         {"identifier": 4, "cited root": 1, TITLE_ROUTE: 0, "nothing": 0})
        # A citation's href does the same.
        in_citation = parse(CITING.replace(leg, '<amending-leg><citation><extref href="DLM400">Mutation Act '
                                                "2001</extref></citation></amending-leg>."),
                            "act_public_2010_3_en_2020-01-01.xml")
        lists = defect_lists([in_citation, self.other, self.old, mutation])
        self.assertIn("DLM889", {row["target_id"] for row in lists["amendment_faults"]})
        # Control: the same note linking an element the Mutation Act has.
        fixed = parse(linked.replace('href="DLM889"', 'href="DLM401"'), "act_public_2010_3_en_2020-01-01.xml")
        lists = defect_lists([fixed, self.other, self.old, mutation])
        self.assertNotIn("DLM401", {row["target_id"] for row in lists["amendment_faults"]})
        self.assertEqual(lists["amendment_chains"]["outcomes"][AMEND_RESOLVED], 2)
        # Control: root ids of two instruments name neither.
        two = parse(linked.replace("Mutation Act 2001</leg-title>",
                                   'Mutation Act 2001</leg-title> and <leg-title href="DLM200">Other Act 2001'
                                   "</leg-title>"), "act_public_2010_3_en_2020-01-01.xml")
        lists = defect_lists([two, self.other, self.old, mutation])
        self.assertNotIn("DLM889", {row["target_id"] for row in lists["amendment_faults"]})
        self.assertEqual(lists["amendment_chains"]["outcomes"][AMEND_UNNAMED], 1)
        # Control: an href that is no root id names nothing.
        not_root = parse(linked.replace('leg-title href="DLM400"', 'leg-title href="DLM401"'),
                         "act_public_2010_3_en_2020-01-01.xml")
        lists = defect_lists([not_root, self.other, self.old, mutation])
        self.assertEqual(lists["amendment_chains"]["named_by"],
                         {"identifier": 4, "cited root": 0, TITLE_ROUTE: 0, "nothing": 1})
        # A note with an identifier is named by it, whatever root it links.
        both = parse(CITING.replace("<amending-leg>Other Act 2001</amending-leg> (2001 No 7).</history-note>\n"
                                    '      <history-note id="DLM152">',
                                    '<amending-leg><leg-title href="DLM400">Other Act 2001</leg-title></amending-leg>'
                                    ' (2001 No 7).</history-note>\n      <history-note id="DLM152">'),
                     "act_public_2010_3_en_2020-01-01.xml")
        lists = defect_lists([both, self.other, self.old, mutation])
        self.assertEqual(lists["amendment_chains"]["named_by"]["identifier"], 4)
        self.assertNotIn("DLM201", {row["target_id"] for row in lists["amendment_faults"]
                                    if row.get("note_identifier") == "Act 2001 No 7"})

    def test_the_title_route_names_only_a_title_one_manifest_work_has(self):
        # Queue 09 item 6 (the parent decision of 2026-12-15 on M13; AUDIT-6
        # discrepancy 1). The three cases the brief names stay unnamed, each
        # with the titled instruments loaded and in a corpus index built with
        # the manifest. Controls: the link's target in the titled Act
        # resolves and still names nothing.
        leg = "<amending-leg>Mutation Act 2001</amending-leg>."
        cases = {
            "two amending-leg titles in one note": (
                CITING.replace(leg, "<amending-leg>Mutation Act 2001</amending-leg> and the "
                                    "<amending-leg>Other Act 2001</amending-leg>."),
                [("act_public_2001_99_en_x.xml", titled_act("DLM400", "Mutation Act 2001"))],
                [work("act_public_2001_99", "Mutation Act 2001")]),
            "a title two manifest instruments share": (
                CITING,
                [("act_public_2001_99_en_x.xml", titled_act("DLM400", "Mutation Act 2001"))],
                [work("act_public_2001_99", "Mutation Act 2001"), work("act_public_2001_98", "Mutation Act 2001")]),
            "a title that is a corpus instrument of another year": (
                CITING,
                [("act_public_2002_99_en_x.xml", titled_act("DLM400", "Mutation Act 2002"))],
                [work("act_public_2002_99", "Mutation Act 2002")]),
        }
        for name, (citing_text, extra, works) in cases.items():
            for target in ("DLM889", "DLM4001"):
                with self.subTest(case=name, target=target):
                    files = [("act_public_2010_3_en_x.xml", citing_text.replace('href="DLM889"', f'href="{target}"')),
                             ("act_public_2001_7_en_x.xml", OTHER), ("act_public_1990_9_en_x.xml", OLD)] + extra
                    corpus = corpus_of(files, BASE_WORKS + works)
                    loaded = [parse(body, file_name) for file_name, body in files]
                    for lists in (defect_lists(loaded), defect_lists(loaded, corpus)):
                        chains = lists["amendment_chains"]
                        self.assertEqual(chains["named_by"],
                                         {"identifier": 4, "cited root": 0, TITLE_ROUTE: 0, "nothing": 1})
                        self.assertNotIn(target, {row["target_id"] for row in lists["amendment_faults"]})
                        if target == "DLM889":
                            # Nowhere, and the note names no single instrument.
                            self.assertEqual(chains["outcomes"][AMEND_UNNAMED], 1)
                        else:
                            self.assertEqual(chains["outcomes"][AMEND_UNNAMED], 0)
                            self.assertEqual(chains["outcomes"][AMEND_RESOLVED], 2)

    def test_the_title_route_is_its_own_category(self):
        # Queue 09 item 6. The M13 note (DLM158: "section 5 of the Mutation
        # Act 2001", no identifier) has one amending-leg title, and exactly one
        # manifest work has it. It names that work, under its own name in
        # named_by, by_series and the outcomes, never as an identifier match.
        mutation = ("act_public_2001_99_en_x.xml", titled_act("DLM400", "Mutation Act 2001"))
        works = BASE_WORKS + [work("act_public_2001_99", "Mutation Act 2001")]

        def run(target: str, titled_in_corpus: bool = True, manifest: bool = True) -> dict:
            files = [("act_public_2010_3_en_x.xml", CITING.replace('href="DLM889"', f'href="{target}"')),
                     ("act_public_2001_7_en_x.xml", OTHER), ("act_public_1990_9_en_x.xml", OLD)]
            files += [mutation] if titled_in_corpus else []
            corpus = corpus_of(files, works if manifest else None)
            return defect_lists([parse(body, file_name) for file_name, body in files], corpus)

        identifier_series_counts = self.lists["amendment_chains"]["by_series"]["Act"]
        # The link's target is in the titled Act: resolved, named by its title.
        chains = run("DLM4001")["amendment_chains"]
        self.assertEqual(chains["named_by"], {"identifier": 4, "cited root": 0, TITLE_ROUTE: 1, "nothing": 0})
        self.assertEqual(chains["by_series"][TITLE_ROUTE]["resolved"], 1)
        self.assertNotIn("nothing", chains["by_series"])
        self.assertEqual(chains["by_series"]["Act"], identifier_series_counts)
        # M13: the titled Act is loaded and has no element DLM889. Dangling,
        # a fault named by the title.
        lists = run("DLM889")
        row, = [row for row in lists["amendment_faults"] if row["target_id"] == "DLM889"]
        self.assertEqual(row["reason"],
                         "dangling: the instrument the note names is loaded and carries no element with this id")
        self.assertEqual((row["named_by"], row["note_amending_leg"], row["note_identifier"], row["named_work_id"]),
                         (TITLE_ROUTE, "Mutation Act 2001", None, "act_public_2001_99"))
        # The target in another work: a mismatch, given as the title's.
        lists = run("DLM201")
        row, = [row for row in lists["amendment_faults"] if row.get("named_by") == TITLE_ROUTE]
        self.assertEqual(row["reason"], "the note's one amending-leg title, Mutation Act 2001, names "
                                        "act_public_2001_99, but its link's target is in act_public_2001_7")
        # The titled work is in the manifest only, and the id is nowhere: the
        # title's own outcome. The identifier's "names an instrument that is
        # not in the corpus" keeps its one link (DLM156, 1999 No 5).
        lists = run("DLM889", titled_in_corpus=False)
        chains = lists["amendment_chains"]
        self.assertEqual((chains["outcomes"][AMEND_TITLE_OUTSIDE], chains["outcomes"][AMEND_NAMED_OUTSIDE],
                          chains["outcomes"][AMEND_UNNAMED]), (1, 1, 0))
        self.assertEqual(chains["by_series"][TITLE_ROUTE]["nowhere"], 1)
        self.assertNotIn("DLM889", {row["target_id"] for row in lists["amendment_faults"]})
        # An index built without the manifest has no titles: unnamed.
        chains = run("DLM4001", manifest=False)["amendment_chains"]
        self.assertEqual(chains["named_by"], {"identifier": 4, "cited root": 0, TITLE_ROUTE: 0, "nothing": 1})

    def test_the_index_keeps_the_titles_that_could_name_an_instrument(self):
        files = [("act_public_2010_3_en_x.xml", CITING), ("act_public_2001_7_en_x.xml", OTHER),
                 ("act_public_1990_9_en_x.xml", OLD)]
        corpus = corpus_of(files, BASE_WORKS + [work("act_public_2001_99", "Mutation Act 2001")])
        # Only the one note without an identifier gives a title. The notes
        # with "(2001 No 7)" give none, so "Other Act 2001", one manifest
        # work's title, is not kept and names nothing.
        self.assertEqual(corpus.titles, {"mutation act 2001": ["act_public_2001_99"]})
        self.assertEqual(corpus.title_work("MUTATION  Act 2001"), "act_public_2001_99")
        self.assertIsNone(corpus.title_work("Other Act 2001"))
        self.assertEqual(corpus.stats()["amending_leg_titles"], 1)
        with TemporaryDirectory() as tmp:
            saved = CorpusIds.load(corpus.save(Path(tmp) / "ids.json.gz"))
        self.assertEqual(saved.titles, corpus.titles)

    def test_an_absent_extref_is_named_by_its_citations_root(self):
        # AUDIT-5 item 5, Astra's "cited root": an extref whose id is nowhere
        # in the corpus, in a citation whose one leg-title links an
        # instrument's root id, points into that instrument. Loaded, the
        # instrument lacks the id: dangling, and a Lean claim.
        cite = ('<citation><extref href="DLM7777">section 9</extref> of the '
                '<leg-title href="DLM200">Other Act 2001</leg-title></citation>')
        citing = CITING.replace("and the <leg-title href=\"AUDITFAKE1\">Fake Act</leg-title>.",
                                "and the <leg-title href=\"AUDITFAKE1\">Fake Act</leg-title>. " + cite)
        doc = parse(citing, "act_public_2010_3_en_2020-01-01.xml")
        ref, = [ref for ref in doc["refs"] if ref["href"] == "DLM7777"]
        self.assertEqual(ref["citation_titles"], ["DLM200"])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in (("act_public_2010_3_en_x.xml", citing), ("act_public_2001_7_en_x.xml", OTHER),
                               ("act_public_1990_9_en_x.xml", OLD)):
                (root / name).write_text(text, encoding="utf-8")
            corpus = CorpusIds.build(sorted(root.glob("*.xml")), root=root)
        lists = defect_lists([doc, self.other, self.old], corpus)
        row, = [row for row in lists["dangling_refs"] if row["target_id"] == "DLM7777"]
        self.assertEqual((row["reason"], row["basis"], row["holder"]),
                         ("absent-from-named-instrument", "cited-root", "DLM200"))
        index = CorpusIndex.build([doc, self.other, self.old], corpus)
        self.assertIn(["body:1", "DLM200#DLM7777"], lean_faults(resolve_instrument(doc, index))["ext_dangling"])
        # Without a corpus index "nowhere" means only "in no loaded
        # instrument": unverified, unnamed, no claim.
        lists = defect_lists([doc, self.other, self.old])
        row, = [row for row in lists["external_unverified_refs"] if row["target_id"] == "DLM7777"]
        self.assertEqual((row["reason"], row["named_instrument"]), (NOWHERE, None))
        # The root of a corpus file that is not loaded names it, unverified.
        lists = defect_lists([doc, self.old], corpus)
        row, = [row for row in lists["external_unverified_refs"] if row["target_id"] == "DLM7777"]
        self.assertEqual((row["reason"], row["named_instrument"]),
                         (NOWHERE, {"identifier": "DLM200", "evidence": "cited-root"}))
        # Controls: two leg-titles, a leg-title with no href, a nested
        # citation, or a href that is no root id, name nothing.
        for changed in (cite.replace("</leg-title>", '</leg-title> and <leg-title href="DLM300">Old Act'
                                                     "</leg-title>"),
                        cite.replace("</leg-title>", "</leg-title> and <leg-title>Old Act</leg-title>"),
                        cite.replace("<extref", "<citation><extref").replace("</extref>", "</extref></citation>"),
                        cite.replace('leg-title href="DLM200"', 'leg-title href="DLM201"')):
            with self.subTest(citation=changed):
                other = parse(citing.replace(cite, changed), "act_public_2010_3_en_2020-01-01.xml")
                lists = defect_lists([other, self.other, self.old], corpus)
                row, = [row for row in lists["external_unverified_refs"] if row["target_id"] == "DLM7777"]
                self.assertEqual(row["basis"], "none")

    def test_sl_identifiers_name_secondary_legislation(self):
        # Since 2021 secondary legislation is numbered "SL 2024/195"; 34
        # pilot history links carry only such an identifier.
        self.assertEqual(note_identifiers("by clause 4 of the Public Finance (Pacific Co-operation Foundation) "
                                          "Order 2024 (SL 2024/195)."), ["SL 2024/195"])
        self.assertEqual(identifier_work_id("SL 2025/260"), "secondary-legislation_pco-drafted_2025_260")
        order = parse(OLD.replace('id="DLM300"', 'id="LMS600"').replace('"DLM301"', '"LMS601"')
                      .replace("Old Act 1990", "Widget Order 2024").replace(' date.terminated="2005-01-01"', ""),
                      "secondary-legislation_pco-drafted_2024_195_en_2025-01-01.xml")
        citing = parse(CITING.replace("(2001 No 7).</history-note>\n      <history-note id=\"DLM152\">",
                                      "(SL 2024/195).</history-note>\n      <history-note id=\"DLM152\">"),
                       "act_public_2010_3_en_2020-01-01.xml")
        lists = defect_lists([citing, self.other, self.old, order])
        row, = [row for row in lists["amendment_faults"] if row["target_id"] == "DLM201"
                and row["note_identifier"] == "SL 2024/195"]
        self.assertEqual(row["reason"],
                         "the note names SL 2024/195, but its link's target is in act_public_2001_7")

    def test_sl_links_resolve_mismatch_dangle_or_point_nowhere(self):
        # Queue 06 item 5, beside AUDIT-6's corpus count of SL links (11,210:
        # 11,182 match, 7 mismatch, 21 nowhere): one SL link of each outcome,
        # counted under the series "SL".
        order = parse(OLD.replace('id="DLM300"', 'id="LMS600"').replace('"DLM301"', '"LMS601"')
                      .replace("Old Act 1990", "Widget Order 2024").replace(' date.terminated="2005-01-01"', ""),
                      "secondary-legislation_pco-drafted_2024_195_en_2025-01-01.xml")
        text = (CITING
                .replace('href="DLM201" id="DLM151"', 'href="LMS601" id="DLM151"')
                .replace("(2001 No 7).</history-note>\n      <history-note id=\"DLM152\">",
                         "(SL 2024/195).</history-note>\n      <history-note id=\"DLM152\">")
                .replace("(2001 No 7).</history-note>\n      <history-note id=\"DLM154\">",
                         "(SL 2024/195).</history-note>\n      <history-note id=\"DLM154\">")
                .replace("(2002 No 1)", "(SL 2024/195)")
                .replace("(1999 No 5)", "(SL 2024/196)"))
        lists = defect_lists([parse(text, "act_public_2010_3_en_2020-01-01.xml"), self.other, self.old, order])
        reasons = {row["target_id"]: row["reason"] for row in lists["amendment_faults"]}
        self.assertEqual(reasons, {
            "DLM209": "dangling: the instrument the note names is loaded and carries no element with this id",
            "DLM201": "the note names SL 2024/195, but its link's target is in act_public_2001_7",
        })
        chains = lists["amendment_chains"]
        self.assertEqual(chains["by_series"]["SL"], {"resolved": 1, "format variant": 0, "mismatch": 1,
                                                     "dangling": 1, "nowhere": 1, "other": 0})
        self.assertEqual(chains["by_series"]["nothing"]["nowhere"], 1)
        self.assertEqual(sum(sum(counts.values()) for counts in chains["by_series"].values()), chains["links"])

    def test_local_and_private_act_numbers_keep_their_series(self):
        # Queue 06 item 5: "(1996 No 1 (P))" is a private Act and "(2001 No
        # 2 (L))" a local Act, each numbered apart from the public Acts. The
        # letter stays in the identifier, so the note never names, or
        # matches, the public Act of that year and number.
        self.assertEqual(note_identifiers("by section 3 of Te Runanga o Ngai Tahu Act 1996 (1996 No 1 (P))."),
                         ["Act 1996 No 1 (P)"])
        self.assertEqual(note_identifiers("(2003 No 1(P))"), ["Act 2003 No 1 (P)"])
        self.assertEqual(note_identifiers("(2001 No 02 (L))"), ["Act 2001 No 2 (L)"])
        self.assertEqual(note_identifiers("(1996 No 1 (P)) and (1996 No 1)"), ["Act 1996 No 1", "Act 1996 No 1 (P)"])
        self.assertEqual(identifier_work_id("Act 1996 No 1 (P)"), "act_private_1996_1")
        self.assertEqual(identifier_work_id("Act 2001 No 2 (L)"), "act_local_2001_2")
        self.assertEqual([identifier_series(name) for name in ("Act 1996 No 1", "Act 1996 No 1 (P)",
                                                                "Act 2001 No 2 (L)", "SR 2019/7", "LI 2020/3")],
                         ["Act", "Act (P)", "Act (L)", "SR", "LI"])
        # DLM201 is held by the public Act 2001 No 7, which is loaded. A note
        # naming the private Act 2001 No 7 does not match it; a note naming
        # the public Act does (DLM150, unchanged).
        text = CITING.replace("(2002 No 1)", "(2001 No 7 (P))").replace("(1999 No 5)", "(1999 No 5 (L))")
        citing = parse(text, "act_public_2010_3_en_2020-01-01.xml")
        for corpus in (False, True):
            with self.subTest(corpus=corpus), TemporaryDirectory() as tmp:
                index = None
                if corpus:
                    root = Path(tmp)
                    for name, source in (("act_public_2010_3_en_x.xml", text), ("act_public_2001_7_en_x.xml", OTHER),
                                         ("act_public_1990_9_en_x.xml", OLD)):
                        (root / name).write_text(source, encoding="utf-8")
                    index = CorpusIds.build(sorted(root.glob("*.xml")), root=root)
                    # The index's history links keep the letter too. DLM201
                    # is linked by notes naming the public and the private
                    # Act 2001 No 7, two instruments, so it names neither.
                    self.assertEqual(index.history["DLM888"], "Act 1999 No 5 (L)")
                    self.assertNotIn("DLM201", index.history)
                lists = defect_lists([citing, self.other, self.old], corpus=index)
                rows = {(row["target_id"], row["note_identifier"]): row["reason"]
                        for row in lists["amendment_faults"]}
                self.assertEqual(rows[("DLM201", "Act 2001 No 7 (P)")],
                                 "the note names Act 2001 No 7 (P), but its link's target is in act_public_2001_7")
                self.assertNotIn(("DLM201", "Act 2001 No 7"), rows)
                chains = lists["amendment_chains"]
                # DLM888 is nowhere: the local Act is named, outside the corpus.
                self.assertEqual(chains["by_series"]["Act (L)"]["nowhere"], 1)
                self.assertEqual(chains["by_series"]["Act (P)"]["mismatch"], 1)
                self.assertEqual(chains["outcomes"][AMEND_UNNAMED], 1)
                self.assertEqual(chains["format_variants"], [])

    def test_an_act_form_number_in_a_regulation_is_a_format_variant(self):
        # Queue 06 item 5: the Radiocommunications Regulations 2001 give
        # SR 2005/171 as "(2005 No 171)". In a regulation's note, an Act-form
        # identifier whose link's holder is the secondary legislation of
        # that year and number is a named format variant, not a mismatch.
        amending = parse(OLD.replace('id="DLM300"', 'id="LMS700"').replace('"DLM301"', '"LMS701"')
                         .replace("Old Act 1990", "Widget Amendment Regulations 2005")
                         .replace(' date.terminated="2005-01-01"', ""),
                         "secondary-legislation_pco-drafted_2005_171_en_2006-01-01.xml")
        regulation = "secondary-legislation_pco-drafted_2001_70_en_2020-01-01.xml"

        def lists_for(identifier: str, name: str) -> dict:
            text = CITING.replace('href="DLM201" id="DLM155"', 'href="LMS701" id="DLM155"').replace(
                "(2002 No 1)", identifier)
            return defect_lists([parse(text, name), self.other, self.old, amending])

        lists = lists_for("(2005 No 171)", regulation)
        chains = lists["amendment_chains"]
        self.assertEqual([row for row in lists["amendment_faults"] if row["target_id"] == "LMS701"], [])
        variant, = chains["format_variants"]
        self.assertEqual((variant["target_id"], variant["note_identifier"], variant["named_work_id"],
                          variant["holder_work_id"]),
                         ("LMS701", "Act 2005 No 171", "act_public_2005_171",
                          "secondary-legislation_pco-drafted_2005_171"))
        self.assertEqual(chains["by_series"]["Act"]["format variant"], 1)
        self.assertEqual(chains["outcomes"][AMEND_RESOLVED], 2)
        # In an Act's note, with another number, or with a private Act's
        # "(P)", the same link is a mismatch.
        holder = "secondary-legislation_pco-drafted_2005_171"
        for identifier, name, named in (("(2005 No 171)", "act_public_2010_3_en_2020-01-01.xml", "Act 2005 No 171"),
                                        ("(2005 No 172)", regulation, "Act 2005 No 172"),
                                        ("(2005 No 171 (P))", regulation, "Act 2005 No 171 (P)")):
            with self.subTest(identifier=identifier, name=name):
                lists = lists_for(identifier, name)
                row, = [row for row in lists["amendment_faults"] if row["target_id"] == "LMS701"]
                self.assertEqual(row["reason"], f"the note names {named}, but its link's target is in {holder}")
                self.assertEqual(lists["amendment_chains"]["format_variants"], [])
        # The regulation's own series names it outright: resolved, no variant.
        lists = lists_for("(SR 2005/171)", regulation)
        self.assertEqual([row for row in lists["amendment_faults"] if row["target_id"] == "LMS701"], [])
        self.assertEqual(lists["amendment_chains"]["format_variants"], [])
        self.assertEqual(lists["amendment_chains"]["by_series"]["SR"]["resolved"], 1)


# Backlog B7, shaped like the Dairy Industry Restructuring Act 2001 s 79 note:
# "this section does not apply on and from 30 November 2012 because of
# section 109A and the Dairy Industry Restructuring (Trading Among Farmers)
# Order 2012 (SR 2012/345)". Its link is to the Act's own section 109A; the
# identifier is the Order's. Here the link is to section 2 of the citing Act
# and the identifier is the Old Act 1990's.
OWN_NOTE = ('<history-note id="DLM160"><amended-provision>Section 1</amended-provision>: this section does not '
            'apply on and from <amendment-date>30 November 2012</amendment-date> because of '
            '<amending-provision href="DLM102" id="DLM161">section 2</amending-provision> and the '
            '<citation><leg-title href="DLM300">Old Act 1990</leg-title></citation> (1990 No 9).</history-note>')


class SampleReadingTests(unittest.TestCase):
    """Two readings of history-note links from backlog B7's hand-checked
    sample of 50 findings, each a false positive before."""

    @classmethod
    def setUpClass(cls):
        cls.other = parse(OTHER, "act_public_2001_7_en_2020-01-01.xml")
        cls.old = parse(OLD, "act_public_1990_9_en_2005-01-01.xml")

    def test_a_link_to_the_citing_instruments_own_provision_is_not_compared_with_the_note(self):
        def lists_for(note: str) -> dict:
            text = CITING.replace("</history></notes>", note + "</history></notes>", 1)
            return defect_lists([parse(text, "act_public_2010_3_en_2020-01-01.xml"), self.other, self.old])

        lists = lists_for(OWN_NOTE)
        self.assertEqual([row for row in lists["amendment_faults"] if row["target_id"] == "DLM102"], [])
        own, = lists["amendment_chains"]["own_instrument_links"]
        self.assertEqual((own["target_id"], own["note_identifier"], own["named_work_id"], own["holder_work_id"],
                          own["evidence"]),
                         ("DLM102", "Act 1990 No 9", "act_public_1990_9", "act_public_2010_3", "mechanical"))
        self.assertEqual(lists["amendment_chains"]["outcomes"][AMEND_RESOLVED], 2)
        # Control: an amending-leg ties the link to the Old Act 1990, so the
        # link to the citing Act's own section is a mismatch, as before.
        tied = OWN_NOTE.replace(
            'and the <citation><leg-title href="DLM300">Old Act 1990</leg-title></citation>',
            "of the <amending-leg>Old Act 1990</amending-leg>")
        lists = lists_for(tied)
        row, = [row for row in lists["amendment_faults"] if row["target_id"] == "DLM102"]
        self.assertEqual(row["reason"], "the note names Act 1990 No 9, but its link's target is in act_public_2010_3")
        self.assertEqual(lists["amendment_chains"]["own_instrument_links"], [])

    def test_a_regulations_act_form_number_that_resolves_nowhere_is_read_as_secondary_legislation(self):
        # Backlog B7, shaped like the Health Entitlement Cards Amendment
        # Regulations 2016 r 4(5) note: "(2017 No 29)" after "Health
        # Entitlement Cards Amendment Regulations 2017" is SR 2017/29, outside
        # the corpus, not the corpus Act 2017 No 29. Here the Gadget Act 2005
        # is Act 2005 No 171 and the link (DLM888) resolves nowhere.
        gadget = parse(titled_act("DLM600", "Gadget Act 2005"), "act_public_2005_171_en_2006-01-01.xml")
        regulation = "secondary-legislation_pco-drafted_2001_70_en_2020-01-01.xml"
        dangling = "dangling: the instrument the note names is loaded and carries no element with this id"

        def lists_for(leg: str, name: str = regulation, extra: tuple = (), plain: bool = False) -> dict:
            # ``plain``: the title is plain text, with no amending-leg.
            title = leg if plain else f"<amending-leg>{leg}</amending-leg>"
            text = (CITING.replace("<amending-leg>Gone Amendment Act 1999</amending-leg>", title)
                    .replace("(1999 No 5)", "(2005 No 171)"))
            return defect_lists([parse(text, name), self.other, self.old, gadget, *extra])

        lists = lists_for("Widget Amendment Regulations 2005")
        self.assertEqual([row for row in lists["amendment_faults"] if row["target_id"] == "DLM888"], [])
        variant, = lists["amendment_chains"]["format_variants_outside"]
        self.assertEqual((variant["target_id"], variant["note_identifier"], variant["note_amending_legs"],
                          variant["act_work_id"], variant["act_title"], variant["read_as_work_id"],
                          variant["evidence"]),
                         ("DLM888", "Act 2005 No 171", ["Widget Amendment Regulations 2005"], "act_public_2005_171",
                          "Gadget Act 2005", "secondary-legislation_pco-drafted_2005_171", "mechanical"))
        self.assertEqual(lists["amendment_chains"]["outcomes"][AMEND_NAMED_OUTSIDE], 1)
        # DLM209's leg gives its Act's title (Other Act 2001): still dangling.
        row, = [row for row in lists["amendment_faults"] if row["target_id"] == "DLM209"]
        self.assertEqual((row["reason"], row["named_work_id"]), (dangling, "act_public_2001_7"))
        # Controls: the leg gives the Act's title or another Act's; the note
        # has no amending-leg (the Act's title is plain text, as in the
        # Health (Infirm and Neglected Persons) Regulations 1958's note
        # citing "(2000 No 91)"); or the note is an Act's. The Act is named
        # and carries no element with this id, as before.
        for leg, name, plain in (("Gadget Act 2005", regulation, False),
                                 ("Gadget Amendment Act 2006", regulation, False),
                                 ("Gadget Act 2005", regulation, True),
                                 ("Widget Amendment Regulations 2005", regulation, True),
                                 ("Widget Amendment Regulations 2005", "act_public_2010_3_en_2020-01-01.xml", False)):
            with self.subTest(leg=leg, name=name, plain=plain):
                lists = lists_for(leg, name, plain=plain)
                row, = [row for row in lists["amendment_faults"] if row["target_id"] == "DLM888"]
                self.assertEqual((row["reason"], row["named_work_id"]), (dangling, "act_public_2005_171"))
                self.assertEqual(lists["amendment_chains"]["format_variants_outside"], [])
        # The secondary legislation of that number is loaded and carries no
        # such id: dangling, against the regulation the number is read as.
        widget = parse(OLD.replace('id="DLM300"', 'id="LMS700"').replace('"DLM301"', '"LMS701"')
                       .replace("Old Act 1990", "Widget Amendment Regulations 2005")
                       .replace(' date.terminated="2005-01-01"', ""),
                       "secondary-legislation_pco-drafted_2005_171_en_2006-01-01.xml")
        lists = lists_for("Widget Amendment Regulations 2005", extra=(widget,))
        row, = [row for row in lists["amendment_faults"] if row["target_id"] == "DLM888"]
        self.assertEqual((row["reason"], row["named_work_id"]),
                         (dangling, "secondary-legislation_pco-drafted_2005_171"))
        self.assertEqual(lists["amendment_chains"]["format_variants_outside"], [])
        # An Act outside the corpus (no known title) is not read as anything
        # else: named outside the corpus, as before, and not listed.
        lists = defect_lists([parse(CITING, regulation), self.other, self.old])
        self.assertEqual(lists["amendment_chains"]["format_variants_outside"], [])
        self.assertEqual(lists["amendment_chains"]["outcomes"][AMEND_NAMED_OUTSIDE], 1)


if __name__ == "__main__":
    unittest.main()
