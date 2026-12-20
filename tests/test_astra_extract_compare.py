"""Structural comparison against archive output and isolated injected changes."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.extract import document
from verify.extract_adapter import history, provisions, REVISION
from verify.extract_compare import CLASSES, DISAGREEMENT, GAP, SCOPE, UNKNOWN, compare, files
from verify.extract_control import control
from verify.extract_io import encode, read_rows

RESULTS = ROOT / "results/astra/extract-diff"
HEADER = dict(type="header", format="nzlaw-extract", version=1, parser="astra",
              parser_revision="test", corpus_files=2)


def sample():
    yield HEADER.copy()
    for filename in ("a.xml", "b.xml"):
        content = "".join(f'<prov id="p{i}"><label>{i}</label><intref href="x"/>'
                          f'<history-note id="n{i}"/></prov>' for i in range(8))
        data = ('<act xml:lang="mi-NZ">' + content + '</act>').encode()
        groups = document(data, filename, filename[:-4], defaultdict(Counter))
        for row in groups["ref"] + groups["provision"]:
            del row["non_operative"]  # historical adapter comparisons are v1
        for kind in sorted(groups):
            yield from groups[kind]


def save(path, rows):
    path.write_bytes(b"".join(map(encode, rows)))
    return path


class ComparisonTests(unittest.TestCase):
    def test_positive_and_negative_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = save(folder / "input.jsonl", sample())
            injected = control(source)
            self.assertEqual(sum(injected["counts_all"].values()), len(CLASSES) - 1)
            self.assertEqual(injected["cause"], {DISAGREEMENT: 27, GAP: 0, SCOPE: 0})
            self.assertEqual(injected["cause_both_accepted"], {DISAGREEMENT: 26, GAP: 0, SCOPE: 0})
            equal = compare(source, source, folder / "equal")
            self.assertEqual(sum(equal["counts_all"].values()), 0)
            self.assertEqual(equal["populations"], {"both": 2})
            self.assertEqual(equal["agreement"]["representation"], 2)
            rows = list(sample())
            rows[-1]["unexpected"] = "unsupported"
            with self.assertRaisesRegex(ValueError, "Field name mismatch.*unexpected"):
                compare(save(folder / "other.jsonl", rows), source, folder / "diff")
            self.assertFalse((folder / "diff/diff-summary.json").exists())

    def test_schema_drift_even_on_both_sides_and_unmatched_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for kind, field in [("header", "parser_revision"), ("file", "file"), ("id", "id"),
                                ("lang", "lang"), ("note", "dates"), ("provision", "deletion-status"),
                                ("ref", "site_id")]:
                with self.subTest(kind=kind):
                    rows = list(sample())
                    row = next(r for r in rows if r["type"] == kind)
                    row["renamed"] = row.pop(field)
                    source = save(folder / "typo", rows)
                    with self.assertRaisesRegex(ValueError, f"Field name mismatch.*{field}.*renamed"):
                        compare(source, source, folder / "diff")
            empty = save(folder / "empty", [dict(HEADER, corpus_files=0)])
            with self.assertRaisesRegex(ValueError, "Field name mismatch.*site_id"):
                compare(empty, source, folder / "diff")

    def test_duplicate_ids_and_one_sided_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            rows = list(sample())
            ids = [r for r in rows if r["type"] == "id"]
            ids[1]["id"] = ids[0]["id"]
            source = save(folder / "original", rows)
            ids[1]["kind"] = "changed"
            other = save(folder / "other", [dict(HEADER, corpus_files=1)] +
                         [r for r in rows if r.get("file") == "a.xml"])
            result = compare(other, source, folder / "diff")
            self.assertEqual(result["counts_all"]["id missing"], 16)
            self.assertEqual(result["counts_all"]["accepted-by-one-only"], 1)
            self.assertEqual(result["counts_both_accepted"]["id kind differs"], 1)
            self.assertEqual(sum(result["counts_both_accepted"].values()), 1)
            first = next(read_rows(folder / "diff/diff-manifest.json"))
            self.assertEqual(first["key"], ["p0", 2])
            compare(other, source, folder / "diff", check=True)

    def test_causes_depend_on_projection_direction_and_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            rows = list(sample())
            first = {row["type"]: row for row in rows if row.get("file") == "a.xml"}
            first["file"]["root_lang"] = None
            first["provision"]["path"] = ["2", "7"]
            source = save(folder / "astra", rows)
            rows[0].update(parser="claude-normalized-adapter", parser_revision=REVISION)
            first["file"]["root_lang"] = "en-NZ"
            first["provision"]["path"] = ["7"]
            first["ref"]["site_id"] = None
            rows.remove(first["lang"])
            result = compare(save(folder / "adapter", rows), source, folder / "diff")
            self.assertEqual(result["cause"], {GAP: 2, SCOPE: 2, DISAGREEMENT: 0})
            self.assertEqual(result["agreement"], dict(jointly_accepted=2, core=2, representation=1,
                                                       host_path_or_site_differ=1, other_only=0))
            diff = list(read_rows(folder / "diff/diff-manifest.json"))
            self.assertEqual(Counter(r["cause"] for r in diff), {SCOPE: 2, GAP: 2})
            # Changing the label itself or site status must not be excused by the superclass.
            first["provision"]["label"] = "wrong"
            first["ref"]["site_status"] = "wrong"
            first["note"]["identifiers"] = ["invented"]
            first["file"]["root_lang"] = "wrong"
            result = compare(save(folder / "adapter", rows), source, folder / "changes")
            self.assertEqual(result["cause"], {GAP: 1, SCOPE: 0, DISAGREEMENT: 4})
            self.assertEqual(result["agreement"]["core"], 1)
            rows[0]["parser"] = "direct"
            result = compare(save(folder / "direct", rows), source, folder / "direct-diff")
            self.assertEqual(result["cause"], {GAP: 0, SCOPE: 0, DISAGREEMENT: 5})

    def test_truncated_or_disordered_input(self):
        rows = list(sample())[1:]
        for broken in [rows[::-1], rows[1:], rows + [rows[-1]], rows[:3]]:
            with self.assertRaises(ValueError):
                list(files(iter(broken), HEADER))

    def test_projection_preserves_order_and_rejects_drift(self):
        host = dict(kind="prov", label="1", id="p", host=True)
        embedded = dict(kind="label-para", label="a", id="", host=False)
        child = dict(kind="subprov", label="2", id="", host=True)
        doc = dict(source_path="test", tree=[dict(host, children=[
            dict(embedded, children=[]), dict(child, children=[])])],
            provisions=[host, child], non_host_provisions=[embedded])
        self.assertEqual(list(provisions(doc)), [host, embedded, child])
        doc["tree"][0]["label"] = "changed"
        with self.assertRaisesRegex(ValueError, "order"):
            list(provisions(doc))

    def test_projection_never_guesses_between_two_note_links(self):
        note = dict(id="n", amending_leg="X", amending_provision_href="p",
                    year=None, number=None, amendment_date=None)
        ordered = [dict(id="s", history=[note])]
        link = dict(href="p", note_amending_legs=["X"], note_identifiers=["SR 1980/1"])
        stats = defaultdict(Counter)
        self.assertEqual(next(history(dict(refs=[link]), ordered, stats))["identifiers"], ["SR 1980/1"])
        self.assertEqual(next(history(dict(refs=[link, link]), ordered, stats))["identifiers"], [])

    def test_cited_hrefs_are_not_titles(self):
        note = dict(id="n", amending_leg="Other Act", amending_provision_href="provision",
                    year=None, number=None, amendment_date=None)
        link = dict(href="provision", note_cited_hrefs=["root"], note_identifiers=["SR 1980/1"])
        ordered = [dict(id="s", history=[note])]
        stats = defaultdict(Counter)
        self.assertEqual(next(history(dict(refs=[link]), ordered, stats))["identifiers"], ["SR 1980/1"])
        self.assertEqual(next(history(dict(refs=[link, link]), ordered, stats))["identifiers"], [])
        ordered[0]["history"].append(dict(note, id="n2", amending_leg="Different title"))
        self.assertEqual([r["identifiers"] for r in history(dict(refs=[link]), ordered, stats)], [[], []])

    def test_archive_and_corpus_pins(self):
        data = json.loads((RESULTS / "adapter-summary.json").read_bytes())
        diff = json.loads((RESULTS / "diff-summary.json").read_bytes())
        injected = json.loads((RESULTS / "control.json").read_bytes())
        self.assertEqual(data["header"]["parser_revision"], REVISION)
        self.assertEqual((data["accepted"], len(data["refused"])), (8889, 1))
        refusal, = data["refused"].values()
        self.assertEqual((refusal[0]["reason"], refusal[0]["id"]), ("unread-href", "DLM6955623"))
        self.assertEqual(data["id_classes"], {"target": 417964, "non-target": 1047841})
        self.assertEqual(data["host_provision"], {"prov": 217886, "subprov": 365081, "label-para": 554832})
        self.assertEqual(data["empty_labels"], {"prov": 369})
        self.assertEqual(data["host_languages"], {"en-NZ": 1134839, "mi-NZ": 2960})
        self.assertEqual(data["host_maori"], dict(spans=4649, provisions_with_spans=3001, files_with_spans=37))
        self.assertEqual(data["refs"], {"extref": 294327, "intref": 212828, "amending-provision": 175765,
                                       "leg-title": 59021, "atidlm:link": 51609, "term": 25556,
                                       "pageref": 340, "resourcepair": 1})
        self.assertEqual(data["atidlm"], {"link-metadata-only": 51609})
        self.assertEqual(data["rows"], dict(header=1, file=8890, id=1465805, note=166164,
                                            provision=1497686, ref=819447))
        self.assertEqual(diff["populations"], {"newly-admitted": 7608, "previously-admitted": 1281,
                                               "astra-only": 1})
        self.assertEqual(diff["claude"], data["header"])
        self.assertEqual(diff["astra"], injected["source"])
        self.assertEqual(diff["counts_all"]["id missing"], 5863)
        self.assertEqual(diff["counts_all"][UNKNOWN], 0)
        self.assertEqual(diff["counts_both_accepted"]["note missing"], 19752)
        self.assertEqual(diff["agreement"], dict(jointly_accepted=8889, core=8889, representation=1214,
                                                 host_path_or_site_differ=7569, other_only=106))
        self.assertEqual(diff["cause"], {GAP: 217154, SCOPE: 4711, DISAGREEMENT: 0})
        self.assertEqual(diff["cause_both_accepted"], {GAP: 199981, SCOPE: 4711, DISAGREEMENT: 0})
        self.assertEqual(diff["cause_by_class"]["ref site differs"][GAP], 155831)
        self.assertEqual(injected["cause"], {GAP: 0, SCOPE: 0, DISAGREEMENT: 27})
        for cause, total in diff["cause"].items():
            self.assertEqual(total, sum(row[cause] for row in diff["cause_by_class"].values()))
        for label in CLASSES:
            self.assertEqual(sum(diff["cause_by_class"].get(label, {}).values()), diff["counts_all"][label])
            self.assertEqual(injected["counts_all"][label], int(label != UNKNOWN))
            self.assertEqual(diff["counts_all"][label],
                             sum(c[label] for c in diff["counts_by_cohort"].values()))
            if label.startswith("id ") or label in ("ref href differs", "ref kind differs",
                                                    "provision missing", "ref missing"):
                self.assertEqual(diff["counts_both_accepted"][label], 0)
