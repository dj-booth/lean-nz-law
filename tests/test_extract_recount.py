"""The recount from a version 3 extract alone (queue 12 item 1): invented
instruments go through ingest, the report (with a corpus index, as the corpus
report is run) and the extract, and the counts the recount reads from the
extract must equal the report's, byte for byte. The committed corpus recount
must equal the committed corpus report summary the same way."""

from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import extract as extract_cli  # noqa: E402
import extract_recount as recount_cli  # noqa: E402
import ingest as ingest_cli  # noqa: E402
import report as report_cli  # noqa: E402
from nzlaw import faults  # noqa: E402
from nzlaw import extract_recount as R  # noqa: E402
from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.extract_format import canonical_line, iter_rows, project  # noqa: E402

# The citing Act. Section 2 (DLM101) makes one reference of each kind the
# recount resolves; section 1 sits in a repealed Part, so its status and its
# reference's site are repealed by inheritance; section 5 has defined-term
# links and struck-out words (non-operative); section 6 inserts a section by
# amending text (a non-host target). Schedule 1 is an amendment schedule
# (its group is a target a host reference may land on); Schedule 2 holds a
# convention whose end matter (non-operative) annexes a clause.
CITING = """<?xml version="1.0"?>
<act id="DLM100" stage="in-force" act.no="3" year="2010"><cover><title>Citing Act 2010</title></cover><body>
  <part id="DLM110" deletion-status="repealed"><label>1</label><heading>Old Part</heading>
    <prov id="DLM111"><label>1</label><prov.body><para><text>See <intref href="DLM102">section 3</intref>.</text>
    </para></prov.body></prov>
  </part>
  <prov id="DLM101"><label>2</label><prov.body><para><text>See
    <intref href="DLM111">section 1</intref>, <intref href="DLM102">section 3</intref>,
    <intref href="DLM999">section 9</intref>, <intref href="DLM121">section 6A</intref>,
    <intref href="DLM131">clause 1 of the Annex</intref>, <intref href="DLM141">the amendments</intref>,
    <intref href="DLM201">section 1 of the Other Act</intref>,
    <extref href="DLM201">section 1 of the Other Act</extref>, <extref href="DLM202">section 2</extref>,
    <extref href="DLM203">section 3</extref>, <extref href="DLM103">section 4 of this Act</extref>,
    <extref href="DLM88888">a section nowhere</extref>, <extref href="SR-FAKE-1">a malformed id</extref>,
    <extref href="https://www.example.org/x">a web page</extref>, <extref href="DLM301">the Old Act</extref>,
    <extref href="DLM210">a quoted section</extref>, <extref href="DLM250">a history note</extref>,
    <extref href="DLM500">an id two Acts hold</extref>, <extref href="DLM600">a section quoted before it is
    enacted</extref>, <extref>no href</extref>,
    <citation><leg-title href="DLM200">Other Act 2001</leg-title>, <extref href="DLM77777">section 7</extref></citation>,
    <leg-title href="DLM200">Other Act 2001</leg-title>, <leg-title href="DLM300">Old Act 1990</leg-title>,
    <leg-title href="DLM201">Other Act 2001</leg-title>, <leg-title href="DLM66666">Gone Act 1950</leg-title>,
    <leg-title href="DLM100">Citing Act 2010</leg-title>.
  </text></para></prov.body></prov>
  <prov id="DLM102" deletion-status="expired"><label>3</label><prov.body><para><text>Spent.</text></para>
  </prov.body></prov>
  <prov id="DLM103"><label>4</label><prov.body><para><text>In this Act,—</text>
    <def-para id="DLM104"><para><text><def-term id="DLM105">widget</def-term> means a thing</text></para></def-para>
    <def-para id="DLM106" deletion-status="repealed"><para><text><def-term id="DLM107">gadget</def-term> means
      [Repealed]</text></para></def-para>
  </para></prov.body></prov>
  <prov id="DLM108"><label>5</label><prov.body><para><text>A <term href="DLM105">widget</term>,
    a <term href="DLM104">widget</term>, a <term href="DLM107">gadget</term>, a <term href="DLM101">section</term>,
    a <term href="DLM777">sprocket</term><struckoutwords> and see <intref href="DLM999">section 9</intref> and
    <extref href="DLM202">section 2 of the Other Act</extref></struckoutwords>.</text></para></prov.body></prov>
  <prov id="DLM109"><label>6</label><prov.body><subprov><label>1</label><para><text>Insert:</text><amend>
    <prov id="DLM121"><label>6A</label><prov.body><para><text>Inserted.</text></para></prov.body></prov>
  </amend></para></subprov></prov.body></prov>
</body>
<schedule.group>
  <schedule id="DLM140"><label>1</label><heading>Amendments</heading>
    <schedule.amendments><schedule.amendments.group2 id="DLM141"><heading>Other Act 2001</heading>
    </schedule.amendments.group2></schedule.amendments>
  </schedule>
  <schedule id="DLM130"><label>2</label><heading>Convention</heading><conv id="DLM132"><conv.body>
    <prov id="DLM133"><label>1</label><prov.body><para><text>Article.</text></para></prov.body></prov>
    </conv.body><conv.end><signature-block><sig.para>Done at Wellington.</sig.para></signature-block>
    <schedule.group><schedule id="DLM134"><label>A</label><schedule.provisions>
      <prov id="DLM131"><label>1</label><prov.body><para><text>See <intref href="DLM133">article 1</intref> and
        <extref href="DLM88888">a section nowhere</extref>.</text></para></prov.body></prov>
    </schedule.provisions></schedule></schedule.group></conv.end></conv>
  </schedule>
</schedule.group>
</act>
"""
# The Act most of those references cite: a live, a repealed and an expired
# section, a history note, a quoted section, an id quoted before the section
# that carries it (an id twice in one file), and an id the third Act holds too.
OTHER = """<?xml version="1.0"?>
<act id="DLM200" stage="in-force" act.no="7" year="2001"><cover><title>Other Act 2001</title></cover><body>
  <prov id="DLM201"><label>1</label><prov.body><para><text>Live.</text></para></prov.body>
    <notes><history><history-note id="DLM250">Section 1 amended by (2005 No 1).</history-note></history></notes>
  </prov>
  <prov id="DLM202" deletion-status="repealed"><label>2</label><prov.body><para><text>[Repealed]</text></para>
  </prov.body></prov>
  <prov id="DLM203" deletion-status="expired"><label>3</label><prov.body><para><text>[Expired]</text></para>
  </prov.body></prov>
  <prov id="DLM204"><label>4</label><prov.body><para><text>It read:</text>
    <prov id="DLM210" quote="1"><label>9</label><prov.body><para><text>Old.</text></para></prov.body></prov>
    <prov id="DLM600" quote="1"><label>10</label><prov.body><para><text>Quoted first.</text></para></prov.body></prov>
  </para></prov.body></prov>
  <prov id="DLM600"><label>10</label><prov.body><para><text>Enacted.</text></para></prov.body></prov>
  <prov id="DLM500"><label>11</label><prov.body><para><text>Held twice.</text></para></prov.body></prov>
</body></act>
"""
# Not yet in force, with the other copy of DLM500, an Arbortext link, and a
# reference from a not-in-force section (a live site).
THIRD = """<?xml version="1.0"?>
<act id="DLM400" stage="not-in-force" act.no="1" year="2005"
     xmlns:atidlm="http://www.arbortext.com/namespace/atidlm"><cover><title>Third Act 2005</title></cover><body>
  <prov id="DLM500"><label>1</label><prov.body><para><text>Held twice.</text></para></prov.body></prov>
  <prov id="DLM401"><label>2</label><prov.body><para><text>See <extref href="DLM201">the Other Act</extref> and
    <atidlm:link atidlm:xmlId="DLM410"><atidlm:linkcontent>section 1</atidlm:linkcontent>
    <atidlm:resourcepair atidlm:markupType="intref" atidlm:targetXmlId="DLM500" atidlm:sourceXmlId="DLM410"/>
    </atidlm:link>.</text></para></prov.body></prov>
  <prov id="DLM402" deletion-status="not-in-force"><label>3</label><prov.body><para><text>See
    <intref href="DLM998">section 9</intref>.</text></para></prov.body></prov>
</body></act>
"""
# A repealed Act.
OLD = """<?xml version="1.0"?>
<act id="DLM300" stage="in-force" date.terminated="2005-01-01"><cover><title>Old Act 1990</title></cover><body>
  <prov id="DLM301"><label>1</label><prov.body><para><text>Gone.</text></para></prov.body></prov>
</body></act>
"""
FILES = {
    "act_public_2010_3_en_2020-01-01.xml": CITING,
    "act_public_2001_7_en_2020-01-01.xml": OTHER,
    "act_public_2005_1_en_2020-01-01.xml": THIRD,
    "act_public_1990_9_en_2005-01-01.xml": OLD,
}


