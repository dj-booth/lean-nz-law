"""Tests of the static explorer, tools/build_site.py (queue 11; made ready to
publish at queue 15).

Structural checks of published text. Not legal advice. Not an official version.

The site is built from committed files only (results/corpus/ and
tools/site_assets/), into temporary folders. Nothing is fetched, and nothing
is published.
"""

from __future__ import annotations

import collections
import contextlib
import csv
import gzip
import hashlib
import html
import html.parser
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import build_site  # noqa: E402
from nzlaw import COPYRIGHT_NOTE, DISCLAIMER  # noqa: E402
from test_wording import COPYRIGHT, HEADER, LAW_PHRASES, LICENCE_WORDS  # noqa: E402

CORPUS = ROOT / "results" / "corpus"
COMMIT = "abc1234"
PAGES = ("index.html", "guide.html", "explorer.html", "te-reo.html", "amendment-chains.html", "non-operative.html",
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
# The repository's files on GitHub (queue 15): a link names the repository or
# one of its files on the branch the site is published from.
REPO_FILE = re.compile(re.escape(build_site.REPO_URL) + r"(?:/blob/" + re.escape(build_site.REPO_BRANCH)
                       + r"/([A-Za-z0-9_./-]+))?")


def tracked_files() -> set | None:
    """The files git tracks, or None outside a git checkout."""

    try:
        result = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=False)
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return {name for name in result.stdout.decode("utf-8").split("\0") if name}

# The explorer's script, read as text: queue 13 checks it against the pages
# and the data without running it (no node).
SCRIPT = (ROOT / "tools" / "site_assets" / "explorer.js").read_text(encoding="utf-8")
SCRIPT_IDS = re.compile(r'(?:\$|document\.getElementById)\(\s*"([^"]+)"\s*\)')
# The category filter is the one element the script may find missing: a page
# that fixes the category leaves it out, and the script checks for it.
OPTIONAL_IDS = {"f-cat"}
# The element each id must be, for what the script does with it (.value,
# .options, .disabled, .innerHTML, .textContent, submit and click events).
ID_TAGS = {"explorer": "div", "filters": "form", "f-q": "input", "f-cat": "select", "f-facet": "select",
           "f-ev": "select", "f-type": "select", "f-from": "input", "f-to": "input", "f-site": "select",
           "f-sort": "select", "f-size": "select", "f-reset": "button", "download-view": "button",
           "f-facet-label": "label", "status": "p", "pager": "nav"}


