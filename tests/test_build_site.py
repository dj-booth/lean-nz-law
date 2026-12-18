"""Tests of the private static explorer, tools/build_site.py (queue 11).

Structural checks of published text. Not legal advice. Not an official version.

The site is built from committed files only (results/corpus/ and
tools/site_assets/), into temporary folders. Nothing is fetched.
"""

from __future__ import annotations

import collections
import contextlib
import gzip
import html.parser
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import build_site  # noqa: E402
from nzlaw import COPYRIGHT_NOTE, DISCLAIMER  # noqa: E402
from test_wording import LAW_PHRASES, LICENCE_WORDS  # noqa: E402

CORPUS = ROOT / "results" / "corpus"
COMMIT = "abc1234"
PAGES = ("index.html", "explorer.html", "te-reo.html", "amendment-chains.html", "non-operative.html",
         "methodology.html", "data.html")
DOWNLOADS = ("summary.json", "summary.csv", "findings.csv", "findings.jsonl", "unverified-external-refs.csv",
             "unverified-external-refs.jsonl", "non-operative.csv", "non-operative.jsonl", "instruments.csv")
# Markup of the PCO's XML, which none of the site's files may hold.
XML_MARKS = re.compile(r"<\?xml|xmlns[:=]|<!DOCTYPE\s+(?!html)", re.IGNORECASE)
PCO_TAGS = re.compile(r"<\s*/?\s*(?:prov|subprov|label-para|intref|extref|leg-title|history-note|amend|atidlm|"
                      r"def-para|def-term|conv|schedule|crosshead|act|regulation)\b[^>]*>", re.IGNORECASE)
MARKUP = re.compile(r"<[A-Za-z!?/]")    # any tag at all, for the data files
# Credentials, contact details and local paths, which none may hold either.
SECRETS = re.compile(
    r"sk-ant-|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|xox[abprs]-"
    r"|AIza[0-9A-Za-z_-]{30,}|X-Api-Key|NZ_LEGISLATION_API_KEY|(?i:password|passwd|secret|token)\s*[:=]"
    r"|[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9.-]*[A-Za-z]{2,}|\+64[\s\d-]{6,}|tel:|/Users/|/home/")
# What the scripts and styles must never do: load, send or store anything.
REQUESTS = re.compile(r"https?:|fetch\s*\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|import\s*\(|@import"
                      r"|url\s*\(|localStorage|sessionStorage|indexedDB|document\.cookie|\beval\s*\(|new Function"
                      r"|serviceWorker|//\s*[a-z0-9.-]+\.[a-z]{2,}/")
PCO_PAGE = re.compile(r"https://www\.legislation\.govt\.nz/(?:act|secondary-legislation)/[a-z-]+/\d{4}/"
                      r"[0-9A-Za-z]+/en/latest/(?:#[A-Za-z0-9][A-Za-z0-9_.-]*)?")


