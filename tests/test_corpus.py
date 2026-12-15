"""The full-corpus id index and the shared-id rule (AUDIT-3 items 2 and 3)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from nzlaw.corpus import CorpusIds, identifier_work_id, note_identifiers  # noqa: E402
from nzlaw.faults import (  # noqa: E402
    CorpusIndex,
    HOST_CLASH,
    IN_ANOTHER_CORPUS_INSTRUMENT,
    IN_ANOTHER_INSTRUMENT,
    IN_UNLOADED_INSTRUMENT,
    NOWHERE,
    QUOTED_TARGET,
    WEB_LINK,
    defect_lists,
    lean_ext_refs,
    resolve_instrument,
    statuses_agree,
)
from nzlaw.parse_xml import parse_instrument  # noqa: E402

PRINCIPAL = """<?xml version="1.0"?>
<act id="P" stage="in-force"><cover><title>Principal Act 1990</title></cover><body>
  <prov id="P-5"><label>5</label><prov.body><para><text>Live.</text></para></prov.body></prov>
  <prov id="P-7" deletion-status="repealed"><label>7</label><prov.body/></prov>
</body></act>
"""
# An amending instrument carries a copy of the section it inserts, with the
# principal Act's id, inside <amend> (as the Taxation (Limited Partnerships)
# Act 2008 does for 47 Income Tax Act 2007 ids).
AMENDING = """<?xml version="1.0"?>
<act id="M" stage="in-force"><cover><title>Principal Amendment Act 2001</title></cover><body>
  <prov id="M-1"><label>1</label><prov.body><para><text>Section 5 is inserted:</text>
    <amend quote="1"><prov id="P-5"><label>5</label><prov.body><para><text>Live.</text></para></prov.body></prov></amend>
  </para></prov.body></prov>
</body></act>
"""
CITING = """<?xml version="1.0"?>
<act id="C" stage="in-force"><cover><title>Citing Act 2020</title></cover><body>
  <prov id="C-1"><label>1</label><prov.body><para><text>
    See <extref href="P-5">section 5</extref>, <extref href="P-7">section 7</extref>,
    <extref href="GONE-3">section 3</extref>, <extref href="NOWHERE-9">section 9</extref>,
    <extref href="Q-1">section 1</extref>, <extref href="BAD-1">section 1</extref>,
    <extref href="https://example.org/x">a web page</extref>, and <intref href="P-5">section 5</intref>.
  </text></para></prov.body></prov>
</body></act>
"""
# Two instruments that both carry Q-1 as a host target: a clash.
TWIN_A = """<?xml version="1.0"?>
<act id="Q" stage="in-force"><cover><title>Q Act</title></cover><body>
  <prov id="Q-1"><label>1</label><prov.body><para><text>A.</text></para></prov.body></prov>
</body></act>
"""
TWIN_B = TWIN_A.replace('id="Q"', 'id="R"').replace("Q Act", "R Act")
# A history note elsewhere links GONE-3, an id no file carries, with one
# instrument identifier.
HISTORY = """<?xml version="1.0"?>
<act id="H" stage="in-force"><cover><title>History Act</title></cover><body>
  <prov id="H-1"><label>1</label><prov.body><para><text>Text.</text></para></prov.body>
    <notes><history><history-note id="HN-1"><amended-provision>Section 1</amended-provision>:
      <amending-operation>amended</amending-operation>, on <amendment-date>1 May 2001</amendment-date>, by
      <amending-provision href="GONE-3" id="AP-1">section 3</amending-provision> of the
      <amending-leg>Gone Amendment Act 2001</amending-leg> (2001 No 7).</history-note></history></notes>
  </prov>
</body></act>
"""
# The parser refuses this file (an unseen deletion-status), so the index
# reads its ids by a plain scan.
REFUSED = """<?xml version="1.0"?>
<act id="BAD" stage="in-force"><cover><title>Odd Act</title></cover><body>
  <prov id="BAD-1" deletion-status="vanished"><label>1</label><prov.body/></prov>
