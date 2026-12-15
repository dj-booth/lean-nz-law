import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from verify.corpus import inputs, preflight
from verify.recount import recount


class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = self.root / "manifest.jsonl"

    def add(self, name, xml, folder="act-public"):
        path = self.root / "xml" / folder / (name + ".xml")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(xml.encode())
        with self.manifest.open("a") as rows:
            print(json.dumps(dict(version_id=name, work_id=name, title=name, group=folder,
                                  xml_path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                  status="in_force", fetch_state="downloaded")), file=rows)
        return path

    def test_reports_every_bad_document(self):
        self.add("A", "<act><x></act>")
        self.add("B", "<act><y>")
        with self.manifest.open("a") as rows:
            print(json.dumps(dict(group="test", status="in_force", xml_path=None, work_id="C",
                                  title="Unavailable", fetch_state="http_404")), file=rows)
        result = preflight(self.root, inputs(self.root))
        self.assertEqual([e["element"] for e in result["errors"]], ["x", "y"])
        self.assertTrue(all(e["file"] and e["error"] for e in result["errors"]))
        self.assertEqual(result["unavailable"][0]["work_id"], "C")

    def test_recursive_and_disk_index(self):
        self.add("A", '<act id="a"><extref href="p"/></act>')
        self.add("B", '<regulation><prov id="p" deletion-status="expired"/></regulation>', "secondary")
        files = inputs(self.root)
        self.assertFalse(preflight(self.root, files)["errors"])
        result, differences = recount(files)
        self.assertFalse(differences)
        self.assertEqual(result["totals"]["files"], 2)
        self.assertEqual(result["totals"]["expired_provision_refs"], 1)

    def test_census_and_exact_value_delta(self):
        from verify.census import build, encode, decode
        self.add("A", '<act><prov id="a" deletion-status="spent"><label-para quote="2"/>'
                 '<leg-title/><leg-title href="1" xml:lang="mi-NZ"/></prov></act>')
        pilot = self.root / "pilot"
        pilot.mkdir()
        (pilot / "base.xml").write_text('<act><prov id="b"/></act>')
        out = self.root / "results"
        build(self.root, pilot, out)
        report = json.loads((out / "census.json").read_bytes())
        row = dict(zip(report["columns"], report["per_instrument"]["A"]))
        self.assertEqual(len(row), len(report["columns"]))
        self.assertEqual(row, report["totals"])
        self.assertEqual((row["leg-title"], row["leg-title@href"], row["xml:lang=mi-NZ"]), (2, 1, 1))
        self.assertEqual(row["deletion-status=spent"], 1)
        self.assertEqual(row["quote=2"], 1)
        markup = json.loads((out / "markup.json").read_bytes())
        self.assertEqual(markup["new_elements"], ["label-para", "leg-title"])
        self.assertEqual(markup["new_values"]["id"], ["a"])
        values = {f"DLM{n:04}" for n in range(150) if n != 91} | {"x", "", "DLM001", "DLM1"}
        self.assertEqual({s for entry in encode(values) for s in decode(entry)}, values)

    def test_resolution_boundaries(self):
        from verify.links import Index, walk
        from xml.etree import ElementTree as ET
        self.add("A", '<act id="a"><prov id="s"/><quote quote="2"><prov id="q"/></quote>'
                 '<part deletion-status="expired"><prov id="e"/></part><text id="n"/></act>')
        self.add("B", '<regulation id="b"><prov id="p"/></regulation>', "secondary")
        with self.manifest.open("a") as rows:
            print(json.dumps(dict(group="act-public", work_id="R", title="Repealed Act", status="repealed",
                                  xml_path=None, fetch_state="metadata_only")), file=rows)
        index = Index(self.root)
        def resolve(xml):
            root = ET.fromstring(xml)
            return [index.resolve("A", node, stack)[0]
                    for node, stack, *_ in walk(root, {"intref", "extref"})]
        self.assertEqual(resolve('<body><intref href="s"/><intref href="p"/><extref href="p"/>'
                                 '<intref href="e"/><extref href="q"/><intref href="n"/>'
                                 '<intref href="z"/><extref href="z"/><intref/></body>'),
                         ["structural", "absent_locally_found_elsewhere", "structural", "expired",
                          "quoted_or_amending", "non_target_id", "truly_absent", "undetermined", "undetermined"])
        self.assertEqual(resolve('<citation><extref href="x"/><leg-title href="b">B</leg-title></citation>'),
                         ["truly_absent"])
        self.assertEqual(resolve('<citation><extref href="x"/><leg-title>Repealed Act</leg-title></citation>'),
                         ["outside.repealed"])
        index.ids["p"].append(index.ids["s"][0])
        self.assertEqual(resolve('<extref href="p"/>'), ["undetermined"])

    def test_source_excerpt(self):
        from verify.baseline import excerpt
        path = self.add("A", '<act>ō<intref id="a" href="a"/>one<intref id="b" href="x"/>two</act>')
        lines = excerpt(path, dict(kind="intref", ordinal=2, id="b", href="x"))
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[1], '<intref id="b" href="x"/>')

    def test_language_is_inherited_and_scopes_are_local(self):
        from verify.duplicates import inspect
        from xml.etree import ElementTree as ET
        root = ET.fromstring('<act><body><part xml:lang="mi-NZ"><prov id="p"><label>1</label></prov>'
                             '</part><prov id="p"><label>1</label></prov><prov id="b"><label>2</label>'
                             '</prov><prov id="b"><label>2</label></prov><prov deletion-status="revoked">'
                             '<label>1</label></prov></body><schedule><label>1</label><prov>'
                             '<label>2</label></prov></schedule></act>')
        totals, rows = inspect(root)
        for kind in ("id", "prov"):
            self.assertEqual(totals[kind + ".within_language"], 1)
            self.assertEqual(totals[kind + ".parallel_only"], 1)
        self.assertEqual(totals["prov.includes_excluded.within_language"], 1)

    def test_run_restart_and_layout_evidence(self):
        from verify.parallels import analyse
        from xml.etree import ElementTree as ET
        xml = ('<act><body><prov id="P"><prov.body><subprov xml:lang="mi-NZ"><label>1</label>'
               '</subprov><subprov><label>2</label></subprov><subprov><label>1</label></subprov>'
               '<subprov><label>2</label></subprov></prov.body></prov></body></act>')
        root = ET.fromstring(xml)
        result = analyse(root)
        self.assertEqual(result["outcome"], "compared groups match")
        self.assertEqual(len(result["pairs"][0]["tag_exceptions"]), 1)
        root.findall(".//subprov")[-1].find("label").text = "4"
        row = analyse(root)["pairs"][0]
        self.assertEqual(row["site"], "P")
        self.assertEqual(row["differences"][0]["mi"], ["subprov 1", "subprov 2"])
        self.assertEqual(row["differences"][0]["en"], ["subprov 1", "subprov 4"])

    def test_local_mi_does_not_imply_parallel_text(self):
        from verify.parallels import analyse
        from xml.etree import ElementTree as ET
        result = analyse(ET.fromstring('<act><body><prov><prov.body><subprov xml:lang="mi-NZ">'
                     '<label>1</label></subprov><subprov><label>2</label></subprov></prov.body>'
                     '</prov></body></act>'))
        self.assertEqual(result["outcome"], "undetermined")
        self.assertEqual(len(result["undetermined"]), 1)

    def test_history_numbers_title_variants_and_conflicts(self):
        from verify.chains import identify, series_keys
        from verify.links import Index
        from xml.etree import ElementTree as ET
        self.add("act_public_2000_1", '<act id="root"><prov id="p"/></act>')
        with self.manifest.open("a") as rows:
            print(json.dumps(dict(group="secondary-legislation-pco-drafted",
                                  work_id="secondary-legislation_pco-drafted_1999_002",
                                  title="Old Regulations", status="revoked",
                                  xml_path=None, fetch_state="metadata_only")), file=rows)
        index = Index(self.root)
        def match(title, suffix):
            n = ET.fromstring('<history-note><amending-leg>' + title +
                              '</amending-leg> ' + suffix + '.</history-note>')
            return identify(index, series_keys(index), n[0], n)[:2]
        self.assertEqual(match("Variant", "(SR 1999/2)"),
                         ("secondary-legislation_pco-drafted_1999_002", "number"))
        self.assertEqual(match("Missing", "(1999 No 8)")[1], "absent_title_and_number")
        self.assertEqual(match("Missing", "(2000 No 1 (L))")[1], "outside_series")
        self.assertEqual(match("Missing", "")[1], "undetermined_title_only")
        self.assertEqual(match("Old Regulations", "(2000 No 1)")[1], "undetermined_conflict")

    def test_inactive_references_are_not_presumed_stale(self):
        from verify.chains import build
        self.add("A", '<act><body><part id="T"><heading>Transitional provisions</heading>'
                 '<citation><extref href="q"/><leg-title>Past Act</leg-title></citation>'
                 '</part><leg-title>Past Act</leg-title></body></act>')
        with self.manifest.open("a") as rows:
            print(json.dumps(dict(group="act-public", work_id="act_public_1990_4", title="Past Act",
                                  status="repealed", xml_path=None, fetch_state="metadata_only")), file=rows)
        build(self.root, self.root)
        d = json.loads((self.root / "chains.json").read_bytes())
        self.assertEqual(d["inactive_context"]["repealed.host.leg-title"],
                         {"stale": 0, "transitional/savings": 1, "undetermined": 1})
        self.assertEqual(d["inactive_context"]["repealed.host.extref"]["transitional/savings"], 1)

    def test_corpus_absence_is_independent_of_owner_and_label(self):
        from verify.baseline import baseline
        self.add("A", '<act><citation>Section <extref href="x">14(2)</extref> of '
                 '<leg-title href="b">B</leg-title></citation><citation>'
                 '<extref href="y">Part 1</extref> of Schedule 3 of B</citation>'
                 '<extref href="z"/><extref href="http://example.invalid"/>'
                 '<quote><prov id="shared"/></quote><extref href="shared"/></act>')
        self.add("B", '<act id="b"><body><prov id="shared"><label>14</label></prov>'
                 '<part id="body"><label>1</label></part></body><schedule deletion-status="repealed">'
                 '<label>3</label><head1 id="part"><label>Part 1</label></head1></schedule></act>')
        baseline(self.root, self.root)
        d = json.loads((self.root / "dangling-baseline.json").read_bytes())
        self.assertEqual(d["absent_from_corpus"]["host.extref"],
                         dict(total=4, by_owner=dict(cited_root=1, loaded_title_only=1, no_owner=1, url=1)))
        self.assertEqual(d["results"]["host.extref"]["truly_absent.loaded_owner"], 1)
        self.assertEqual(d["preferred_nonembedded"]["host.extref"], {"structural": 1})
        rows = json.loads((self.root / "absent-001.json").read_bytes())["rows"]
        first, second = (r["label_hint"]["matches"][0] for r in rows)
        self.assertEqual((first["id"], first["deleted"]), ("shared", False))
        self.assertEqual((second["id"], second["deleted"]), ("part", True))

    def test_end_matter_and_renumbering(self):
        from verify.baseline import baseline
        self.add("A", '<act><body><prov id="s2"><label>2</label><citation>'
                 '<intref href="old">clause 2</intref> of the agreement</citation></prov></body>'
                 '<end><promulgation><issue-authority><intref href="absent">section 2</intref>'
                 '</issue-authority></promulgation></end></act>')
        baseline(self.root, self.root)
        rows = json.loads((self.root / "absent-001.json").read_bytes())["rows"]
        self.assertEqual([r["scope"] for r in rows], ["host", "nonhost"])
        agreement, authority = [r["renumbering_hint"] for r in rows]
        self.assertEqual(agreement["matches"][0]["id"], "s2")
        self.assertTrue(agreement["matches"][0]["scope_differs"])
        self.assertEqual((agreement["status"], authority["status"]), ("probable", "label_match"))

    def test_schedule_scopes_and_explicit_alternatives(self):
        from verify.duplicates import inspect
        from xml.etree import ElementTree as ET
        root = ET.fromstring('<act><schedule><head3><heading>Article 1</heading></head3>'
                             '<prov><label>1</label></prov><head3><heading>Article 2</heading></head3>'
                             '<prov><label>1</label></prov><head6><heading>Alternative A</heading></head6>'
                             '<prov><label>2</label></prov><head6><heading>Alternative B</heading></head6>'
                             '<prov><label>2</label></prov><prov><label>3</label><prov.body>[one] text'
                             '</prov.body></prov><para>or</para><prov><label>3</label><prov.body>[two] text'
                             '</prov.body></prov><prov><label>Clause</label><heading>A1—Title</heading>'
                             '</prov><prov><label>Clause</label><heading>B2—Title</heading></prov>'
                             '</schedule><body><prov><label>1</label></prov><prov><label>1</label>'
                             '<para xml:lang="mi-NZ"/></prov></body></act>')
        counts, rows = inspect(root)
        self.assertEqual(counts["prov.alternatives"], 1)
        self.assertEqual(counts["prov.possible_untagged_parallel"], 1)
        self.assertEqual(counts["prov.within_language"], 0)

    def test_hand_check_strata_and_deterministic_windows(self):
        from verify.baseline import baseline
        self.add("B", '<act id="b"><prov id="p"><label>1</label></prov></act>')
        with self.manifest.open("a") as manifest:
            print(json.dumps(dict(group="act-public", work_id="past", title="Past", status="repealed",
                                  xml_path=None, fetch_state="metadata_only")), file=manifest)
        self.add("A", "<act>" + "".join(
            f'<citation><extref href="m{i}">section 1</extref> of B</citation>'
            f'<extref href="n{i}"/><citation><extref href="o{i}"/> of Past</citation>'
            for i in range(12)) + '<end><extref href="excluded"/></end></act>')
        baseline(self.root, self.root)
        sample = self.root / "extref-sample.json"
        first = sample.read_bytes()
        data = json.loads(first)["rows"]
        self.assertCountEqual([r["stratum"] for r in data], ["loaded_owner", "no_owner", "outside"] * 10)
        self.assertEqual(len({r["ordinal"] for r in data}), 30)
        for row in data:
            self.assertEqual(len(row["excerpt"]), 3)
            self.assertIn(row["href"], row["excerpt"][1])
            self.assertEqual(row["scope"], "host")
        baseline(self.root, self.root)
        self.assertEqual(first, sample.read_bytes())

    def test_insertwords_inherit_scope_and_struckoutwords_are_audited(self):
        from verify.duplicates import inspect
        from verify.links import walk
        from xml.etree import ElementTree as ET
        inner = '<insertwords><prov id="p"><label>1</label><intref href="p"/></prov></insertwords>'
        for tag in ("amend", "amend.in", "quote", "quote.in", "schedule.amendments", "struckoutwords"):
            root = ET.fromstring(f'<body>{inner}<{tag}>{inner}</{tag}></body>')
            self.assertEqual([(embedded, block) for *_, embedded, deleted, block in
                              walk(root, {"intref"}, ids=True)],
                             [(False, "")] * 2 + [(True, "embedded" if tag == "struckoutwords" else tag)] * 2)
            self.assertEqual(inspect(root)[0]["host.labelled"], 1)
        self.add("A", f'<act>{inner}<amend><quote>{inner}</quote></amend>'
                 '<struckoutwords/><struckoutwords><text>words</text></struckoutwords></act>')
        self.assertEqual(preflight(self.root, inputs(self.root))["word_markers"],
                         dict(insertwords=2, inside_amend_or_quote=1, struckoutwords=2,
                              struck_with_children=1, struck_with_text=1))

    def test_parity_includes_labels_in_inserted_text(self):
        from verify.parallels import compare
        from xml.etree import ElementTree as ET
        item = ET.fromstring('<insertwords><label-para><label>a</label></label-para></insertwords>')
        self.assertEqual(compare([item], list(item))["differences"], [])
        self.assertEqual(compare([item], [])["differences"][0]["mi"], ["label-para a"])