def quietly(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return function(*args, **kwargs)


def explorer_payload(site: Path) -> dict:
    text = (site / "data" / "explorer-data.js").read_text(encoding="utf-8")
    start = text.index("window.NZLAW_DATA = ") + len("window.NZLAW_DATA = ")
    return json.loads(text[start:text.rindex(";")])


class Links(html.parser.HTMLParser):
    """Every href and src of a page, with its tag and attributes."""

    def __init__(self):
        super().__init__()
        self.found, self.ids, self.inline_scripts, self.tags = [], set(), 0, collections.Counter()
        self._in_script = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags[tag] += 1
        if "id" in attrs:
            self.ids.add(attrs["id"])
        for key in ("href", "src", "action", "srcset", "poster", "data"):
            if key in attrs:
                self.found.append((tag, key, attrs[key], attrs))
        self._in_script = tag == "script"

    def handle_endtag(self, tag):
        self._in_script = False

    def handle_data(self, data):
        if self._in_script and data.strip():
            self.inline_scripts += 1


class BuildSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.site = Path(cls.tmp.name) / "site"
        cls.rc = quietly(build_site.build, cls.site, commit=COMMIT)
        if cls.rc != 0:
            raise AssertionError("the site did not build from the committed files")
        cls.summary = json.loads((cls.site / "data" / "summary.json").read_text(encoding="utf-8"))
        cls.report = json.loads((CORPUS / "report-summary.json").read_text(encoding="utf-8"))
        cls.lean = json.loads((CORPUS / "lean-build-summary.json").read_text(encoding="utf-8"))
        cls.tereo = json.loads((CORPUS / "tereo-parity.json").read_text(encoding="utf-8"))
        cls.categories = {entry["key"]: entry for entry in cls.summary["categories"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def files(self, site=None):
        site = site or self.site
        return sorted(path.relative_to(site).as_posix() for path in site.rglob("*") if path.is_file())

    # ------------------------------------------------------------ the build

    def test_it_writes_every_page_asset_and_download(self):
        files = set(self.files())
        for name in PAGES + ("assets/site.css", "assets/explorer.js", "data/explorer-data.js"):
            self.assertIn(name, files)
        for name in DOWNLOADS:
            self.assertIn(f"data/{name}", files)
        self.assertEqual(len(files), len(PAGES) + 3 + len(DOWNLOADS))

    def test_the_same_commit_gives_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as other:
            again = Path(other) / "site"
            self.assertEqual(quietly(build_site.build, again, commit=COMMIT), 0)
            self.assertEqual(self.files(again), self.files())
            for name in self.files():
                self.assertEqual((again / name).read_bytes(), (self.site / name).read_bytes(), name)

    def test_the_build_fails_on_any_drift_from_results_corpus(self):
        with tempfile.TemporaryDirectory() as other:
            data = Path(other) / "explorer"
            shutil.copytree(build_site.DATA, data)
            with gzip.open(data / "rows.jsonl.gz", "rt", encoding="utf-8") as handle:
                rows = handle.readlines()
            build_site.write_jsonl_gz(data / "rows.jsonl.gz", [json.loads(row) for row in rows[1:]])
            out = Path(other) / "site"
            self.assertEqual(quietly(build_site.build, out, commit=COMMIT, data_dir=data), 1)
            self.assertFalse(out.exists())
            problems = build_site.check_inputs(build_site.load_inputs(data), data)
            self.assertTrue(any(problem.startswith("dangling_refs: 341 rows") for problem in problems), problems)

    def test_it_will_not_empty_a_folder_it_did_not_write(self):
        with tempfile.TemporaryDirectory() as other:
            (Path(other) / "notes.txt").write_text("keep", encoding="utf-8")
            with self.assertRaises(SystemExit):
                quietly(build_site.build, Path(other), commit=COMMIT)
            self.assertTrue((Path(other) / "notes.txt").exists())

    def test_the_committed_data_is_small_and_matches_its_checksums(self):
        sizes = {path.name: path.stat().st_size for path in build_site.DATA.iterdir()}
        self.assertEqual(set(sizes), {"meta.json", "rows.jsonl.gz", "instruments.jsonl.gz", "nonoperative.jsonl.gz"})
        self.assertLess(sum(sizes.values()), 5 * 1024 * 1024)
        meta = json.loads((build_site.DATA / "meta.json").read_text(encoding="utf-8"))
        for name, digest in meta["files"].items():
            self.assertEqual(build_site.sha256_file(build_site.DATA / name), digest, name)
        self.assertEqual(meta["disclaimer"], DISCLAIMER)
        self.assertEqual(meta["notice"], COPYRIGHT_NOTE)

    def test_git_ignores_the_generated_site(self):
        try:
            result = subprocess.run(["git", "check-ignore", "-q", "site/index.html"], cwd=ROOT)
        except OSError:
            self.skipTest("no git")
        if result.returncode == 128:
            self.skipTest("not a git checkout")
        self.assertEqual(result.returncode, 0)

    # ------------------------------------------------------------ wording

    def test_every_page_carries_the_banner_and_the_copyright_notice(self):
        for page in PAGES:
            text = (self.site / page).read_text(encoding="utf-8")
            banner = text[:text.index('<main id="main"')]
            self.assertIn(f'<p class="banner-lead">{build_site.HEADER}</p>', banner, page)
            self.assertIn(COPYRIGHT_NOTE, banner, page)
            self.assertEqual(build_site.HEADER,
                             "Structural checks of published text. Not legal advice. Not an official version.")
            self.assertIn(DISCLAIMER, text, page)
            self.assertIn('<meta name="robots" content="noindex, nofollow">', text, page)

    def test_the_data_files_carry_the_notices_too(self):
        self.assertEqual(self.summary["header"], build_site.HEADER)
        self.assertEqual(self.summary["disclaimer"], DISCLAIMER)
        self.assertEqual(self.summary["notice"], COPYRIGHT_NOTE)
        self.assertTrue((self.site / "data" / "explorer-data.js").read_text(encoding="utf-8")
                        .startswith(f"/* {build_site.HEADER}"))

    def test_no_raw_xml_secrets_or_forbidden_wording_in_any_output(self):
        for name in self.files():
            text = (self.site / name).read_text(encoding="utf-8")
            for label, pattern in (("XML", XML_MARKS), ("PCO markup", PCO_TAGS), ("secret or contact", SECRETS),
                                   ("the backlog's phrases", LAW_PHRASES), ("licence words", LICENCE_WORDS)):
                match = pattern.search(text)
                self.assertIsNone(match, f"{name}: {label}: {match and text[max(0, match.start() - 40):match.end() + 40]}")
            self.assertNotIn(str(ROOT), text, name)
            if name.startswith("data/"):
                match = MARKUP.search(text)
                self.assertIsNone(match, f"{name}: {match and text[max(0, match.start() - 40):match.end() + 40]}")

    def test_text_fields_are_capped(self):
        for row in explorer_payload(self.site)["rows"]:
            self.assertLessEqual(len(row[6]), max(build_site.TEXT_CAP, build_site.EXCERPT_CAP))

    # ------------------------------------------------------------ links and assets

    def test_pages_link_only_to_the_site_and_to_legislation_govt_nz(self):
        for page in PAGES:
            parser = Links()
            parser.feed((self.site / page).read_text(encoding="utf-8"))
            self.assertEqual(parser.inline_scripts, 0, page)
            for tag in ("iframe", "img", "object", "embed", "base", "audio", "video", "style"):
                self.assertEqual(parser.tags[tag], 0, f"{page}: {tag}")
            for tag, key, value, attrs in parser.found:
                parts = urllib.parse.urlsplit(value)
                if parts.scheme:
                    self.assertEqual((tag, key, parts.scheme, parts.netloc),
                                     ("a", "href", "https", "www.legislation.govt.nz"), f"{page}: {value}")
                    self.assertTrue(PCO_PAGE.fullmatch(value), f"{page}: {value}")
                    self.assertEqual((attrs.get("target"), attrs.get("rel")), ("_blank", "noopener noreferrer"))
                    continue
                self.assertNotIn(":", parts.path, f"{page}: {value}")
                if parts.path:
                    self.assertTrue((self.site / parts.path).is_file(), f"{page}: {value}")
                elif parts.fragment and "=" not in parts.fragment:
                    self.assertIn(parts.fragment, parser.ids, f"{page}: {value}")
            for tag, key, value, attrs in parser.found:
                if tag in ("script", "link"):
                    self.assertFalse(urllib.parse.urlsplit(value).scheme, f"{page}: {value}")

    def test_every_link_in_the_data_is_a_pco_page(self):
        payload = explorer_payload(self.site)
        for instrument in payload["instruments"]:
            self.assertTrue(PCO_PAGE.fullmatch(instrument[6]), instrument)
        for name in ("findings.jsonl", "unverified-external-refs.jsonl", "non-operative.jsonl"):
            with open(self.site / "data" / name, encoding="utf-8") as handle:
                for line in handle:
                    row = json.loads(line)
                    for key in ("link", "target_link"):
                        if row.get(key):
                            self.assertTrue(PCO_PAGE.fullmatch(row[key]), f"{name}: {row[key]}")

    def test_the_scripts_and_styles_make_no_requests(self):
        for name in ("assets/explorer.js", "assets/site.css"):
            text = (self.site / name).read_text(encoding="utf-8")
            match = REQUESTS.search(text)
            self.assertIsNone(match, f"{name}: {match and match.group(0)}")
        script = (self.site / "assets" / "explorer.js").read_text(encoding="ascii")
        self.assertTrue(script.isascii())

    # ------------------------------------------------------------ counts: zero drift from results/corpus

    def test_every_category_count_matches_results_corpus(self):
        summary, lists = self.report["summary"], self.report["list_lengths"]
        for key, entry in self.categories.items():
            if key == "te_reo_parity":
                rows, evidence = len(self.tereo["findings"]), summary["evidence"]["te_reo_parity/findings"]
                self.assertEqual(rows, summary["te_reo_parity_findings"])
                denominator = summary["denominators"]["te_reo_parity_findings"]
            else:
                rows, evidence, denominator = lists[key], summary["evidence"][key], summary["denominators"][key]
                self.assertEqual(rows, summary[key], key)
            self.assertEqual(entry["rows"], rows, key)
            self.assertEqual(entry["evidence"], dict(sorted(evidence.items())), key)
            self.assertEqual(entry["live_sites"], summary["live_sites"].get(key), key)
            self.assertEqual(entry["denominator"], denominator, key)
            self.assertEqual(sum(entry["facets"].values()), rows, key)
        self.assertEqual(self.summary["duplicate_labels_by_kind"], summary["duplicate_labels_by_kind"])
        self.assertEqual(self.summary["amendment_chain_findings_by_check"],
                         summary["amendment_chain_findings_by_check"])
        self.assertEqual(self.summary["findings"],
                         sum(entry["rows"] for entry in self.categories.values() if entry["finding"]))
        self.assertEqual(self.summary["not_findings"], lists["external_unverified_refs"])

    def test_the_corpus_lean_and_te_reo_counts_match_results_corpus(self):
        corpus, lean, tereo = self.summary["corpus"], self.summary["lean"], self.summary["te_reo"]
        self.assertEqual(corpus["instruments"], self.report["corpus"]["loaded"])
        self.assertEqual(corpus["instruments"], self.lean["instruments"])
        self.assertEqual((corpus["acts"], corpus["secondary_legislation"]),
                         (self.lean["instruments_by_kind"]["act"], self.lean["instruments_by_kind"]["regulation"]))
        self.assertEqual(corpus["refused"], self.report["corpus"]["index"]["refused"])
        self.assertEqual(lean["modules"], self.lean["modules_generated"])
        self.assertEqual(lean["failures"], self.lean["failure_count"])
        self.assertEqual(lean["claims"], self.lean["claims_in_fully_checked_instruments"])
        self.assertEqual(tereo["findings"], len(self.tereo["findings"]))
        self.assertEqual((tereo["instruments"], tereo["pairs"], tereo["lean_claims"]),
                         (self.tereo["summary"]["instruments"], self.tereo["summary"]["pairs"],
                          self.tereo["summary"]["lean_claims"]["total"]))
        nonop = self.summary["non_operative"]
        self.assertEqual(nonop["references_by_block"], self.report["reference_counts"]["non_operative_by_block"])
        self.assertEqual(nonop["references"], sum(self.report["reference_counts"]["non_operative_by_block"].values()))
        self.assertEqual(nonop["provisions"], sum(nonop["provisions_by_block"].values()))

    def test_the_explorer_rows_match_the_summary(self):
        payload = explorer_payload(self.site)
        by_category = collections.defaultdict(collections.Counter)
        for row in payload["rows"]:
            category = payload["categories"][row[0]]
            by_category[category["code"]]["rows"] += 1
            by_category[category["code"]][("proved", "mechanical")[row[1]]] += 1
            self.assertLess(row[2], len(payload["instruments"]))
            self.assertLess(row[8], len(payload["instruments"]))
            for index in (5, 9, 11, 13):
                self.assertLess(row[index], len(payload["strings"]))
        for entry in self.summary["categories"]:
            counts = by_category[entry["code"]]
            self.assertEqual(counts["rows"], entry["rows"], entry["code"])
            self.assertEqual({key: counts[key] for key in ("proved", "mechanical") if counts[key]}, entry["evidence"])
        downloads = {name: (self.site / "data" / name).read_text(encoding="utf-8").count("\n")
                     for name in ("findings.jsonl", "unverified-external-refs.jsonl", "non-operative.jsonl")}
        self.assertEqual(downloads["findings.jsonl"], self.summary["findings"])
        self.assertEqual(downloads["unverified-external-refs.jsonl"], self.summary["not_findings"])
        self.assertEqual(downloads["non-operative.jsonl"],
                         self.summary["non_operative"]["provisions"] + self.summary["non_operative"]["references"])

    def test_the_pages_state_the_counts(self):
        index = (self.site / "index.html").read_text(encoding="utf-8")
        for entry in self.summary["categories"]:
            self.assertIn(f'<p class="count">{entry["rows"]:,}</p>', index, entry["key"])
        lean, corpus = self.summary["lean"], self.summary["corpus"]
        for figure in (corpus["instruments"], lean["modules"], lean["claims"]["IntRef"], lean["claims"]["ExtRef"]):
            self.assertIn(f">{figure:,}<", index)
        nonop = self.summary["non_operative"]
        page = (self.site / "non-operative.html").read_text(encoding="utf-8")
        for figure in (nonop["provisions"], nonop["references"], nonop["provisions"] + nonop["references"]):
            self.assertIn(f">{figure:,}<", page)
        self.assertIn(f'>{self.categories["te_reo_parity"]["rows"]:,}<',
                      (self.site / "te-reo.html").read_text(encoding="utf-8"))
        self.assertIn(f'>{self.categories["amendment_chain_findings"]["rows"]:,}<',
                      (self.site / "amendment-chains.html").read_text(encoding="utf-8"))

    def test_the_headline_numbers_of_the_queue_11_brief(self):
        # The corpus run of 14 December 2026 at d8a75be. A new run changes
        # these on purpose; the tests above check them against results/corpus.
        rows = {key: entry["rows"] for key, entry in self.categories.items()}
        self.assertEqual(rows, {
            "dangling_refs": 342, "repealed_provision_refs": 8582, "expired_provision_refs": 109,
            "type_mismatch_refs": 294, "duplicate_labels": 1052, "amendment_chain_findings": 1510,
            "amendment_faults": 62, "defined_term_faults": 63, "te_reo_parity": 58, "subdivision_refs": 4618,
            "external_unverified_refs": 13608,
        })
        self.assertEqual(self.summary["duplicate_labels_by_kind"]["live"], 141)
        self.assertEqual((self.summary["corpus"]["instruments"], self.summary["lean"]["modules"]), (8890, 17796))
        self.assertEqual(self.summary["lean"]["claims"], {"IntRef": 208621, "ExtRef": 191965})
        nonop = self.summary["non_operative"]
        self.assertEqual((nonop["provisions"], nonop["references"], nonop["instruments_with_provisions"]),
                         (2726, 447, 50))

    def test_every_example_is_one_row_with_its_links(self):
        examples = json.loads((build_site.ASSETS / "examples.json").read_text(encoding="utf-8"))["examples"]
        self.assertEqual([example["id"] for example in self.summary["examples"]],
                         [example["id"] for example in examples])
        on_overview = [example for example in examples if "overview" in example["pages"]]
        self.assertTrue(5 <= len(on_overview) <= 8)
        index = (self.site / "index.html").read_text(encoding="utf-8")
        for example in self.summary["examples"]:
            self.assertTrue(PCO_PAGE.fullmatch(example["link"]), example)
            self.assertIn("#", example["link"])
        for example in on_overview:
            self.assertIn(f'id="example-{example["id"]}"', index)


class HelperTests(unittest.TestCase):
    def test_site_labels(self):
        self.assertEqual(build_site.site_label("body:89/3/c"), "89(3)(c)")
        self.assertEqual(build_site.site_label("body:CZ 13"), "CZ 13")
        self.assertEqual(build_site.site_label("sch1AA:1/1"), "Schedule 1AA, 1(1)")
        self.assertEqual(build_site.site_label("body#pursuant"), "body#pursuant")
        self.assertEqual(build_site.site_label("schSchedule:1"), "schSchedule:1")
        self.assertEqual(build_site.site_label("pair 2"), "Text pair 2")
        self.assertEqual(build_site.site_label(None), "")

    def test_deep_links(self):
        entry = {"id": "DLM1", "url": "https://www.legislation.govt.nz/act/public/1991/70/en/latest/"}
        self.assertEqual(build_site.deep_link(entry, "DLM2"), entry["url"] + "#DLM2")
        self.assertEqual(build_site.deep_link(entry, "DLM1"), entry["url"])
        self.assertEqual(build_site.deep_link(entry, ""), entry["url"])
        self.assertEqual(build_site.deep_link(None, "DLM2"), "")

    def test_citations_dates_and_caps(self):
        self.assertEqual(build_site.citation("act", 1858, "38"), "1858 No 38")
        self.assertEqual(build_site.citation("secondary_legislation", 2000, "210"), "2000/210")
        self.assertEqual(build_site.date_text("1989-07-26"), "26 July 1989")
        self.assertEqual(build_site.date_text(None), "")
        self.assertEqual(build_site.cap("a  b\n c", 10), "a b c")
        self.assertEqual(len(build_site.cap("x" * 300, 200)), 200)
        self.assertEqual(build_site.plural(1, "instrument"), "1 instrument")
        self.assertEqual(build_site.plural(1234, "instrument"), "1,234 instruments")

    def test_te_reo_records(self):
        self.assertEqual(build_site.shown([0, "heading"]), "heading at position 0")
        self.assertEqual(build_site.shown([2, "label-para", "i", False, "i"]), "label-para i")
        self.assertEqual(build_site.shown(5), "paragraph at position 5")
        self.assertEqual(build_site.shown(None), "none")

    def test_the_hash_links_are_encoded(self):
        self.assertEqual(build_site.hash_link("explorer.html", cat="chain", n=3), "explorer.html#cat=chain&n=3")
        self.assertEqual(build_site.hash_link(facet="Note's date"), "#facet=Note%27s%20date")


if __name__ == "__main__":
    unittest.main()
