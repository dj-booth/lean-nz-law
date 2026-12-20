"""The canonical extract (queue 07 items 1 and 2): the validator against the
spec's golden example and its mutations, shards with their manifest, and
Claude's emitter (tools/extract.py)."""

from __future__ import annotations

import gzip
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "docs" / "review"))

import compare_extracts  # noqa: E402
import extract as extract_cli  # noqa: E402
import extract_check  # noqa: E402
import ingest as ingest_cli  # noqa: E402
import make_extract_golden  # noqa: E402
from nzlaw.extract_format import VERSION, canonical_line, iter_lines, project, write_shards  # noqa: E402
from nzlaw.extract_validate import Validator, check_manifest, compare_manifests  # noqa: E402

GOLDEN = ROOT / "tests" / "golden" / "extract"
EXAMPLE = GOLDEN / "example.jsonl"
EXAMPLE_V3 = GOLDEN / "example-v3.jsonl"
SYNTHETIC_GOLDEN = GOLDEN / "synthetic.jsonl"
SYNTHETIC_GOLDEN_V3 = GOLDEN / "synthetic-v3.jsonl"

GOOD = """<?xml version="1.0"?>
<act id="DLM1"><cover><title>Good Act 2001</title></cover><body>
  <prov id="DLM2"><label>1</label><prov.body><para><text>Text.</text></para></prov.body></prov>
</body></act>
"""
# Refused: an element outside the vocabulary. Its root is in Maori.
REFUSED = """<?xml version="1.0"?>
<regulation id="LMS10" xml:lang="mi-NZ"><cover><title>Refused Regulations 2020</title></cover><body>
  <prov id="LMS11"><label>1</label><prov.body><para><text>Text.</text></para></prov.body></prov>
  <mystery-note id="LMS12"><para><text>Not read.</text></para></mystery-note>
</body></regulation>
"""
BROKEN = "<act id='DLM9'><body>"
TWIN = GOOD.replace("Good Act 2001", "Good Act 2001 (copy)")
# One invented Act with the cases the spec settles: a reference in an
# unnumbered subsection without an id, a Maori span without an id, an
# Arbortext link, a reference in a definition, a history note with repeated
# and private-Act identifiers, a repeal over a not-in-force subsection, a
# schedule inserted by amending text inside a numbered provision, a quoted
# link, a provision without an id and one without a label, and a history note
# outside every provision.
EDGE = """<?xml version="1.0"?>
<act id="DLM100" xmlns:atidlm="http://www.arbortext.com/namespace/atidlm"><cover><title>Edge Act 2001</title></cover>
<body>
  <prov id="DLM101"><label>1</label><prov.body>
    <subprov><label>1</label><para><text>See <intref href="DLM102" id="DLM110">section 2</intref>.</text>
      <label-para><label>a</label><para><text>A <text xml:lang="mi-NZ">kupu</text> and
        <atidlm:link atidlm:xmlId="DLM111"><atidlm:linkcontent>section 2</atidlm:linkcontent>
        <atidlm:resourcepair atidlm:markupType="intref" atidlm:targetXmlId="DLM102" atidlm:sourceXmlId="DLM111"/>
        </atidlm:link>.</text></para></label-para>
    </para></subprov>
    <subprov><label/><para><text>An unnumbered subsection.</text></para></subprov>
    <subprov id="DLM112"><label>2</label><para><text>In this section,</text>
      <def-para id="DLM103"><para><text><def-term>thing</def-term> is as in <intref href="DLM101">section 1</intref>.</text>
      </para></def-para>
    </para></subprov>
  </prov.body>
  <notes><history><history-note id="DLM113">Section 1 amended, on <amendment-date>1 July 2002</amendment-date>, by
    <amending-provision href="DLM900" id="DLM114">section 4</amending-provision> of the
    <amending-leg>Other Act 2002</amending-leg> (2002 No 03), and on <amendment-date>1 July 2003</amendment-date>
    by (SR 2003/4), the <amending-leg>Other Act 2002</amending-leg> (2002 No 3) and (1996 No 1 (P)).</history-note>
  </history></notes></prov>
  <prov id="DLM104" deletion-status="repealed"><label>2</label><prov.body>
    <subprov deletion-status="not-in-force"><label>1</label><para><text>See
      <extref href="DLM901">another Act</extref>.</text></para></subprov>
  </prov.body></prov>
  <prov id="DLM105"><label>3</label><prov.body><subprov><label>1</label><para><text>Insert:</text><amend>
    <schedule id="DLM106"><label>M</label><schedule.provisions><prov id="DLM107"><label>1</label><prov.body><para>
      <text>The <quote.in href="DLM902">Quoted Act</quote.in>.</text></para></prov.body></prov>
      <prov><label>2</label><prov.body><para><text>A clause without an id.</text></para></prov.body>
        <notes><history><history-note id="DLM117">Clause 2 inserted by (2004 No 5).</history-note></history></notes>
      </prov></schedule.provisions>
    </schedule></amend></para></subprov></prov.body></prov>
  <prov><label>4</label><prov.body><para><text>No id.</text></para></prov.body></prov>
  <prov id="DLM108"><prov.body><para><text>No label.</text></para></prov.body></prov>
</body>
<end><schedule id="DLM109"><label>1</label><schedule.provisions><prov id="DLM115"><label>1</label><prov.body><para>
  <text>Clause.</text></para></prov.body></prov></schedule.provisions>
  <notes><history><history-note id="DLM116">Schedule 1 replaced, on <amendment-date>2 July 2003</amendment-date>,
    by (SR 2003/4).</history-note></history></notes>
</schedule></end>
</act>
"""
# Non-operative matter (format version 2): struck-out words, a paragraph
# marked skeleton="yes", and a convention whose end matter holds a signature
# block and an annexed schedule. The convention's article stays host text.
NON_OPERATIVE = """<?xml version="1.0"?>
<act id="DLM200"><cover><title>Treaty Act 2001</title></cover>
<body>
  <prov id="DLM201"><label>1</label><prov.body><subprov><label>1</label><para><text>See
    <intref href="DLM211">clause 1 of the Annex</intref><struckoutwords> and
    <intref href="DLM209">article 1</intref></struckoutwords>.</text>
    <label-para skeleton="yes"><label>a</label><para><text>See <intref href="DLM201">section 1</intref>.</text>
    </para></label-para></para></subprov></prov.body></prov>
</body>
<end><schedule id="DLM205"><label>1</label><conv id="DLM206"><conv.body>
  <prov id="DLM209"><label>1</label><prov.body><para><text>Article.</text></para></prov.body></prov>
  </conv.body><conv.end><signature-block><sig.para>Done at Wellington.</sig.para></signature-block>
  <schedule.group><schedule id="DLM210"><label>A</label><schedule.provisions>
    <prov id="DLM211"><label>1</label><prov.body><para><text>See <intref href="DLM209">article 1</intref>.</text>
    </para></prov.body></prov>
  </schedule.provisions></schedule></schedule.group></conv.end></conv></schedule></end>
</act>
"""
# Version 3's target facts (queue 12): an instrument not yet in force, a
# Part's repeal inherited by its section and by the references in it, an
# amendment schedule's groups (targets a host reference may land on), and an
# extref in a citation with one leg-title.
TARGETS = """<?xml version="1.0"?>
<act id="DLM300" stage="not-in-force"><cover><title>Targets Act 2001</title></cover><body>
  <part id="DLM301" deletion-status="repealed"><label>1</label><heading>Old</heading>
    <prov id="DLM302"><label>1</label><prov.body><para><text>See <intref href="DLM311" id="DLM303">Part 1 of
      Schedule 1</intref> and the <citation><leg-title href="DLM900">Other Act 2001</leg-title>,
      <extref href="DLM901" id="DLM304">section 1</extref></citation>.</text></para></prov.body></prov>
  </part>
</body>
<schedule.group><schedule id="DLM310"><label>1</label><heading>Amendments</heading>
  <schedule.amendments><schedule.amendments.group1 id="DLM311"><heading>Part 1</heading>
    <schedule.amendments.group2 id="DLM312"><heading>Other Act 2001</heading></schedule.amendments.group2>
  </schedule.amendments.group1></schedule.amendments>
</schedule></schedule.group>
</act>
"""