def pipeline(tmp: Path, files: dict[str, str]) -> tuple[dict, Path]:
    """Ingest ``files``, write the report with a corpus index of the same
    files and the version 3 extract; return the report and the extract."""

    xml = tmp / "xml"
    xml.mkdir()
    for name, text in files.items():
        (xml / name).write_text(text, encoding="utf-8")
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        if ingest_cli.main([str(xml), "-o", str(tmp / "norm"), "--classification", "pco"]) != 0:
            raise AssertionError("ingest failed")
        CorpusIds.build(sorted(xml.glob("*.xml")), root=xml).save(tmp / "ids.json.gz")
        if report_cli.main([str(tmp / "norm"), "-o", str(tmp / "report"), "--corpus-index",
                            str(tmp / "ids.json.gz")]) != 0:
            raise AssertionError("the report failed")
        if extract_cli.main([str(tmp / "norm"), "-o", str(tmp / "extract")]) != 0:
            raise AssertionError("the extract failed")
    report = json.loads((tmp / "report" / "report.json").read_text(encoding="utf-8"))
    return report, tmp / "extract"


def write_rows(rows: list[dict], path: Path) -> Path:
    path.write_bytes(b"".join(canonical_line(row) for row in rows))
    return path


class SharedNamesTests(unittest.TestCase):
    def test_the_names_and_rules_are_the_reports_own(self):
        # The recount imports nothing from the report; what it must share
        # with it is checked here.
        self.assertEqual(R.UNVERIFIED_REASONS, faults.UNVERIFIED_REASONS)
        self.assertEqual(R.REFERENCE_FINDINGS, faults.REFERENCE_FINDINGS)
        self.assertEqual(R.ROW_LISTS, faults.ROW_LISTS[:len(R.ROW_LISTS)])
        self.assertEqual(R.CROSS_REFERENCE_KINDS, faults.CROSS_REFERENCE_KINDS)
        self.assertEqual(R.INACTIVE_SITES, faults.INACTIVE_SITES)
        self.assertEqual(set(R.LIVE_STATUSES), set(faults.LIVE_STATUSES))
        self.assertEqual(R.DEFINITION_KINDS, faults.DEFINITION_KINDS)
        for mine, theirs in ((R.PCO_ID, faults.PCO_ID), (R.WEB_ADDRESS, faults.WEB_ADDRESS)):
            self.assertEqual((mine.pattern, mine.flags), (theirs.pattern, theirs.flags))


class EndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.report, cls.extract = pipeline(Path(cls.tmp.name), FILES)
        cls.counts = R.recount(cls.extract)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def rows(self) -> list[dict]:
        return list(iter_rows(self.extract))

    def test_the_recount_equals_the_report_byte_for_byte(self):
        result = R.compare(self.counts, self.report)
        self.assertEqual(result["differences"], [])
        self.assertTrue(result["equal"])
        self.assertEqual(result["sections"], ["list_lengths", "non_operative", "reference_counts", "summary"])
        self.assertEqual(R.canonical(R.comparable(self.counts)), R.canonical(R.comparable(self.report)))

    def test_each_case_is_counted_where_the_report_counts_it(self):
        summary = self.counts["summary"]
        self.assertEqual(summary["by_reference_kind"], {
            # Internal: section 9 (twice, once from a not-in-force section),
            # the inserted section 6A, another Act's section. External: the
            # malformed id, the quoted section, the history note, no href,
            # and section 7 of the Act the citation names.
            "dangling_refs": {"internal": 4, "external": 5},
            # Section 1 of the repealed Part; the Other Act's section 2.
            "repealed_provision_refs": {"internal": 1, "external": 1},
            # Section 3, from a live and from a repealed site; section 3 of
            # the Other Act.
            "expired_provision_refs": {"internal": 2, "external": 1},
            "repealed_instrument_refs": {"external": 1, "act-citation": 1},
            "type_mismatch_refs": {"external": 1, "act-citation": 1},
            "external_unverified_refs": {"external": 3, "act-citation": 1},
        })
        self.assertEqual(summary["by_site_status"]["expired_provision_refs"], {"live": 2, "repealed": 1})
        self.assertEqual(summary["by_site_status"]["dangling_refs"], {"live": 8, "not-in-force": 1})
        self.assertEqual(summary["live_sites"]["expired_provision_refs"], 2)
        self.assertEqual(summary["external_unverified_by_reason"], {R.IN_UNLOADED_INSTRUMENT: 0, R.NOWHERE: 2,
                                                                    R.WEB_LINK: 1, R.HOST_CLASH: 1})
        # Section 4 of this Act's repealed definition, a section, a sprocket.
        self.assertEqual(summary["defined_term_faults"], 3)
        self.assertEqual(summary["host_id_clashes"], 1)
        # No reference here is on two lists.
        self.assertEqual(summary["references_with_findings"], 9 + 2 + 3 + 2 + 2)
        lengths = self.counts["list_lengths"]
        self.assertEqual((lengths["shared_ids"], lengths["duplicate_ids"]), (1, 1))
        # The struck-out words and the convention's annex, read as host text.
        self.assertEqual(self.counts["non_operative"]["if_read_as_host"]["checks"], {
            "dangling_refs": 1, "repealed_provision_refs": 1, "expired_provision_refs": 0,
            "repealed_instrument_refs": 0, "type_mismatch_refs": 0, "external_unverified_refs": 1,
            "defined_term_faults": 0})
        by_kind = self.counts["reference_counts"]["by_kind"]
        self.assertEqual(by_kind["atidlm:link"], {"all": 1, "host": 1, "host_live_site": 1, "non_operative": 0})
        self.assertEqual(by_kind["intref"]["non_operative"], 2)

    def test_the_target_facts_are_in_the_extract(self):
        rows = self.rows()
        files = {row["file"]: row["status"] for row in rows if row["type"] == "file"}
        self.assertEqual(sorted(files.values()), ["in-force", "in-force", "not-in-force", "repealed"])
        ids = {(row["id"], row["class"]): (row["status"], row["scope"]) for row in rows if row["type"] == "id"}
        self.assertEqual(ids[("DLM111", "target")], ("repealed", "host"))  # inherited from its Part
        self.assertEqual(ids[("DLM121", "target")], ("live", "non-host"))  # amending text
        self.assertEqual(ids[("DLM131", "target")], ("live", "non-operative"))  # the convention's annex
        self.assertEqual(ids[("DLM141", "target")], ("live", "host"))  # an amendment-schedule group
        self.assertEqual(ids[("DLM107", "non-target")], ("repealed", "host"))  # a repealed definition's term
        self.assertEqual(ids[("DLM210", "target")], ("live", "non-host"))  # quoted
        titles = [row["citation_titles"] for row in rows if row["type"] == "ref" and row["citation_titles"]]
        self.assertEqual(titles, [["DLM200"]])

    def test_the_recount_reads_the_target_facts(self):
        # The same extract with one target fact changed: the count moves.
        rows = self.rows()
        for row in rows:
            if row["type"] == "id" and row["id"] == "DLM202":
                row["status"] = "live"
            if row["type"] == "id" and row["id"] == "DLM121":
                row["scope"] = "host"
        changed = R.recount(write_rows(rows, Path(self.tmp.name) / "changed.jsonl"))
        self.assertEqual(changed["summary"]["repealed_provision_refs"], 1)
        self.assertEqual(changed["summary"]["dangling_refs"], 8)
        self.assertEqual(changed["non_operative"]["if_read_as_host"]["checks"]["repealed_provision_refs"], 0)
        self.assertFalse(R.compare(changed, self.report)["equal"])

    def test_what_cannot_be_recounted_exactly_is_refused(self):
        rows = self.rows()
        tmp = Path(self.tmp.name)
        # Version 2 has no target facts.
        with self.assertRaisesRegex(R.RecountError, "needs version 3"):
            R.recount(write_rows([project(row, 2) for row in rows], tmp / "v2.jsonl"))
        # A refused file: the report's corpus index reads its ids.
        refused = [dict(row) for row in rows if row["type"] in ("header", "file")]
        refused[1].update(accepted=False, reasons=["unseen-markup"], status=None)
        with self.assertRaisesRegex(R.RecountError, "was refused"):
            R.recount(write_rows(refused, tmp / "refused.jsonl"))
        # Two read files with one root id.
        twins = [dict(row) for row in rows if row["type"] in ("header", "file")]
        twins[2]["root_id"] = twins[1]["root_id"]
        with self.assertRaisesRegex(R.RecountError, "also the root of another read file"):
            R.recount(write_rows(twins, tmp / "twins.jsonl"))
        # Out of order.
        with self.assertRaisesRegex(R.RecountError, "out of order"):
            R.recount(write_rows([rows[0]] + [row for row in rows[1:] if row["type"] == "file"][::-1],
                                 tmp / "order.jsonl"))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = recount_cli.main([str(tmp / "v2.jsonl")])
        self.assertEqual(code, 2)
        self.assertIn("cannot recount", err.getvalue())

    def test_the_command(self):
        tmp = Path(self.tmp.name)
        (tmp / "report.json").write_text(json.dumps(self.report), encoding="utf-8")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = recount_cli.main([str(self.extract), "-o", str(tmp / "counts.json"), "--expect-report",
                                     str(tmp / "report.json"), "--max-rss-mib", "1000000"])
        self.assertEqual(code, 0, err.getvalue())
        self.assertIn("byte for byte", err.getvalue())
        self.assertEqual(json.loads((tmp / "counts.json").read_text(encoding="utf-8")), self.counts)
        # A report that says otherwise, and a memory limit already passed.
        self.report["summary"]["dangling_refs"] += 1
        try:
            (tmp / "other.json").write_text(json.dumps(self.report), encoding="utf-8")
        finally:
            self.report["summary"]["dangling_refs"] -= 1
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = recount_cli.main([str(self.extract), "--expect-report", str(tmp / "other.json"),
                                     "--max-rss-mib", "1000000"])
        self.assertEqual(code, 1)
        self.assertIn("summary.dangling_refs: recount 9, report 10", err.getvalue())
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            self.assertEqual(recount_cli.main([str(self.extract), "--max-rss-mib", "1"]), 1)
        self.assertIn("memory limit", err.getvalue())


