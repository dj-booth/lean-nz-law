"""Hand-checked synthetic corpus: ingest, faults, Lean text, committed files."""

from __future__ import annotations

import filecmp
import json
import os
import re
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from nzlaw.faults import (  # noqa: E402
    CorpusIndex,
    defect_lists,
    lean_faults,
    resolve_instrument,
    statuses_agree,
)
from nzlaw.generate import (  # noqa: E402
    GenerateError,
    chunks,
    emit_check,
    emit_check_modules,
    even_groups,
    generate,
    hint,
    load_instruments,
)
from nzlaw.ingest import IngestError, _portable_path, ingest_files  # noqa: E402
from nzlaw.parse_xml import parse_instrument  # noqa: E402
from nzlaw.report import build_report  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "synthetic"
GOLDEN = json.loads((ROOT / "tests" / "golden" / "expected.json").read_text(encoding="utf-8"))


def _ingest(out: Path) -> list[dict]:
    ingest_files([FIXTURES], out)
    return load_instruments(out)


class PipelineTests(unittest.TestCase):
    def test_ingest_is_deterministic_and_marks_the_fixtures_synthetic(self):
        with TemporaryDirectory() as tmp:
            first = Path(tmp) / "a"
            second = Path(tmp) / "b"
            ingest_files([FIXTURES], first)
            ingest_files([FIXTURES], second)
            names = sorted(path.name for path in first.glob("*.json"))
            self.assertEqual(names, ["DLM-SYN-HOST.json", "DLM-SYN-OTHER.json", "DLM-SYN-REPEALED.json"])
            for name in names:
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())
            documents = load_instruments(first)
            self.assertTrue(all(item["classification"] == "synthetic" for item in documents))

    def test_hand_counted_shape(self):
        with TemporaryDirectory() as tmp:
            documents = {item["id"]: item for item in _ingest(Path(tmp))}
        host = documents["DLM-SYN-HOST"]
        paths = [(prov["ctx"], "/".join(prov["path"]), prov["id"], prov["status"]) for prov in host["provisions"]]
        self.assertEqual(
            paths,
            [
                ("body", "1", "DLM-H-1", "live"),
                ("body", "4", "DLM-H-4", "live"),
                ("body", "5A", "DLM-H-5A", "live"),
                ("body", "5A/1", "DLM-H-5A-1", "live"),
                ("body", "5A/1/a", "DLM-H-5A-1-a", "live"),
                ("body", "5A/1/a/ii", "DLM-H-5A-1-a-ii", "live"),
                ("body", "6", "DLM-H-6", "live"),
                ("body", "6/1", "DLM-H-6-1", "live"),
                ("body", "6/1/a", "DLM-H-6-1-a", "live"),
                ("body", "6/1/a/i", "DLM-H-6-1-a-i", "live"),
                ("body", "6/1/a/ii", "DLM-H-6-1-a-ii", "live"),
                ("body", "7", "DLM-H-7", "repealed"),
                ("body", "8", "DLM-H-8", "live"),
                ("body", "8", "DLM-H-8-DUP", "live"),
                ("body", "9", "DLM-H-9", "not-in-force"),
                ("body", "10", "DLM-H-10", "live"),
                ("body", "11", "DLM-H-11", "live"),
                ("body", "12", "DLM-H-12", "live"),
                ("sch1", "1", "DLM-H-SCH1-1", "live"),
                ("sch1", "2", "DLM-H-SCH1-2", "live"),
            ],
            paths,
        )
        self.assertEqual(host["defs"], ["Act"])
        section_12 = host["provisions"][-3]
        self.assertEqual(section_12["id"], "DLM-H-12")
        self.assertEqual(section_12["lang"], "mi-NZ")
        self.assertEqual(section_12["maori_spans"], ["Whakamārama", "He ture tauira tēnei."])
        section_4 = next(prov for prov in host["provisions"] if prov["id"] == "DLM-H-4")
        self.assertEqual(section_4["maori_spans"], ["taonga"])
        section_5a = next(prov for prov in host["provisions"] if prov["id"] == "DLM-H-5A")
        self.assertEqual(len(section_5a["history"]), 1)
        note = section_5a["history"][0]
        self.assertEqual(note["year"], "2021")
        self.assertEqual(note["number"], "12")
        self.assertEqual(note["amendment_date"], "1 March 2021")
        self.assertEqual(note["amending_provision"], "section 4")
        self.assertEqual(note["amending_provision_href"], "DLM-AMEND-4")
        self.assertIn("Synthetic Amendment Act 2021", note["amending_leg"])
        self.assertEqual(note["amending_operation"], "inserted")
        non_host_ids = {prov["id"] for prov in host["non_host_provisions"]}
        self.assertEqual(non_host_ids, {"DLM-INS-3A", "DLM-AMSCH-1"})
        kinds = {node["kind"] for node in host["tree"]}
        self.assertIn("part", kinds)
        self.assertIn("schedule", kinds)
        self.assertEqual(documents["DLM-SYN-REPEALED"]["status"], "repealed")
        self.assertEqual(documents["DLM-SYN-OTHER"]["status"], "in-force")

    def test_golden_faults_and_excluded_blocks(self):
        with TemporaryDirectory() as tmp:
            documents = _ingest(Path(tmp))
        faults = defect_lists(documents)
        for key in (
            "dangling_refs",
            "external_unverified_refs",
            "repealed_provision_refs",
            "expired_provision_refs",
            "repealed_instrument_refs",
            "duplicate_labels",
        ):
            self.assertEqual(faults[key], GOLDEN[key], key)
        self.assertEqual(faults["duplicate_ids"], [])
        host = next(item for item in documents if item["id"] == "DLM-SYN-HOST")
        host_hrefs = {ref["href"] for ref in host["refs"] if ref["host"]}
        for href in GOLDEN["excluded_hrefs"]:
            self.assertNotIn(href, host_hrefs)
            self.assertTrue(any(ref["href"] == href and ref["host"] is False for ref in host["refs"]))
        index = CorpusIndex.build(documents)
        resolved = resolve_instrument(host, index)
        self.assertTrue(statuses_agree(resolved, host, index))
        self.assertEqual(lean_faults(resolved), GOLDEN["lean"])
        by_internal = {(ref["site"], ref["target"]): ref["status"] for ref in resolved["int_refs"]}
        by_external = {(ref["site"], ref["href"], ref["document"]): ref for ref in resolved["ext_refs"]}
        for expected in GOLDEN["resolved_not_faults"]:
            if expected["document"] is None:
                self.assertEqual(by_internal[(expected["site"], expected["href"])], expected["status"])
            else:
                ref = by_external[(expected["site"], expected["href"], expected["document"])]
                self.assertEqual(ref["prov_status"], expected["status"])
                self.assertEqual(ref["instr_status"], "live")
        report = build_report(documents)
        self.assertIn("Not legal advice", report["disclaimer"])
        self.assertIn("Not an official version", report["disclaimer"])
        self.assertIn("not findings about New Zealand law", report["notice"])
        # Amendment links are checked (AUDIT-3 item 5), and so are dates,
        # deletions and versions (AUDIT-5 item 6); the todo says what is not.
        self.assertEqual(report["amendment_chains"]["status"], "checked")
        self.assertEqual(report["amendment_chains"]["links"], 1)
        self.assertIn("Not checked: notes on a Part or schedule itself", report["amendment_chains"]["todo"])
        self.assertEqual(report["amendment_chains"]["chain_checks"]["notes"], 1)
        # Te reo parity runs over the corpus (AUDIT-5 item 7); a report
        # without its results says so.
        self.assertEqual(report["te_reo_parity"]["status"], "not run")
        self.assertIn("tools/tereo_parity.py", report["te_reo_parity"]["note"])
        self.assertNotIn("te_reo_parity_findings", report["summary"])
        for other in documents:
            if other["id"] == "DLM-SYN-HOST":
                continue
            other_resolved = resolve_instrument(other, index)
            self.assertEqual(lean_faults(other_resolved), {
                "int_dangling": [],
                "int_repealed": [],
                "int_expired": [],
                "ext_dangling": [],
                "ext_repealed": [],
                "ext_expired": [],
                "ext_repealed_instr": [],
            })

    def test_source_path_does_not_depend_on_the_working_directory(self):
        source = FIXTURES / "synth-host-act.xml"
        previous = os.getcwd()
        try:
            os.chdir(ROOT.parent)
            from_parent = _portable_path(source)
        finally:
            os.chdir(previous)
        self.assertEqual(from_parent, "fixtures/synthetic/synth-host-act.xml")
        self.assertEqual(_portable_path(source), "fixtures/synthetic/synth-host-act.xml")

    def test_colliding_ids_are_refused_not_overwritten(self):
        def xml(ident: str) -> str:
            return (
                f'<?xml version="1.0"?><act id="{ident}" stage="in-force"><cover><title>T {ident}</title></cover>'
                '<body><prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov></body></act>'
            )

        with TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            (src / "a.xml").write_text(xml("act:1"), encoding="utf-8")
            (src / "b.xml").write_text(xml("act/1"), encoding="utf-8")
            with self.assertRaises(IngestError):
                ingest_files([src], Path(tmp) / "out")

        documents = [
            parse_instrument(xml(ident), f"{ident}.xml", classification="synthetic")
            for ident in ("DLM-1", "DLM1")
        ]
        with TemporaryDirectory() as tmp:
            with self.assertRaises(GenerateError):
                generate(documents, Path(tmp))
            self.assertFalse((Path(tmp) / "Gen").exists())

    def test_chunks_cover_every_item_once_and_hints_point_at_the_row(self):
        # Chunking must leave no gap and no overlap, and a two-level hint
        # must name the same row as the flat position; a position past the
        # end must name no row, so the kernel searches.
        rows = list(range(1003))
        for size in (1, 7, 250, 1003, 5000):
            parts = chunks(rows, size)
            self.assertEqual([item for part in parts for item in part], rows)
            self.assertTrue(all(0 < len(part) <= size for part in parts))
            for position in (0, 1, 249, 250, 251, 1002):
                chunk, offset = hint(position, size)
                self.assertEqual(parts[chunk][offset], position)
            chunk, offset = hint(len(rows), size)
            self.assertTrue(chunk >= len(parts) or offset >= len(parts[chunk]))
        self.assertEqual(chunks([], 250), [])

    def test_a_split_check_module_states_the_same_declarations(self):
        # AUDIT-4 item 3: an instrument with more reference chunks than the
        # per-module limit is split. The part modules and the last module
        # hold exactly the declarations of the one-file module; each part
        # holds at most the limit of chunks and their theorems; the last
        # module imports every part and holds no chunk theorem, so it runs
        # no lookup. Regenerating without a split removes the parts.
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            documents = _ingest(out / "json")
            index = CorpusIndex.build(documents)
            host = next(item for item in documents if item["id"] == "DLM-SYN-HOST")
            resolved = resolve_instrument(host, index)
            single = emit_check(host, resolved, ref_chunk=1)
            modules = emit_check_modules(host, resolved, ref_chunk=1, per_module=2)
            self.assertEqual(emit_check_modules(host, resolved, ref_chunk=1, per_module=10 ** 6),
                             [("Gen.Check.DlmSynHost", single)])
            names = [name for name, _ in modules]
            parts = names[:-1]
            self.assertEqual(names[-1], "Gen.Check.DlmSynHost")
            self.assertEqual(parts, [f"Gen.Check.DlmSynHost.Part{number}" for number in range(len(parts))])
            self.assertGreater(len(parts), 2)
            merged = [block for _, text in modules for block in _declarations(text)]
            self.assertEqual(sorted(merged), sorted(_declarations(single)))
            for name, text in modules[:-1]:
                chunk_defs = re.findall(r"^def \w+_[ie]\d+ :", text, re.MULTILINE)
                self.assertTrue(1 <= len(chunk_defs) <= 2, name)
                self.assertEqual(len(re.findall(r"ChunkAgrees", text)), len(chunk_defs), name)
            main = modules[-1][1]
            self.assertNotIn("ChunkAgrees", main)
            for part in parts:
                self.assertIn(f"import {part}\n", main)
            generate(documents, out / "split", ref_chunk=1, per_module=2)
            folder = out / "split" / "Gen" / "Check" / "DlmSynHost"
            self.assertEqual(sorted(path.name for path in folder.glob("*.lean")),
                             sorted(f"{part.rsplit('.', 1)[1]}.lean" for part in parts))
            checked = (out / "split" / "NzLaw" / "Checked.lean").read_text(encoding="utf-8")
            self.assertNotIn("Part0", checked)
            generate(documents, out / "split")
            self.assertFalse(folder.exists())
        self.assertEqual([len(group) for group in even_groups(list(range(45)), 12)], [12, 11, 11, 11])
        self.assertEqual(even_groups(list(range(5)), 12), [[0, 1, 2, 3, 4]])
        self.assertEqual(even_groups([], 12), [])

    def test_generator_matches_committed_files_and_has_no_forbidden_tactics(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            documents = _ingest(out / "json")
            generate(documents, out)
            for relative in ("Gen/Data", "Gen/Check", "NzLaw/Checked.lean"):
                self._assert_same(out / relative, ROOT / relative)
            report_dir = out / "report"
            from nzlaw.report import write_report

            write_report(documents, report_dir)
            self._assert_same(report_dir, ROOT / "results" / "fixtures")
            self._assert_same(out / "json", ROOT / "fixtures" / "synthetic" / "normalized")
            self.assertEqual(sorted(path.name for path in (out / "Gen").glob("*.lean")), [])
            lean_text = "\n".join(path.read_text(encoding="utf-8") for path in (out / "Gen").glob("**/*.lean"))
            for suffix, pairs in GOLDEN["lean"].items():
                rendered = _render_pairs(pairs)
                self.assertIn(f"_{suffix} :", lean_text)
                self.assertIn(rendered, lean_text)
        forbidden = []
        lean_files = list(ROOT.glob("*.lean")) + list((ROOT / "NzLaw").glob("**/*.lean")) + list((ROOT / "Gen").glob("**/*.lean"))
        self.assertTrue(lean_files)
        for path in lean_files:
            text = path.read_text(encoding="utf-8")
            if re.search(r"\bsorry\b|native_decide|decide\s*\+native|^\s*admit\b", text, re.MULTILINE):
                forbidden.append(path)
        self.assertEqual(forbidden, [])

    def _assert_same(self, generated: Path, committed: Path):
        if generated.is_dir():
            names = sorted(path.name for path in generated.iterdir() if path.is_file())
            committed_names = sorted(path.name for path in committed.iterdir() if path.is_file())
            self.assertEqual(names, committed_names, committed)
            for name in names:
                self.assertTrue(
                    filecmp.cmp(generated / name, committed / name, shallow=False),
                    name,
                )
            return
        self.assertTrue(filecmp.cmp(generated, committed, shallow=False), committed)


EXCERPT = ROOT / "tests" / "golden" / "pco" / "crimes-act-1961-excerpt.xml"
# The non-host blocks of the orchestrator's probe (audit/mutate2.py).
PROBE_NON_HOST = {
    "amend", "amend.in", "quote", "quote.in", "schedule.amendments", "history", "history-note",
    "editorial-note", "amends-note", "notes", "example", "footnote", "cf", "skeletons", "skeleton.act",
    "reprint.note", "reprint.notes", "cover.reprint-note", "end.reprint-note", "cover", "front",
}


class RealExcerptMutationTests(unittest.TestCase):
    """The audit's mutations M1, M3 and M5 (mutate.py) and M7-M10 (mutate2.py),
    applied the same way to a pruned excerpt of the real Crimes Act 1961 XML.
    Each injected defect must be caught, as a finding and in the kernel's list."""

    def setUp(self):
        import xml.etree.ElementTree as ET

        self.ET = ET
        self.text = EXCERPT.read_text(encoding="utf-8")
        self.base = self._faults(self.text)

    def _faults(self, text: str) -> dict:
        document = parse_instrument(text, "excerpt.xml", classification="pco")
        index = CorpusIndex.build([document])
        resolved = resolve_instrument(document, index)
        self.assertTrue(statuses_agree(resolved, document, index))
        return {"lists": defect_lists([document]), "lean": lean_faults(resolved)}

    def _tree(self):
        root = self.ET.fromstring(self.text.encode("utf-8"))
        parent = {child: node for node in root.iter() for child in node}
        return root, parent

    @staticmethod
    def _ancestors(el, parent):
        out = []
        while el in parent:
            el = parent[el]
            out.append(el)
        return out

    def _host(self, el, parent) -> bool:
        return not any(
            node.tag in PROBE_NON_HOST or (node.get("quote") or "").strip() for node in self._ancestors(el, parent)
        )

    def _section_intrefs(self, root, parent, count):
        found = []
        for el in root.iter("intref"):
            above = self._ancestors(el, parent)
            if self._host(el, parent) and any(node.tag == "prov" for node in above) and not any(
                node.tag in ("entry", "empowering-prov") for node in above
            ):
                found.append(el)
                if len(found) == count:
                    break
        return found

    def _mutate(self, root) -> dict:
        return self._faults(self.ET.tostring(root, encoding="unicode"))

    def _new_dangling(self, after: dict) -> list[tuple[str, str]]:
        before = {(row["site"], row["target_id"], row["reason"]) for row in self.base["lists"]["dangling_refs"]}
        return [
            (row["target_id"], row["reason"])
            for row in after["lists"]["dangling_refs"]
            if (row["site"], row["target_id"], row["reason"]) not in before
        ]

    def _assert_caught(self, after: dict, targets: list[str], reason_prefix: str):
        new = self._new_dangling(after)
        self.assertEqual([target for target, _ in new], targets)
        for _, reason in new:
            self.assertTrue(reason.startswith(reason_prefix), reason)
        kernel = [target for _, target in after["lean"]["int_dangling"]]
        for target in targets:
            self.assertIn(target, kernel)

    def test_base_excerpt_has_no_dangling_reference(self):
        self.assertEqual(self.base["lists"]["dangling_refs"], [])
        self.assertEqual(len(self.base["lists"]["repealed_provision_refs"]), 6)

    def test_m1_fake_id_in_section_text(self):
        # A well-formed id nothing carries is absent; the probe's own
        # "AUDITFAKE" ids are not PCO-shaped, so they are malformed.
        root, parent = self._tree()
        for number, el in enumerate(self._section_intrefs(root, parent, 5)):
            el.set("href", f"DLM9999999{number}")
        self._assert_caught(self._mutate(root), [f"DLM9999999{n}" for n in range(5)], "absent")
        root, parent = self._tree()
        for number, el in enumerate(self._section_intrefs(root, parent, 5)):
            el.set("href", f"AUDITFAKE{number}")
        self._assert_caught(self._mutate(root), [f"AUDITFAKE{n}" for n in range(5)], "malformed-href")

    def test_m3_repealing_a_cited_section_is_caught_for_every_citation(self):
        root, parent = self._tree()
        ids = {el.get("id"): el for el in root.iter() if el.get("id")}
        cited = [el.get("href") for el in self._section_intrefs(root, parent, 100)]
        target = next(h for h in cited if ids.get(h) is not None and ids[h].tag == "prov"
                      and not ids[h].get("deletion-status"))
        ids[target].set("deletion-status", "repealed")
        after = self._mutate(root)
        before = len(self.base["lists"]["repealed_provision_refs"])
        self.assertEqual(len(after["lists"]["repealed_provision_refs"]) - before, cited.count(target))
        self.assertIn(target, [t for _, t in after["lean"]["int_repealed"]])

    def test_m4_a_duplicated_section_number_is_one_finding(self):
        # audit/mutate.py M4 relabels a live body section to its neighbour's
        # number; every subsection and paragraph under it then collides too
        # (9 rows before AUDIT-3 item 4). It must be one finding, with the
        # rest under "cascade".
        root, _ = self._tree()
        body = root.find("body")
        first, second = [el for el in body.findall("prov")][:2]
        second.find("label").text = first.find("label").text
        after = self._mutate(root)["lists"]["duplicate_labels"]
        new = [row for row in after if row not in self.base["lists"]["duplicate_labels"]]
        self.assertEqual(len(new), 1, new)
        self.assertEqual(new[0]["ids"], [first.get("id"), second.get("id")])
        self.assertEqual(new[0]["kind"], "live")
        self.assertTrue(new[0]["cascade"])

    def test_m7_link_to_another_reference_element(self):
        root, parent = self._tree()
        refs = [el for el in root.iter() if el.tag in ("intref", "extref") and el.get("id")]
        targets = [refs[-1 - k].get("id") for k in range(3)]
        for el, target in zip(self._section_intrefs(root, parent, 3), targets):
            el.set("href", target)
        self._assert_caught(self._mutate(root), targets, "href points at a non-target element (kind ")

    def test_m8_link_to_a_history_note(self):
        root, parent = self._tree()
        notes = [el.get("id") for el in root.iter("history-note") if el.get("id")][:3]
        for el, target in zip(self._section_intrefs(root, parent, 3), notes):
            el.set("href", target)
        self._assert_caught(self._mutate(root), notes, "href points at a non-target element (kind history-note)")

    def test_m9_link_to_a_provision_in_non_host_text(self):
        root, parent = self._tree()
        non_host = [
            el.get("id") for el in root.iter()
            if el.get("id") and el.tag in ("prov", "subprov", "label-para", "para") and not self._host(el, parent)
        ][:3]
        self.assertEqual(len(non_host), 3)
        for el, target in zip(self._section_intrefs(root, parent, 3), non_host):
            el.set("href", target)
        self._assert_caught(self._mutate(root), non_host, "target is in non-host text (skeleton)")

    def test_m10_link_to_a_defined_term_element(self):
        root, parent = self._tree()
        terms = [el.get("id") for el in root.iter("def-term") if el.get("id")][:2]
        for el, target in zip(self._section_intrefs(root, parent, 2), terms):
            el.set("href", target)
        self._assert_caught(self._mutate(root), terms, "href points at a non-target element (kind def-term)")


def _declarations(text: str) -> list[str]:
    """The top-level ``def`` and ``theorem`` blocks of a Lean module."""

    blocks: list[str] = []
    current: list[str] | None = None
    for line in text.splitlines():
        if line.startswith(("def ", "theorem ")):
            if current is not None:
                blocks.append("\n".join(current).rstrip())
            current = [line]
        elif current is not None:
            current.append(line)
    if current is not None:
        blocks.append("\n".join(current).rstrip())
    return blocks


def _render_pairs(pairs: list[list[str]]) -> str:
    if not pairs:
        return "[]"
    return "[" + ", ".join(f'("{site}", "{target}")' for site, target in pairs) + "]"


if __name__ == "__main__":
    unittest.main()