def problems_of(lines: list[bytes]) -> list[str]:
    validator = Validator(limit=1000)
    for line in lines:
        validator.feed(line)
    found, _ = validator.finish()
    return found


def example_rows() -> list[dict]:
    return [json.loads(line) for line in EXAMPLE.read_bytes().splitlines()]


def example_v3_rows() -> list[dict]:
    return [json.loads(line) for line in EXAMPLE_V3.read_bytes().splitlines()]


def lines_of(rows: list[dict]) -> list[bytes]:
    return [canonical_line(row) for row in rows]


class ValidatorTests(unittest.TestCase):
    def test_the_golden_example_is_valid(self):
        self.assertEqual(problems_of(EXAMPLE.read_bytes().splitlines(keepends=True)), [])
        with redirect_stdout(io.StringIO()) as out:
            code = extract_check.main([str(EXAMPLE)])
        self.assertEqual(code, 0)
        summary = json.loads(out.getvalue())
        self.assertEqual(summary["rows_by_type"],
                         {"file": 2, "header": 1, "id": 8, "lang": 2, "note": 1, "provision": 6, "ref": 3})

    def assertCaught(self, rows: list[dict], fragment: str, raw: list[bytes] | None = None):
        found = problems_of(raw if raw is not None else lines_of(rows))
        self.assertTrue(any(fragment in text for text in found), f"{fragment!r} not in {found}")

    def test_each_break_is_caught(self):
        rows = example_rows()
        spaced = [line.replace(b'","', b'", "', 1) for line in lines_of(rows)]
        self.assertCaught(rows, "canonical form", raw=spaced)

        def changed(index: int, **fields) -> list[dict]:
            copy = [dict(row) for row in rows]
            copy[index].update(fields)
            for key, value in list(copy[index].items()):
                if value is KeyError:
                    del copy[index][key]
            return copy

        ids = [n for n, row in enumerate(rows) if row["type"] == "id"]
        provisions = [n for n, row in enumerate(rows) if row["type"] == "provision"]
        refs = [n for n, row in enumerate(rows) if row["type"] == "ref"]
        notes = [n for n, row in enumerate(rows) if row["type"] == "note"]
        self.assertCaught(changed(ids[1], kind=KeyError), "missing field")
        self.assertCaught(changed(ids[1], text="body text"), "unknown field")
        self.assertCaught(changed(ids[1], ordinal=9), "out of order")
        self.assertCaught(changed(ids[2], **{"class": "non-target"}), "has class non-target")
        self.assertCaught(changed(0, version=True), "field 'version'")
        self.assertCaught(changed(0, corpus_files=3), "corpus_files")
        self.assertCaught(changed(provisions[0], id="EX2"), "no target id row of kind prov")
        self.assertCaught(changed(provisions[1], path=["1", "2"]), "does not end in its label")
        self.assertCaught(changed(refs[0], site_id="EX2"), "is not a target id")
        self.assertCaught(changed(notes[0], provision_id="EX6"), "is not a prov id")
        self.assertCaught(changed(provisions[2], status="gone"), "field 'status'")
        # Both root language fields (queue 06 addendum A6 item 4): lang is
        # root_lang, or en-NZ when the root has none.
        self.assertCaught(changed(1, lang="mi-NZ"), "lang 'mi-NZ' is not root_lang 'en-NZ'")
        # Format version 2: non_operative on every provision and ref, never
        # with host.
        self.assertCaught(changed(refs[0], non_operative=True), "ref 1 is both host and non-operative")
        self.assertCaught(changed(provisions[0], non_operative=True), "provision 1 is both host and non-operative")
        self.assertCaught(changed(provisions[5], non_operative=KeyError), "missing field(s) ['non_operative']")
        self.assertCaught(changed(refs[1], non_operative=1), "field 'non_operative'")
        swapped = list(rows)
        swapped[ids[0]], swapped[ids[1]] = swapped[ids[1]], swapped[ids[0]]
        self.assertCaught(swapped, "out of order")
        # A refused file has only its file record.
        refused = rows + [{"type": "id", "file": "example-refused.xml", "ordinal": 1, "id": "EX20", "kind": "act",
                           "class": "target"}]
        self.assertCaught(refused, "refused, but has ['id'] records")
        self.assertCaught(rows[1:], "the first line is not a header")

    def test_a_version_1_extract_is_still_read(self):
        # Version 1 (11eefe3, and Astra's extract) has no non_operative field.
        rows = example_rows()
        old = [{key: value for key, value in row.items() if key != "non_operative"} for row in rows]
        old[0]["version"] = 1
        self.assertEqual(problems_of(lines_of(old)), [])
        # Each version holds its own fields.
        self.assertTrue(any("unknown field(s) ['non_operative']" in text
                            for text in problems_of(lines_of([old[0]] + rows[1:]))))
        self.assertTrue(any("missing field(s) ['non_operative']" in text
                            for text in problems_of(lines_of([rows[0]] + old[1:]))))
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "x"
            write_shards(lines_of(old), out, old[0], limit=700)
            self.assertEqual(json.loads((out / "manifest.json").read_text(encoding="utf-8"))["version"], 1)
            self.assertEqual(check_manifest(out / "manifest.json"), [])

    def test_shards_and_manifest_round_trip(self):
        rows = example_rows()
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "x"
            manifest = write_shards(lines_of(rows), out, rows[0], limit=700)
            self.assertGreater(len(manifest["shards"]), 2)
            self.assertEqual(manifest["rows"], len(rows))
            self.assertTrue(all(shard["jsonl_bytes"] <= 700 for shard in manifest["shards"]))
            self.assertEqual(check_manifest(out / "manifest.json"), [])
            self.assertEqual(list(iter_lines(out)), lines_of(rows))
            with redirect_stdout(io.StringIO()):
                self.assertEqual(extract_check.main([str(out / "manifest.json")]), 0)
            # Tampering with one shard is caught by its hash and row count.
            shard = out / manifest["shards"][1]["path"]
            data = gzip.decompress(shard.read_bytes())
            shard.write_bytes(gzip.compress(data.replace(b'"EX', b'"XX', 1), mtime=0))
            self.assertTrue(any("do not match" in text for text in check_manifest(out / "manifest.json")))
            # The same lines give the same bytes again.
            again = Path(tmp) / "y"
            write_shards(lines_of(rows), again, rows[0], limit=700)
            write_shards(lines_of(rows), out, rows[0], limit=700)
            self.assertEqual([p.read_bytes() for p in sorted(out.iterdir())],
                             [p.read_bytes() for p in sorted(again.iterdir())])

    def test_a_manifest_in_another_schema_is_reported_not_a_crash(self):
        rows = example_rows()
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "x"
            manifest = write_shards(lines_of(rows), out, rows[0], limit=700)
            # The draft's manifest: no format, sizes, file names or header fields.
            draft = {"encoding": "gzip", "rows": manifest["rows"], "shards": [
                {key: shard[key] for key in ("path", "rows", "jsonl_sha256", "bytes", "sha256")}
                for shard in manifest["shards"]]}
            (out / "manifest.json").write_text(json.dumps(draft), encoding="utf-8")
            found = check_manifest(out / "manifest.json")
            self.assertIn("manifest: wrong format or version", found)
            self.assertIn("extract-00000.jsonl.gz: the manifest lacks ['jsonl_bytes', 'first_file', 'last_file']",
                          found)
            self.assertFalse(any("do not match" in text for text in found))
            # What it does hold is still checked.
            shard = out / "extract-00001.jsonl.gz"
            shard.write_bytes(gzip.compress(gzip.decompress(shard.read_bytes()).replace(b"\n", b" \n", 1), mtime=0))
            self.assertIn("extract-00001.jsonl.gz: uncompressed bytes do not match the manifest",
                          check_manifest(out / "manifest.json"))

    def test_the_version_3_example(self):
        # Version 3 (queue 12) is version 2 and the target facts: the same
        # rows, and without the new fields the version 2 example, byte for byte.
        self.assertEqual(VERSION, 3)
        rows = example_v3_rows()
        self.assertEqual(problems_of(lines_of(rows)), [])
        self.assertEqual(b"".join(canonical_line(project(row, 2)) for row in rows), EXAMPLE.read_bytes())
        self.assertEqual(lines_of([project(row, 1) for row in rows]),
                         lines_of([project(row, 1) for row in example_rows()]))
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(extract_check.main([str(EXAMPLE_V3)]), 0)
        self.assertEqual(json.loads(out.getvalue())["rows_by_type"],
                         {"file": 2, "header": 1, "id": 8, "lang": 2, "note": 1, "provision": 6, "ref": 3})
        with TemporaryDirectory() as tmp:
            write_shards(lines_of(rows), Path(tmp) / "x", rows[0], limit=900)
            self.assertEqual(check_manifest(Path(tmp) / "x" / "manifest.json"), [])

    def test_each_version_3_break_is_caught(self):
        rows = example_v3_rows()

        def changed(index: int, **fields) -> list[dict]:
            copy = [dict(row) for row in rows]
            copy[index].update(fields)
            for key, value in list(copy[index].items()):
                if value is KeyError:
                    del copy[index][key]
            return copy

        def caught(changed_rows: list[dict], fragment: str) -> None:
            found = problems_of(lines_of(changed_rows))
            self.assertTrue(any(fragment in text for text in found), f"{fragment!r} not in {found}")

        read = next(n for n, row in enumerate(rows) if row["type"] == "file" and row["accepted"])
        refused = next(n for n, row in enumerate(rows) if row["type"] == "file" and not row["accepted"])
        ids = {row["id"]: n for n, row in enumerate(rows) if row["type"] == "id"}
        refs = [n for n, row in enumerate(rows) if row["type"] == "ref"]
        caught(changed(ids["EX3"], scope=KeyError), "missing field(s) ['scope']")
        caught(changed(ids["EX3"], scope="elsewhere"), "field 'scope'")
        caught(changed(ids["EX3"], status="gone"), "field 'status'")
        caught(changed(read, status=None), "read, but has no instrument status")
        caught(changed(refused, status="in-force"), "refused, but has the instrument status")
        caught(changed(read, status="lapsed"), "field 'status'")
        # The root is host text and live.
        caught(changed(ids["EX1"], scope="non-host"), "the root id EX1 has scope 'non-host'")
        # An id row agrees with the provision and the reference that describe
        # the same element.
        caught(changed(ids["EX5"], status="live"),
               "provision 3 id EX5 has no target id row with its status 'repealed' and scope 'host'")
        caught(changed(ids["EX3"], scope="non-operative"),
               "provision 1 id EX3 has no target id row with its status 'live' and scope 'host'")
        caught(changed(ids["EX7"], scope="host"),
               "ref 3 ref_id EX7 has no id row with its site status 'live' and scope 'non-host'")
        caught(changed(ids["EX4"], status="repealed"),
               "ref 1 ref_id EX4 has no id row with its site status 'live' and scope 'host'")
        # Only an extref has citation titles.
        caught(changed(refs[0], citation_titles=["DLM1"]), "ref 1 is a intref with citation titles")
        # A version 3 header over version 2 rows, and the other way round.
        old = [project(row, 2) for row in rows]
        caught([rows[0]] + old[1:], "missing field(s) ['scope', 'status']")
        caught([old[0]] + rows[1:], "unknown field(s) ['scope', 'status']")