class CorpusTests(unittest.TestCase):
    def test_the_committed_recount_equals_the_committed_report_summary(self):
        # results/extract/recount.json is tools/extract_recount.py run on the
        # extract that results/extract/manifest.json describes; the report
        # summary is the corpus report's (docs/review/report_summary.py).
        recount = json.loads((ROOT / "results/extract/recount.json").read_text(encoding="utf-8"))
        summary = json.loads((ROOT / "results/corpus/report-summary.json").read_text(encoding="utf-8"))
        manifest = json.loads((ROOT / "results/extract/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(recount["extract"]["version"], 3)
        self.assertEqual(recount["extract"]["parser_revision"], manifest["parser_revision"])
        self.assertEqual(recount["extract"]["corpus_files"], manifest["corpus_files"])
        result = R.compare(recount, summary)
        self.assertEqual(result["differences"], [])
        self.assertTrue(result["equal"])
        self.assertEqual(result["sections"], ["list_lengths", "reference_counts", "summary"])
        # The counts the brief names: the ones a version 2 recount missed.
        self.assertEqual((recount["summary"]["dangling_refs"], recount["summary"]["repealed_provision_refs"],
                          recount["summary"]["expired_provision_refs"],
                          recount["summary"]["external_unverified_refs"]), (342, 8582, 109, 13608))


if __name__ == "__main__":
    unittest.main()