def quietly(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return function(*args, **kwargs)


def strict_json(text: str):
    """JSON with no NaN or Infinity and no key given twice in one object."""

    def constant(name):
        raise ValueError(f"not JSON: {name}")

    def pairs(items):
        keys = [key for key, _ in items]
        if len(keys) != len(set(keys)):
            raise ValueError(f"a key given twice: {keys}")
        return dict(items)

    return json.loads(text, parse_constant=constant, object_pairs_hook=pairs)


def explorer_payload(site: Path) -> dict:
    text = (site / "data" / "explorer-data.js").read_text(encoding="utf-8")
    start = text.index("window.NZLAW_DATA = ") + len("window.NZLAW_DATA = ")
    return json.loads(text[start:text.rindex(";")])


def script_array(name: str) -> list:
    """A list literal the script assigns to ``name``."""

    match = re.search(rf"\b{name} = (\[[^\]]*\])", SCRIPT)
    if match is None:
        raise AssertionError(f"the script assigns no list to {name}")
    return json.loads(match.group(1))


def work_page(work_id: str) -> str:
    """A work's page on legislation.govt.nz, from its work id alone."""

    return "https://www.legislation.govt.nz/" + work_id.replace("_", "/") + "/en/latest/"


def js_link(instrument: list, element: str) -> str:
    """The script's link(): the instrument's page, with the element's id as
    the fragment unless it is the instrument's root."""

    return instrument[6] + "#" + element if element and element != instrument[0] else instrument[6]


def js_target_link(instruments: list, row: list) -> str:
    """The script's targetLink(): the target instrument's page, with the
    target id as the fragment unless the row's last value says that work has
    no element with it (queue 14)."""

    target = instruments[row[8]] if row[8] >= 0 else None
    return js_link(target, "" if row[14] else row[7]) if target and row[7] else ""


# The script's search, done again in Python (queue 14): haystack() joins
# these fields of a row with SEPARATOR and folds them, and filtered() keeps a
# row when the folded text holds every word of the query. With no category
# chosen it lists findings only.
HAYSTACK = ('a[2], a[3], a[1], a[0], r[3], r[4], r[6], r[7], S[r[9]], r[10], S[r[11]], t ? t[2] : "", '
            't ? t[3] : ""')
SEPARATOR = " " + chr(1) + " "
COMBINING = re.compile("[" + chr(0x300) + "-" + chr(0x36F) + "]")


def fold(value: str) -> str:
    """The script's fold(): case and macrons ignored."""

    return COMBINING.sub("", unicodedata.normalize("NFD", value)).lower()


def search(payload: dict, query: str) -> list:
    """The finding rows the explorer lists for a search and no other filter,
    in its order, as (category code, report row)."""

    strings, instruments, terms = payload["strings"], payload["instruments"], fold(query).split()
    found = []
    for r in payload["rows"]:
        category = payload["categories"][r[0]]
        if not category["finding"]:
            continue
        a, t = instruments[r[2]], instruments[r[8]] if r[8] >= 0 else None
        text = fold(SEPARATOR.join([a[2], a[3], a[1], a[0], r[3], r[4], r[6], r[7], strings[r[9]], r[10],
                                    strings[r[11]], t[2] if t else "", t[3] if t else ""]))
        if all(term in text for term in terms):
            found.append((category["code"], r[12]))
    return found


# The Māori Purposes (Wi Pere Trust) Act 1991, which queue 11's extract
# (48cf27e) listed twice: in the corpus, and as a work named outside it.
WI_PERE = "act_public_1991_38"


def with_queue_11_duplicate(instruments: list) -> list:
    """The committed instruments with queue 11's second entry for the Act put
    back where that extract wrote it: the corpus works, then the works named
    outside the corpus in work id order. The second entry is the corpus entry
    with no root id, no version, in_corpus false and the manifest's status."""

    inside = [entry for entry in instruments if entry["in_corpus"]]
    entry = next(entry for entry in inside if entry["work_id"] == WI_PERE)
    second = {**entry, "id": None, "in_corpus": False, "status": "in_force", "version": None}
    outside = [entry for entry in instruments if not entry["in_corpus"]] + [second]
    return inside + sorted(outside, key=lambda entry: entry["work_id"])


def strings_in(value):
    """Every string in a JSON value, keys included."""

    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from strings_in(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from strings_in(item)


class Elements(html.parser.HTMLParser):
    """Each element with an id (in order, so repeats show), the scripts a page
    loads, the options of each select, the attributes of the explorer's root
    and the tags inside it."""

    def __init__(self):
        super().__init__()
        self.ids, self.scripts, self.options, self.hrefs = [], [], {}, []
        self.root, self.inside, self._select, self._depth = None, collections.Counter(), None, 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append((attrs["id"], tag))
        if tag == "script" and "src" in attrs:
            self.scripts.append(attrs["src"])
        if tag == "a" and "href" in attrs:
            self.hrefs.append(attrs["href"])
        if tag == "select":
            self._select = attrs.get("id")
            self.options[self._select] = []
        if tag == "option" and self._select is not None:
            self.options[self._select].append((attrs.get("value"), "selected" in attrs))
        if attrs.get("id") == "explorer":
            self.root, self._depth = attrs, 1
        elif self._depth:
            self.inside[tag] += 1
            if tag == "div":
                self._depth += 1

    def handle_endtag(self, tag):
        if tag == "select":
            self._select = None
        if tag == "div" and self._depth:
            self._depth -= 1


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
        self.assertIn(".nojekyll", files)
        self.assertEqual(len(files), len(PAGES) + 3 + len(DOWNLOADS) + 1)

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
            # Queue 15: the banner states the scope and the snapshot date.
            self.assertIn(f'<p class="banner-scope">{html.escape(build_site.scope_sentence(self.summary), quote=True)}'
                          '</p>', banner, page)
            for figure in (self.summary["corpus"]["instruments"], self.summary["corpus"]["acts"],
                           self.summary["corpus"]["secondary_legislation"]):
                self.assertIn(f"{figure:,}", banner[banner.index("banner-scope"):], page)
            self.assertIn(build_site.date_text(self.summary["corpus"]["date"]), banner, page)
            self.assertNotIn("noindex", text, page)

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

    def test_pages_link_only_to_the_site_legislation_govt_nz_and_the_repository(self):
        tracked = tracked_files()
        repository_links = 0
        for page in PAGES:
            parser = Links()
            parser.feed((self.site / page).read_text(encoding="utf-8"))
            self.assertEqual(parser.inline_scripts, 0, page)
            for tag in ("iframe", "img", "object", "embed", "base", "audio", "video", "style"):
                self.assertEqual(parser.tags[tag], 0, f"{page}: {tag}")
            for tag, key, value, attrs in parser.found:
                parts = urllib.parse.urlsplit(value)
                if tag == "link" and attrs.get("rel") == "canonical":
                    # The page's own address once published (queue 15); nothing loads it.
                    self.assertEqual(value, build_site.canonical(page), page)
                    continue
                if parts.scheme:
                    self.assertEqual((tag, key, parts.scheme), ("a", "href", "https"), f"{page}: {value}")
                    self.assertEqual((attrs.get("target"), attrs.get("rel")), ("_blank", "noopener noreferrer"))
                    if parts.netloc == "www.legislation.govt.nz":
                        self.assertTrue(PCO_PAGE.fullmatch(value), f"{page}: {value}")
                        continue
                    # Otherwise the repository, or one of its files (queue 15).
                    match = REPO_FILE.fullmatch(value)
                    self.assertIsNotNone(match, f"{page}: {value}")
                    repository_links += 1
                    if match.group(1):
                        self.assertTrue((ROOT / match.group(1)).is_file(), f"{page}: {value}")
                        if tracked is not None:
                            self.assertIn(match.group(1), tracked, f"{page}: {value} is not tracked by git")
                    continue
                self.assertNotIn(":", parts.path, f"{page}: {value}")
                # Relative, so the site works from disk and under a sub-path.
                self.assertFalse(value.startswith("/"), f"{page}: {value}")
                if parts.path:
                    self.assertTrue((self.site / parts.path).is_file(), f"{page}: {value}")
                elif parts.fragment and "=" not in parts.fragment:
                    self.assertIn(parts.fragment, parser.ids, f"{page}: {value}")
            for tag, key, value, attrs in parser.found:
                if tag == "script" or (tag == "link" and attrs.get("rel") != "canonical"):
                    self.assertFalse(urllib.parse.urlsplit(value).scheme, f"{page}: {value}")
                    self.assertFalse(value.startswith("/"), f"{page}: {value}")
        self.assertGreater(repository_links, 20)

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
        self.assertTrue(5 <= len(on_overview) <= 10)
        # Queue 15: the overview's examples cover the brief's kinds.
        self.assertLessEqual({"dangling", "repealed", "te-reo", "chain", "duplicate"},
                             {example["category"] for example in self.summary["examples"]
                              if example["id"] in {item["id"] for item in on_overview}})
        index = (self.site / "index.html").read_text(encoding="utf-8")
        for example in self.summary["examples"]:
            self.assertTrue(PCO_PAGE.fullmatch(example["link"]), example)
            self.assertIn("#", example["link"])
        for example in on_overview:
            self.assertIn(f'id="example-{example["id"]}"', index)

    def test_the_landing_page_says_what_the_site_is_and_links_into_it(self):
        index = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertEqual(index.count("<h1"), 1)
        self.assertIn(f'<h1 id="page-title">{html.escape(build_site.HEADLINE, quote=True)}</h1>', index)
        hero = index[index.index('<section class="landing"'):index.index('<section class="uses-section"')]
        for href in ("explorer.html", "guide.html", "data.html"):
            self.assertRegex(hero, f'<a class="button[^"]*" href="{href}">')
        rows = {entry["code"]: entry["rows"] for entry in self.summary["categories"]}
        self.assertIn(f'href="explorer.html#cat=dangling">Dangling links ({rows["dangling"]:,})</a>', hero)
        self.assertIn(f'</span> parity ({rows["te-reo"]:,})</a>', hero)
        titles = {inst[2] for inst in explorer_payload(self.site)["instruments"]}
        for title in build_site.PILL_ACTS:
            self.assertIn(title, titles)
            self.assertIn(f'href="explorer.html#q={title.replace(" ", "%20")}">{title}</a>', hero)
        for text in ("Not legal advice", "Not an official version", f'{self.summary["corpus"]["instruments"]:,} instruments',
                     f'{self.summary["lean"]["claims_total"]:,} Lean-checked references'):
            self.assertIn(f"<span>{text}</span>", hero)
        # The other pages keep the banner open.
        for page in PAGES:
            text = (self.site / page).read_text(encoding="utf-8")
            self.assertEqual("banner-more" in text, page == "index.html", page)

    def test_each_landing_page_bug_is_one_row_with_its_own_evidence(self):
        index = (self.site / "index.html").read_text(encoding="utf-8")
        cards = re.findall(r'<li class="bug">.*?</li>', index, re.DOTALL)
        self.assertEqual(len(cards), len(build_site.BUGS))
        for card, bug in zip(cards, build_site.BUGS):
            proved = bug.match[0] in ("dangling_refs", "repealed_provision_refs", "expired_provision_refs")
            self.assertIn(f'{"Lean-proved" if proved else "Mechanical"} · {bug.label}</span>', card)
            self.assertIn(f'href="{bug.url}"', card)
        # Two readers differ on the Land Transport Act row: its card says so.
        self.assertIn("one of our two readers calls this link deliberate", cards[2])
        # 34 of the 63 defined-term rows reach a repealed definition, not all of them.
        self.assertIn("All 63 broken", cards[4])
        self.assertIn("34 links go to definitions marked repealed", cards[4])
        self.assertIn("27 to an id in no file", cards[4])
        resolved, problems = build_site.resolve_bugs([])
        self.assertEqual(resolved, [])
        self.assertGreaterEqual(len(problems), len(build_site.BUGS))

    # ------------------------------------------------------------ queue 13: the script, checked without running it

    def parsed(self, page: str) -> Elements:
        parser = Elements()
        parser.feed((self.site / page).read_text(encoding="utf-8"))
        return parser

    def script_pages(self) -> list[str]:
        pages = [page for page in PAGES if "assets/explorer.js" in self.parsed(page).scripts]
        self.assertEqual(pages, ["explorer.html", "amendment-chains.html"])
        return pages

    def test_every_element_id_the_script_reads_is_on_each_page_that_loads_it(self):
        wanted = set(SCRIPT_IDS.findall(SCRIPT))
        self.assertEqual(wanted, set(ID_TAGS))
        self.assertIn("if (!f.cat)", SCRIPT)            # the script copes with a page without the filter
        for page in self.script_pages():
            parser = self.parsed(page)
            # The data first: the script reads window.NZLAW_DATA as it loads.
            self.assertEqual(parser.scripts, ["data/explorer-data.js", "assets/explorer.js"], page)
            ids = [ident for ident, _ in parser.ids]
            self.assertEqual(len(ids), len(set(ids)), f"{page}: an id used twice")
            tags = dict(parser.ids)
            fixed = parser.root.get("data-category")
            self.assertIsNotNone(fixed, page)
            for ident in sorted(wanted):
                if ident in OPTIONAL_IDS and fixed:
                    self.assertNotIn(ident, tags, page)
                    continue
                self.assertIn(ident, tags, f"{page}: the script reads #{ident}")
                self.assertEqual(tags[ident], ID_TAGS[ident], f"{page}: #{ident}")
            # root.querySelector("tbody") must find the rows' body, and only it.
            self.assertIn('querySelector("tbody")', SCRIPT)
            self.assertEqual(parser.inside["tbody"], 1, page)
        for page in set(PAGES) - set(self.script_pages()):
            self.assertNotIn("explorer", dict(self.parsed(page).ids), page)

    def test_the_options_the_script_compares_are_the_pages_options(self):
        evidence, types, sizes = script_array("EV"), script_array("TYPE_CODES"), script_array("SIZES")
        default_size = re.search(r'\bsize: "(\d+)"', SCRIPT).group(1)
        sorts = set(re.findall(r'sort === "(\w+)"', SCRIPT))
        payload = explorer_payload(self.site)
        self.assertEqual(len(types), len(payload["types"]))
        for page in self.script_pages():
            options = self.parsed(page).options
            values = {name: [value for value, _ in found] for name, found in options.items()}
            self.assertEqual(values["f-ev"], [""] + evidence, page)
            self.assertEqual(values["f-type"], [""] + types, page)
            self.assertEqual(values["f-size"], sizes, page)
            self.assertEqual([value for value, selected in options["f-size"] if selected], [default_size], page)
            self.assertEqual(values["f-site"], ["", "live"], page)
            self.assertIn('S[r[5]] !== "live"', SCRIPT)
            self.assertEqual(values["f-sort"][0], "", page)
            self.assertEqual(set(values["f-sort"][1:]), sorts, page)
            # The script fills these in from the data.
            self.assertEqual(values["f-facet"], [], page)
            self.assertEqual(values.get("f-cat", []), [], page)

    def test_every_link_into_the_explorer_names_rows_it_has(self):
        keys = set(script_array("KEYS"))
        payload = explorer_payload(self.site)
        codes = {category["code"]: number for number, category in enumerate(payload["categories"])}
        rows = {(row[0], row[12]) for row in payload["rows"]}
        checked = 0
        for page in PAGES:
            parser = self.parsed(page)
            fixed = parser.root.get("data-category") if parser.root else None
            for href in parser.hrefs:
                path, _, fragment = href.partition("#")
                if "=" not in fragment:
                    continue
                self.assertIn(path, ("", "explorer.html"), f"{page}: {href}")
                if path == "":
                    self.assertTrue(fixed, f"{page}: {href} filters a page with no explorer")
                params = dict(urllib.parse.parse_qsl(fragment, keep_blank_values=True, strict_parsing=True))
                self.assertLessEqual(set(params), keys, f"{page}: {href}")
                if path and set(params) == {"q"}:
                    # A search over every category (the landing page's Acts): it lists rows.
                    self.assertTrue(search(payload, params["q"]), f"{page}: {href}")
                    checked += 1
                    continue
                category = params.get("cat", fixed if path == "" else "")
                self.assertIn(category, codes, f"{page}: {href}")
                if "facet" in params:
                    facets = {name for name, _ in payload["categories"][codes[category]]["facets"]}
                    self.assertIn(params["facet"], facets, f"{page}: {href}")
                if "n" in params:
                    self.assertRegex(params["n"], r"^\d{1,5}$")
                    self.assertIn((codes[category], int(params["n"])), rows, f"{page}: {href}")
                checked += 1
        self.assertGreater(checked, 20)

    def test_every_page_fragment_names_an_element_of_the_page_it_opens(self):
        ids = {page: {ident for ident, _ in self.parsed(page).ids} for page in PAGES}
        for page in PAGES:
            for href in self.parsed(page).hrefs:
                parts = urllib.parse.urlsplit(href)
                if parts.scheme or not parts.fragment or "=" in parts.fragment:
                    continue
                self.assertIn(parts.fragment, ids[parts.path or page], f"{page}: {href}")

    # ------------------------------------------------------------ queue 13: every data file, parsed strictly

    def test_the_explorer_data_is_one_assignment_of_strict_json(self):
        lines = (self.site / "data" / "explorer-data.js").read_text(encoding="utf-8").split("\n")
        self.assertEqual(lines[0], f"/* {build_site.HEADER} Written by tools/build_site.py; do not edit. */")
        self.assertEqual(lines[2:], [""])
        self.assertTrue(lines[1].startswith("window.NZLAW_DATA = ") and lines[1].endswith(";"))
        payload = strict_json(lines[1][len("window.NZLAW_DATA = "):-1])
        self.assertEqual(payload, explorer_payload(self.site))
        self.assertEqual(set(payload), {"schema_version", "header", "categories", "types", "strings", "instruments",
                                        "rows", "lean_source"})
        self.assertEqual(payload["header"], build_site.HEADER)
        # Every field the script reads is there.
        self.assertLessEqual(set(re.findall(r"\bD\.([A-Za-z_]\w*)", SCRIPT)), set(payload))
        fields = set(re.findall(r"\bcategory\.([A-Za-z_]\w*)", SCRIPT)) | set(
            re.findall(r"\bC\[(?:[^\[\]]|\[[^\]]*\])*\]\.([A-Za-z_]\w*)", SCRIPT))
        self.assertIn("finding", set(re.findall(r"\bC\[(?:[^\[\]]|\[[^\]]*\])*\]\.([A-Za-z_]\w*)", SCRIPT)))
        self.assertEqual(fields, {"code", "label", "short", "finding", "facet", "facets", "rows", "guide", "source"})
        for category in payload["categories"]:
            self.assertLessEqual(fields, set(category), category["code"])

    def test_the_explorer_rows_have_the_shape_the_script_reads(self):
        payload = explorer_payload(self.site)
        strings, instruments = payload["strings"], payload["instruments"]
        self.assertEqual(len(strings), len(set(strings)))
        self.assertTrue(all(isinstance(value, str) for value in strings))
        string_at = (5, 9, 11, 13)
        kinds = (int, int, int, str, str, int, str, str, int, int, str, int, int, int, int)
        for row in payload["rows"]:
            self.assertEqual([type(value) for value in row], list(kinds), row)
            self.assertLess(row[0], len(payload["categories"]))
            self.assertIn(row[1], (0, 1))
            self.assertIn(row[14], (0, 1))
            self.assertLess(row[2], len(instruments))
            self.assertTrue(-1 <= row[8] < len(instruments), row)
            self.assertTrue(all(0 <= row[index] < len(strings) for index in string_at), row)
            self.assertGreaterEqual(row[12], 0)
        for instrument in instruments:
            self.assertEqual([type(value) for value in instrument], [str, str, str, str, int, int, str], instrument)
            self.assertIn(instrument[4], (0, 1))
        self.assertEqual(len({instrument[1] for instrument in instruments}), len(instruments))
        codes = [category["code"] for category in payload["categories"]]
        self.assertEqual(len(codes), len(set(codes)))

    def test_every_download_parses_and_the_csv_and_json_lines_agree(self):
        def cell(value):
            return "" if value is None else "yes" if value is True else "no" if value is False else str(value)

        def csv_rows(name):
            text = (self.site / "data" / name).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("﻿"), name)
            return list(csv.reader(io.StringIO(text[1:], newline="")))

        strict_json((self.site / "data" / "summary.json").read_text(encoding="utf-8"))
        pairs = (("findings", build_site.ROW_FIELDS), ("unverified-external-refs", build_site.ROW_FIELDS),
                 ("non-operative", build_site.NONOP_FIELDS))
        for stem, fields in pairs:
            with open(self.site / "data" / f"{stem}.jsonl", encoding="utf-8") as handle:
                records = [strict_json(line) for line in handle]
            table = csv_rows(f"{stem}.csv")
            self.assertEqual(table[0], list(fields), stem)
            self.assertEqual(len(table) - 1, len(records), stem)
            for record, row in zip(records, table[1:]):
                self.assertEqual(list(record), list(fields), stem)
                self.assertEqual([cell(record[field]) for field in fields], row, stem)
        instruments = csv_rows("instruments.csv")
        self.assertEqual(instruments[0], list(build_site.INSTRUMENT_FIELDS))
        summary = csv_rows("summary.csv")
        self.assertEqual([row[0] for row in summary[1:]], [entry["code"] for entry in self.summary["categories"]])
        self.assertEqual([int(row[3]) for row in summary[1:]], [entry["rows"] for entry in self.summary["categories"]])

    def test_the_data_page_lists_each_download_as_it_is(self):
        listed = re.findall(r'<tr><td><a href="data/([^"]+)" download>[^<]*</a></td><td>[^<]*</td>'
                            r'<td class="num">([\d,]+)</td><td class="num">([\d,]+)</td>'
                            r'<td><code class="hash">([0-9a-f]{64})</code></td></tr>',
                            (self.site / "data.html").read_text(encoding="utf-8"))
        self.assertEqual([name for name, *_ in listed], list(DOWNLOADS))
        for name, rows, size, digest in listed:
            data = (self.site / "data" / name).read_bytes()
            self.assertEqual(int(size.replace(",", "")), len(data), name)
            self.assertEqual(digest, hashlib.sha256(data).hexdigest(), name)
            if name == "summary.json":
                count = len(json.loads(data)["categories"])
            elif name.endswith(".jsonl"):
                count = data.count(b"\n")
            else:
                count = len(list(csv.reader(io.StringIO(data.decode("utf-8")[1:], newline="")))) - 1
            self.assertEqual(int(rows.replace(",", "")), count, name)

    # ------------------------------------------------------------ queue 13: counts and addresses, against results/corpus

    def test_the_explorer_data_matches_results_corpus_with_no_drift(self):
        payload = explorer_payload(self.site)
        summary, lists = self.report["summary"], self.report["list_lengths"]
        by_code = {category.code: category for category in build_site.CATEGORIES}
        self.assertEqual([category["code"] for category in payload["categories"]],
                         [category.code for category in build_site.CATEGORIES])
        counted = collections.defaultdict(collections.Counter)
        for row in payload["rows"]:
            counts = counted[row[0]]
            counts["rows"] += 1
            counts[("proved", "mechanical")[row[1]]] += 1
            counts["live"] += payload["strings"][row[5]] == "live"
            counts[("facet", payload["strings"][row[11]])] += 1
        for number, category in enumerate(payload["categories"]):
            key = by_code[category["code"]].key
            if key == "te_reo_parity":
                expected, evidence = len(self.tereo["findings"]), summary["evidence"]["te_reo_parity/findings"]
            else:
                expected, evidence = lists[key], summary["evidence"][key]
            counts = counted[number]
            self.assertEqual((category["rows"], counts["rows"]), (expected, expected), key)
            self.assertEqual({name: counts[name] for name in ("proved", "mechanical") if counts[name]}, evidence, key)
            if summary["live_sites"].get(key) is not None:
                self.assertEqual(counts["live"], summary["live_sites"][key], key)
            self.assertEqual({name: count for name, count in category["facets"]},
                             {name[1]: count for name, count in counts.items() if isinstance(name, tuple)}, key)
        self.assertEqual(sum(1 for row in payload["rows"] if payload["categories"][row[0]]["finding"]),
                         self.summary["findings"])

    def test_every_address_is_its_work_page_with_the_element_as_the_fragment(self):
        payload = explorer_payload(self.site)
        instruments = payload["instruments"]
        for instrument in instruments:
            self.assertEqual(instrument[6], work_page(instrument[1]), instrument)
            self.assertTrue(PCO_PAGE.fullmatch(instrument[6]), instrument)
        self.assertEqual(len({instrument[6] for instrument in instruments}), len(instruments))
        # The rows the downloads hold are the explorer's rows, in its order,
        # and their links are the links the script makes.
        rows = {True: [], False: []}
        for row in payload["rows"]:
            rows[payload["categories"][row[0]]["finding"]].append(row)
        for name, finding in (("findings.jsonl", True), ("unverified-external-refs.jsonl", False)):
            with open(self.site / "data" / name, encoding="utf-8") as handle:
                records = [json.loads(line) for line in handle]
            self.assertEqual(len(records), len(rows[finding]), name)
            for row, record in zip(rows[finding], records):
                instrument = instruments[row[2]]
                self.assertEqual((record["work_id"], record["report_row"], record["anchor"]),
                                 (instrument[1], row[12], row[4]), name)
                self.assertEqual(record["link"], js_link(instrument, row[4]), name)
                self.assertTrue(record["link"].startswith(work_page(record["work_id"])), name)
                self.assertEqual(record["target_link"], js_target_link(instruments, row), name)
                if record["target_link"]:
                    self.assertTrue(PCO_PAGE.fullmatch(record["target_link"]), record["target_link"])
        with open(self.site / "data" / "non-operative.jsonl", encoding="utf-8") as handle:
            for line in handle:
                record = json.loads(line)
                anchor = record["anchor"]
                self.assertEqual(record["link"], work_page(record["work_id"]) + (
                    "#" + anchor if anchor and anchor != record["instrument_id"] else ""), record)
        # Every page of the site links only to pages of works it lists.
        with open(self.site / "data" / "instruments.csv", encoding="utf-8") as handle:
            listed = {row["url"] for row in csv.DictReader(io.StringIO(handle.read()[1:]))}
        for page in PAGES:
            for href in self.parsed(page).hrefs:
                if href.startswith("https://www.legislation.govt.nz/"):
                    self.assertIn(href.partition("#")[0], listed, f"{page}: {href}")

    def test_a_work_in_the_corpus_is_never_called_outside_it(self):
        with open(self.site / "data" / "instruments.csv", encoding="utf-8") as handle:
            works = list(csv.DictReader(io.StringIO(handle.read()[1:])))
        self.assertEqual(len({work["work_id"] for work in works}), len(works))
        in_corpus = {work["url"] for work in works if work["in_corpus"] == "yes"}
        self.assertEqual(len(in_corpus), self.summary["corpus"]["instruments"])
        self.assertEqual(len(works) - len(in_corpus), self.summary["corpus"]["named_outside_the_corpus"])
        # Each row counted once (Astra 13 expected 8,914 works and 16,690).
        self.assertEqual(sum(int(work["findings"]) for work in works), self.summary["findings"])
        self.assertEqual(sum(int(work["not_findings"]) for work in works), self.summary["not_findings"])
        self.assertEqual((len(works), self.summary["findings"]), (8914, 16690))
        said = 0
        with open(self.site / "data" / "unverified-external-refs.jsonl", encoding="utf-8") as handle:
            for line in handle:
                record = json.loads(line)
                if record["detail"].endswith("that work is not in the corpus"):
                    said += 1
                    self.assertNotIn(record["target_link"].partition("#")[0], in_corpus, record["report_row"])
        self.assertGreater(said, 0)
        # The Māori Purposes (Wi Pere Trust) Act 1991 is in the corpus; queue
        # 11's extract also listed it as named outside it.
        payload = explorer_payload(self.site)
        wi_pere = [instrument for instrument in payload["instruments"] if instrument[1] == "act_public_1991_38"]
        self.assertEqual([instrument[0] for instrument in wi_pere], ["DLM229597"])
        # The script's search reads each row's instrument root id (a[0]), so
        # every row needs one: a search for DLM229597 finds both its rows.
        instruments = payload["instruments"]
        self.assertTrue(all(instruments[row[2]][0] for row in payload["rows"]))
        self.assertIn("a[0]", SCRIPT[SCRIPT.index("function haystack"):SCRIPT.index("var orders")])
        found = [(payload["categories"][row[0]]["code"], row[12]) for row in payload["rows"]
                 if instruments[row[2]][0] == "DLM229597"]
        self.assertEqual(found, [("repealed", 1730), ("below-section", 535)])

    # ------------------------------------------------------------ queue 14: target links and the search

    def test_a_target_link_names_an_element_only_where_the_work_has_it(self):
        payload = explorer_payload(self.site)
        strings, instruments = payload["strings"], payload["instruments"]
        # A target instrument in the corpus (it has a root id) while the
        # target id is in no corpus file: the work's page alone, for exactly
        # those rows (Astra 13: rows 7343 and 7344 and the absent DLM229808).
        lacking = [(payload["categories"][row[0]]["code"], row[12]) for row in payload["rows"]
                   if row[8] >= 0 and row[7] and instruments[row[8]][0] and strings[row[13]] == "in no corpus file"]
        flagged = [(payload["categories"][row[0]]["code"], row[12]) for row in payload["rows"] if row[14]]
        self.assertEqual(flagged, lacking)
        self.assertEqual(flagged, [("unverified", 7343), ("unverified", 7344)])
        with open(self.site / "data" / "unverified-external-refs.jsonl", encoding="utf-8") as handle:
            records = {record["report_row"]: record for record in map(json.loads, handle)}
        for number in (7343, 7344):
            self.assertEqual((records[number]["target"], records[number]["target_link"]),
                             ("DLM229808", work_page(WI_PERE)))
            self.assertTrue(records[number]["detail"].endswith(
                "; that work is in the corpus but has no element with this id"), records[number]["detail"])
        # Works outside the corpus keep the fragment their history link gives.
        outside = [record for record in records.values() if record["detail"].endswith("that work is not in the corpus")]
        self.assertEqual(len(outside), 103)
        for record in outside:
            self.assertTrue(PCO_PAGE.fullmatch(record["target_link"]), record["report_row"])
            self.assertTrue(record["target_link"].endswith("/en/latest/#" + record["target"]), record["report_row"])
        # Both target links the script makes come from targetLink(), which
        # reads the row's last value.
        self.assertIn('function targetLink(r, t) {\n    return t && r[7] ? link(t, r[14] ? "" : r[7]) : "";', SCRIPT)
        self.assertIn("target = t ? extLink(targetLink(r, t), ids) : ids;", SCRIPT)          # the table
        self.assertIn('S[r[13]], targetLink(r, t), S[r[11]],', SCRIPT)                      # the view's CSV
        self.assertEqual(SCRIPT.count("targetLink("), 3)
        self.assertNotIn("link(t, r[7])", SCRIPT)

    def test_the_python_search_is_the_scripts(self):
        body = re.search(r"hay\[j\] = fold\(\[(.*?)\]\.join\(", SCRIPT, re.S)
        self.assertIsNotNone(body)
        self.assertEqual(" ".join(body.group(1).split()), HAYSTACK)
        backslash = chr(92)
        self.assertIn('].join(" ' + backslash + 'u0001 "));', SCRIPT)
        self.assertIn('.normalize("NFD").replace(/[' + backslash + "u0300-" + backslash + 'u036f]/g, "").toLowerCase()',
                      SCRIPT)
        self.assertIn("var terms = fold(state.q).split(/" + backslash + "s+/).filter(Boolean);", SCRIPT)
        self.assertIn("all = text.indexOf(terms[t]) >= 0;", SCRIPT)
        self.assertIn('var category = state.cat === "" ? -1', SCRIPT)
        self.assertIn("if (category === -1 ? !C[r[0]].finding : r[0] !== category) { continue; }", SCRIPT)
        payload = explorer_payload(self.site)
        self.assertEqual(search(payload, "DLM229597"), [("repealed", 1730), ("below-section", 535)])
        self.assertEqual(search(payload, "Maori purposes wi pere"), search(payload, "Māori Purposes Wi Pere"))
        self.assertGreater(len(search(payload, "wi pere")), 2)

    # ------------------------------------------------------------ queue 13: notices, XML and secrets

    def test_every_html_file_carries_the_notices_word_for_word(self):
        self.assertEqual(COPYRIGHT_NOTE, COPYRIGHT)
        self.assertEqual(build_site.HEADER, HEADER + ".")
        self.assertEqual(DISCLAIMER, HEADER + " of New Zealand legislation.")
        written = sorted(path.relative_to(self.site).as_posix() for path in self.site.rglob("*.html"))
        self.assertEqual(written, sorted(PAGES))
        for page in written:
            text = (self.site / page).read_text(encoding="utf-8")
            banner = text[text.index('<div class="banner"'):text.index('<header class="masthead">')]
            footer = text[text.index('<footer class="site-footer">'):text.index("</footer>")]
            self.assertIn(f'<p class="banner-lead">{HEADER}.</p>', banner, page)
            self.assertIn(f'<p class="banner-notice">{COPYRIGHT}</p>', banner, page)
            self.assertIn(f"<p>{DISCLAIMER}</p>", footer, page)
            self.assertIn(f"<p>{COPYRIGHT}</p>", footer, page)
            self.assertEqual(text.count(COPYRIGHT), 2, page)

    def test_no_xml_or_secret_hides_behind_an_escape(self):
        for page in PAGES:
            text = html.unescape((self.site / page).read_text(encoding="utf-8"))
            for label, pattern in (("XML", XML_MARKS), ("PCO markup", PCO_TAGS), ("secret or contact", SECRETS)):
                match = pattern.search(text)
                self.assertIsNone(match, f"{page}: {label}: {match and text[max(0, match.start() - 40):match.end() + 40]}")
        sources = [explorer_payload(self.site), json.loads((self.site / "data" / "summary.json").read_text("utf-8")),
                   json.loads((build_site.ASSETS / "examples.json").read_text(encoding="utf-8"))]
        for name in ("rows.jsonl.gz", "instruments.jsonl.gz", "nonoperative.jsonl.gz"):
            sources.append(build_site.read_jsonl_gz(build_site.DATA / name))
        sources.append(json.loads((build_site.DATA / "meta.json").read_text(encoding="utf-8")))
        scanned = 0
        for source in sources:
            for value in strings_in(source):
                scanned += 1
                for label, pattern in (("XML", XML_MARKS), ("PCO markup", PCO_TAGS), ("markup", MARKUP),
                                       ("secret or contact", SECRETS)):
                    match = pattern.search(value)
                    self.assertIsNone(match, f"{label}: {value[:200]!r}")
                self.assertNotIn(str(ROOT), value)
        self.assertGreater(scanned, 100_000)
        for name in ("explorer.js", "site.css", "examples.json"):
            text = (build_site.ASSETS / name).read_text(encoding="utf-8")
            match = SECRETS.search(text)
            self.assertIsNone(match, f"{name}: {match and match.group(0)}")

    def test_the_site_is_ready_to_publish_and_nothing_here_publishes_it(self):
        # Queue 15: each page has its title, description, canonical address,
        # Open Graph and Twitter Card tags, and nothing asks search engines to
        # keep away. The built folder has .nojekyll, so GitHub Pages serves the
        # files as they are.
        self.assertEqual(build_site.SITE_URL, "https://dj-booth.github.io/lean-nz-law/")
        titles = set()
        for page in PAGES:
            text = (self.site / page).read_text(encoding="utf-8")
            head = text[:text.index("</head>")]
            self.assertNotRegex(head, r"(?i)noindex|nofollow|name=\"robots\"", page)
            self.assertIn('<meta name="referrer" content="no-referrer">', head, page)
            url = build_site.canonical(page)
            self.assertEqual(url, build_site.SITE_URL + ("" if page == "index.html" else page))
            title = re.search(r"<title>([^<]+)</title>", head).group(1)
            titles.add(title)
            description = re.search(r'<meta name="description" content="([^"]+)">', head).group(1)
            self.assertLessEqual(len(html.unescape(description)), 300, page)
            for tag in (f'<link rel="canonical" href="{url}">', '<meta property="og:type" content="website">',
                        f'<meta property="og:url" content="{url}">', f'<meta property="og:title" content="{title}">',
                        f'<meta property="og:description" content="{description}">',
                        '<meta name="twitter:card" content="summary">',
                        f'<meta name="twitter:title" content="{title}">',
                        f'<meta name="twitter:description" content="{description}">'):
                self.assertIn(tag, head, page)
            self.assertEqual(head.count('rel="canonical"'), 1, page)
            # No address that would break under a sub-path or on disk.
            self.assertNotRegex(text, r'(?:href|src)="/', page)
        self.assertEqual(len(titles), len(PAGES))
        self.assertEqual((self.site / ".nojekyll").read_bytes(), b"")
        # The script's links within the site are relative too.
        payload = explorer_payload(self.site)
        guide_ids = {ident for ident, _ in self.parsed("guide.html").ids}
        for category in payload["categories"]:
            path, _, fragment = category["guide"].partition("#")
            self.assertEqual(path, "guide.html", category["code"])
            self.assertIn(fragment, guide_ids, category["code"])
        # Nothing in the repository publishes it: no Pages files, and no
        # workflow that deploys anything. Publishing is a separate, manual
        # step (docs/EXPLORER.md).
        for name in ("CNAME", ".nojekyll", "docs/CNAME", "docs/.nojekyll", "docs/index.html"):
            self.assertFalse((ROOT / name).exists(), name)
        workflows = ROOT / ".github" / "workflows"
        for path in sorted(workflows.glob("*")) if workflows.is_dir() else []:
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"deploy-pages|upload-pages-artifact|gh-pages|github-pages", path.name)

    # ------------------------------------------------------------ queue 15: the reading guide and the links to the code

    def test_the_guide_covers_every_category_with_its_samples_and_code(self):
        page = (self.site / "guide.html").read_text(encoding="utf-8")
        ids = {ident for ident, _ in self.parsed("guide.html").ids}
        samples = self.summary["samples_by_category"]
        read = 0
        for category in build_site.CATEGORIES:
            self.assertIn(f"guide-{category.code}", ids, category.key)
            start = page.index(f'id="guide-{category.code}"')
            entry = page[start:page.index("</section>", start)]
            guide = build_site.GUIDE[category.key]
            for path, _ in guide.code + guide.docs:
                self.assertIn(f'href="{build_site.repo_url(path)}"', entry, f"{category.key}: {path}")
            self.assertIn(html.escape(guide.checked, quote=True), entry, category.key)
            self.assertIn(f'href="explorer.html#cat={category.code}"', entry, category.key)
            if category.finding:
                counts = samples[category.key]
                read += counts["read"]
                self.assertEqual(counts["read"], sum(counts[verdict] for verdict in build_site.VERDICTS))
                self.assertIn(f"read {counts['read']:,} row", entry, category.key)
        read += sum(counts["read"] for counts in self.summary["samples_other_types"].values())
        self.assertEqual(read, 100)
        self.assertEqual(samples["amendment_faults"]["false_positive_by_sample"], [2, 0])
        # The figures of the scope section, from the committed files.
        scope = self.summary["scope"]
        self.assertEqual((scope["unverified"]["nowhere"], scope["unverified"]["web_addresses"],
                          scope["unverified"]["named"], scope["unverified"]["not_named"]), (13410, 198, 5812, 7598))
        self.assertEqual((scope["arbor"]["host_links"], scope["arbor"]["links_in_those_instruments"],
                          scope["arbor"]["places"]), (40745, 39028, {"live": 30112, "repealed or expired": 3875,
                                                                     "nowhere": 5011, "other": 30}))
        self.assertEqual((scope["inactive"]["repealed"]["a"], scope["inactive"]["sample"]["overall"]["correct"],
                          scope["inactive"]["sample"]["stale"]["correct"]), (1423, 43, 13))
        for figure in ("13,410", "5,578", "5,812", "7,598", "40,745", "39,028", "30,112", "1,423", "43 of 50",
                       "13 of 18", "2,726"):
            self.assertIn(figure, page)

    def test_every_row_and_category_names_its_guide_and_its_code(self):
        tracked = tracked_files()
        paths = build_site.repository_paths()
        for path in paths:
            self.assertTrue((ROOT / path).is_file(), path)
            if tracked is not None:
                self.assertIn(path, tracked, path)
        payload = explorer_payload(self.site)
        self.assertEqual(payload["lean_source"], build_site.repo_url("NzLaw/Basic.lean"))
        for category in payload["categories"]:
            match = REPO_FILE.fullmatch(category["source"])
            self.assertIsNotNone(match, category["code"])
            self.assertIn(match.group(1), paths, category["code"])
        self.assertIn("r[1] === 0 ? D.lean_source : category.source", SCRIPT)
        self.assertIn('<a href=\\"" + esc(category.guide) + "\\">How it is checked</a>', SCRIPT)
        with open(self.site / "data" / "findings.jsonl", encoding="utf-8") as handle:
            for line in handle:
                record = json.loads(line)
                self.assertEqual(record["guide"], build_site.SITE_URL + "guide.html#guide-" + record["category"])
                key = next(category.key for category in build_site.CATEGORIES if category.code == record["category"])
                expected = "NzLaw/Basic.lean" if record["evidence"] == "proved" else build_site.GUIDE[key].code[0][0]
                self.assertEqual(record["checked_by"], build_site.repo_url(expected), record["report_row"])

    def test_the_readme_and_the_pr_description_state_the_sites_numbers(self):
        corpus, lean = self.summary["corpus"], self.summary["lean"]
        figures = (corpus["instruments"], corpus["acts"], corpus["secondary_legislation"], corpus["ids"],
                   lean["modules"], lean["claims_total"], lean["claims"]["IntRef"], lean["claims"]["ExtRef"],
                   self.summary["findings"], self.summary["not_findings"])
        for name in ("README.md", "docs/PR-DESCRIPTION.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            for figure in figures:
                self.assertIn(f"{figure:,}", text, f"{name}: {figure:,}")
            self.assertIn(build_site.SITE_URL, text, name)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertLess(readme.index(build_site.SITE_URL), 600, "the README leads with the explorer")
        self.assertIn(COPYRIGHT, readme)
        # The category table states each category's rows.
        for entry in self.summary["categories"]:
            if entry["finding"]:
                self.assertRegex(readme, rf"\| {re.escape(entry['label'])} \| {entry['rows']:,}\b", entry["key"])

    # ------------------------------------------------------------ queue 13: what the methodology states

    def test_the_methodology_states_the_cross_check_the_recount_and_the_second_reading(self):
        crosscheck = json.loads((ROOT / "results" / "astra" / "b12-crosscheck.json").read_text(encoding="utf-8"))
        second = json.loads((ROOT / "results" / "astra" / "second-reader-sample.json").read_text(encoding="utf-8"))
        recount = json.loads((ROOT / "results" / "extract" / "recount.json").read_text(encoding="utf-8"))
        rows = sum(crosscheck["comparison"]["both_matched_keys"].values())
        same_decision = sum((row["astra"] == "false-positive") == (row["claude"] == "false-positive")
                            for row in second["rows"])
        # The figures of Astra 12 (queue 13 brief).
        self.assertEqual((rows, sum(crosscheck["comparison"]["counts_all"].values())), (3998342, 0))
        self.assertEqual((second["checked"], second["agreed"], same_decision), (100, 99, 100))
        verification = self.summary["verification"]
        self.assertEqual((verification["crosscheck"]["rows"], verification["crosscheck"]["differences"]), (rows, 0))
        self.assertEqual(verification["crosscheck"]["lean_modules"], self.lean["modules_generated"])
        self.assertEqual((verification["second_reader"]["same_verdict"], verification["second_reader"]["same_decision"]),
                         (99, 100))
        self.assertTrue(verification["extract_v3"]["equal_to_the_report"])
        page = (self.site / "methodology.html").read_text(encoding="utf-8")
        for text in (f"agree on {rows:,} of {rows:,} rows over the 8,890 files",
                     "17,796 of 17,796 module records", "for 100 of 100 rows", "the same verdict for 99 of 100",
                     "The one difference is sample 1, row 9: true for the first reader and deliberate for the second",
                     "corrected the written reason of sample 2, row 35; its verdict stands",
                     "the first reader's verdicts were in view during it, so the two are not blind readings",
                     "“notice to admit documents” and “notice to admit facts”", "equals the report's counts byte for byte",
                     "The PCO's manifest lists 35,913 works", "The largest Lean process used 2,043 MiB"):
            self.assertIn(text, page)
        for category in build_site.CATEGORIES:
            if category.key in recount["list_lengths"]:
                count = f"{recount['list_lengths'][category.key]:,}"
                self.assertIn(f'<tr><td>{category.label}</td><td class="num">{count}</td><td class="num">{count}</td></tr>',
                              page)

    def test_the_whakatohea_example_has_the_second_readings_correction(self):
        examples = {example["id"]: example for example in
                    json.loads((build_site.ASSETS / "examples.json").read_text(encoding="utf-8"))["examples"]}
        example = examples["whakatohea-9"]
        self.assertNotIn("no subsection (5)", example["headline"] + example["explanation"])
        self.assertNotIn("with no (5)", example["explanation"])
        self.assertIn("(7)", example["headline"])
        for page in ("index.html", "te-reo.html"):
            text = (self.site / page).read_text(encoding="utf-8")
            self.assertIn(html.escape(example["headline"], quote=True), text, page)
            self.assertNotIn("has no subsection (5)", text, page)


class VerificationInputTests(unittest.TestCase):
    """The build refuses a methodology its committed files do not bear out
    (queue 13). Each test changes one input in memory."""

    @classmethod
    def setUpClass(cls):
        cls.inputs = build_site.load_inputs()

    def changed(self, name: str, change) -> build_site.Inputs:
        value = json.loads(json.dumps(self.inputs.review[name]))
        change(value)
        return self.inputs._replace(review={**self.inputs.review, name: value})

    def test_the_committed_inputs_have_no_problems(self):
        self.assertEqual(build_site.verification_problems(self.inputs), [])
        by_work = build_site.works(self.inputs.instruments)
        self.assertEqual(build_site.example_sample_problems(self.inputs.examples, self.inputs.review, by_work), [])
        self.assertEqual(build_site.check_inputs(self.inputs), [])

    def test_a_recount_that_drifts_from_the_report_is_refused(self):
        inputs = self.changed("extract_v3", lambda value: value["list_lengths"].update(dangling_refs=341))
        problems = build_site.verification_problems(inputs)
        self.assertTrue(any("results/extract/recount.json differs" in problem for problem in problems), problems)

    def test_a_first_reading_the_second_reader_did_not_see_is_refused(self):
        def change(value):
            value["rows"][0]["verdict"] = "false-positive"

        problems = build_site.verification_problems(self.changed("sample_1", change))
        self.assertTrue(any("the first reading of sample 1 differs" in problem for problem in problems), problems)

    def test_a_second_reading_that_does_not_add_up_is_refused(self):
        problems = build_site.verification_problems(self.changed("second_reader", lambda value: value.update(agreed=100)))
        self.assertTrue(any("do not add up" in problem for problem in problems), problems)

    def test_a_cross_check_of_this_run_that_differs_from_results_corpus_is_refused(self):
        def change(value):
            value["corpus"]["claims"]["IntRef"] -= 1

        problems = build_site.verification_problems(self.changed("proof_audit", change))
        self.assertTrue(any("cross-check of this run differs" in problem for problem in problems), problems)

    def test_an_example_must_be_a_row_both_readers_judged_true(self):
        by_work = build_site.works(self.inputs.instruments)
        example = next(item for item in self.inputs.examples if item["id"] == "crown-minerals-89")
        # Sample 1, row 9 is in another instrument, and the second reader
        # judged it deliberate.
        moved = {**example, "checked": "sample 1, row 9"}
        problems = build_site.example_sample_problems([moved], self.inputs.review, by_work)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("is in another instrument", problems[0])
        self.assertIn("the second reader did not judge sample 1, row 9 true", problems[1])
        self.assertEqual(build_site.example_sample_problems([{**example, "checked": "row 7"}], self.inputs.review,
                                                            by_work), ["example crown-minerals-89: names no sample row ('row 7')"])

    def test_an_address_that_is_not_its_works_page_is_refused(self):
        entry = next(item for item in self.inputs.instruments if item["work_id"] == "act_public_1991_70")
        wrong = {**entry, "url": "https://www.legislation.govt.nz/act/public/1991/71/en/latest/"}
        self.assertEqual(build_site.link_problems([], [], [wrong]),
                         ["act_public_1991_70: address 'https://www.legislation.govt.nz/act/public/1991/71/en/latest/'"
                          " is not the page of its work id"])
        self.assertEqual(build_site.link_problems([], [], [entry]), [])
        self.assertEqual(build_site.pco_page("secondary-legislation_pco-drafted_2015_256"),
                         "https://www.legislation.govt.nz/secondary-legislation/pco-drafted/2015/256/en/latest/")

    def test_a_history_link_naming_a_loaded_work_adds_no_second_entry(self):
        def work(title, year, number, status):
            return {"title": title, "type": "act", "year": str(year), "status": status,
                    "formats": {"html": f"https://www.legislation.govt.nz/act/public/{year}/{number}/en/latest/"}}

        def unverified(work_id, target):
            return {"list": "external_unverified_refs", "target": target,
                    "detail": {"named_instrument": {"evidence": "history-link", "work_id": work_id}}}

        manifest = {"act_public_1991_38": work("Loaded Act 1991", 1991, 38, "in_force"),
                    "act_public_1907_40": work("Repealed Act 1907", 1907, 40, "repealed")}
        rows = [unverified("act_public_1991_38", "DLM229808"), unverified("act_public_1907_40", "DLM1"),
                unverified("act_public_1907_40", "DLM2"), {"list": "dangling_refs", "target": "DLM3", "detail": {}}]
        named = build_site.named_works(rows, manifest, {"act_public_1991_38"})
        self.assertEqual(list(named), ["act_public_1907_40"])
        self.assertEqual((named["act_public_1907_40"]["citation"], named["act_public_1907_40"]["in_corpus"]),
                         ("1907 No 40", False))
        # Before queue 13 the loaded work was named as well.
        self.assertEqual(sorted(build_site.named_works(rows, manifest, set())),
                         ["act_public_1907_40", "act_public_1991_38"])

    def test_the_committed_rows_name_24_works_outside_the_corpus(self):
        corpus = {entry["work_id"] for entry in self.inputs.instruments if entry["in_corpus"]}
        manifest = {entry["work_id"]: {"title": entry["title"], "type": entry["type"], "year": entry["year"],
                                       "formats": {"html": entry["url"]}, "status": entry.get("status")}
                    for entry in self.inputs.instruments}
        named = build_site.named_works(self.inputs.rows, manifest, corpus)
        self.assertEqual(len(named), 24)
        self.assertNotIn("act_public_1991_38", named)
        self.assertEqual(set(named), {entry["work_id"] for entry in self.inputs.instruments
                                      if not entry["in_corpus"]} - corpus)

    def test_a_work_keeps_its_corpus_entry(self):
        inside = {"work_id": "act_public_1991_38", "id": "DLM229597", "in_corpus": True}
        outside = {"work_id": "act_public_1991_38", "id": None, "in_corpus": False}
        other = {"work_id": "act_public_1907_40", "id": None, "in_corpus": False}
        for order in ([inside, outside, other], [outside, other, inside]):
            self.assertEqual(build_site.works(order), {"act_public_1991_38": inside, "act_public_1907_40": other})


class DuplicateWorkRegressionTests(unittest.TestCase):
    """Queue 14, after Astra 13's check of the build at 1cdeb57. Queue 11's
    explorer data listed the Māori Purposes (Wi Pere Trust) Act 1991 twice, in
    the corpus and as a work named outside it, and the build let the second
    entry win. instruments.csv had 8,915 rows for 8,914 works and summed to
    16,692 findings, not the 16,690 the site shows, and the site counted 25
    works outside the corpus, not 24. The explorer had no root id for the Act,
    so a search for DLM229597 found its row 1730 (through the row's Lean
    theorem) and missed row 535. Report rows 7343 and 7344 linked to
    DLM229808, which the Act does not have.

    The committed data no longer has the second entry (queue 13), so these
    tests put it back in a copy of the data and build the site from the copy."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        data = Path(cls.tmp.name) / "explorer"
        shutil.copytree(build_site.DATA, data)
        cls.instruments = with_queue_11_duplicate(build_site.read_jsonl_gz(data / "instruments.jsonl.gz"))
        build_site.write_jsonl_gz(data / "instruments.jsonl.gz", cls.instruments)
        meta = json.loads((data / "meta.json").read_text(encoding="utf-8"))
        meta["files"]["instruments.jsonl.gz"] = build_site.sha256_file(data / "instruments.jsonl.gz")
        meta["instruments"]["named_outside_the_corpus"] += 1
        (data / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                        encoding="utf-8")
        cls.site, cls.committed = Path(cls.tmp.name) / "site", Path(cls.tmp.name) / "committed"
        if quietly(build_site.build, cls.site, commit=COMMIT, data_dir=data) != 0:
            raise AssertionError("the site did not build from the data with the second entry")
        if quietly(build_site.build, cls.committed, commit=COMMIT) != 0:
            raise AssertionError("the site did not build from the committed data")
        cls.payload = explorer_payload(cls.site)
        cls.summary = json.loads((cls.site / "data" / "summary.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_copy_lists_the_act_twice_as_queue_11_did(self):
        entries = [(entry["id"], entry["in_corpus"]) for entry in self.instruments if entry["work_id"] == WI_PERE]
        self.assertEqual(entries, [("DLM229597", True), (None, False)])
        self.assertEqual(len(self.instruments), 8915)

    def test_instruments_csv_lists_each_work_once_and_sums_to_the_sites_totals(self):
        text = (self.site / "data" / "instruments.csv").read_text(encoding="utf-8")
        works = list(csv.DictReader(io.StringIO(text[1:])))
        self.assertEqual((len(works), len({work["work_id"] for work in works})), (8914, 8914))
        self.assertEqual((sum(int(work["findings"]) for work in works), self.summary["findings"]), (16690, 16690))
        self.assertEqual(sum(int(work["not_findings"]) for work in works), self.summary["not_findings"])
        self.assertEqual([(work["id"], work["in_corpus"], work["findings"]) for work in works
                          if work["work_id"] == WI_PERE], [("DLM229597", "yes", "2")])
        self.assertEqual(self.summary["corpus"]["named_outside_the_corpus"], 24)

    def test_a_search_for_the_acts_root_id_finds_both_its_rows(self):
        self.assertEqual([instrument[0] for instrument in self.payload["instruments"] if instrument[1] == WI_PERE],
                         ["DLM229597"])
        self.assertEqual(search(self.payload, "DLM229597"), [("repealed", 1730), ("below-section", 535)])

    def test_rows_naming_the_act_link_its_page_without_the_id_it_lacks(self):
        with open(self.site / "data" / "unverified-external-refs.jsonl", encoding="utf-8") as handle:
            records = {record["report_row"]: record for record in map(json.loads, handle)}
        for number in (7343, 7344):
            self.assertEqual((records[number]["target"], records[number]["target_link"]),
                             ("DLM229808", work_page(WI_PERE)))
            self.assertEqual(records[number]["detail"], "A history note's structure names Māori Purposes (Wi Pere "
                             "Trust) Act 1991 (1991 No 38); that work is in the corpus but has no element with this id")
        flagged = [row for row in self.payload["rows"] if row[14]]
        self.assertEqual([(self.payload["categories"][row[0]]["code"], row[12]) for row in flagged],
                         [("unverified", 7343), ("unverified", 7344)])
        for row in flagged:
            self.assertEqual(js_target_link(self.payload["instruments"], row), work_page(WI_PERE))

    def test_the_second_entry_changes_nothing_the_build_writes(self):
        def files(site):
            return sorted(path.relative_to(site).as_posix() for path in site.rglob("*") if path.is_file())

        self.assertEqual(files(self.site), files(self.committed))
        for name in files(self.committed):
            self.assertEqual((self.site / name).read_bytes(), (self.committed / name).read_bytes(), name)

    def test_the_build_refuses_downloads_that_count_a_work_twice(self):
        summary = {"findings": 2, "not_findings": 0}
        once = {"work_id": WI_PERE, "findings": 2, "not_findings": 0}
        self.assertEqual(build_site.output_problems(summary, [once], {"instruments": [["DLM229597", WI_PERE]],
                                                                      "rows": [[0, 0, 0]]}), [])
        self.assertEqual(build_site.output_problems(summary, [once, once], {"instruments": [["", WI_PERE]],
                                                                            "rows": [[0, 0, 0]]}), [
            "instruments.csv lists a work more than once: ['act_public_1991_38']",
            "instruments.csv: its findings column sums to 4; the site shows 2",
            "explorer rows whose instrument has no root id to search by: ['act_public_1991_38']"])
        # The build checks what it would write before it writes anything.
        with tempfile.TemporaryDirectory() as other, mock.patch.object(
                build_site, "instrument_rows", lambda records, by_work: [once, once]):
            out = Path(other) / "site"
            self.assertEqual(quietly(build_site.build, out, commit=COMMIT), 1)
            self.assertFalse(out.exists())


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