def ingest_and_extract(tmp: Path, files: dict[str, str], manifest: list[dict] | None = None,
                       version: int = 2) -> list[dict]:
    """Ingest XML files written to tmp/xml, extract them in format
    ``version`` and return the rows (the stream is checked against the spec
    on the way). The tests written for version 2 read its projection."""

    src = tmp / "xml"
    src.mkdir()
    for name, text in files.items():
        (src / name).write_text(text, encoding="utf-8")
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        ingest_cli.main([str(src), "-o", str(tmp / "norm"), "--classification", "pco"])
        args = [str(tmp / "norm"), "-o", str(tmp / "extract"), "--format-version", str(version)]
        if manifest is not None:
            (tmp / "manifest.jsonl").write_text("".join(json.dumps(row) + "\n" for row in manifest), encoding="utf-8")
            args += ["--manifest", str(tmp / "manifest.jsonl")]
        code = extract_cli.main(args)
    if code != 0:
        raise AssertionError(f"tools/extract.py exited {code}")
    lines = list(iter_lines(tmp / "extract"))
    found = problems_of(lines)
    if found:
        raise AssertionError(f"the extract breaks the spec: {found[:5]}")
    if check_manifest(tmp / "extract" / "manifest.json"):
        raise AssertionError("the manifest does not match the shards")
    return [json.loads(line) for line in lines]