</body></act>
"""
FILES = {"p.xml": PRINCIPAL, "m.xml": AMENDING, "c.xml": CITING, "q.xml": TWIN_A, "r.xml": TWIN_B,
         "h.xml": HISTORY, "z.xml": REFUSED}


def parse(text: str) -> dict:
    return parse_instrument(text, "inline.xml", classification="synthetic")


class CorpusIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in FILES.items():
                (root / name).write_text(text, encoding="utf-8")
            built = CorpusIds.build(sorted(root.glob("*.xml")), root=root)
            built.save(root / "index.json.gz")
            cls.corpus = CorpusIds.load(root / "index.json.gz")
        cls.docs = {name: parse(text) for name, text in FILES.items() if name != "z.xml"}

    def lists(self, *names, corpus=True):
        documents = [self.docs[name] for name in names]
        index = CorpusIndex.build(documents, self.corpus if corpus else None)
        for document in documents:
            self.assertTrue(statuses_agree(resolve_instrument(document, index), document, index))
        return defect_lists(documents, self.corpus if corpus else None), index

    @staticmethod
    def by_target(rows):
        return {row["target_id"]: row for row in rows}

    def test_index_keeps_every_id_with_its_class(self):
        stats = self.corpus.stats()
        self.assertEqual((stats["files"], stats["parsed"], stats["refused"]), (7, 6, 1))
        classes = {(copy["instrument"], copy["class"]) for copy in self.corpus.holders("P-5")}
        self.assertEqual(classes, {("P", "host"), ("M", "non-host")})
        self.assertEqual([copy["class"] for copy in self.corpus.holders("HN-1")], ["non-target"])
        self.assertEqual([copy["class"] for copy in self.corpus.holders("BAD-1")], ["unparsed"])
        self.assertIn("vanished", next(f for f in self.corpus.files if f["root_id"] == "BAD")["refusal"])
        self.assertNotIn("GONE-3", self.corpus)
        self.assertEqual(self.corpus.history["GONE-3"], "Act 2001 No 7")
        self.assertEqual(set(self.corpus.shared()), {"P-5", "Q-1"})

    def test_host_copy_wins_over_an_amending_instruments_copy(self):
        # AUDIT-3 item 3, AUDIT-A2 addendum 1: P-5 resolves to the principal
        # Act, whatever order the instruments sort in, and is a Lean claim.
        for corpus in (True, False):
            faults, index = self.lists("c.xml", "m.xml", "p.xml", corpus=corpus)
            self.assertEqual(index.owner["P-5"], "P")
            resolved = resolve_instrument(self.docs["c.xml"], index)
            claims = {ref["href"]: ref for ref in lean_ext_refs(resolved)}
            self.assertEqual((claims["P-5"]["instr_target"], claims["P-5"]["prov_status"]), ("P", "live"))
            self.assertEqual(claims["P-7"]["prov_status"], "repealed")
            shared = {row["id"]: row for row in faults["shared_ids"]}
            self.assertEqual(shared["P-5"]["decision"], "host copy in P")
            internal = self.by_target(row for row in faults["dangling_refs"] if row["scope"] == "internal")
            self.assertEqual(internal["P-5"]["reason"], IN_ANOTHER_INSTRUMENT)

    def test_unloaded_principal_is_not_replaced_by_the_amending_copy(self):
        # With the principal Act not loaded, the amending Act's copy must not
        # make the extref dangling: the corpus index knows the host copy.
        faults, index = self.lists("c.xml", "m.xml")
        unverified = self.by_target(faults["external_unverified_refs"])
        self.assertEqual(unverified["P-5"]["reason"], IN_UNLOADED_INSTRUMENT)
        self.assertEqual(unverified["P-5"]["holder"], "P")
        self.assertEqual(unverified["P-5"]["holder_element"], {"kind": "prov", "class": "host", "status": "live"})
        self.assertEqual(unverified["P-7"]["holder_element"]["status"], "repealed")
        self.assertNotIn("P-5", {row["target_id"] for row in faults["dangling_refs"] if row["scope"] == "external"})
        self.assertEqual(lean_ext_refs(resolve_instrument(self.docs["c.xml"], index)), [])
        internal = self.by_target(row for row in faults["dangling_refs"] if row["scope"] == "internal")
        self.assertEqual(internal["P-5"]["reason"], IN_ANOTHER_CORPUS_INSTRUMENT)
        # Without the corpus index the loaded instruments are the corpus, and
        # the only copy in sight is the quoted one.
        faults, _ = self.lists("c.xml", "m.xml", corpus=False)
        dangling = self.by_target(row for row in faults["dangling_refs"] if row["scope"] == "external")
        self.assertEqual(dangling["P-5"]["reason"], QUOTED_TARGET)

    def test_unverified_references_are_split_and_nowhere_ids_named_by_structure(self):
        faults, _ = self.lists("c.xml")
        unverified = self.by_target(faults["external_unverified_refs"])
        self.assertEqual(unverified["GONE-3"]["reason"], NOWHERE)
        self.assertEqual(unverified["GONE-3"]["named_instrument"]["identifier"], "Act 2001 No 7")
        self.assertEqual(unverified["GONE-3"]["named_instrument"]["evidence"], "history-link")
        self.assertNotIn("unresolved", unverified["GONE-3"])
        self.assertEqual(unverified["NOWHERE-9"]["reason"], NOWHERE)
        self.assertTrue(unverified["NOWHERE-9"]["unresolved"])
        self.assertEqual(unverified["https://example.org/x"]["reason"], WEB_LINK)
        # A refused file's id is in the corpus: never "nowhere".
        self.assertEqual(unverified["BAD-1"]["reason"], IN_UNLOADED_INSTRUMENT)
        self.assertEqual(unverified["BAD-1"]["holder_element"]["class"], "unparsed")
        counts = faults["summary"]["external_unverified_by_reason"]
        self.assertEqual(counts[IN_UNLOADED_INSTRUMENT], 3)
        self.assertEqual(counts[NOWHERE], 2)
        self.assertEqual(counts[WEB_LINK], 1)
        self.assertEqual(counts[HOST_CLASH], 1)
        self.assertEqual(faults["summary"]["unresolved_external"], 1)
        # Every extref of the citing Act is on the list: none is dropped.
        self.assertEqual(len(faults["external_unverified_refs"]), 7)

    def test_two_host_copies_are_a_clash_not_a_pick(self):
        faults, index = self.lists("c.xml", "q.xml", "r.xml")
        self.assertNotIn("Q-1", index.owner)
        unverified = self.by_target(faults["external_unverified_refs"])
        self.assertEqual(unverified["Q-1"]["reason"], HOST_CLASH)
        self.assertEqual(unverified["Q-1"]["holders"], ["Q", "R"])
        claims = [ref["href"] for ref in lean_ext_refs(resolve_instrument(self.docs["c.xml"], index))]
        self.assertNotIn("Q-1", claims)
        shared = {row["id"]: row for row in faults["shared_ids"]}
        self.assertTrue(shared["Q-1"]["decision"].startswith("clash"))
        self.assertEqual(faults["summary"]["host_id_clashes"], 1)
        # One copy loaded and the other only in the corpus is a clash too.
        faults, index = self.lists("c.xml", "q.xml")
        self.assertEqual(self.by_target(faults["external_unverified_refs"])["Q-1"]["reason"], HOST_CLASH)

    def test_history_identifiers_and_work_ids(self):
        self.assertEqual(note_identifiers("by s 3 of the X Act 2001 (2001 No 7) and (SR 2019/023)"),
                         ["Act 2001 No 7", "SR 2019/23"])
        self.assertEqual(identifier_work_id("Act 1993 No 126"), "act_public_1993_126")
        self.assertEqual(identifier_work_id("LI 2021/007"), "secondary-legislation_pco-drafted_2021_7")


if __name__ == "__main__":
    unittest.main()