def of_type(rows: list[dict], kind: str, name: str) -> list[dict]:
    """The rows of one type in one file, without type, file and ordinal (the
    ordinals are checked by the validator)."""

    return [{key: value for key, value in row.items() if key not in ("type", "file", "ordinal")}
            for row in rows if row["type"] == kind and row.get("file") == name]


class EmitterTests(unittest.TestCase):
    def test_the_synthetic_fixtures_give_the_golden_extract(self):
        lines = make_extract_golden.synthetic_lines()
        self.assertEqual(problems_of(lines), [])
        self.assertEqual(b"".join(lines), SYNTHETIC_GOLDEN.read_bytes(),
                         "run docs/review/make_extract_golden.py and read the diff")
        with TemporaryDirectory() as tmp:
            extract_cli.build(make_extract_golden.SYNTHETIC, None, None, Path(tmp))
            header = json.loads(next(iter_lines(Path(tmp))))
        self.assertRegex(header["parser_revision"], r"^sha256:[0-9a-f]{64}$")
        self.assertEqual(header["parser_revision"], extract_cli.parser_revision())

    def test_the_same_input_gives_the_same_bytes(self):
        with TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "a", Path(tmp) / "b"
            for out in (first, second, first):
                extract_cli.build(make_extract_golden.SYNTHETIC, None, None, out, limit=3000)
            names = sorted(path.name for path in first.iterdir())
            self.assertEqual(names, sorted(path.name for path in second.iterdir()))
            self.assertGreater(len(names), 4)
            self.assertEqual([(first / name).read_bytes() for name in names],
                             [(second / name).read_bytes() for name in names])
            self.assertEqual(check_manifest(first / "manifest.json"), [])
            # A regenerated extract is checked against a committed manifest.
            expected = json.loads((second / "manifest.json").read_text(encoding="utf-8"))
            with redirect_stdout(io.StringIO()):
                self.assertEqual(extract_check.main([str(first), "--expect", str(second / "manifest.json")]), 0)
            expected["shards"][2]["jsonl_sha256"] = "0" * 64
            expected["parser_revision"] = "sha256:" + "1" * 64
            self.assertEqual(compare_manifests(json.loads((first / "manifest.json").read_text(encoding="utf-8")),
                                               expected), [
                f"manifest: parser_revision is {extract_cli.parser_revision()!r}, expected {expected['parser_revision']!r}",
                "extract-00002.jsonl.gz: jsonl_sha256 differs from the expected manifest"])

    def test_a_refused_file_gives_only_its_file_record(self):
        manifest = [{"work_id": "act_public_2001_1", "xml_path": "corpus/act/a.xml"},
                    {"work_id": "act_public_2001_9", "xml_path": None}]
        with TemporaryDirectory() as tmp:
            rows = ingest_and_extract(Path(tmp), {"a.xml": GOOD, "b.xml": REFUSED, "d.xml": BROKEN, "e.xml": TWIN},
                                      manifest)
        files = {row["file"]: row for row in rows if row["type"] == "file"}
        self.assertEqual(rows[0]["corpus_files"], 4)
        self.assertEqual(files["a.xml"], {
            "type": "file", "file": "a.xml", "ordinal": 1, "work": "act_public_2001_1", "root": "act",
            "root_id": "DLM1", "root_lang": None, "lang": "en-NZ", "accepted": True, "reasons": []})
        self.assertEqual(files["b.xml"], {
            "type": "file", "file": "b.xml", "ordinal": 1, "work": None, "root": "regulation",
            "root_id": "LMS10", "root_lang": "mi-NZ", "lang": "mi-NZ", "accepted": False,
            "reasons": ["unseen-markup"]})
        self.assertEqual(files["d.xml"], {
            "type": "file", "file": "d.xml", "ordinal": 1, "work": None, "root": None, "root_id": None,
            "root_lang": None, "lang": None, "accepted": False, "reasons": ["not-well-formed"]})
        self.assertEqual((files["e.xml"]["root_id"], files["e.xml"]["accepted"], files["e.xml"]["reasons"]),
                         ("DLM1", False, ["collision"]))
        for name in ("b.xml", "d.xml", "e.xml"):
            self.assertEqual([row["type"] for row in rows if row.get("file") == name], ["file"])
        self.assertEqual([row["type"] for row in rows if row.get("file") == "a.xml"],
                         ["file", "id", "id", "provision"])

    def test_the_cases_the_spec_settles(self):
        with TemporaryDirectory() as tmp:
            rows = ingest_and_extract(Path(tmp), {"edge.xml": EDGE})
        self.assertEqual([(row["id"], row["kind"], row["class"]) for row in of_type(rows, "id", "edge.xml")], [
            ("DLM100", "act", "target"), ("DLM101", "prov", "target"), ("DLM110", "intref", "non-target"),
            ("DLM112", "subprov", "target"), ("DLM103", "def-para", "target"),
            ("DLM113", "history-note", "non-target"), ("DLM114", "amending-provision", "non-target"),
            ("DLM104", "prov", "target"), ("DLM105", "prov", "target"), ("DLM106", "schedule", "target"),
            ("DLM107", "prov", "target"), ("DLM117", "history-note", "non-target"), ("DLM108", "prov", "target"),
            ("DLM109", "schedule", "target"), ("DLM115", "prov", "target"),
            ("DLM116", "history-note", "non-target")])
        provisions = [(row["id"], row["kind"], row["label"], row["path"], row["host"], row["status"],
                       row["deletion-status"]) for row in of_type(rows, "provision", "edge.xml")]
        self.assertEqual(provisions, [
            ("DLM101", "prov", "1", ["1"], True, "live", None),
            (None, "subprov", "1", ["1", "1"], True, "live", None),
            (None, "label-para", "a", ["1", "1", "a"], True, "live", None),
            # The unnumbered subsection is not a provision.
            ("DLM112", "subprov", "2", ["1", "2"], True, "live", None),
            # The outer repeal wins over the not-in-force inside it.
            ("DLM104", "prov", "2", ["2"], True, "repealed", "repealed"),
            (None, "subprov", "1", ["2", "1"], True, "repealed", "not-in-force"),
            ("DLM105", "prov", "3", ["3"], True, "live", None),
            (None, "subprov", "1", ["3", "1"], True, "live", None),
            # A schedule starts a new path, even inside section 3(1).
            ("DLM107", "prov", "1", ["1"], False, "live", None),
            (None, "prov", "2", ["2"], False, "live", None),
            (None, "prov", "4", ["4"], True, "live", None),
            ("DLM108", "prov", None, [], True, "live", None),
            ("DLM115", "prov", "1", ["1"], True, "live", None)])
        self.assertTrue(all(row["lang"] == "en-NZ" for row in of_type(rows, "provision", "edge.xml")))
        refs = [(row["kind"], row["ref_id"], row["href"], row["host"], row["site_id"], row["site_status"])
                for row in of_type(rows, "ref", "edge.xml")]
        self.assertEqual(refs, [
            # The subsection and paragraph have no id: the site is the section.
            ("intref", "DLM110", "DLM102", True, "DLM101", "live"),
            ("atidlm:link", None, "DLM102", True, "DLM101", "live"),
            ("intref", None, "DLM101", True, "DLM103", "live"),
            ("amending-provision", "DLM114", "DLM900", False, "DLM101", "live"),
            ("extref", None, "DLM901", True, "DLM104", "repealed"),
            ("quote.in", None, "DLM902", False, "DLM107", "live")])
        self.assertEqual(of_type(rows, "note", "edge.xml"), [
            {"id": "DLM113", "provision_id": "DLM101",
             "identifiers": ["Act 2002 No 3", "SR 2003/4", "Act 2002 No 3", "Act 1996 No 1 (P)"],
             "titles": ["Other Act 2002", "Other Act 2002"], "dates": ["1 July 2002", "1 July 2003"]},
            # The nearest provision has no id; section 3 (DLM105) is further out.
            {"id": "DLM117", "provision_id": None, "identifiers": ["Act 2004 No 5"], "titles": [], "dates": []},
            # Outside every provision.
            {"id": "DLM116", "provision_id": None, "identifiers": ["SR 2003/4"], "titles": [],
             "dates": ["2 July 2003"]}])
        # The span has no id; its nearest ancestor with one is the section.
        self.assertEqual(of_type(rows, "lang", "edge.xml"), [{"id": "DLM101", "kind": "text", "lang": "mi-NZ"}])
        # No non-operative matter here.
        self.assertFalse(any(row["non_operative"] for row in rows if row["type"] in ("provision", "ref")))

    def test_non_operative_matter(self):
        with TemporaryDirectory() as tmp:
            rows = ingest_and_extract(Path(tmp), {"treaty.xml": NON_OPERATIVE})
        self.assertEqual(rows[0]["version"], 2)
        provisions = [(row["id"], row["kind"], row["path"], row["host"], row["non_operative"])
                      for row in of_type(rows, "provision", "treaty.xml")]
        self.assertEqual(provisions, [
            ("DLM201", "prov", ["1"], True, False),
            (None, "subprov", ["1", "1"], True, False),
            (None, "label-para", ["1", "1", "a"], False, True),
            # The convention's article is host text; its annex is not.
            ("DLM209", "prov", ["1"], True, False),
            ("DLM211", "prov", ["1"], False, True)])
        refs = [(row["href"], row["host"], row["non_operative"], row["site_id"])
                for row in of_type(rows, "ref", "treaty.xml")]
        self.assertEqual(refs, [
            ("DLM211", True, False, "DLM201"),
            ("DLM209", False, True, "DLM201"),
            ("DLM201", False, True, "DLM201"),
            ("DLM209", False, True, "DLM211")])
        # The annex's elements stay targets.
        self.assertIn(("DLM211", "prov", "target"), [(row["id"], row["kind"], row["class"])
                                                    for row in of_type(rows, "id", "treaty.xml")])

    def test_version_3_target_facts(self):
        with TemporaryDirectory() as tmp:
            rows = ingest_and_extract(Path(tmp), {"edge.xml": EDGE, "targets.xml": TARGETS, "treaty.xml": NON_OPERATIVE},
                                      version=3)
        self.assertEqual(rows[0]["version"], 3)
        self.assertEqual({row["file"]: row["status"] for row in rows if row["type"] == "file"},
                         {"edge.xml": "in-force", "targets.xml": "not-in-force", "treaty.xml": "in-force"})
        self.assertEqual([(row["id"], row["status"], row["scope"]) for row in of_type(rows, "id", "edge.xml")], [
            ("DLM100", "live", "host"), ("DLM101", "live", "host"), ("DLM110", "live", "host"),
            ("DLM112", "live", "host"), ("DLM103", "live", "host"),
            # A history note and its link are not host text.
            ("DLM113", "live", "non-host"), ("DLM114", "live", "non-host"),
            ("DLM104", "repealed", "host"), ("DLM105", "live", "host"),
            # The schedule amending text inserts, and its clause.
            ("DLM106", "live", "non-host"), ("DLM107", "live", "non-host"), ("DLM117", "live", "non-host"),
            ("DLM108", "live", "host"), ("DLM109", "live", "host"), ("DLM115", "live", "host"),
            ("DLM116", "live", "non-host")])
        self.assertEqual([(row["id"], row["kind"], row["status"], row["scope"])
                          for row in of_type(rows, "id", "targets.xml")], [
            ("DLM300", "act", "live", "host"),
            # The Part's repeal is inherited by its section and the references in it.
            ("DLM301", "part", "repealed", "host"), ("DLM302", "prov", "repealed", "host"),
            ("DLM303", "intref", "repealed", "host"), ("DLM304", "extref", "repealed", "host"),
            ("DLM310", "schedule", "live", "host"),
            # An amendment schedule's groups: targets a host reference may land on.
            ("DLM311", "schedule.amendments.group1", "live", "host"),
            ("DLM312", "schedule.amendments.group2", "live", "host")])
        self.assertEqual([(row["id"], row["scope"]) for row in of_type(rows, "id", "treaty.xml")], [
            ("DLM200", "host"), ("DLM201", "host"), ("DLM205", "host"), ("DLM206", "host"), ("DLM209", "host"),
            # The convention's end matter: non-operative.
            ("DLM210", "non-operative"), ("DLM211", "non-operative")])
        # Only an extref carries the leg-title hrefs of the citation around it.
        self.assertEqual([(row["kind"], row["citation_titles"]) for row in of_type(rows, "ref", "targets.xml")],
                         [("intref", []), ("leg-title", []), ("extref", ["DLM900"])])
        self.assertFalse(any(row["citation_titles"] for row in rows
                             if row["type"] == "ref" and row["file"] != "targets.xml"))

    def test_an_earlier_version_is_the_projection_of_version_3(self):
        with TemporaryDirectory() as tmp:
            rows = ingest_and_extract(Path(tmp), {"edge.xml": EDGE, "targets.xml": TARGETS, "treaty.xml": NON_OPERATIVE},
                                      version=3)
            for version in (2, 1):
                out = Path(tmp) / f"extract-v{version}"
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(extract_cli.main([str(Path(tmp) / "norm"), "-o", str(out),
                                                       "--format-version", str(version)]), 0)
                lines = list(iter_lines(out))
                self.assertEqual(json.loads(lines[0])["version"], version)
                self.assertEqual(problems_of(lines), [])
                self.assertEqual(lines, lines_of([project(row, version) for row in rows]))
            with self.assertRaisesRegex(extract_cli.ExtractError, "format version 4"):
                extract_cli.build(Path(tmp) / "norm", None, None, Path(tmp) / "x", version=4)

    def test_the_synthetic_fixtures_give_the_version_3_golden_extract(self):
        lines = make_extract_golden.synthetic_lines(3)
        self.assertEqual(problems_of(lines), [])
        self.assertEqual(b"".join(lines), SYNTHETIC_GOLDEN_V3.read_bytes(),
                         "run docs/review/make_extract_golden.py and read the diff")
        self.assertEqual(lines_of([project(json.loads(line), 2) for line in lines]),
                         SYNTHETIC_GOLDEN.read_bytes().splitlines(keepends=True))

    def test_old_json_and_counts_that_do_not_add_up_are_refused(self):
        with TemporaryDirectory() as tmp:
            norm = Path(tmp) / "norm"
            norm.mkdir()
            old = json.loads((make_extract_golden.SYNTHETIC / "DLM-SYN-OTHER.json").read_text(encoding="utf-8"))
            (norm / "DLM-SYN-OTHER.json").write_text(json.dumps(old), encoding="utf-8")
            listing = {"kind": "ingest-refusals", "summary": {"files_read": 2}, "refusals": []}
            (Path(tmp) / "norm.refusals.json").write_text(json.dumps(listing), encoding="utf-8")
            with self.assertRaisesRegex(extract_cli.ExtractError, "says 2 files were read"):
                extract_cli.build(norm, Path(tmp) / "norm.refusals.json", None, Path(tmp) / "x")
            del old["notes"]
            (norm / "DLM-SYN-OTHER.json").write_text(json.dumps(old), encoding="utf-8")
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(extract_cli.main([str(norm), "-o", str(Path(tmp) / "x")]), 2)
            self.assertIn("written before the extract fields existed", err.getvalue())


def compared(tmp: Path, a_rows: list[dict], b_rows: list[dict], b_raw: list[bytes] | None = None):
    """Run docs/review/compare_extracts.py on two extracts; return its exit
    code, summary and difference rows."""

    (tmp / "a.jsonl").write_bytes(b"".join(lines_of(a_rows)))
    (tmp / "b.jsonl").write_bytes(b"".join(b_raw if b_raw is not None else lines_of(b_rows)))
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        code = compare_extracts.main([str(tmp / "a.jsonl"), str(tmp / "b.jsonl"), "-o", str(tmp / "out")])
    if code == 2:
        return code, None, []
    summary = json.loads((tmp / "out" / "summary.json").read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in iter_lines(tmp / "out" / "rows" / "manifest.json")]
    return code, summary, rows


def nonzero(summary: dict, scope: str = "all_files") -> dict[str, int]:
    return {name: count for name, count in summary["classes"][scope].items() if count}


class CompareTests(unittest.TestCase):
    def test_an_extract_against_itself_has_no_difference(self):
        rows = example_rows()
        with TemporaryDirectory() as tmp:
            code, summary, diffs = compared(Path(tmp), rows, rows)
        self.assertEqual((code, nonzero(summary), diffs), (0, {}, []))
        self.assertEqual(summary["files"]["both_accepted"], 1)
        self.assertEqual(summary["row_totals"]["all_files"]["a"]["provision"], 6)
        self.assertEqual(set(summary["classes"]["all_files"]), set(compare_extracts.CLASSES))

    def test_each_difference_gets_its_class(self):
        rows = example_rows()
        changed = [dict(row) for row in rows]

        def where(kind: str, ordinal: int, name: str = "example-act.xml") -> dict:
            return next(row for row in changed if row["type"] == kind and row.get("file") == name
                        and row["ordinal"] == ordinal)

        where("provision", 3).update(label="2A", path=["2A"])
        where("ref", 1).update(href="EX8")
        where("id", 2).update(kind="front")
        where("lang", 2).update(id=None)
        where("file", 1).update(root_lang=None)
        changed.remove(where("note", 1))
        changed.insert(changed.index(where("id", 8)) + 1, {"type": "id", "file": "example-act.xml", "ordinal": 9,
                                                           "id": "EX9", "kind": "text", "class": "non-target"})
        with TemporaryDirectory() as tmp:
            code, summary, diffs = compared(Path(tmp), rows, changed)
        self.assertEqual(code, 0)
        self.assertEqual(nonzero(summary), {
            "file root_lang differs": 1, "id extra": 1, "id kind differs": 1, "lang id differs": 1,
            "note missing": 1, "provision label differs": 1, "provision path differs": 1, "ref href differs": 1})
        self.assertEqual(summary["differences"], {"all_files": 8, "both_accepted": 8})
        label = next(row for row in diffs if row["class"] == "provision label differs")
        self.assertEqual((label["a"], label["b"], label["a_ordinal"], label["key"]),
                         ("2", "2A", 3, {"id": "EX5", "kind": "prov", "label": "2"}))
        # One file read by one side only: all its rows count there, on both sides.
        refused = [dict(row) for row in rows]
        refused[-1].update(accepted=True, reasons=[])
        refused.append({"type": "id", "file": "example-refused.xml", "ordinal": 1, "id": "EX20", "kind": "act",
                        "class": "target"})
        with TemporaryDirectory() as tmp:
            _, summary, _ = compared(Path(tmp), rows, refused)
        self.assertEqual(nonzero(summary), {"accepted-by-one-only": 3})
        self.assertEqual(summary["files"]["accepted_by_one_only"], ["example-refused.xml"])
        self.assertEqual(nonzero(summary, "both_accepted"), {})
        # A file only one side has.
        with TemporaryDirectory() as tmp:
            _, summary, _ = compared(Path(tmp), rows, rows[:-1])
        self.assertEqual(nonzero(summary), {"file missing": 1})

    def test_schema_and_unclassified(self):
        rows = example_rows()
        # A field one side never carries is reported once and left out.
        no_lang = [{key: value for key, value in row.items() if not (row["type"] == "file" and key == "lang")}
                   for row in rows]
        no_lang[1]["root_lang"] = None
        with TemporaryDirectory() as tmp:
            code, summary, _ = compared(Path(tmp), rows, no_lang)
        self.assertEqual(code, 0)
        self.assertEqual([(item["side"], item["type"], item["field"]) for item in summary["schema"]],
                         [("b", "file", "lang")])
        self.assertEqual(nonzero(summary), {"file root_lang differs": 1})
        # A field only some rows carry, an unknown field, a line that is not
        # JSON: unclassified, and the exit status is 1.
        some = [dict(row) for row in rows]
        del next(row for row in some if row["type"] == "provision")["status"]
        next(row for row in some if row["type"] == "ref")["text"] = "words"
        raw = lines_of(some)
        raw.insert(3, b"not json\n")
        with TemporaryDirectory() as tmp:
            code, summary, _ = compared(Path(tmp), rows, some, raw)
        self.assertEqual(code, 1)
        self.assertEqual(summary["unclassified"]["count"], 3)
        problems = sorted(item["problem"] for item in summary["unclassified"]["first"])
        self.assertEqual(problems, ["not JSON", "provision.status missing on 1 of 6 rows",
                                    "ref: fields the type does not have ['text']"])

    def test_a_version_1_extract_against_a_version_2_one(self):
        # The field version 1 lacks is listed under schema and left out;
        # every other field is compared.
        rows = example_rows()
        old = [{key: value for key, value in row.items() if key != "non_operative"} for row in rows]
        old[0]["version"] = 1
        with TemporaryDirectory() as tmp:
            code, summary, diffs = compared(Path(tmp), rows, old)
        self.assertEqual((code, nonzero(summary), diffs), (0, {}, []))
        self.assertEqual([(item["side"], item["type"], item["field"]) for item in summary["schema"]],
                         [("b", "provision", "non_operative"), ("b", "ref", "non_operative")])
        # Between two version 2 extracts it is compared.
        flipped = [dict(row) for row in rows]
        struck = next(row for row in flipped if row["type"] == "ref" and row["non_operative"])
        struck["non_operative"] = False
        with TemporaryDirectory() as tmp:
            _, summary, diffs = compared(Path(tmp), rows, flipped)
        self.assertEqual(nonzero(summary), {"ref non_operative differs": 1})

    def test_a_version_2_extract_against_a_version_3_one(self):
        # The version 3 fields are listed under schema and left out; a field
        # neither side carries (a version 1 extract against a version 2 one
        # above) is not listed at all.
        rows = example_v3_rows()
        with TemporaryDirectory() as tmp:
            code, summary, diffs = compared(Path(tmp), rows, [project(row, 2) for row in rows])
        self.assertEqual((code, nonzero(summary), diffs), (0, {}, []))
        self.assertEqual([(item["side"], item["type"], item["field"]) for item in summary["schema"]],
                         [("b", "file", "status"), ("b", "id", "scope"), ("b", "id", "status"),
                          ("b", "ref", "citation_titles")])
        # Between two version 3 extracts the target facts are compared.
        flipped = [dict(row) for row in rows]
        next(row for row in flipped if row["type"] == "id" and row["id"] == "EX5")["status"] = "live"
        next(row for row in flipped if row["type"] == "id" and row["id"] == "EX7")["scope"] = "host"
        next(row for row in flipped if row["type"] == "file" and row["accepted"])["status"] = "repealed"
        next(row for row in flipped if row["type"] == "ref")["citation_titles"] = ["DLM1"]
        with TemporaryDirectory() as tmp:
            _, summary, _ = compared(Path(tmp), rows, flipped)
        self.assertEqual(nonzero(summary), {"file status differs": 1, "id status differs": 1, "id scope differs": 1,
                                            "ref citation_titles differs": 1})

    def test_an_input_that_cannot_be_read_exits_2(self):
        rows = example_rows()
        with TemporaryDirectory() as tmp:
            (Path(tmp) / "a.jsonl").write_bytes(b"".join(lines_of(rows)))
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = compare_extracts.main([str(Path(tmp) / "a.jsonl"), str(Path(tmp) / "nowhere.jsonl"),
                                              "-o", str(Path(tmp) / "out")])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
