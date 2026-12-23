#!/usr/bin/env python3
"""Build the static explorer of the corpus findings (queue 11; made ready to
publish at queue 15).

Structural checks of published text. Not legal advice. Not an official version.

Two steps, standard library only.

extract
    Reads the local outputs of a corpus run, none of them committed: the full
    report.json of tools/report.py, the corpus id index of
    tools/corpus_index.py (ids.json.gz), the PCO manifest of the corpus
    (manifest.jsonl) and the folder of normalized instruments. Writes the
    explorer's compact data to results/corpus/explorer/, which is committed:
    one row per row of the report's lists with the fields the site shows, the
    corpus instruments with their PCO metadata, and the non-operative
    provisions and references, which are counted apart. No XML is kept; link
    text is cut at 200 characters and note excerpts at 300 (the report's own
    are shorter, so nothing is cut today).

build (the default)
    Reads committed files only and writes a self-contained static site to
    site/ (git-ignored): eight HTML pages, a style sheet, a script, the
    explorer's rows as JavaScript (so the pages work when opened from disk),
    CSV and JSON Lines downloads, and an empty .nojekyll so GitHub Pages
    serves the folder as it is. Every link within the site is relative, so
    it works from disk and under a sub-path such as SITE_URL. No external
    fonts, scripts or styles, and no request to any server. The build fails
    if any count it renders differs from results/corpus/, or if a link to a
    file of the repository names a file that is not there. The same commit
    gives the same bytes.

usage:
  python3 tools/build_site.py extract --report R/report.json --index W/ids.json.gz \\
      --manifest C/manifest.jsonl --normalized W/norm [--report-commit SHA]
  python3 tools/build_site.py [build] [--out DIR] [--commit SHA]
"""

from __future__ import annotations

import argparse
import collections
import csv
import gzip
import hashlib
import html
import io
import json
import math
import re
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw import COPYRIGHT_NOTE, DISCLAIMER  # noqa: E402
from nzlaw.extract_recount import compare as compare_recount  # noqa: E402
from nzlaw.parse_xml import NON_OPERATIVE_BLOCKS, non_operative  # noqa: E402

CORPUS = ROOT / "results" / "corpus"
DATA = CORPUS / "explorer"
ASSETS = ROOT / "tools" / "site_assets"
DEFAULT_OUT = ROOT / "site"

# The banner's first line, word for word (queue 11 brief), on every page.
HEADER = "Structural checks of published text. Not legal advice. Not an official version."
SITE_NAME = "Structural findings in New Zealand legislation"
# Where the site and its repository are to be published (queue 15). The pages
# name the site's address in their metadata (canonical address, Open Graph and
# Twitter Card tags) and link to files of the repository; nothing is fetched
# from either, and every link within the site stays relative.
SITE_URL = "https://dj-booth.github.io/lean-nz-law/"
REPO_URL = "https://github.com/dj-booth/lean-nz-law"
REPO_BRANCH = "main"
# The committed explorer data's format (meta.json), unchanged since queue 11.
SCHEMA_VERSION = 1
# The site's own outputs (summary.json, the explorer's data). Version 2
# (queue 15): each category has its guide and its code, the data names the
# Lean library that proved rows come from, and the downloads have both.
SITE_SCHEMA_VERSION = 2
TEXT_CAP = 200
EXCERPT_CAP = 300


class Category(NamedTuple):
    key: str        # the report's list
    code: str       # short id, used in page addresses
    label: str      # card and filter label
    short: str      # label in a table row
    finding: bool   # False: counted, not a finding
    facet: str      # name of the second filter for this category
    summary: str    # one or two plain sentences


CATEGORIES = (
    Category("dangling_refs", "dangling", "Dangling references", "Dangling reference", True, "Reference",
             "A cross-reference whose link reaches no provision it could cite: an id in no file, quoted or "
             "amending text, a table or explanatory note, or, for an internal reference, another instrument."),
    Category("repealed_provision_refs", "repealed", "References to repealed provisions", "Repealed target",
             True, "Reference",
             "A cross-reference whose target provision is marked repealed. Many are deliberate: amending "
             "provisions name what they repealed, and transitional provisions keep old references."),
    Category("expired_provision_refs", "expired", "References to expired provisions", "Expired target", True,
             "Reference",
             "A cross-reference whose target is marked expired. Provisions that end others name them, so many "
             "are deliberate."),
    Category("type_mismatch_refs", "type", "Reference type mismatches", "Type mismatch", True, "Reference",
             "The reference element does not fit its target: an external reference into its own instrument, "
             "or an Act citation that links to a provision rather than an Act."),
    Category("duplicate_labels", "duplicate", "Duplicate labels", "Duplicate label", True, "Kind",
             "Two or more provisions with one label in one numbering scope. Most are labels reused after a "
             "repeal, or Māori and English texts that carry the same numbers."),
    Category("amendment_chain_findings", "chain", "Amendment-chain findings", "Amendment chain", True, "Check",
             "History notes checked against dates and the text: a note dated before the amending Act's assent, "
             "a deletion no note records, a note with no date, and six more checks."),
    Category("amendment_faults", "amendment-link", "Amendment-link faults", "Amendment link", True, "Fault",
             "A history note's link to the amending provision lands in a different instrument from the one "
             "the note names, or nowhere."),
    Category("defined_term_faults", "defined-term", "Defined-term link faults", "Defined-term link", True,
             "Reason",
             "A link from a defined term reaches no definition, a repealed definition, or a definition outside "
             "host text."),
    Category("te_reo_parity", "te-reo", "Te reo Māori parity findings", "Te reo parity", True, "Category",
             "Where an Act sets out Māori and English texts side by side, a difference in their numbering, "
             "headings, paragraph breaks or empty elements. Meaning is never compared."),
    Category("subdivision_refs", "below-section", "References below section level", "Below section level",
             True, "Outcome",
             "A reference such as “section 4(2)(b)” whose subsection or paragraph is absent from the "
             "section, or marked repealed or expired. Most are amending instructions."),
    Category("external_unverified_refs", "unverified", "External references the corpus cannot check",
             "Not checkable", False, "Reason",
             "The target id is in no in-force instrument's XML, or the link is a web address. Most cite "
             "repealed or revoked works, which the corpus does not hold."),
)
BY_KEY = {category.key: category for category in CATEGORIES}

# ----------------------------------------------------------------- the reading guide (queue 15)

# Each category's type in the two hand-checked samples (docs/FINDINGS-SAMPLE.md).
# The samples have one more type, an id that two instruments share, which is a
# list of the report that the site does not show.
SAMPLE_TYPES = {
    "dangling_refs": "dangling", "repealed_provision_refs": "repealed-target",
    "expired_provision_refs": "expired-target", "type_mismatch_refs": "type-mismatch",
    "duplicate_labels": "duplicate-label", "amendment_chain_findings": "amendment-chain",
    "amendment_faults": "amendment-link", "defined_term_faults": "defined-term",
    "te_reo_parity": "parity", "subdivision_refs": "subdivision",
}
UNSHOWN_SAMPLE_TYPES = {"shared-id": "ids that two instruments share"}

# The classes tools/nzlaw/inactive.py gives the citations of repealed, expired
# and revoked targets, as docs/INACTIVE-REFS.md sets them out (backlog B4).
INACTIVE_CLASS_NOTES = {
    "a": "live text cites the target, and no word or heading marks the citation as transitional, saved or "
         "historical",
    "b": "a transitional, savings or commencement provision, a spent amending provision, enacting words, a recital "
         "or a historical table; the old law named beside the new; or a target the citing instrument itself repealed",
    "c": "the words acknowledge the repeal, expiry or revocation, or cite the earlier text (“as it read before”, "
         "“despite the repeal of”)",
    "d": "the citing provision is itself repealed, expired or not in force",
    "e": "a live provision in the same Part, subpart or schedule has the cited label, so the words may mean that "
         "provision and only the link be stale",
}
# The report's lists that the Arbortext links would add to, if read as
# references (docs/ARBOR-LINKS.md), in the guide's words.
ARBOR_NAMES = {
    "dangling_refs": ("dangling reference", "dangling references"),
    "repealed_provision_refs": ("reference to a repealed provision", "references to repealed provisions"),
    "expired_provision_refs": ("reference to an expired provision", "references to expired provisions"),
    "type_mismatch_refs": ("type mismatch", "type mismatches"),
    "external_unverified_refs": ("reference the corpus cannot check", "references the corpus cannot check"),
}
# The non-operative blocks, as the guide lists them.
BLOCK_PLURALS = {"convention-end": "the end matter of conventions set out in schedules",
                 "signature-block": "signature blocks", "skeletonised": "provisions marked as skeletons",
                 "struck-out": "words an amendment struck out"}

# The Lean side of every proved row, in the repository.
LEAN_CODE = (
    ("NzLaw/Basic.lean", "the types, the lookup and the agreement checks the kernel runs"),
    ("tools/nzlaw/generate.py", "writes each instrument's data and check modules, with its fault lists as theorems"),
    ("Gen/Check/DlmSynHost.lean", "a generated check module, on synthetic text, as lake build checks it"),
)
# The repository's documents the pages link to, besides the guide's own.
DOC_LINKS = {
    "README.md": "the repository's overview, and how to run the checks",
    "docs/FINDINGS-SAMPLE.md": "the two hand-checked samples of 50 rows, and the fixes the first one led to",
    "docs/astra/SECOND-READER.md": "the second reader's reading of the same 100 rows",
    "docs/astra/B12-CROSSCHECK.md": "Astra's independent cross-check of the corpus run",
    "docs/astra/EXTRACT-V3-AND-SITE-CHECK.md": "Astra's check of extract version 3 and of this explorer",
    "docs/EVIDENCE-LABELS.md": "what proved and mechanical mean, row by row",
    "docs/INACTIVE-REFS.md": "the citations of repealed, expired and revoked targets, sorted by their words",
    "docs/ARBOR-LINKS.md": "the Arbortext links, where they point and what checking them would take",
    "docs/EXTRACT-FORMAT.md": "the canonical extract of the corpus, and the recount from it alone",
    "docs/CORPUS-RUNNER.md": "the incremental corpus runner, its measurements and a budget",
    "docs/CHAIN-MUTATIONS.md": "the amendment-chain checks run on deliberately changed copies of real files",
    "docs/EXPLORER.md": "how this site is built and tested",
    "docs/DESIGN.md": "the design rules and the open questions",
}
# The committed results the data page links to.
RESULT_LINKS = ("results/corpus/report-summary.json", "results/corpus/lean-build-summary.json")


class Guide(NamedTuple):
    checked: str      # what is checked in the XML
    defect: str       # when a row is a drafting or markup defect worth a look
    deliberate: str   # when it is deliberate drafting or a convention
    code: tuple       # (repository path, what it does): the check's own code
    docs: tuple       # (repository path, what it holds): where it is written up


GUIDE = {
    "dangling_refs": Guide(
        "Every cross-reference in an instrument's own text (an internal reference, an external reference or an "
        "Act citation) carries in its link the PCO id of the element it cites. The id is looked up among the "
        "reference targets of the instrument the link goes to; for an internal reference, that is the citing "
        "instrument itself. A row is a link that reaches no element it could cite: the id is in no file of the "
        "corpus; it is the id of an element that is not a reference target, such as text inside an amending "
        "block, a table, an explanatory note or a long title; or an internal reference's id is in another "
        "instrument.",
        "A link to an id in no file, or an internal reference that lands in another instrument. In the samples, "
        "“subsequent transfer under section 94” in the Ngati Toa Rangatira Claims Settlement Act 2014 s 152(5) "
        "links to s 94 of the Reserves Act 1977, not to the Act's own s 94; and “schedule 2” in the Taxation "
        "(Annual Rates, Trans-Tasman Savings Portability, KiwiSaver, and Remedial Matters) Act 2010 links to the "
        "table inside schedule 2 rather than the schedule.",
        "Amending instruments link to the text they insert, which sits inside an amending block (“replace forms "
        "1 and 2 with the forms 1, 2, and 2A set out in the Schedule”), and “Repeal the Long Title.” links to the "
        "long title it repeals, which is not a reference target. These rows are true structural facts, and "
        "expected drafting.",
        (("tools/nzlaw/faults.py", "resolves each reference by id, before Lean checks it"),),
        (("docs/EVIDENCE-LABELS.md", "which theorem each proved row names"),),
    ),
    "repealed_provision_refs": Guide(
        "The link's target exists in the corpus, and the published XML marks that provision, Part, schedule or "
        "form repealed or revoked. The kernel reads the status from the target instrument's own data.",
        "Live operative text that cites a repealed provision with nothing in its words to date or save the "
        "reference, above all where a live successor exists. In the samples, the Crown Minerals Act 1991 "
        "s 89(3)(c), inserted in 2025, links to the old s 88, repealed in 2018, while the live s 88 has another "
        "id; and a live definition in the Severe Weather Emergency Recovery (Waka Kotahi New Zealand Transport "
        "Agency) Order 2023 cites a section of the Resource Management Act 1991 repealed in 2024.",
        "Most are deliberate. An amending provision names what it repealed (“Repeal sections 56 to 58”). A "
        "transitional or savings provision keeps an old reference on purpose (“regulations made under section "
        "547 until the end of the transition period”, Financial Markets Conduct Act 2013 Schedule 4). An "
        "amending instruction made before the target's own later repeal still names it (“After section "
        "33A(1)(b)(ixa), the following is inserted”). The words around each citation are sorted by rule below, "
        "to show where the stale ones are likely to be.",
        (("tools/nzlaw/faults.py", "resolves each reference and reads its target's status"),
         ("tools/nzlaw/inactive.py", "sorts the citations by the words around them")),
        (("docs/INACTIVE-REFS.md", "the classes, their rules and their hand-checked samples"),
         ("docs/EVIDENCE-LABELS.md", "which theorem each proved row names")),
    ),
    "expired_provision_refs": Guide(
        "As for repealed targets, with the target marked expired or spent. Expired targets are proved and "
        "listed apart from repealed ones.",
        "A continuing provision that cites an expired Part with nothing to date the reference: the Hazardous "
        "Substances and New Organisms Act 1996 s 96F(a) disapplies “Parts 11 to 15” for a substance under a "
        "group standard, and Part 11 expired in 2006.",
        "Expiry and commencement provisions name what they end or bring into force (“Sections 7 to 9 expire on "
        "the date that section 15 comes into force”), and a dated reference (“as in force on 28 June 2006”) "
        "cites the old text on purpose.",
        (("tools/nzlaw/faults.py", "resolves each reference and reads its target's status"),
         ("tools/nzlaw/inactive.py", "sorts the citations by the words around them")),
        (("docs/INACTIVE-REFS.md", "the classes, their rules and their hand-checked samples"),),
    ),
    "type_mismatch_refs": Guide(
        "The reference element the drafter chose does not fit where its link goes: an external reference (an "
        "element for a reference to another instrument) whose target is in its own instrument, or an Act "
        "citation that links to a provision rather than to an Act.",
        "“Part 1 of this schedule” in the Overseas Investment Act 2005, marked as a reference to another "
        "instrument; and amending instructions whose link goes to the amending instrument's own provision "
        "rather than the one it amends (“After regulation 5, insert:” in the Education (School Attendance) "
        "Amendment Regulations 2025).",
        "By convention the reprint note “Amendment(s) incorporated in the Act(s)” links its Act citation to the "
        "provision that received the amendment. Transitional words enacted in an amendment Act name “the "
        "principal Act”, now the same Act. A citation of the Treaty of Waitangi links to the schedule that sets "
        "out its text.",
        (("tools/nzlaw/faults.py", "compares each reference element with its target"),),
        (("docs/EVIDENCE-LABELS.md", "the evidence label of each list"),),
    ),
    "duplicate_labels": Guide(
        "Two or more provisions carry one label path, such as two subsections (2) of one section, in one context "
        "(the body or one schedule), one language and one numbering scope: numbering restarts inside a "
        "definition, a schedule Part, a form or a table cell, for example, so paragraph (a) of two definitions "
        "is not a duplicate. Each duplicated number is one row, with the status of each copy, and its kind says "
        "why the copies may share the label.",
        "Two or more live copies are the kind most worth a look. The Electoral Amendment Act 2007 s 24 has two "
        "live subsections (2), because the new s 224(2) it substitutes is marked up as its own second "
        "subsection; Article 4(1) of the agreement reproduced in the Double Tax Agreements (Turks and Caicos "
        "Islands) Order 2010 has two paragraphs (m).",
        "A label reused after a repeal or expiry (a live s 57ZA of the Commerce Act 1986 beside the s 57ZA "
        "repealed in 2004), and Māori and English texts that carry the same numbers, are expected.",
        (("tools/nzlaw/faults.py", "groups provisions by label path, language and numbering scope"),),
        (("docs/DESIGN.md", "the numbering scopes and the kinds"),),
    ),
    "amendment_chain_findings": Guide(
        "Each history note on a host provision is read against dates and the text: a note dated before the "
        "amending Act's assent or the amending instrument's signature; a note dated after the version's as-at "
        "date; a note with no commencement date; a deleted provision no note records; a note that records the "
        "deletion of a provision the text has in force, or does not have; a note whose identifier names "
        "another instrument; one provision's notes out of date order.",
        "A provision marked repealed that no history note records (the Statutes Amendment Act 1947 s 45), and a "
        "note that gives no date for the change it records (the Cook Islands Act 1915 s 349A).",
        "A note dated after the version's as-at date is most often an editorial change that the PCO made and "
        "shows in a republished version whose as-at date stays the same. A note dated before assent is often a "
        "retrospective start, such as a tax change from the start of the tax year (Income Tax Act 2007 s YA 1).",
        (("tools/nzlaw/chains.py", "the nine checks of history notes"),),
        (("docs/CHAIN-MUTATIONS.md", "the checks run on deliberately changed copies of real files"),),
    ),
    "amendment_faults": Guide(
        "A history note names the amending instrument by its identifier, such as “(2019 No 4)”, and links to "
        "the amending provision. The link's id is resolved, and the instrument that holds it is compared with "
        "the instrument the note names. A row is a link that lands in a different instrument, or in no file.",
        "Every row read after the fixes was true: identifier typos (“(2024 No 34)” for 2023 No 34 in the "
        "Taxation Review Authorities Act 1994; “(SL 2023/289)” for SL 2022/289 in the Gas Governance "
        "(Compliance) Regulations 2008), a private Act's identifier on a link to the public Act of the same "
        "number (Maori Purposes Act 1979), and a link to an id in no file.",
        "None was found. The first sample found two false positives, a link to the citing Act's own section "
        "and a regulation's Act-form number; both causes were fixed, and the list fell from 91 to 62 rows.",
        (("tools/nzlaw/faults.py", "resolves each history link and compares it with the note"),),
        (("docs/FINDINGS-SAMPLE.md", "the false positives of the first sample and their fixes"),),
    ),
    "defined_term_faults": Guide(
        "A defined term's link (a term element, as in a section's “Defined in this Act” list) is checked "
        "against the definitions of its own instrument. A row is a link to an id that holds no definition, to a "
        "definition marked repealed, to a definition outside the instrument's own text, or to an element of "
        "another instrument.",
        "Every row read was true. In the Income Tax Act 2007, “unit trust” links to an id in no file from 19 "
        "places, and “Defined in this Act” lists link terms whose definitions in s YA 1 are marked repealed.",
        "None was found.",
        (("tools/nzlaw/faults.py", "resolves each defined-term link in its own instrument"),),
        (("docs/FINDINGS-SAMPLE.md", "the rows read by hand"),),
    ),
    "te_reo_parity": Guide(
        "Where an Act sets out its text in Māori and in English as paired runs, the two runs' structure is "
        "compared: their label sequences, headings, paragraph breaks, empty elements and numbered structure. "
        "Meaning is never compared, and a difference in wording is invisible to this check.",
        "The Whakatōhea Claims Settlement Act 2024 s 9 labels the paragraphs of subsections (7) and (11) "
        "differently in its two texts; the English run of the Te Aupouri Claims Settlement Act 2015 s 7 opens "
        "with an introductory sentence the Māori run does not have.",
        "Most rows are presentational: the Māori run carries its heading as a cross-heading where the English "
        "heading is the provision's own, or an empty subsection separates the two runs.",
        (("tools/tereo_parity.py", "compares the two runs' labels and writes a Lean claim for each match"),
         ("tools/nzlaw/tereo.py", "reads the labels of a run"),
         ("NzLaw/TeReo.lean", "the Lean claim that a pair's labels match"),
         ("tools/verify/parallels.py", "Astra's pairing of the runs and its other structure classes")),
        (("docs/DESIGN.md", "what the parity check compares, and what it cannot show (item 10)"),),
    ),
    "subdivision_refs": Guide(
        "Subsections and paragraphs have no ids of their own, so a reference such as “section 14(2)(b)” links "
        "to the section. The words after the section's label are read and looked up in that section's labels. "
        "A row is a designation the section does not have, or one marked repealed or expired. The words never "
        "resolve the reference itself: the link does.",
        "None of the rows read was a defect. Each is a structural fact, and most are amending instructions.",
        "Instructions that name what they repealed or revoked (“Repeal section 180D(a) and (b).”), and "
        "instructions to a provision that was later replaced, so that its labels changed.",
        (("tools/nzlaw/subdiv.py", "reads the designation and looks it up"),),
        (("docs/FINDINGS-SAMPLE.md", "the rows read by hand"),),
    ),
    "external_unverified_refs": Guide(
        "An external reference or Act citation whose target id is in no in-force instrument's XML, or whose link "
        "is a web address. The corpus cannot check these, so they are listed and counted, and never treated as "
        "findings.",
        "Not findings: the corpus holds no target to compare them with.",
        "Most cite repealed or revoked works, which the corpus of in-force XML does not hold.",
        (("tools/nzlaw/faults.py", "resolves each reference and gives an unverified one its reason"),),
        (("docs/INACTIVE-REFS.md", "how the cited instrument is named, and its status in the manifest"),),
    ),
}

# Report lists of reference rows: each row has ref_index into its instrument's refs.
REF_LISTS = (
    "dangling_refs", "repealed_provision_refs", "expired_provision_refs", "type_mismatch_refs",
    "defined_term_faults", "amendment_faults", "subdivision_refs", "external_unverified_refs",
)
REF_DETAIL = {
    "dangling_refs": ("lean_theorem", "basis", "holder"),
    "repealed_provision_refs": ("lean_theorem", "basis"),
    "expired_provision_refs": ("lean_theorem", "basis"),
    "type_mismatch_refs": ("basis",),
    "defined_term_faults": ("target_kind", "holder"),
    "amendment_faults": ("named_by", "named_work_id", "note_identifier", "holder_work_id"),
    "subdivision_refs": ("designation", "form", "item", "outcome", "subdivision_status", "under", "holder",
                         "basis"),
    "external_unverified_refs": ("basis", "unresolved", "named_instrument"),
}
CHAIN_KEPT_APART = {"evidence", "excerpt", "holder_id", "holder_path", "holder_status", "instrument_id",
                    "instrument_title", "reason", "note_id"}
TEREO_KEPT_APART = {"evidence", "root_id", "title", "site", "mi", "en", "first_difference"}
ID_RE = re.compile(r"\b(?:DLM|LMS)\d+\b")
SCOPE_NAMES = {"internal": "internal reference", "external": "external reference",
               "act-citation": "Act citation"}
TYPE_NAMES = {"act": "Act", "secondary_legislation": "Secondary legislation"}


# ----------------------------------------------------------------- helpers

def cap(text, limit: int):
    """Text with its runs of white space folded, cut at ``limit`` characters."""

    if text is None:
        return None
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def dumps(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def gzip_bytes(data: bytes) -> bytes:
    """Gzip with no file name or time in the header, so equal data gives equal bytes."""

    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, mtime=0, compresslevel=9) as handle:
        handle.write(data)
    return buffer.getvalue()


def write_jsonl_gz(path: Path, rows) -> str:
    data = gzip_bytes("".join(dumps(row) + "\n" for row in rows).encode("utf-8"))
    path.write_bytes(data)
    return sha256_bytes(data)


def read_jsonl_gz(path: Path) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def read_json(path: Path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def git_commit() -> str:
    """The checkout's short commit, marked -dirty if tools/ or results/ has changes."""

    try:
        head = subprocess.run(["git", "rev-parse", "--short=7", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "tools", "results"], cwd=ROOT,
                               capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return head + ("-dirty" if dirty else "")


def first_difference(mi: list, en: list) -> dict:
    """The first item where a Māori run's records and an English run's differ."""

    for item, (left, right) in enumerate(zip(mi, en)):
        if left != right:
            return {"item": item, "mi": left, "en": right, "mi_items": len(mi), "en_items": len(en)}
    item = min(len(mi), len(en))
    return {"item": item, "mi": mi[item] if item < len(mi) else None, "en": en[item] if item < len(en) else None,
            "mi_items": len(mi), "en_items": len(en)}


def citation(kind: str, year, number: str) -> str:
    """'1858 No 38' for an Act, '2000/210' for secondary legislation (the XML
    the corpus keeps gives no series letter, so none is guessed)."""

    return f"{year} No {number}" if kind == "act" else f"{year}/{number}"


# ----------------------------------------------------------------- extract

def holder_root(index_ids: dict, files: list[dict], ident: str, citing: str):
    """The root id of the file that holds ``ident`` as a target, with the
    element's kind and status there: the one host copy if there is one, else
    the citing instrument's own copy, else the first."""

    packed = index_ids.get(ident)
    if packed is None:
        return None
    items = [packed] if isinstance(packed, str) else list(packed)
    holders = []
    for item in items:
        number, kind, cls, status = item.split("\t")
        holders.append((files[int(number)]["root_id"], kind, cls, status))
    hosts = [holder for holder in holders if holder[2] == "host"]
    own = [holder for holder in holders if holder[0] == citing]
    chosen = hosts[0] if len(hosts) == 1 else (own[0] if own else holders[0])
    return {"root": chosen[0], "kind": chosen[1], "status": chosen[3]}


def provision_paths(doc: dict) -> dict:
    """(ctx, label path) -> the id of the first provision or target there
    with an id; a schedule is at its ctx with the empty path."""

    paths: dict = {}
    for prov in doc.get("provisions", []) + doc.get("non_host_provisions", []) + doc.get("targets", []):
        if prov.get("id"):
            paths.setdefault((prov.get("ctx"), "/".join(prov.get("path") or ())), prov["id"])
    return paths


def enclosing_anchor(paths: dict, site: str, ids: dict, *more: str):
    """The id of the nearest provision or target with an id at or above a
    site ("ctx:label/path"), cutting the path at each "/" from the right down
    to the ctx itself; failing that, the last corpus id written in ``more``
    (a duplicate's numbering scope) or in the site's ctx."""

    ctx, _, path = site.partition(":")
    while True:
        found = paths.get((ctx, path))
        if found:
            return found
        if not path:
            break
        path = path.rpartition("/")[0]
    for text in (*more, ctx):
        written = [ident for ident in ID_RE.findall(text or "") if ident in ids]
        if written:
            return written[-1]
    return None


def named_works(rows: list[dict], manifest: dict, corpus_works: set) -> dict:
    """The works the unverified rows name by history link, with their PCO
    metadata, leaving out works in the corpus: a work in the corpus has its
    one entry, though its target id is missing from it (queue 13; until then
    the Māori Purposes (Wi Pere Trust) Act 1991 was listed twice)."""

    named = {}
    for row in rows:
        work_id = ((row["detail"].get("named_instrument") or {}).get("work_id")
                   if row["list"] == "external_unverified_refs" else None)
        if work_id and work_id not in named and work_id not in corpus_works:
            work = manifest.get(work_id)
            if work and (work.get("formats") or {}).get("html"):
                number = work_id.rsplit("_", 1)[-1]
                named[work_id] = {
                    "id": None, "work_id": work_id, "title": work["title"], "type": work["type"],
                    "group": work.get("instrument_type_group"), "classification": work.get("classification"),
                    "year": int(work["year"]), "number": number,
                    "citation": citation(work["type"], work["year"], number), "version": None,
                    "url": work["formats"]["html"], "in_corpus": False, "status": work.get("status"),
                }
    return named


def extract(args) -> int:
    report = read_json(args.report)
    with gzip.open(args.index, "rt", encoding="utf-8") as handle:
        index = json.load(handle)
    manifest = {}
    with open(args.manifest, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                entry = json.loads(line)
                manifest[entry["work_id"]] = entry
    files = index["files"]
    ids = index["ids"]
    root_file = {entry["root_id"]: number for number, entry in enumerate(files)}
    pair_starts = {(entry["work_id"], pair["number"]): pair.get("starts") or []
                   for entry in read_json(args.parity)["per_instrument"] for pair in entry.get("pairs", [])}
    problems: list[str] = []

    # The instruments: every corpus file, with its PCO metadata.
    instruments = []
    title_differs = 0
    for entry in files:
        work = manifest.get(entry["work_id"])
        if work is None or not (work.get("formats") or {}).get("html"):
            problems.append(f"no PCO metadata with an address for {entry['work_id']}")
            continue
        number = entry["work_id"].rsplit("_", 1)[-1]
        stem = entry["path"].rsplit("/", 1)[-1][:-4]
        title_differs += work["title"] != entry["title"]
        instruments.append({
            "id": entry["root_id"], "work_id": entry["work_id"], "title": entry["title"],
            "type": work["type"], "group": work.get("instrument_type_group"),
            "classification": work.get("classification"), "year": int(work["year"]), "number": number,
            "citation": citation(work["type"], work["year"], number), "version": stem.split("_en_", 1)[-1],
            "url": work["formats"]["html"], "in_corpus": True,
        })

    # The rows, in the report's order, list by list.
    rows: list[dict] = []
    for name in REF_LISTS:
        for n, row in enumerate(report[name]):
            detail = {key: row[key] for key in REF_DETAIL[name] if row.get(key) not in (None, "", [], {})}
            rows.append({
                "list": name, "n": n, "instrument": row["instrument_id"], "evidence": row["evidence"],
                "site": row.get("site"), "site_status": row.get("site_status"), "scope": row.get("scope"),
                "text": cap(row.get("text"), TEXT_CAP), "target": row.get("target_id"),
                "reason": row.get("reason"), "detail": detail, "ref_index": row["ref_index"],
            })
    for n, row in enumerate(report["duplicate_labels"]):
        rows.append({
            "list": "duplicate_labels", "n": n, "instrument": row["instrument_id"], "evidence": row["evidence"],
            "site": f"{row['ctx']}:{row['path']}", "site_status": None, "scope": None,
            "text": row["path"], "target": None, "reason": row["kind"],
            "detail": {"kind": row["kind"], "ctx": row["ctx"], "path": row["path"], "lang": row["lang"],
                       "statuses": row["statuses"], "ids": [ident for ident in row["ids"] if ident],
                       "numbering_scope": row.get("scope"), "cascade": len(row.get("cascade") or [])},
        })
    for n, row in enumerate(report["amendment_chain_findings"]):
        detail = {key: value for key, value in row.items()
                  if key not in CHAIN_KEPT_APART and value not in (None, "", [], {})}
        if "notes" in detail:
            detail["notes"] = [{**note, "excerpt": cap(note.get("excerpt"), EXCERPT_CAP)} for note in detail["notes"]]
        rows.append({
            "list": "amendment_chain_findings", "n": n, "instrument": row["instrument_id"],
            "evidence": row["evidence"], "site": row["holder_path"], "site_status": row["holder_status"],
            "scope": None, "text": cap(row.get("excerpt"), EXCERPT_CAP), "target": row.get("note_id"),
            "reason": row["reason"], "detail": detail, "holder_id": row.get("holder_id"),
        })
    for n, row in enumerate(report["te_reo_parity"]["findings"]):
        detail = {key: value for key, value in row.items() if key not in TEREO_KEPT_APART}
        detail["first_difference"] = row.get("first_difference") or first_difference(row.get("mi") or [],
                                                                                      row.get("en") or [])
        rows.append({
            "list": "te_reo_parity", "n": n, "instrument": row["root_id"], "evidence": row["evidence"],
            "site": f"pair {row['pair']}", "site_status": None, "scope": None, "text": None, "target": None,
            "reason": row["category"], "detail": detail, "anchor_id": row["site"],
        })

    by_root = collections.defaultdict(list)
    for row in rows:
        by_root[row["instrument"]].append(row)
    unknown = sorted(set(by_root) - set(root_file))
    if unknown:
        problems.append(f"rows name instruments outside the index: {unknown[:5]}")

    # One pass over the normalized instruments: anchors, and non-operative matter.
    anchors = collections.Counter()
    nonop: list[dict] = []
    nonop_instruments = set()
    for number, entry in enumerate(files):
        stem = entry["path"].rsplit("/", 1)[-1][:-4]
        root = entry["root_id"]
        doc = read_json(Path(args.normalized) / f"{stem}.json")
        if doc.get("id") != root:
            problems.append(f"{stem}: normalized id {doc.get('id')} is not the index's {root}")
            continue
        paths = None
        for row in by_root.get(root, ()):
            if "ref_index" in row:
                ref = doc["refs"][row.pop("ref_index")]
                if cap(ref.get("text"), TEXT_CAP) != row["text"] or ref.get("site") != row["site"]:
                    problems.append(f"{row['list']}/{row['n']}: ref_index does not match its ref")
                row["anchor"] = ref.get("site_target")
                anchors["the citing reference's nearest target"] += bool(row["anchor"])
            elif row["list"] == "te_reo_parity":
                # A pair's site is an id, or Astra's locator (tag#position)
                # where the element has none: then the first start of the
                # pair's two runs that has an id, if one does.
                site = row.pop("anchor_id")
                starts = pair_starts.get((row["detail"]["work_id"], row["detail"]["pair"]), [])
                if site in ids:
                    row["anchor"] = site
                    anchors["the pair's site"] += 1
                else:
                    row["anchor"] = next((start for start in starts if start in ids), None)
                    anchors["the start of the pair's first run with an id"] += bool(row["anchor"])
            elif row["list"] == "amendment_chain_findings" and row.get("holder_id"):
                row["anchor"] = row.pop("holder_id")
                anchors["the note's holder"] += 1
            elif row["list"] == "duplicate_labels" and row["detail"]["ids"]:
                row["anchor"] = row["detail"]["ids"][0]
                anchors["a duplicate's own id"] += 1
            else:
                row.pop("holder_id", None)
                paths = paths if paths is not None else provision_paths(doc)
                row["anchor"] = enclosing_anchor(paths, row["site"], ids,
                                                 row["detail"].get("numbering_scope") or "")
                anchors["the nearest enclosing provision, schedule or form"] += bool(row["anchor"])
            if row["anchor"] is None:
                anchors["none"] += 1
            elif ids.get(row["anchor"]) is None:
                problems.append(f"{row['list']}/{row['n']}: anchor {row['anchor']} is in no file")
        for prov in doc.get("provisions", []) + doc.get("non_host_provisions", []):
            if non_operative(prov):
                nonop_instruments.add(root)
                nonop.append({
                    "row": "provision", "instrument": root, "block": prov["block"], "element": prov["kind"],
                    "id": prov.get("id"), "ctx": prov.get("ctx"), "label": prov.get("label"),
                    "path": "/".join(prov.get("path") or ()), "status": prov.get("status"),
                    "heading": cap(prov.get("heading"), TEXT_CAP),
                })
        for ref_index, ref in enumerate(doc["refs"]):
            if non_operative(ref):
                nonop_instruments.add(root)
                nonop.append({
                    "row": "reference", "instrument": root, "block": ref["block"], "element": ref["kind"],
                    "ref_index": ref_index, "site": ref.get("site"), "anchor": ref.get("site_target"),
                    "text": cap(ref.get("text"), TEXT_CAP), "href": ref.get("href"),
                })
        del doc

    # Targets: the instrument that holds each target id, as the index has it.
    targets = collections.Counter()
    for row in rows:
        if row["list"] in REF_LISTS and row["target"]:
            holder = holder_root(ids, files, row["target"], row["instrument"])
            if holder:
                row["target_instrument"], row["target_kind"], row["target_status"] = (
                    holder["root"], holder["kind"], holder["status"])
                targets["held by a corpus file"] += 1
            else:
                targets["in no corpus file"] += 1
        elif row["list"] == "amendment_chain_findings" and row["target"]:
            row["target_instrument"] = row["instrument"]

    # Works the unverified rows name by history link that are not in the corpus.
    named = named_works(rows, manifest, {entry["work_id"] for entry in instruments})
    instruments.extend(named[key] for key in sorted(named))

    # Checks against the report: every list in full, every non-operative count.
    lengths = {name: len(report[name]) for name in REF_LISTS + ("duplicate_labels", "amendment_chain_findings")}
    lengths["te_reo_parity"] = len(report["te_reo_parity"]["findings"])
    found = collections.Counter(row["list"] for row in rows)
    for name, count in lengths.items():
        if found[name] != count:
            problems.append(f"{name}: {found[name]} rows, the report has {count}")
    expected = report["non_operative"]
    got = {
        "provisions": sum(row["row"] == "provision" for row in nonop),
        "references": sum(row["row"] == "reference" for row in nonop),
        "instruments": len(nonop_instruments),
    }
    for key, value in got.items():
        if value != expected[key]:
            problems.append(f"non-operative {key}: {value}, the report has {expected[key]}")
    if problems:
        for problem in problems[:40]:
            print("problem:", problem, file=sys.stderr)
        return 1

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows_sha = write_jsonl_gz(out / "rows.jsonl.gz", rows)
    instruments_sha = write_jsonl_gz(out / "instruments.jsonl.gz", instruments)
    nonop_sha = write_jsonl_gz(out / "nonoperative.jsonl.gz", nonop)
    corpus_date = max(entry["listed_at"][:10] for entry in manifest.values() if entry.get("xml_path"))
    provisions_by_instrument = collections.Counter(row["instrument"] for row in nonop if row["row"] == "provision")
    meta = {
        "kind": "explorer-data",
        "schema_version": SCHEMA_VERSION,
        "disclaimer": DISCLAIMER,
        "notice": COPYRIGHT_NOTE,
        "note": ("Compact rows of the corpus report for the static explorer, written by tools/build_site.py "
                 "extract from local files that are not committed. Rows keep the report's fields the site shows "
                 "and an anchor: the id of the nearest element with an id at the row's site, from the normalized "
                 f"instrument. Link text is cut at {TEXT_CAP} characters and note excerpts at {EXCERPT_CAP}. "
                 "No XML is kept. Structural checks of published text, not legal advice."),
        "inputs": {
            "report": {"sha256": sha256_file(Path(args.report)), "commit": args.report_commit,
                       "command": ("python3 tools/report.py W/norm --corpus-index W/ids.json.gz "
                                   "--parity results/corpus/tereo-parity.json -o R")},
            "corpus_index": {"sha256": sha256_file(Path(args.index)), "files": len(files), "ids": len(ids)},
            "pco_manifest": {"sha256": sha256_file(Path(args.manifest)), "works": len(manifest),
                             "with_xml": sum(1 for entry in manifest.values() if entry.get("xml_path")),
                             "corpus_date": corpus_date},
            "normalized": {"files": len(files)},
            "parity": {"sha256": sha256_file(Path(args.parity))},
        },
        "extracted_by": {"command": ("python3 tools/build_site.py extract --report R/report.json --index "
                                     "W/ids.json.gz --manifest C/manifest.jsonl --normalized W/norm "
                                     "--report-commit SHA")},
        "rows": dict(sorted(found.items())),
        "anchors": dict(sorted(anchors.items())),
        "targets": dict(sorted(targets.items())),
        "instruments": {"corpus": sum(1 for entry in instruments if entry["in_corpus"]),
                        "named_outside_the_corpus": len(named),
                        "titles_differing_from_the_manifest": title_differs},
        "non_operative": {
            **got,
            "instruments_with_provisions": len(provisions_by_instrument),
            "provisions_by_block": expected["provisions_by_block"],
            "provisions_by_kind": expected["provisions_by_kind"],
            "references_by_block": expected["references_by_block"],
            "references_by_kind": expected["references_by_kind"],
            "if_read_as_host": expected["if_read_as_host"],
            "note": expected["note"],
        },
        "files": {"rows.jsonl.gz": rows_sha, "instruments.jsonl.gz": instruments_sha,
                  "nonoperative.jsonl.gz": nonop_sha},
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                   encoding="utf-8")
    print(f"rows {len(rows)}; instruments {len(instruments)} ({len(named)} named outside the corpus); "
          f"non-operative {got}; anchors {dict(anchors)}; targets {dict(targets)}")
    return 0


# ----------------------------------------------------------------- build: inputs

class Inputs(NamedTuple):
    summary: dict       # results/corpus/report-summary.json
    lean: dict          # results/corpus/lean-build-summary.json
    tereo: dict         # results/corpus/tereo-parity.json
    chains: list        # results/corpus/amendment-chain-findings.jsonl.gz
    corpus_run: dict    # results/corpus/corpus-run.json
    meta: dict          # results/corpus/explorer/meta.json
    rows: list          # results/corpus/explorer/rows.jsonl.gz
    instruments: list   # results/corpus/explorer/instruments.jsonl.gz
    nonop: list         # results/corpus/explorer/nonoperative.jsonl.gz
    examples: list      # tools/site_assets/examples.json
    review: dict        # other committed results the methodology cites
    toolchain: str      # lean-toolchain


REVIEW_FILES = {
    "sample_1": "results/review/findings-sample-1-scored.json",
    "sample_2": "results/review/findings-sample-2-scored.json",
    "forged": "results/review/forged-claims.json",
    "chain_mutation": "results/review/chain-mutation.json",
    "subdiv_mutation": "results/review/subdiv-mutation.json",
    "runner_equiv": "results/review/runner-equiv-corpus.json",
    "extract_v2": "results/astra/extract-direct-v2/diff-summary.json",
    "extract_v2_control": "results/astra/extract-direct-v2/control.json",
    # Queue 13: the version 3 recount, Astra 12's cross-check of the corpus
    # run, its audit of the Lean build records and its second reading.
    "extract_v3": "results/extract/recount.json",
    "crosscheck": "results/astra/b12-crosscheck.json",
    "proof_audit": "results/astra/brief12/proof-audit.json",
    "second_reader": "results/astra/second-reader-sample.json",
    # Queue 15: the reading guide's sources. The rule-based classes of the
    # citations of repealed and expired targets (backlog B4) and their
    # hand-checked sample, and the Arbortext triage (queue 12).
    "inactive": "results/corpus/inactive.json",
    "inactive_sample": "results/review/inactive-sample-2.json",
    "arbor": "results/review/arbor-links.json",
}
SAMPLE_ROW = re.compile(r"sample ([12]), row (\d+)")


def load_inputs(data_dir: Path = DATA) -> Inputs:
    review = {name: read_json(ROOT / path) for name, path in REVIEW_FILES.items()}
    return Inputs(
        summary=read_json(CORPUS / "report-summary.json"),
        lean=read_json(CORPUS / "lean-build-summary.json"),
        tereo=read_json(CORPUS / "tereo-parity.json"),
        chains=read_jsonl_gz(CORPUS / "amendment-chain-findings.jsonl.gz"),
        corpus_run=read_json(CORPUS / "corpus-run.json"),
        meta=read_json(data_dir / "meta.json"),
        rows=read_jsonl_gz(data_dir / "rows.jsonl.gz"),
        instruments=read_jsonl_gz(data_dir / "instruments.jsonl.gz"),
        nonop=read_jsonl_gz(data_dir / "nonoperative.jsonl.gz"),
        examples=read_json(ASSETS / "examples.json")["examples"],
        review=review,
        toolchain=(ROOT / "lean-toolchain").read_text(encoding="utf-8").strip(),
    )


def chain_keys(rows: list[dict]) -> list[str]:
    """docs/review/chain_rows.py's key for each chain row, in the given order."""

    seen: collections.Counter = collections.Counter()
    keys = []
    for row in rows:
        base = "|".join((row["instrument_id"], row["check"], row["holder_path"],
                         row.get("note_id") or row.get("amended_provision") or ""))
        seen[base] += 1
        keys.append(base if seen[base] == 1 else f"{base}#{seen[base]}")
    return keys


def works(instruments: list[dict]) -> dict:
    """Each work id's one entry. A work in the corpus keeps its corpus entry
    when the data also lists it as named by a history note, as the extract of
    queue 11 listed the Māori Purposes (Wi Pere Trust) Act 1991: the site must
    not call that Act outside the corpus (queue 13, which also re-extracted
    the data without the second entry; named_works)."""

    by_work = {entry["work_id"]: entry for entry in instruments if not entry["in_corpus"]}
    by_work.update((entry["work_id"], entry) for entry in instruments if entry["in_corpus"])
    return by_work


def second_reading(review: dict) -> dict:
    """Astra 12's second reading of the two findings samples, with how often
    it agrees with the first: on the verdict, and on the decision between a
    finding (true or deliberate) and a false positive."""

    second = review["second_reader"]
    rows = second["rows"]
    by_key = {row["key"]: row for row in rows}

    def decision(verdict: str) -> bool:
        return verdict == "false-positive"

    def agreement(chosen: list[dict]) -> dict:
        return {"rows": len(chosen), "same_verdict": sum(1 for row in chosen if row["astra"] == row["claude"]),
                "same_decision": sum(1 for row in chosen if decision(row["astra"]) == decision(row["claude"]))}

    samples = []
    for entry in second["by_sample"]:
        counts = entry["counts"]
        samples.append({"sample": entry["sample"], "true": counts.get("true", 0),
                        "deliberate": counts.get("deliberate", 0), "false_positive": counts.get("false-positive", 0),
                        **agreement([row for row in rows if row["sample"] == entry["sample"]])})
    return {
        "commit": second["commit"][:7], **agreement(rows), "samples": samples,
        "differences": [{"sample": row["sample"], "row": row["number"], "first": row["claude"],
                         "second": row["astra"]} for row in rows if row["astra"] != row["claude"]],
        "differences_both_findings": all(not decision(row["astra"]) and not decision(row["claude"])
                                         for row in rows if row["astra"] != row["claude"]),
        "reasons_corrected": [{"sample": by_key[key]["sample"], "row": by_key[key]["number"]}
                              for key in second["reason_corrections"] if key in by_key],
    }


def crosscheck(review: dict) -> dict:
    """Astra 12's cross-check of the corpus run and its audit of the Lean
    build records, as the site states them."""

    found, audit = review["crosscheck"], review["proof_audit"]
    comparison, corpus = found["comparison"], audit["corpus"]
    proof = found["observations"]["verification"]["proof_audit"]
    forged = found["observations"]["lean"]
    return {
        "commit": found["commit"][:7], "audit_commit": audit["commit"][:7],
        "files": comparison["agreement"]["core"], "rows": sum(comparison["both_matched_keys"].values()),
        "differences": sum(comparison["counts_all"].values()),
        "files_with_differences": len(comparison["files_with_diffs"]),
        "recount_discrepancies": len(found["recount"]["discrepancies"]),
        "lean_modules": corpus["modules"], "lean_modules_built": corpus["rc_zero"],
        "lean_modules_killed": corpus["killed"], "claims": corpus["claims"],
        "recompiled": proof["full_corpus_recompiled"], "repository_lean_files": len(audit["repository"]),
        "repository_hits": len(audit["repo_hits"]), "forbidden_tactic_uses": proof["forbidden_tactic_uses"],
        "admit_strings": [{"file": hit["file"], "literal": hit["literal"].strip('"')} for hit in corpus["hits"]],
        "forgeries_rejected": sum(case["forgeries_rejected"] for case in forged),
        "forgeries_run": sum(case["forgeries_run"] for case in forged),
        "controls_accepted": sum(case["controls_accepted"] for case in forged),
        "controls_run": sum(case["controls_run"] for case in forged),
    }


def recount_lists(review: dict) -> list[str]:
    """The site's categories the version 3 recount counts, in the site's order."""

    return [category.key for category in CATEGORIES if category.key in review["extract_v3"]["list_lengths"]]


VERDICTS = ("true", "deliberate", "false_positive")


def samples_by_type(review: dict) -> dict:
    """The rows of each type in the two hand-checked samples, by the first
    reader's verdict, and how many the second reader gave the same verdict."""

    by_type: dict = {}
    for name in ("sample_1", "sample_2"):
        for kind, counts in review[name]["types"].items():
            entry = by_type.setdefault(kind, {"read": 0, **{verdict: 0 for verdict in VERDICTS},
                                              "second_reader_rows": 0, "second_reader_same_verdict": 0})
            entry["read"] += counts["sampled"]
            for verdict in VERDICTS:
                entry[verdict] += counts[verdict]
            entry.setdefault("false_positive_by_sample", [0, 0])[int(name[-1]) - 1] += counts["false_positive"]
    for row in review["second_reader"]["rows"]:
        entry = by_type.setdefault(row["type"], {"read": 0, **{verdict: 0 for verdict in VERDICTS},
                                                 "second_reader_rows": 0, "second_reader_same_verdict": 0,
                                                 "false_positive_by_sample": [0, 0]})
        entry["second_reader_rows"] += 1
        entry["second_reader_same_verdict"] += row["astra"] == row["claude"]
    return by_type


def arbor_places(arbor: dict) -> dict:
    """Where the Arbortext links of the instruments that have no other host
    cross-reference point: at a live element, at a repealed or expired one,
    or at an id in no corpus file (docs/ARBOR-LINKS.md)."""

    places = collections.Counter()
    for key, count in arbor["those_instruments_by_kind_place_and_holder"].items():
        holder = key.rsplit(" | ", 1)[-1]
        places["nowhere" if holder == "none" else "live" if holder == "host, live" else
               "repealed or expired" if holder in ("host, repealed", "host, expired") else "other"] += count
    return dict(places)


def scope_figures(inputs: Inputs) -> dict:
    """The figures of the guide's scope section (queue 15), from committed files:
    the external references the corpus cannot check, the citations of repealed
    and expired targets sorted by the words around them, and the Arbortext
    links that no check reads."""

    review, summary = inputs.review, inputs.summary["summary"]
    reasons = summary["external_unverified_by_reason"]
    unverified = [row for row in inputs.rows if row["list"] == "external_unverified_refs"]
    nowhere = [row for row in unverified if row.get("reason") == "target id nowhere in the corpus"]
    inactive = review["inactive"]["summary"]
    named = inactive["named_work_status"]
    arbor = review["arbor"]
    added = arbor["read_as_references"]["those_instruments_only"]
    precision = review["inactive_sample"]["precision"]
    return {
        "unverified": {
            "rows": len(unverified),
            "nowhere": reasons["target id nowhere in the corpus"],
            "web_addresses": reasons["web address, not a legislation id"],
            "distinct_ids_nowhere": len({row.get("target") for row in nowhere}),
            "named": sum(named.values()), "named_status": dict(sorted(named.items())),
            "not_named": reasons["target id nowhere in the corpus"] - sum(named.values()),
        },
        "inactive": {
            "classes": review["inactive"]["classes"],
            "repealed": inactive["by_list"]["repealed provision"],
            "expired": inactive["by_list"]["expired provision"],
            "manifest": inactive["by_list"]["inactive instrument (manifest)"],
            "sample": {"seed": review["inactive_sample"]["seed"], "overall": precision["overall"],
                       "stale": precision["a"]},
        },
        "arbor": {
            "host_links": arbor["host_links"],
            "instruments_with_host_links": arbor["instruments_with_host_links"],
            "instruments_with_links_only": arbor["instruments_whose_host_cross_references_are_all_links"],
            "links_in_those_instruments": arbor["host_links_in_those_instruments"],
            "places": arbor_places(arbor),
            "if_read": {key: added.get(key, 0) for key in ARBOR_NAMES},
            "distinct_unverified_ids": arbor["unverified_links"]["those_instruments_only"]["distinct_ids"],
        },
    }


def repository_paths() -> list[str]:
    """Every file of the repository the site links to."""

    paths = [path for path, _ in LEAN_CODE] + list(RESULT_LINKS)
    for guide in GUIDE.values():
        paths += [path for path, _ in guide.code + guide.docs]
    return sorted(set(paths) | set(DOC_LINKS))


def guide_problems(inputs: Inputs) -> list[str]:
    """The reading guide against its sources and the counts the site shows
    (queue 15): every category has its guide, the samples' types are the
    categories', the classes of the citations of repealed and expired targets
    count the site's rows, the Arbortext triage counts the report's links, and
    every file of the repository the site links to is there."""

    problems = []
    review, summary, lists = inputs.review, inputs.summary["summary"], inputs.summary["list_lengths"]
    if set(GUIDE) != set(BY_KEY):
        problems.append(f"the guide covers {sorted(GUIDE)}, the categories are {sorted(BY_KEY)}")
    findings = {category.key for category in CATEGORIES if category.finding}
    if set(SAMPLE_TYPES) != findings:
        problems.append("the samples' types do not map onto the finding categories")
    by_type = samples_by_type(review)
    if set(by_type) != set(SAMPLE_TYPES.values()) | set(UNSHOWN_SAMPLE_TYPES):
        problems.append(f"the samples have the types {sorted(by_type)}")
    for kind, entry in by_type.items():
        if entry["read"] != sum(entry[verdict] for verdict in VERDICTS) or entry["read"] != entry["second_reader_rows"]:
            problems.append(f"sample type {kind}: its verdicts and the second reader's rows do not add up")
    inactive = review["inactive"]["summary"]
    for key, name in (("repealed_provision_refs", "repealed provision"), ("expired_provision_refs", "expired provision")):
        classes = inactive["by_list"][name]
        if classes["total"] != lists[key] or sum(classes[c] for c in "abcde") != classes["total"]:
            problems.append(f"results/corpus/inactive.json: its {name} classes do not count the site's {lists[key]:,} rows")
    naming, named = inactive["unverified_naming"], inactive["named_work_status"]
    nowhere = summary["external_unverified_by_reason"]["target id nowhere in the corpus"]
    if sum(naming.values()) != nowhere:
        problems.append(f"results/corpus/inactive.json names {sum(naming.values()):,} unverified references, "
                        f"the report has {nowhere:,} whose id is nowhere in the corpus")
    if sum(named.values()) != sum(naming.get(way, 0) for way in ("leg-title text", "citation words", "history-link")):
        problems.append("results/corpus/inactive.json: its named works do not add up")
    sample = review["inactive_sample"]["precision"]
    if sample["overall"]["sampled"] != sum(sample[c]["sampled"] for c in "abcde"):
        problems.append("results/review/inactive-sample-2.json: its classes do not add up")
    if set(INACTIVE_CLASS_NOTES) != set(review["inactive"]["classes"]):
        problems.append("the guide's classes of citations differ from results/corpus/inactive.json")
    manifest = inactive["by_list"]["inactive instrument (manifest)"]
    if manifest["total"] != named.get("repealed", 0) + named.get("revoked", 0):
        problems.append("results/corpus/inactive.json: its classes of references to repealed or revoked works do "
                        "not count the named works with that status")
    arbor, coverage = review["arbor"], inputs.summary["coverage"]["summary"]
    links = sum(coverage["host_references_no_check_reads"][kind]["host"] for kind in ("atidlm:link", "resourcepair"))
    if arbor["host_links"] != links:
        problems.append(f"results/review/arbor-links.json counts {arbor['host_links']:,} host Arbortext entries, "
                        f"the report's coverage {links:,}")
    if arbor["instruments_whose_host_cross_references_are_all_links"] != coverage[
            "instruments_without_host_cross_references_by_class"]["arbortext-links"]:
        problems.append("results/review/arbor-links.json and the report's coverage differ on the instruments "
                        "whose only host references are Arbortext links")
    if sum(arbor_places(arbor).values()) != arbor["host_links_in_those_instruments"] or not arbor[
            "base_recount_equals_results_extract_recount"]:
        problems.append("results/review/arbor-links.json does not add up")
    if not set(ARBOR_NAMES) <= set(arbor["read_as_references"]["those_instruments_only"]):
        problems.append("results/review/arbor-links.json does not count the lists the guide names")
    if set(BLOCK_PLURALS) != set(BLOCK_NAMES):
        problems.append("the guide's names of the non-operative blocks differ from the site's")
    for path in repository_paths():
        if not (ROOT / path).is_file():
            problems.append(f"the site links to {path}, which is not in the repository")
    return problems


def verification_problems(inputs: Inputs) -> list[str]:
    """The figures the methodology states from Astra's files and the
    recount, against results/corpus/ and against each other (queue 13)."""

    problems, review = [], inputs.review
    recount = compare_recount(review["extract_v3"], inputs.summary)
    if not recount["equal"]:
        problems.append("results/extract/recount.json differs from results/corpus/report-summary.json: "
                        + "; ".join(recount["differences"][:5]))
    second = review["second_reader"]
    reading = second_reading(review)
    if (reading["rows"], reading["same_verdict"]) != (second["checked"], second["agreed"]):
        problems.append("the second reader's rows do not add up to its own totals")
    stated = review["crosscheck"]["observations"]["verification"]["second_reader"]
    if (stated["checked"], stated["agreed"], stated["structural_agreement"]) != (
            reading["rows"], reading["same_verdict"], reading["same_decision"]):
        problems.append("the second reading differs from Astra's cross-check of it")
    if second["seeds"] != [review["sample_1"]["seed"], review["sample_2"]["seed"]]:
        problems.append("the second reader read samples with other seeds")
    for number in (1, 2):
        first = {row["key"]: row["verdict"] for row in review[f"sample_{number}"]["rows"]}
        copied = {row["key"]: row["claude"] for row in second["rows"] if row["sample"] == number}
        if first != copied:
            problems.append(f"the first reading of sample {number} differs from the copy the second reader "
                            f"compared with ({REVIEW_FILES[f'sample_{number}']})")
    checked = crosscheck(review)
    report_commit = inputs.meta["inputs"]["report"]["commit"] or ""
    if report_commit and checked["commit"] == report_commit[:7]:
        # The run the site shows: Astra's figures must be its figures.
        if (checked["files"], checked["lean_modules"], checked["claims"]) != (
                inputs.summary["corpus"]["loaded"], inputs.lean["modules_generated"],
                inputs.lean["claims_in_fully_checked_instruments"]):
            problems.append("Astra's cross-check of this run differs from results/corpus/")
    if checked["audit_commit"] != checked["commit"]:
        problems.append("Astra's proof audit and its cross-check name different commits")
    return problems


def check_inputs(inputs: Inputs, data_dir: Path = DATA) -> list[str]:
    """Every count the site renders, against results/corpus/: the problems found."""

    problems = []
    summary, lists = inputs.summary["summary"], inputs.summary["list_lengths"]
    by_list = collections.defaultdict(list)
    for row in inputs.rows:
        by_list[row["list"]].append(row)
    for category in CATEGORIES:
        rows = by_list[category.key]
        expected = (inputs.summary["te_reo_parity"]["findings"] if category.key == "te_reo_parity"
                    else lists[category.key])
        if len(rows) != expected:
            problems.append(f"{category.key}: {len(rows)} rows, results/corpus has {expected}")
        evidence = dict(collections.Counter(row["evidence"] for row in rows))
        expected_evidence = summary["evidence"]["te_reo_parity/findings" if category.key == "te_reo_parity"
                                                else category.key]
        if evidence != expected_evidence:
            problems.append(f"{category.key}: evidence {evidence}, results/corpus has {expected_evidence}")
        if category.key in summary["live_sites"]:
            live = sum(row.get("site_status") == "live" for row in rows)
            if live != summary["live_sites"][category.key]:
                problems.append(f"{category.key}: {live} live sites, results/corpus has "
                                f"{summary['live_sites'][category.key]}")
        if [row["n"] for row in rows] != list(range(len(rows))):
            problems.append(f"{category.key}: rows out of the report's order")
    kinds = dict(collections.Counter(row["detail"]["kind"] for row in by_list["duplicate_labels"]))
    if kinds != summary["duplicate_labels_by_kind"]:
        problems.append(f"duplicate kinds {kinds} differ from results/corpus")
    checks = dict(collections.Counter(row["detail"]["check"] for row in by_list["amendment_chain_findings"]))
    if checks != summary["amendment_chain_findings_by_check"]:
        problems.append(f"chain checks {checks} differ from results/corpus")
    ours = sorted(chain_keys([{"instrument_id": row["instrument"], "check": row["detail"]["check"],
                               "holder_path": row["site"], "note_id": row.get("target"),
                               "amended_provision": row["detail"].get("amended_provision")}
                              for row in by_list["amendment_chain_findings"]]))
    if ours != sorted(row["key"] for row in inputs.chains):
        problems.append("chain rows differ from results/corpus/amendment-chain-findings.jsonl.gz")
    tereo = [(row["detail"]["work_id"], row["detail"]["pair"], row["detail"]["category"], row["detail"]["source"])
             for row in by_list["te_reo_parity"]]
    if tereo != [(row["work_id"], row["pair"], row["category"], row["source"]) for row in inputs.tereo["findings"]]:
        problems.append("te reo rows differ from results/corpus/tereo-parity.json")
    nonop = inputs.meta["non_operative"]
    refs_by_block = inputs.summary["reference_counts"]["non_operative_by_block"]
    if nonop["references_by_block"] != refs_by_block or nonop["references"] != sum(refs_by_block.values()):
        problems.append("non-operative references differ from results/corpus")
    counted = collections.Counter(row["row"] for row in inputs.nonop)
    if counted["provision"] != nonop["provisions"] or counted["reference"] != nonop["references"]:
        problems.append("non-operative rows differ from meta.json")
    if sum(nonop["provisions_by_block"].values()) != nonop["provisions"]:
        problems.append("non-operative provisions by block do not add up")
    if dict(collections.Counter(row["list"] for row in inputs.rows)) != inputs.meta["rows"]:
        problems.append("rows differ from meta.json")
    for name, digest in inputs.meta["files"].items():
        if sha256_file(data_dir / name) != digest:
            problems.append(f"{name} differs from the sha256 in meta.json")
    kinds = collections.Counter(entry["type"] for entry in inputs.instruments if entry["in_corpus"])
    if (kinds["act"], kinds["secondary_legislation"]) != (inputs.lean["instruments_by_kind"]["act"],
                                                         inputs.lean["instruments_by_kind"]["regulation"]):
        problems.append(f"instrument types {dict(kinds)} differ from results/corpus/lean-build-summary.json")
    if inputs.lean["modules_generated"] != inputs.lean["modules_recorded"] or inputs.lean["failure_count"]:
        problems.append("the Lean build summary records failures or missing modules")
    if set(BLOCK_ORDER) != set(NON_OPERATIVE_BLOCKS) or set(nonop["provisions_by_block"]) - set(BLOCK_ORDER):
        problems.append("the non-operative blocks differ from nzlaw.parse_xml.NON_OPERATIVE_BLOCKS")
    deleted = deletions_checked(inputs.summary)
    if f" {deleted} deleted host provisions" not in summary["denominators"]["amendment_chain_findings"]["of"]:
        problems.append(f"{deleted} deleted provisions checked is not the chain denominator's figure")
    in_corpus = [entry for entry in inputs.instruments if entry["in_corpus"]]
    for field in ("id", "work_id"):
        repeated = sorted(value for value, count in collections.Counter(entry[field] for entry in in_corpus).items()
                          if count > 1)
        if repeated:
            problems.append(f"corpus instruments share a {field}: {repeated[:5]}")
    if len(in_corpus) != inputs.summary["corpus"]["loaded"]:
        problems.append(f"{len(in_corpus)} corpus instruments, results/corpus has {inputs.summary['corpus']['loaded']}")
    if inputs.meta["inputs"]["pco_manifest"]["with_xml"] != len(in_corpus):
        problems.append("the manifest's works with XML are not the corpus instruments")
    return problems + verification_problems(inputs) + guide_problems(inputs)


def deletions_checked(report_summary: dict) -> int:
    """Deleted host provisions the chain check reads for a deletion note."""

    deletions = report_summary["amendment_chains"]["chain_checks"]["checks"]["deletions"]
    return deletions["deleted_provisions"] - deletions["not_checked_inside_a_deleted_part_or_schedule"]


def wilson(successes: int, total: int, z: float = 1.959964) -> tuple[float, float]:
    """The Wilson 95% interval for successes of total."""

    if total == 0:
        return 0.0, 1.0
    p = successes / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return max(0.0, centre - half), min(1.0, centre + half)


def site_summary(inputs: Inputs, commit: str) -> dict:
    """The counts the site renders, from committed files only."""

    s, lists, refs = inputs.summary["summary"], inputs.summary["list_lengths"], inputs.summary["reference_counts"]
    by_list = collections.defaultdict(list)
    for row in inputs.rows:
        by_list[row["list"]].append(row)
    categories = []
    for category in CATEGORIES:
        rows = by_list[category.key]
        denominator = s["denominators"]["te_reo_parity_findings" if category.key == "te_reo_parity"
                                        else category.key]
        categories.append({
            "key": category.key, "code": category.code, "label": category.label, "finding": category.finding,
            "rows": len(rows),
            "instruments": len({row["instrument"] for row in rows}),
            "live_sites": s["live_sites"].get(category.key),
            "evidence": dict(sorted(collections.Counter(row["evidence"] for row in rows).items())),
            "denominator": denominator,
            "facets": dict(sorted(collections.Counter(facet_of(row) for row in rows).items())),
        })
    corpus_types = collections.Counter(entry["type"] for entry in inputs.instruments if entry["in_corpus"])
    samples = [inputs.review["sample_1"]["overall"], inputs.review["sample_2"]["overall"]]
    forged = collections.Counter((case["case"][0], case["result"]) for run in inputs.review["forged"]["runs"]
                                 for case in run["cases"])
    pooled = samples[0]["true"] + samples[0]["deliberate"] + samples[1]["true"] + samples[1]["deliberate"]
    tereo = inputs.tereo["summary"]
    chain_checks = inputs.summary["amendment_chains"]["chain_checks"]
    extract_v2 = inputs.review["extract_v2"]
    recount = compare_recount(inputs.review["extract_v3"], inputs.summary)
    run = inputs.corpus_run["invocations_logged"]
    by_type = samples_by_type(inputs.review)
    return {
        "kind": "explorer-summary",
        "schema_version": SITE_SCHEMA_VERSION,
        "header": HEADER,
        "disclaimer": DISCLAIMER,
        "notice": COPYRIGHT_NOTE,
        "build": {
            "commit": commit,
            "report_sha256": inputs.meta["inputs"]["report"]["sha256"],
            "report_commit": inputs.meta["inputs"]["report"]["commit"],
        },
        "corpus": {
            "instruments": inputs.summary["corpus"]["loaded"],
            "acts": corpus_types["act"],
            "secondary_legislation": corpus_types["secondary_legislation"],
            "date": inputs.meta["inputs"]["pco_manifest"]["corpus_date"],
            "works_listed": inputs.meta["inputs"]["pco_manifest"]["works"],
            "works_with_xml": inputs.meta["inputs"]["pco_manifest"]["with_xml"],
            "refused": inputs.summary["corpus"]["index"]["refused"],
            "named_outside_the_corpus": sum(1 for entry in works(inputs.instruments).values() if not entry["in_corpus"]),
            "ids": inputs.summary["corpus"]["index"]["ids"],
            "host_cross_references": refs["host_cross_references"],
            "host_cross_references_live_site": refs["host_cross_references_live_site"],
            "history_notes_read": chain_checks["notes"],
            "deleted_provisions_checked": deletions_checked(inputs.summary),
        },
        "lean": {
            "toolchain": inputs.toolchain.rpartition(":")[-1],
            "modules": inputs.lean["modules_generated"],
            "failures": inputs.lean["failure_count"],
            "instruments_fully_checked": inputs.lean["instruments_fully_checked"],
            "claims": inputs.lean["claims_in_fully_checked_instruments"],
            "claims_total": sum(inputs.lean["claims_in_fully_checked_instruments"].values()),
            "largest_process_mb": run["C1"]["peak_rss_mb"],
            "cold_proof_seconds": run["C1"]["wall_s"],
        },
        "findings": sum(entry["rows"] for entry in categories if entry["finding"]),
        "not_findings": sum(entry["rows"] for entry in categories if not entry["finding"]),
        "categories": categories,
        "duplicate_labels_by_kind": s["duplicate_labels_by_kind"],
        "amendment_chain_findings_by_check": s["amendment_chain_findings_by_check"],
        "non_operative": {key: value for key, value in inputs.meta["non_operative"].items() if key != "note"},
        "te_reo": {
            "instruments": tereo["instruments"], "pairs": tereo["pairs"],
            "pairs_by_group": tereo["pairs_by_astra_group"], "lean_claims": tereo["lean_claims"]["total"],
            "lean_modules": tereo["lean_modules"], "findings": len(inputs.tereo["findings"]),
            "undetermined_instruments": len(tereo["undetermined_instruments"]),
        },
        "verification": {
            "samples": [{"seed": inputs.review[name]["seed"], **{key: inputs.review[name]["overall"][key]
                                                                 for key in ("true", "deliberate", "false_positive")}}
                        for name in ("sample_1", "sample_2")],
            "pooled_after_fixes": {"correct": pooled, "of": pooled,
                                   "wilson95": [round(value, 3) for value in wilson(pooled, pooled)]},
            "forged_claims": {"false_claims_rejected": forged[("F", "rejected")],
                              "controls_accepted": forged[("C", "accepted")]},
            "chain_mutations": inputs.review["chain_mutation"]["table"],
            "subdivision_mutations": inputs.review["subdiv_mutation"]["table"],
            "extract_v2": {"files": extract_v2["agreement"]["core"],
                           "rows": sum(extract_v2["both_matched_keys"].values()),
                           "differences": sum(extract_v2["counts_all"].values()),
                           "control_changes_detected": inputs.review["extract_v2_control"]["cause"]["true-disagreement"]},
            "runner_equivalence": {
                "normalized_json": inputs.review["runner_equiv"]["normalized_json"]["byte_identical"],
                "lean_modules": inputs.review["runner_equiv"]["lean_modules"]["runner"],
                "all_equal": inputs.review["runner_equiv"]["all_equal"]},
            "extract_v3": {
                "version": inputs.review["extract_v3"]["extract"]["version"],
                "files": inputs.review["extract_v3"]["extract"]["corpus_files"],
                "equal_to_the_report": recount["equal"], "bytes_compared": recount["bytes"],
                "lists": {key: inputs.review["extract_v3"]["list_lengths"][key] for key in recount_lists(inputs.review)}},
            "crosscheck": crosscheck(inputs.review),
            "second_reader": second_reading(inputs.review),
        },
        # Queue 15: the reading guide's figures.
        "samples_by_category": {key: by_type.get(kind) for key, kind in SAMPLE_TYPES.items()},
        "samples_other_types": {kind: by_type.get(kind) for kind in UNSHOWN_SAMPLE_TYPES},
        "scope": scope_figures(inputs),
        "site_url": SITE_URL,
        "repository": REPO_URL,
    }


def facet_of(row: dict) -> str:
    """The value of a row's second filter (its kind within the category)."""

    name, detail = row["list"], row["detail"]
    if name in ("dangling_refs", "repealed_provision_refs", "expired_provision_refs", "type_mismatch_refs"):
        return SCOPE_NAMES.get(row.get("scope"), row.get("scope") or "")
    if name == "duplicate_labels":
        return detail["kind"]
    if name == "amendment_chain_findings":
        return detail["check"]
    if name == "amendment_faults":
        reason = row.get("reason") or ""
        return "the note names another instrument" if reason.startswith("the note names") else reason.split(":")[0]
    if name == "te_reo_parity":
        return detail["category"]
    if name == "subdivision_refs":
        return detail["outcome"]
    return row.get("reason") or ""


# ----------------------------------------------------------------- build: rows

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")
SCHEDULE_CTX = re.compile(r"sch(\d+[A-Z]*)")
PCO_URL = re.compile(r"https://www\.legislation\.govt\.nz/(?:act|secondary-legislation)/[a-z-]+/\d{4}/"
                     r"[0-9A-Za-z]+/en/latest/")
ELEMENT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")


def pco_page(work_id: str) -> str:
    """The page legislation.govt.nz has for a work: the parts of its work id
    as the path (act_public_1991_70 is /act/public/1991/70/en/latest/). The
    PCO's metadata gives every address; the build checks each is this one,
    so a link depends on nothing but the work and the element's id."""

    return f"https://www.legislation.govt.nz/{work_id.replace('_', '/')}/en/latest/"
EVIDENCE_NAMES = {"proved": "Proved", "mechanical": "Mechanical"}
KIND_NAMES = {"prov": "provision", "explnote": "explanatory note", "long-title": "long title",
              "def-term": "defined term", "def-para": "definition paragraph", "act": "Act", "conv": "convention",
              "head1": "heading", "head2": "heading", "head3": "heading", "head5": "heading"}
LANG_NAMES = {"en-NZ": "English text", "mi-NZ": "Māori text"}
FACET_NAMES = {
    "duplicate_labels": {
        "live": "two or more live copies", "reused-after-repeal": "label reused after a repeal",
        "all-repealed": "every copy repealed", "parallel-text": "parallel Māori and English text",
        "alternatives": "alternative versions of one clause",
        "note-mark": "note marks (asterisk, dagger, bullet or dash)", "unlabelled": "unlabelled copies",
    },
    "amendment_chain_findings": {
        "after-version": "note dated after the version's as-at date",
        "assent": "note dated before the amending Act's assent",
        "commencement": "note with no commencement date",
        "deleted-unrecorded": "deleted provision no note records",
        "deletion-live": "note records a deletion; the text has the provision in force",
        "deletion-missing": "note records a deletion of a provision the text lacks",
        "identifier-mismatch": "note's identifier names another instrument",
        "not-monotone": "one provision's note dates out of order",
        "signature": "note dated before the amending instrument was signed",
    },
    "te_reo_parity": {
        "headings": "headings", "empty_elements": "empty elements", "numbered_structure": "numbered structure",
        "paragraph_breaks": "paragraph breaks", "label sequence": "label sequence",
    },
    "subdivision_refs": {
        "absent": "subdivision absent", "present": "subdivision marked repealed or expired",
        "under (N)": "found under a subsection the words leave out",
    },
    "defined_term_faults": {"absent": "no definition with the linked id"},
}
BLOCK_NAMES = {"convention-end": "End matter of a convention", "signature-block": "Signature block",
               "skeletonised": "Provision marked as a skeleton", "struck-out": "Words an amendment struck out"}
BLOCK_ORDER = tuple(BLOCK_NAMES)    # NON_OPERATIVE_BLOCKS is a set: this fixes the order
CHAIN_MUTATIONS = {
    "C0": "Control: each file parsed, written back unchanged and parsed again; both lists should be unchanged",
    "C1": "A history note's amending link set to an id no corpus file carries; one new amendment-link fault "
          "expected",
    "C2": "The note recording a provision's repeal, revocation or expiry taken out; one new deleted-unrecorded "
          "row expected",
    "C3": "A note's date set to the day before the amending instrument's assent or signature; one new assent "
          "or signature row expected",
    "C3=": "The same note's date set to the assent or signature day itself; no new row expected",
}
SUBDIV_MUTATIONS = {
    "S1": "A subdivision a reference names marked repealed; a new finding expected",
    "S2": "A subdivision a reference names relabelled; a new finding expected",
    "S3": "The designation cut from the link's words; the findings should be unchanged",
}
ROW_FIELDS = ("category", "category_label", "is_finding", "evidence", "report_row", "instrument_title",
              "citation", "instrument_type", "year", "work_id", "instrument_id", "site", "site_label",
              "site_status", "anchor", "link", "text", "target", "target_title", "target_state", "target_link",
              "reason", "facet", "detail", "guide", "checked_by")
FIELD_NOTES = {
    "category": "the category's short code, as in the explorer's address",
    "category_label": "the category's name",
    "is_finding": "no for the external references the corpus cannot check",
    "evidence": "proved (an entry of a fault list a Lean theorem states) or mechanical",
    "report_row": "the row's number in its list of the corpus report, from 0",
    "instrument_title": "the instrument the row is in",
    "citation": "its year and number: 1991 No 70 for an Act, 2000/210 for secondary legislation (the corpus "
                "data gives no series prefix such as SR or LI)",
    "instrument_type": "Act or Secondary legislation",
    "year": "the instrument's year",
    "work_id": "the PCO's work id",
    "instrument_id": "the id of the instrument's root element",
    "site": "where the row is, as the checker writes it",
    "site_label": "the same as a provision path, 89(3)(c), where its shape is plain",
    "site_status": "the status of the provision at the site",
    "anchor": "the id of the nearest element with an id at the site",
    "link": "the instrument's page on legislation.govt.nz, with the anchor as the fragment",
    "text": f"the link's words or the history note's text, cut at {TEXT_CAP} and {EXCERPT_CAP} characters",
    "target": "the id the link points at; for an amendment-chain row, the history note's id",
    "target_title": "the instrument that holds the target, if one does",
    "target_state": "the target element's kind and status",
    "target_link": ("the target's page on legislation.govt.nz, with the target as the fragment; the page alone "
                    "where the corpus holds the work but none of its elements has that id"),
    "reason": "the checker's reason, where the kind does not already say it",
    "facet": "the row's kind within its category",
    "detail": "particulars: the Lean theorem, the dates compared, the labels that differ",
    "guide": "the site's guide to the row's category: what is checked, and when a row is deliberate",
    "checked_by": ("the repository file whose code makes the row: the Lean library for a proved row, the "
                   "category's check for a mechanical one"),
}
NONOP_FIELDS = ("row", "block", "block_label", "element", "instrument_title", "citation", "instrument_type",
                "year", "work_id", "instrument_id", "site", "site_label", "label", "status", "anchor", "link",
                "text", "target")
INSTRUMENT_FIELDS = ("work_id", "id", "title", "citation", "type", "group", "classification", "year", "number",
                     "version", "url", "in_corpus", "findings", "not_findings")
NUMBER_WORDS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
                "twelve")


def date_text(value) -> str:
    """'1989-07-26' -> '26 July 1989'; anything else as it is."""

    match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", value or "")
    if not match:
        return value or ""
    return f"{int(match.group(3))} {MONTHS[int(match.group(2)) - 1]} {match.group(1)}"


def path_label(path: str) -> str:
    """'89/3/c' -> '89(3)(c)'."""

    parts = [part for part in path.split("/") if part]
    return parts[0] + "".join(f"({part})" for part in parts[1:]) if parts else ""


def site_label(site) -> str:
    """A reader's form of a site where its shape is plain ('body:89/3/c' ->
    '89(3)(c)', 'sch1:2/n' -> 'Schedule 1, 2(n)'); any other site as the
    checker writes it."""

    if not site:
        return ""
    if site.startswith("pair "):
        return "Text pair " + site[5:]
    ctx, sep, path = site.partition(":")
    if not sep or not path:
        return site
    if ctx == "body":
        return path_label(path)
    match = SCHEDULE_CTX.fullmatch(ctx)
    return f"Schedule {match.group(1)}, {path_label(path)}" if match else site


def deep_link(entry, element=None) -> str:
    """The instrument's page on legislation.govt.nz, from its PCO metadata,
    with the element's id as the fragment (none for the instrument's root)."""

    if not entry:
        return ""
    return f"{entry['url']}#{element}" if element and element != entry.get("id") else entry["url"]


def guide_anchor(code: str) -> str:
    """A category's entry in the reading guide, relative to the site."""

    return f"guide.html#guide-{code}"


def repo_url(path: str) -> str:
    """A file of the repository on GitHub, on the branch the site is published from."""

    return f"{REPO_URL}/blob/{REPO_BRANCH}/{path}"


def checked_by(key: str, evidence: str) -> str:
    """The repository file whose code makes a row: the Lean library the kernel
    runs for a proved row, the category's own check for a mechanical one."""

    return repo_url(LEAN_CODE[0][0] if evidence == "proved" else GUIDE[key].code[0][0])


def capitalised(text: str) -> str:
    return text[:1].upper() + text[1:]


def facet_name(key: str, value: str) -> str:
    return capitalised(FACET_NAMES.get(key, {}).get(value, value or ""))


def work_name(work_id, by_work: dict) -> str:
    entry = by_work.get(work_id)
    return f"{entry['title']} ({entry['citation']})" if entry else (work_id or "")


def shown(value) -> str:
    """A te reo run record as plain text. Astra's records (tools/verify/
    parallels.py) are [position, tag] for a heading or an empty element and
    a bare position for a paragraph, where the position is the number of
    numbered elements before it in the run; the label check's are [depth,
    tag, label, written, number]."""

    if value is None:
        return "none"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return f"paragraph at position {value}"
    if isinstance(value, list):
        if len(value) == 2 and isinstance(value[0], int) and isinstance(value[1], str):
            return f"{value[1]} at position {value[0]}"
        if len(value) == 5 and isinstance(value[1], str):
            return f"{value[1]} {value[2]}"
        return " ".join(str(item) for item in value)
    return str(value)


def plural(count: int, word: str, words: str = "") -> str:
    return f"{num(count)} {word if count == 1 else (words or word + 's')}"


def chain_detail(d: dict) -> str:
    check, note = d.get("check"), date_text(d.get("note_date"))
    if check == "assent":
        return (f"The note dates a change by the {d.get('amending_title')} on {date_text(d.get('compared_date'))}; "
                f"its assent was on {date_text(d.get('amending_assent_date'))}")
    if check == "signature":
        return (f"The note dates a change by the {d.get('amending_title')} on {date_text(d.get('compared_date'))}; "
                f"it was signed on {date_text(d.get('amending_signature_date'))}")
    if check == "after-version":
        return (f"The note dates a change ({d.get('operation')}) on {note}; this version is as at "
                f"{date_text(d.get('version_as_at'))}")
    if check == "deleted-unrecorded":
        return f"The provision is marked {d.get('deletion_status')}"
    if check in ("deletion-live", "deletion-missing"):
        named = site_label(d.get("named_path"))
        text = (f"The note records the deletion of {named}, which the text has as {d.get('named_status')}"
                if check == "deletion-live" else
                f"The note records the deletion of {named}, which the text does not have")
        return text + (f"; the note is dated {note}" if note else "")
    if check == "identifier-mismatch":
        text = f"The note's identifier “{d.get('note_identifier')}” names the {d.get('identifier_title')}"
        return text + (f"; its words name the {d['amending_leg']}" if d.get("amending_leg") else "")
    if check == "not-monotone":
        dates = ", ".join(date_text(note.get("note_date")) for note in d.get("notes") or [])
        return f"{d.get('amended_provision')}: notes dated {dates}"
    return ""


def target_absent(row: dict, by_work: dict) -> bool:
    """Whether a row's target is known to be missing from the work its target
    link goes to: an unverified reference whose history note names a work the
    corpus holds, while no corpus file has the target id, so that work has no
    element with it. The link is then the work's page with no fragment, as a
    fragment would say the element is there (queue 14, after Astra 13: report
    rows 7343 and 7344 name the Māori Purposes (Wi Pere Trust) Act 1991, which
    has no DLM229808). Works outside the corpus keep the fragment their
    history link gives: the corpus cannot check them either way."""

    if row["list"] != "external_unverified_refs" or not row.get("target") or row.get("target_instrument"):
        return False
    entry = by_work.get((row["detail"].get("named_instrument") or {}).get("work_id"))
    return bool(entry and entry["in_corpus"])


def describe(row: dict, by_work: dict) -> str:
    """One plain line of a row's particulars beyond its reason."""

    name, d = row["list"], row["detail"]
    if name in ("dangling_refs", "repealed_provision_refs", "expired_provision_refs"):
        return f"Lean theorem {d['lean_theorem']}" if d.get("lean_theorem") else ""
    if name == "subdivision_refs":
        text = f"Looked up {d.get('designation', '')}"
        if d.get("under"):
            text += f" under ({d['under']})"
        if d.get("subdivision_status"):
            return text + f": marked {d['subdivision_status']}"
        return text + (": absent" if d.get("outcome") == "absent" else "")
    if name == "amendment_faults":
        parts = []
        if d.get("named_work_id"):
            parts.append(f"The note names {work_name(d['named_work_id'], by_work)}"
                         + (f" as “{d['note_identifier']}”" if d.get("note_identifier") else ""))
        if d.get("holder_work_id"):
            parts.append(f"its link lands in {work_name(d['holder_work_id'], by_work)}")
        return "; ".join(parts)
    if name == "external_unverified_refs":
        work_id = (d.get("named_instrument") or {}).get("work_id")
        if not work_id:
            return ""
        entry = by_work.get(work_id)
        text = f"A history note's structure names {work_name(work_id, by_work)}"
        if entry is not None and not entry["in_corpus"]:
            return text + "; that work is not in the corpus"
        if target_absent(row, by_work):
            return text + "; that work is in the corpus but has no element with this id"
        return text
    if name == "duplicate_labels":
        statuses = d.get("statuses") or []
        text = f"{len(statuses)} copies of {d.get('path')}: {', '.join(status or 'no status' for status in statuses)}"
        if d.get("lang") in LANG_NAMES and d["lang"] != "en-NZ":
            text += f"; {LANG_NAMES[d['lang']]}"
        return text + (f"; {d['cascade']} colliding subdivisions listed under it" if d.get("cascade") else "")
    if name == "amendment_chain_findings":
        return chain_detail(d)
    if name == "te_reo_parity":
        first = d.get("first_difference") or {}
        text = f"Paired by {d.get('basis')}" + (f"; {d['reason']}" if d.get("reason") else "")
        if first:
            item = first.get("item", first.get("position"))
            text += (f". First difference at item {item + 1}" if isinstance(item, int) else ". First difference")
            text += f" ({first['where']})" if first.get("where") else ""
            text += f": Māori {shown(first.get('mi'))}, English {shown(first.get('en'))}"
            if "mi_items" in first:
                text += f" (runs of {first['mi_items']} and {first['en_items']} items)"
        return text
    return ""


def target_state(row: dict) -> str:
    name = row["list"]
    if name == "amendment_chain_findings":
        return "history note" if row.get("target") else ""
    if name in ("duplicate_labels", "te_reo_parity") or not row.get("target"):
        return ""
    if row.get("target_instrument"):
        kind = KIND_NAMES.get(row.get("target_kind"), row.get("target_kind") or "element")
        return f"{kind}, {row['target_status']}" if row.get("target_status") else kind
    return "in no corpus file"


def record(row: dict, by_root: dict, by_work: dict) -> dict:
    """A row as the site shows it and the downloads hold it."""

    category = BY_KEY[row["list"]]
    inst = by_root[row["instrument"]]
    tinst = by_root.get(row["target_instrument"]) if row.get("target_instrument") else None
    if tinst is None and row["list"] == "external_unverified_refs":
        tinst = by_work.get((row["detail"].get("named_instrument") or {}).get("work_id"))
    target, anchor, facet = row.get("target") or "", row.get("anchor") or "", facet_of(row)
    absent = target_absent(row, by_work)
    return {
        "category": category.code, "category_label": category.label, "is_finding": category.finding,
        "evidence": row["evidence"], "report_row": row["n"],
        "instrument_title": inst["title"], "citation": inst["citation"],
        "instrument_type": TYPE_NAMES[inst["type"]], "year": inst["year"], "work_id": inst["work_id"],
        "instrument_id": inst["id"], "site": row.get("site") or "", "site_label": site_label(row.get("site")),
        "site_status": row.get("site_status") or "", "anchor": anchor, "link": deep_link(inst, anchor),
        "text": "" if row["list"] == "duplicate_labels" else (row.get("text") or ""), "target": target,
        "target_title": f"{tinst['title']} ({tinst['citation']})" if tinst else "",
        "target_state": target_state(row),
        "target_link": deep_link(tinst, "" if absent else target) if tinst and target else "",
        "reason": "" if row.get("reason") == facet else (row.get("reason") or ""),
        "facet": facet_name(row["list"], facet),
        "detail": describe(row, by_work),
        "guide": SITE_URL + guide_anchor(category.code),
        "checked_by": checked_by(row["list"], row["evidence"]),
        "_list": row["list"], "_reason": row.get("reason"), "_inst": inst["work_id"],
        "_tinst": tinst["work_id"] if tinst else None, "_absent": absent,
    }


def nonop_record(row: dict, by_root: dict) -> dict:
    inst = by_root[row["instrument"]]
    if row["row"] == "provision":
        site = f"{row['ctx']}:{row['path']}" if row.get("path") else (row.get("ctx") or "")
        anchor, text, target = row.get("id") or "", row.get("heading") or "", ""
    else:
        site, anchor, text, target = (row.get("site") or "", row.get("anchor") or "", row.get("text") or "",
                                      row.get("href") or "")
    return {
        "row": row["row"], "block": row["block"], "block_label": BLOCK_NAMES.get(row["block"], row["block"]),
        "element": row["element"], "instrument_title": inst["title"], "citation": inst["citation"],
        "instrument_type": TYPE_NAMES[inst["type"]], "year": inst["year"], "work_id": inst["work_id"],
        "instrument_id": inst["id"], "site": site, "site_label": site_label(site), "label": row.get("label") or "",
        "status": row.get("status") or "", "anchor": anchor, "link": deep_link(inst, anchor), "text": text,
        "target": target,
    }


def link_problems(records: list[dict], nonop: list[dict], instruments: list[dict]) -> list[str]:
    """Every address the site writes: a PCO page from the manifest, with an
    element id as its fragment."""

    problems = []
    for entry in instruments:
        if not PCO_URL.fullmatch(entry["url"] or ""):
            problems.append(f"{entry['work_id']}: address {entry['url']!r} is not a PCO page")
        elif entry["url"] != pco_page(entry["work_id"]):
            problems.append(f"{entry['work_id']}: address {entry['url']!r} is not the page of its work id")
    for rec in records + nonop:
        for key in ("link", "target_link"):
            url = rec.get(key)
            if not url:
                continue
            page, _, fragment = url.partition("#")
            if not PCO_URL.fullmatch(page) or (fragment and not ELEMENT_ID.fullmatch(fragment)):
                problems.append(f"{rec.get('category', 'non-operative')}: {key} {url!r} is not a PCO page and id")
    return problems


def resolve_examples(examples: list[dict], records: list[dict], by_work: dict) -> tuple[list, list]:
    """Each curated example with its one report row; problems if a row is
    missing or found twice, or a count the example states differs."""

    problems, resolved = [], []
    for example in examples:
        match = example["match"]
        found = [rec for rec in records
                 if rec["_list"] == match["list"] and rec["work_id"] == match["work_id"] and rec["site"] == match["site"]
                 and ("target" not in match or rec["target"] == match["target"])
                 and ("reason" not in match or rec["_reason"] == match["reason"])]
        if len(found) != 1:
            problems.append(f"example {example['id']}: {len(found)} matching rows, not 1")
            continue
        entry = by_work[match["work_id"]]
        if not example["title"].startswith(entry["title"]):
            problems.append(f"example {example['id']}: title does not start with {entry['title']!r}")
        for count in example.get("counts", []):
            rows = sum(1 for rec in records if rec["_list"] == count["list"]
                       and all(rec.get(key) == value for key, value in count["where"].items()))
            if rows != count["rows"]:
                problems.append(f"example {example['id']}: {rows} rows where {count['where']}, it says {count['rows']}")
        if example.get("target_label") and not found[0]["target_link"]:
            problems.append(f"example {example['id']}: names a target the site cannot link")
        resolved.append({**example, "record": found[0]})
    return resolved, problems


def example_sample_problems(examples: list[dict], review: dict, by_work: dict) -> list[str]:
    """Each example's sample row, as its "checked" names it: a row of the same
    instrument that the first reader and the second both judged a true
    structural finding (queue 13)."""

    problems = []
    second = {(row["sample"], row["number"]): row for row in review["second_reader"]["rows"]}
    for example in examples:
        match = SAMPLE_ROW.fullmatch(example.get("checked") or "")
        if not match:
            problems.append(f"example {example['id']}: names no sample row ({example.get('checked')!r})")
            continue
        sample, number = int(match.group(1)), int(match.group(2))
        rows = review[f"sample_{sample}"]["rows"]
        if not 1 <= number <= len(rows):
            problems.append(f"example {example['id']}: sample {sample} has no row {number}")
            continue
        row, entry = rows[number - 1], by_work.get(example["match"]["work_id"])
        if entry is None or row["key"].split("#")[1] != entry["id"]:
            problems.append(f"example {example['id']}: sample {sample}, row {number} is in another instrument")
        if row["verdict"] != "true":
            problems.append(f"example {example['id']}: the first reader judged sample {sample}, row {number} "
                            f"{row['verdict']}")
        other = second.get((sample, number))
        if other is None or other["key"] != row["key"] or other["astra"] != "true":
            problems.append(f"example {example['id']}: the second reader did not judge sample {sample}, "
                            f"row {number} true")
    return problems


# ----------------------------------------------------------------- build: data files

def public(rec: dict, fields) -> dict:
    return {field: rec.get(field) for field in fields}


def csv_bytes(fields, records) -> bytes:
    """CSV with a byte-order mark (so spreadsheet programs read UTF-8)."""

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(fields)
    for rec in records:
        writer.writerow(["" if rec.get(field) is None else
                         ("yes" if rec.get(field) is True else "no" if rec.get(field) is False else rec.get(field))
                         for field in fields])
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def jsonl_bytes(fields, records) -> bytes:
    return "".join(json.dumps(public(rec, fields), ensure_ascii=False, separators=(",", ":")) + "\n"
                   for rec in records).encode("utf-8")


def explorer_payload(records: list[dict], by_work: dict, summary: dict) -> dict:
    """The explorer's rows as arrays, repeated strings and instruments by index.
    A row's last value is 1 where its target link is the target work's page
    alone (target_absent), else 0."""

    strings: dict = {}

    def string(value) -> int:
        return strings.setdefault(value or "", len(strings))

    used = sorted({rec["_inst"] for rec in records} | {rec["_tinst"] for rec in records if rec["_tinst"]})
    position = {work_id: number for number, work_id in enumerate(used)}
    order = {category.code: number for number, category in enumerate(CATEGORIES)}
    rows = [[order[rec["category"]], 0 if rec["evidence"] == "proved" else 1, position[rec["_inst"]],
             rec["site_label"], rec["anchor"], string(rec["site_status"]), rec["text"], rec["target"],
             position[rec["_tinst"]] if rec["_tinst"] else -1, string(rec["reason"]), rec["detail"],
             string(rec["facet"]), rec["report_row"], string(rec["target_state"]), 1 if rec["_absent"] else 0]
            for rec in records]
    instruments = [[by_work[work_id]["id"] or "", work_id, by_work[work_id]["title"], by_work[work_id]["citation"],
                    0 if by_work[work_id]["type"] == "act" else 1, by_work[work_id]["year"], by_work[work_id]["url"]]
                   for work_id in used]
    categories = []
    for category, counts in zip(CATEGORIES, summary["categories"]):
        facets = collections.Counter(rec["facet"] for rec in records if rec["category"] == category.code)
        categories.append({
            "code": category.code, "label": category.label, "short": category.short, "finding": category.finding,
            "facet": category.facet, "summary": category.summary, "rows": counts["rows"],
            "facets": [[name, count] for name, count in sorted(facets.items(), key=lambda item: (-item[1], item[0]))],
            "guide": guide_anchor(category.code), "source": checked_by(category.key, "mechanical"),
        })
    return {"schema_version": SITE_SCHEMA_VERSION, "header": HEADER, "categories": categories,
            "types": [TYPE_NAMES["act"], TYPE_NAMES["secondary_legislation"]], "strings": list(strings),
            "instruments": instruments, "rows": rows, "lean_source": repo_url(LEAN_CODE[0][0])}


def instrument_rows(records: list[dict], by_work: dict) -> list[dict]:
    """instruments.csv: each work once (by_work), in work id order, with its
    rows counted as findings or not."""

    counts = collections.defaultdict(collections.Counter)
    for rec in records:
        counts[rec["work_id"]]["findings" if rec["is_finding"] else "not_findings"] += 1
    return [{**entry, "findings": counts[entry["work_id"]]["findings"],
             "not_findings": counts[entry["work_id"]]["not_findings"]}
            for entry in sorted(by_work.values(), key=lambda entry: entry["work_id"])]


def output_problems(summary: dict, works_rows: list[dict], payload: dict) -> list[str]:
    """What the build would write, against the counts the site shows:
    instruments.csv lists each work once, and its findings and not_findings
    columns sum to the findings and to the references that are not findings;
    every row's instrument in the explorer data has the root id the script's
    search reads. At 1cdeb57 the data listed a corpus work twice and the build
    let the second entry win: Astra 13 found the CSV summing to 2 findings more
    than the site's 16,690 and a search for DLM229597 finding one of its two
    rows (queue 14)."""

    problems = []
    repeated = sorted(work for work, count in collections.Counter(entry["work_id"] for entry in works_rows).items()
                      if count > 1)
    if repeated:
        problems.append(f"instruments.csv lists a work more than once: {repeated[:5]}")
    for column in ("findings", "not_findings"):
        total = sum(entry[column] for entry in works_rows)
        if total != summary[column]:
            problems.append(f"instruments.csv: its {column} column sums to {total:,}; the site shows "
                            f"{summary[column]:,}")
    instruments = payload["instruments"]
    nameless = sorted({instruments[row[2]][1] for row in payload["rows"] if not instruments[row[2]][0]})
    if nameless:
        problems.append(f"explorer rows whose instrument has no root id to search by: {nameless[:5]}")
    return problems


def summary_csv(summary: dict) -> bytes:
    fields = ("category", "label", "is_finding", "rows", "proved", "mechanical", "live_sites", "instruments",
              "out_of", "out_of_live_sites", "out_of_what")
    rows = [{"category": entry["code"], "label": entry["label"], "is_finding": entry["finding"],
             "rows": entry["rows"], "proved": entry["evidence"].get("proved", 0),
             "mechanical": entry["evidence"].get("mechanical", 0), "live_sites": entry["live_sites"],
             "instruments": entry["instruments"], "out_of": entry["denominator"]["all"],
             "out_of_live_sites": entry["denominator"]["live_sites"], "out_of_what": entry["denominator"]["of"]}
            for entry in summary["categories"]]
    return csv_bytes(fields, rows)


# ----------------------------------------------------------------- build: pages

NAV = (
    ("index.html", "Overview"),
    ("guide.html", "How to read"),
    ("explorer.html", "Explorer"),
    ("te-reo.html", '<span lang="mi">Te reo Māori</span> parity'),
    ("amendment-chains.html", "Amendment chains"),
    ("non-operative.html", "Non-operative text"),
    ("methodology.html", "Methodology"),
    ("data.html", "Data"),
)


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def num(value) -> str:
    return f"{value:,}"


def ext_link(url: str, text_html: str) -> str:
    """A link to legislation.govt.nz, opened in a new tab."""

    return (f'<a class="ext" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{text_html}'
            '<span class="visually-hidden"> (legislation.govt.nz, opens in a new tab)</span></a>')


def gh_link(url: str, text_html: str) -> str:
    """A link to the repository on GitHub, opened in a new tab."""

    return (f'<a class="ext" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{text_html}'
            '<span class="visually-hidden"> (GitHub, opens in a new tab)</span></a>')


def repo_link(path: str, text_html: str = "") -> str:
    """A link to a file of the repository, named by its path unless told otherwise."""

    return gh_link(repo_url(path), text_html or f"<code>{esc(path)}</code>")


def canonical(page: str) -> str:
    """A page's address once published: the site's own address for the overview."""

    return SITE_URL if page == "index.html" else SITE_URL + page


def scope_sentence(summary: dict) -> str:
    """What the site covers and when, in one plain sentence, for the banner."""

    corpus = summary["corpus"]
    return (f"The checks read the Parliamentary Counsel Office's published XML of {num(corpus['instruments'])} "
            f"in-force New Zealand instruments ({num(corpus['acts'])} public Acts and "
            f"{num(corpus['secondary_legislation'])} pieces of PCO-drafted secondary legislation), as downloaded "
            f"from legislation.govt.nz on {date_text(corpus['date'])}. A finding is a fact about that text and its "
            "markup, often deliberate drafting, and never a statement of what the law means.")


def badge(evidence: str, count=None) -> str:
    text = EVIDENCE_NAMES[evidence] + ("" if count is None else " " + num(count))
    return f'<span class="badge badge-{evidence}">{text}</span>'


def hash_link(page: str = "", **params) -> str:
    """A link to the explorer with its filters in the address's fragment."""

    return page + "#" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)


def shell(page: str, title: str, main: str, info: dict, scripts=(), description: str = "") -> str:
    """A page: its metadata (description, canonical address, Open Graph and
    Twitter Card tags, for a link's preview), the banner, the sections, the
    page itself and the footer. Every link within the site is relative."""

    items = []
    for href, label in NAV:
        current = ' aria-current="page"' if href == page else ""
        items.append(f'<li><a href="{href}"{current}>{label}</a></li>')
    nav = "".join(items)
    script_tags = "".join(f'<script src="{esc(src)}"></script>\n' for src in scripts)
    full_title = SITE_NAME if page == "index.html" else f"{title} · {SITE_NAME}"
    description = description or HEADER
    url = canonical(page)
    scope = (f'<p class="banner-scope">{esc(info["scope"])}</p>\n'
             f'<p class="banner-notice">{esc(COPYRIGHT_NOTE)}</p>')
    body_class = ""
    if page == "index.html":
        # The landing page keeps the whole banner, with all but its first line folded.
        scope = f'<details class="banner-more">\n<summary>Scope and copyright</summary>\n{scope}\n</details>'
        body_class = ' class="home"'
    return f"""<!DOCTYPE html>
<html lang="en-NZ">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(SITE_NAME)}">
<meta property="og:locale" content="en_NZ">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(url)}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{esc(full_title)}">
<meta name="twitter:description" content="{esc(description)}">
<link rel="stylesheet" href="assets/site.css">
</head>
<body{body_class}>
<a class="skip-link" href="#main">Skip to content</a>
<div class="banner" role="note" aria-label="About these findings">
<div class="wrap">
<p class="banner-lead">{esc(HEADER)}</p>
{scope}
</div>
</div>
<header class="masthead">
<div class="wrap masthead-inner">
<a class="site-name" href="index.html">{esc(SITE_NAME)}</a>
<nav class="site-nav" aria-label="Sections"><ul>{nav}</ul></nav>
</div>
</header>
<main id="main" class="wrap">
{main}
</main>
<footer class="site-footer">
<div class="wrap">
<p>{esc(DISCLAIMER)}</p>
<p>{esc(COPYRIGHT_NOTE)}</p>
<p>The findings are structural checks, made from the published XML by deterministic code and the Lean kernel. Read each instrument itself on legislation.govt.nz, where the Parliamentary Counsel Office publishes it; every row here links to its provision there.</p>
<p>Code, data and documentation: {gh_link(REPO_URL, "the lean-nz-law repository on GitHub")}. Built by <code>tools/build_site.py</code> at commit <code>{esc(info['commit'])}</code> from the corpus report of commit <code>{esc(info['report_commit'])}</code> (report sha256 <code>{esc(info['report_sha256'][:16])}</code>). <a href="methodology.html#reproduce">How to reproduce it</a>.</p>
</div>
</footer>
{script_tags}</body>
</html>
"""


def category_card(entry: dict, category: Category, extra: str = "") -> str:
    badges = " ".join(badge(key, entry["evidence"][key]) for key in ("proved", "mechanical")
                      if entry["evidence"].get(key))
    meta = []
    if entry["live_sites"] is not None:
        meta.append(f"{num(entry['live_sites'])} at live sites")
    meta.append(f"in {plural(entry['instruments'], 'instrument')}")
    denominator = entry["denominator"]
    meta.append(f"out of {num(denominator['all'])} {esc(denominator['of'])}")
    kind = "card" if category.finding else "card card-muted"
    flag = "" if category.finding else '<p class="not-finding">Not findings</p>'
    return f"""<article class="{kind}" id="category-{category.code}">
<h3><a href="explorer.html#cat={category.code}">{esc(category.label)}</a></h3>
{flag}<p class="count">{num(entry['rows'])}</p>
<p class="badges">{badges}</p>
<p class="card-text">{esc(category.summary)}</p>
{extra}<p class="card-links"><a href="{guide_anchor(category.code)}">How to read this category</a> · <a href="explorer.html#cat={category.code}">The rows</a></p>
<p class="card-meta">{' · '.join(meta)}</p>
</article>"""


def example_html(example: dict) -> str:
    rec = example["record"]
    links = [f"<li>{ext_link(rec['link'], esc(example['site_label']) + ' on legislation.govt.nz')}</li>"]
    if example.get("target_label"):
        links.append(f"<li>{ext_link(rec['target_link'], esc(capitalised(example['target_label'])))}</li>")
    explorer = hash_link("explorer.html", cat=rec["category"], n=rec["report_row"])
    links.append(f'<li><a href="{esc(explorer)}">The row in the explorer</a></li>')
    return f"""<article class="example" id="example-{esc(example['id'])}">
<p class="example-kicker"><span>{esc(rec['category_label'])}</span> {badge(rec['evidence'])}</p>
<h3>{esc(example['headline'])}</h3>
<p class="example-where">{esc(example['title'])}</p>
<p>{esc(example['explanation'])}</p>
<ul class="example-links">{''.join(links)}</ul>
<p class="example-check">Checked by hand by two readers in the findings samples ({esc(example['checked'])}).</p>
</article>"""


def tactics_text(checked: dict) -> str:
    """Whether any forbidden tactic is used, in a phrase."""

    uses = checked["forbidden_tactic_uses"] + checked["repository_hits"]
    names = "<code>sorry</code>, <code>admit</code> or <code>native_decide</code>"
    return f"no use of {names} as a tactic" if uses == 0 else f"{num(uses)} uses of {names} as a tactic"


BRIEF_TEAWA = 'https://www.legislation.govt.nz/secondary-legislation/pco-drafted/2026/52/en/latest/#LMS1572989'
BRIEF_NGATITOA = 'https://www.legislation.govt.nz/act/public/2014/17/en/latest/#DLM5954058'
BRIEF_CROWN = 'https://www.legislation.govt.nz/act/public/1991/70/en/latest/#DLM246770'
BRIEF_LTA = 'https://www.legislation.govt.nz/act/public/1998/110/en/latest/#LMS649421'
BRIEF_WAKA = 'https://www.legislation.govt.nz/secondary-legislation/pco-drafted/2023/279/en/latest/#LMS896238'
BRIEF_SCHOOL = 'https://www.legislation.govt.nz/secondary-legislation/pco-drafted/2025/303/en/latest/#LMS1554099'
BRIEF_ITA = 'https://www.legislation.govt.nz/act/public/2007/97/en/latest/#DLM2582849'
BRIEF_CHILD = 'https://www.legislation.govt.nz/act/public/1991/142/en/latest/#DLM256577'
BRIEF_TRA = 'https://www.legislation.govt.nz/act/public/1994/165/en/latest/#DLM347477'
BRIEF_AUPOURI = 'https://www.legislation.govt.nz/act/public/2015/77/en/latest/#DLM6576313'


BRIEF_REPO = 'https://github.com/dj-booth/lean-nz-law/blob/main/'


# The rest of the plain-English brief (David, 20 December 2026), below the
# landing page's cards: what the project is, and the examples the cards leave out.
BRIEF = f"""<section class="brief" aria-labelledby="brief-title">
<h2 id="brief-title">About this project</h2>
<p>This project treats New Zealand's whole in-force statute book, 8,890 public Acts and PCO-drafted secondary legislation instruments from legislation.govt.nz, like a software codebase. It compiles 400,586 cross-references into Lean 4, so that a formal proof checker, together with deterministic XML checks and te reo Māori parity checks, can find broken links, citations of repealed or expired provisions, copy-paste slips in the markup, wrong Act numbers in history notes, and structural mismatches between the Māori and English texts of bilingual legislation. These are structural checks of published text, not legal advice, and not an official version.</p>
<h3>More of what the checks found</h3>
<p class="section-lede">Each is a row that two readers read by hand in the published XML and judged a true structural finding ({gh_link(BRIEF_REPO + 'docs/FINDINGS-SAMPLE.md', 'the hand-checked samples')}). Each link opens the provision on legislation.govt.nz.</p>
<ul>
<li><strong>A live definition citing a repealed section.</strong> The {ext_link(BRIEF_WAKA, '<cite>Severe Weather Emergency Recovery (Waka Kotahi New Zealand Transport Agency) Order 2023</cite>, clause 4(1)')} defines "culturally significant land" by reference to section 331B(7) of the Resource Management Act 1991, which was repealed on 1 April 2024.</li>
<li><strong>Self-linking amendment instructions.</strong> In the {ext_link(BRIEF_SCHOOL, '<cite>Education (School Attendance) Amendment Regulations 2025</cite>, regulation 6')}, the instruction "After regulation 5, insert:" links to regulation 5 of the amending regulations themselves, not to the principal regulations.</li>
<li><strong>Wrong Act numbers in history notes.</strong> A history note on the {ext_link(BRIEF_CHILD, '<cite>Child Support Act 1991</cite>, section 165')} cites the <cite>Income Tax Act 2007</cite> as "(2007 No 35)" instead of "(2007 No 97)". A note on the {ext_link(BRIEF_TRA, '<cite>Taxation Review Authorities Act 1994</cite>, section 13')} cites the <cite>Charities Amendment Act 2023</cite> as "(2024 No 34)"; it is 2023 No 34.</li>
<li><strong>Te reo Māori structural parity: 58 findings in 24 instruments.</strong> For example, the English text of {ext_link(BRIEF_AUPOURI, '<cite>Te Aupouri Claims Settlement Act 2015</cite>, section 7')} opens with an unlabelled sentence that has no counterpart in the Māori text.</li>
</ul>
<p>To build on the data, start with the structured extract ({gh_link(BRIEF_REPO + 'docs/EXTRACT-FORMAT.md', 'docs/EXTRACT-FORMAT.md')}) or the <a href="data.html">CSV and JSON Lines exports</a>.</p>
</section>"""


# ---- the landing page (David, 22 December 2026): what this is and what to do with it, in 30 seconds

HEADLINE = "New Zealand's entire statute book, checked like software."
PILL_ACTS = ("Income Tax Act 2007", "Land Transport Act 1998", "Crown Minerals Act 1991")


class Bug(NamedTuple):
    """A card of the landing page: one report row, in plain words."""

    match: tuple    # the row's list, work id, site and target
    url: str        # its provision on legislation.govt.nz
    label: str      # the category, for the badge
    title: str
    text: str       # HTML; {repealed} and {absent} are counts of defined-term rows


BUGS = (
    Bug(("dangling_refs", "secondary-legislation_pco-drafted_2026_52", "body:4", "LMS842384"), BRIEF_TEAWA,
        "Dangling", "2026 Order links to Wellington Sludge",
        "In the <cite>Infrastructure Funding and Financing (Te Awa Lakes Project Levy) Order 2026</cite> cl 4, "
        "“Schedule 1” links to Schedule 1 of the <cite>Wellington Sludge Minimisation Facility Levy Order 2023</cite>."),
    Bug(("repealed_provision_refs", "act_public_1991_70", "body:89/3/c", "DLM246768"), BRIEF_CROWN,
        "Repealed", "2025 amendment links to a section repealed in 2018",
        "<cite>Crown Minerals Act 1991</cite> s 89(3)(c) links to the old s 88 (<cite>Recorded documents</cite>), not "
        "the live s 88 (<cite>Notification of expiry of permit</cite>)."),
    # The second reader judged this row deliberate (docs/FINDINGS-SAMPLE.md, sample 1 row 9), so the card says so.
    Bug(("repealed_provision_refs", "act_public_1998_110", "body:175A/1", "LMS649420"), BRIEF_LTA,
        "Repealed", "Live law still cites a section repealed in January 2026",
        "<cite>Land Transport Act 1998</cite> s 175A(1) requires a review of the targets in s 175, repealed on "
        "1 January 2026. The review was due by 30 June 2024, so one of our two readers calls this link deliberate."),
    Bug(("dangling_refs", "act_public_2014_17", "body:152/5", "DLM444971"), BRIEF_NGATITOA,
        "Dangling", "Treaty settlement Act links to Reserves Act offences",
        "In <cite>Ngati Toa Rangatira Claims Settlement Act 2014</cite> s 152(5), “section 94” links to s 94 of the "
        "<cite>Reserves Act 1977</cite> (<cite>Offences on reserves</cite>), not its own s 94."),
    Bug(("defined_term_faults", "act_public_2007_97", "body:MZ 3", "DLM1520630"), BRIEF_ITA,
        "Defined term", "All {rows} broken defined-term links are in one Act",
        "In the <cite>Income Tax Act 2007</cite>, {repealed} links go to definitions marked repealed (as in s MZ 3’s "
        "“Defined in this Act” list) and {absent} to an id in no file."),
)


def resolve_bugs(records: list[dict]) -> tuple[list, list]:
    """Each card's one report row and its text with the counts filled in;
    problems if a row is missing, found twice or linked elsewhere, or if the
    defined-term rows are no longer all in one Act."""

    problems, resolved = [], []
    terms = [rec for rec in records if rec["_list"] == "defined_term_faults"]
    counts = {"rows": num(len(terms)),
              "repealed": num(sum(rec["_reason"] == "repealed definition" for rec in terms)),
              "absent": num(sum(rec["_reason"] == "absent" for rec in terms))}
    if {rec["work_id"] for rec in terms} != {"act_public_2007_97"}:
        problems.append("landing page: the defined-term rows are not all in the Income Tax Act 2007")
    for bug in BUGS:
        found = [rec for rec in records
                 if (rec["_list"], rec["work_id"], rec["site"], rec["target"]) == bug.match]
        if len(found) != 1:
            problems.append(f"landing page: {len(found)} rows match {bug.match}, not 1")
        elif found[0]["link"] != bug.url:
            problems.append(f"landing page: {bug.match} links to {found[0]['link']}, not {bug.url}")
        else:
            resolved.append({"record": found[0], "label": bug.label, "title": bug.title.format(**counts),
                             # A section number stays on the line of its "s".
                             "text": re.sub(r"\b(s|cl) (?=[A-Z0-9])", "\\1&nbsp;", bug.text.format(**counts))})
    return resolved, problems


def bug_card(bug: dict) -> str:
    rec = bug["record"]
    evidence = "Lean-proved" if rec["evidence"] == "proved" else EVIDENCE_NAMES[rec["evidence"]]
    row = hash_link("explorer.html", cat=rec["category"], n=rec["report_row"])
    return f"""<li class="bug">
<p class="bug-badge"><span class="badge badge-{rec['evidence']}">{evidence} · {esc(bug['label'])}</span></p>
<h3>{esc(bug['title'])}</h3>
<p>{bug['text']}</p>
<p class="bug-links">{ext_link(rec['link'], 'Verify on legislation.govt.nz')} <a href="{esc(row)}">See the row<span class="visually-hidden"> in the explorer: {esc(bug['title'])}</span></a></p>
</li>"""


def landing_html(summary: dict, bugs: list[dict]) -> str:
    """The hero, what each reader can do, and five findings, for the top of the overview."""

    rows = {entry["code"]: num(entry["rows"]) for entry in summary["categories"]}
    instruments = num(summary["corpus"]["instruments"])
    pills = [(hash_link("explorer.html", cat="dangling"), f"Dangling links ({rows['dangling']})")]
    pills += [(hash_link("explorer.html", q=title), title) for title in PILL_ACTS]
    pills.append((hash_link("explorer.html", cat="te-reo"),
                  f'<span lang="mi">Te reo Māori</span> parity ({rows["te-reo"]})'))
    pill_items = "".join(f'<li><a class="pill" href="{esc(href)}">{label}</a></li>' for href, label in pills)
    trust = ("Structural checks of published PCO XML (legislation.govt.nz)", "Not legal advice",
             "Not an official version", f"{instruments} instruments",
             f"{num(summary['lean']['claims_total'])} Lean-checked references")
    return f"""<section class="landing" aria-labelledby="page-title">
<h1 id="page-title">{esc(HEADLINE)}</h1>
<p class="landing-sub">All {instruments} in-force NZ Acts and regulations compiled into Lean 4—so anyone can search broken cross-references, repealed citations, copy-paste errors, and <span lang="mi">te reo Māori</span> structural mismatches in seconds.</p>
<p class="actions"><a class="button button-main" href="explorer.html">Search any Act in the Explorer <span aria-hidden="true">→</span></a> <a class="button" href="guide.html">How to read the findings</a> <a class="button" href="data.html">Download CSV &amp; JSONL</a></p>
<nav class="jump" aria-label="Jump to a filtered view of the explorer"><span class="jump-label" aria-hidden="true">Jump to</span><ul class="pills">{pill_items}</ul></nav>
<p class="trust">{' · '.join(f'<span>{esc(part)}</span>' for part in trust)}</p>
</section>

<section class="uses-section" aria-labelledby="uses-title">
<h2 id="uses-title">What you can do with this right now</h2>
<div class="uses">
<article class="use">
<p class="use-who">Lawyers &amp; legal researchers</p>
<h3>Check any Act before you rely on it</h3>
<p>Search an Act to catch links pointing to repealed sections or the wrong statute.</p>
<p class="use-links"><a href="explorer.html">Search by Act <span aria-hidden="true">→</span></a></p>
</article>
<article class="use">
<p class="use-who">PCO drafters &amp; clerks</p>
<h3>Grab a ready-made QA punch-list</h3>
<p>Filter copy-paste XML links, wrong Act numbers in history notes, and broken defined-term links, or <a href="data.html">export CSV/JSONL</a>.</p>
<p class="use-links"><a href="explorer.html#cat=dangling">View dangling &amp; link faults <span aria-hidden="true">→</span></a></p>
</article>
<article class="use">
<p class="use-who">MPs, select committees &amp; policy teams</p>
<h3>Audit post-repeal cleanup &amp; bilingual parity</h3>
<p>See where live laws still cite repealed sections, or inspect <span lang="mi">te reo Māori</span> / English structural alignment.</p>
<p class="use-links"><a href="explorer.html#cat=repealed">View repealed citations <span aria-hidden="true">→</span></a> <a href="te-reo.html"><span lang="mi">Māori</span> parity <span aria-hidden="true">→</span></a></p>
</article>
<article class="use">
<p class="use-who">Developers &amp; legal-tech builders</p>
<h3>Build on machine-checked NZ law</h3>
<p>Fork the open-source Lean 4 proofs and structured extract, or re-run the checks on future PCO releases.</p>
<p class="use-links">{gh_link(REPO_URL, 'View GitHub repo')}</p>
</article>
</div>
</section>

<section aria-labelledby="bugs-title">
<h2 id="bugs-title">Real bugs caught in live NZ law</h2>
<p class="section-lede">Each is a row of the report, read by hand in the published XML. They are about the text and its links, not what the law means.</p>
<ul class="bugs">
{chr(10).join(bug_card(bug) for bug in bugs)}
</ul>
</section>"""


def overview_main(summary: dict, examples: list[dict], bugs: list[dict]) -> str:
    corpus, lean, verify = summary["corpus"], summary["lean"], summary["verification"]
    version = ".".join(lean["toolchain"].lstrip("v").split(".")[:2])
    findings = [entry for entry in summary["categories"] if entry["finding"]]
    cards = []
    for entry in findings:
        extra = ""
        if entry["key"] == "duplicate_labels":
            live = summary["duplicate_labels_by_kind"]["live"]
            extra = f'<p class="card-extra">{num(live)} with two or more live copies</p>\n'
        cards.append(category_card(entry, BY_KEY[entry["key"]], extra))
    unverified = [entry for entry in summary["categories"] if not entry["finding"]]
    nonop = summary["non_operative"]
    shown_examples = [example for example in examples if "overview" in example["pages"]]
    refused = "none refused" if corpus["refused"] == 0 else f"{num(corpus['refused'])} refused"
    proved = [entry for entry in findings if entry["evidence"].get("proved")]
    proved_rows = sum(entry["evidence"].get("proved", 0) for entry in findings)
    proved_names = " and ".join([", ".join(BY_KEY[entry["key"]].label.lower() for entry in proved[:-1]),
                                 BY_KEY[proved[-1]["key"]].label.lower()])
    checked, second = verify["crosscheck"], verify["second_reader"]
    pooled = verify["pooled_after_fixes"]
    first_fp = verify["samples"][0]["false_positive"]
    return f"""{landing_html(summary, bugs)}

<section class="intro" aria-labelledby="numbers-title">
<h2 id="numbers-title">The numbers</h2>
<p class="eyebrow">Published XML as downloaded on {esc(date_text(corpus['date']))}</p>
<p>Cross-references, history notes and provision labels in New Zealand's in-force public Acts and PCO-drafted secondary legislation, read from the Parliamentary Counsel Office's published XML and checked for structural consistency. The site is for lawyers, parliamentary drafters and legislators who want to see where the published text and its markup do not line up, and to check each finding for themselves on legislation.govt.nz.</p>
<div class="hero">
<p class="hero-number">{num(corpus['instruments'])}</p>
<p class="hero-label">in-force public Acts and PCO-drafted instruments: {num(corpus['acts'])} Acts and {num(corpus['secondary_legislation'])} pieces of secondary legislation, every file read, {refused}.</p>
</div>
<dl class="stats">
<div class="stat"><dt>Findings</dt><dd class="stat-number">{num(summary['findings'])}</dd><dd class="stat-note">in {NUMBER_WORDS[len(findings)]} categories; many are deliberate drafting</dd></div>
<div class="stat"><dt>Lean {esc(version)} modules</dt><dd class="stat-number">{num(lean['modules'])}</dd><dd class="stat-note">built with {num(lean['failures'])} failures</dd></div>
<div class="stat"><dt><code>IntRef</code> claims</dt><dd class="stat-number">{num(lean['claims']['IntRef'])}</dd><dd class="stat-note">one for each internal cross-reference, kernel-checked</dd></div>
<div class="stat"><dt><code>ExtRef</code> claims</dt><dd class="stat-number">{num(lean['claims']['ExtRef'])}</dd><dd class="stat-note">external references and Act citations whose target the corpus holds, kernel-checked</dd></div>
<div class="stat"><dt>Kernel-checked claims in all</dt><dd class="stat-number">{num(lean['claims_total'])}</dd><dd class="stat-note">with {tactics_text(checked)}, in the modules or the repository</dd></div>
<div class="stat"><dt>Element ids indexed</dt><dd class="stat-number">{num(corpus['ids'])}</dd><dd class="stat-note">every PCO id in the {num(corpus['instruments'])} files, so a link to an id in no file is told apart</dd></div>
</dl>
</section>

<section class="read-first" aria-labelledby="read-first-title">
<h2 id="read-first-title">Read this first</h2>
<ul>
<li><strong>A finding is a structural fact about the published text, not a statement about the law.</strong> Each row says something checkable about the published XML: a link whose target id is in no file, a history note dated before its amending Act's assent, two live subsections with one number. Many rows are deliberate drafting: an amending provision names what it repealed. <a href="guide.html">How to read the findings</a> says, category by category, what is checked and how to tell a defect from deliberate drafting.</li>
<li><strong>Two kinds of evidence.</strong> {badge('proved')} rows ({num(proved_rows)}: {esc(proved_names)}) are entries of fault lists that Lean {esc(version)} theorems state and the Lean kernel checks. {badge('mechanical')} rows ({num(summary['findings'] - proved_rows)}, among them every row of the other {NUMBER_WORDS[len(findings) - len(proved)]} categories) come from deterministic code and are not Lean claims. Each row says which it is.</li>
<li><strong>Checked independently.</strong> Two parsers, written independently, extract {num(checked['rows'])} rows from the {num(checked['files'])} files (ids, provisions, references, history notes) and differ on {num(checked['differences'])} of them. Two seeded samples of 50 rows were read by hand in the XML. The first found {plural(first_fp, 'false positive')}, whose causes were fixed, so they are no longer in the report; each of the other {num(pooled['correct'])} rows is a true or a deliberate finding. A second reader made the same choice between a finding and a false positive for {num(second['same_decision'])} of {num(second['rows'])} rows, and gave the same verdict for {num(second['same_verdict'])} of {num(second['rows'])}.</li>
<li><strong>Not findings.</strong> {num(unverified[0]['rows'])} external references cite an id in no in-force instrument's XML, or a web address, so the corpus cannot check them; they are counted and listed apart. Non-operative text (the end matter of conventions, signature blocks) is counted apart too, so the counts cover operative text only. <a href="guide.html#scope">What the findings do not cover</a> sets out the rest.</li>
<li><strong>Check any row yourself.</strong> Every row links to its provision on legislation.govt.nz, to its target, to its category's guide and to the code that made it. Every row is in the <a href="data.html">downloads</a>, as CSV and JSON Lines.</li>
</ul>
</section>

<section aria-labelledby="examples-title">
<h2 id="examples-title">{capitalised(NUMBER_WORDS[len(shown_examples)])} examples, checked by hand</h2>
<p class="section-lede">Each is a report row that two readers read in the published XML, and both judged a true structural finding. The links open the provision on legislation.govt.nz.</p>
<div class="examples">
{chr(10).join(example_html(example) for example in shown_examples)}
</div>
</section>

{BRIEF}

<section aria-labelledby="findings-title">
<h2 id="findings-title">Findings by category</h2>
<p class="section-lede">{num(summary['findings'])} rows in {NUMBER_WORDS[len(findings)]} categories, counted exactly from the corpus report. Each row is a structural fact about the published text, and many are deliberate drafting. {badge('proved')} rows are entries of fault lists that Lean theorems state and the kernel checks. {badge('mechanical')} rows come from deterministic code and are not Lean claims.</p>
<div class="cards">
{chr(10).join(cards)}
</div>
</section>

<section aria-labelledby="unverified-title">
<h2 id="unverified-title">Counted, but not findings</h2>
<div class="cards cards-one">
{chr(10).join(category_card(entry, BY_KEY[entry['key']]) for entry in unverified)}
</div>
</section>

<section aria-labelledby="nonop-title">
<h2 id="nonop-title">Non-operative text, counted apart</h2>
<p class="section-lede">{num(nonop['provisions'] + nonop['references'])} rows of non-operative text are counted on their own, and the counts above leave them out: {num(nonop['provisions'])} provisions in {num(nonop['instruments_with_provisions'])} instruments and {num(nonop['references'])} references, {num(nonop['instruments'])} instruments in all. They are the end matter of conventions set out in schedules, signature blocks, provisions marked as skeletons and words an amendment struck out. <a href="non-operative.html">Non-operative text</a> has its own page.</p>
</section>"""


def sample_sentence(entry) -> str:
    """What the two hand-checked samples found in one category."""

    if not entry or not entry["read"]:
        return "The hand-checked samples read no row of this category."
    false = entry["false_positive"]
    text = (f"The two hand-checked samples read {plural(entry['read'], 'row')} of this category: "
            f"{num(entry['true'])} true, {num(entry['deliberate'])} deliberate and {plural(false, 'false positive')}")
    if false and not entry["false_positive_by_sample"][1]:
        text += (" (in the first sample; the fix it led to took that row out of the report)" if false == 1 else
                 " (in the first sample; the fixes they led to took those rows out of the report)")
    return (text + f". The second reader gave the same verdict for {num(entry['second_reader_same_verdict'])} "
            f"of {num(entry['second_reader_rows'])}.")


def kinds_table(entry: dict, category: Category) -> str:
    """A category's rows by kind, each kind linked to its rows in the explorer."""

    facets = sorted(entry["facets"].items(), key=lambda item: (-item[1], item[0]))
    if len(facets) < 2:
        return ""
    rows = [[f'<a href="{esc(hash_link("explorer.html", cat=category.code, facet=facet_name(category.key, value)))}">'
             f'{esc(facet_name(category.key, value))}</a>', num(count)] for value, count in facets]
    return table([esc(category.facet), "Rows"], rows, numeric=(1,), cls="data data-compact")


def code_and_docs(guide: Guide) -> str:
    """A category's code and write-ups in the repository, as links to GitHub."""

    def items(pairs):
        return "".join(f"<li>{repo_link(path)}: {esc(what)}</li>" for path, what in pairs)

    return (f'<div class="guide-sources"><div><h4>The code</h4><ul>{items(guide.code)}</ul></div>'
            f'<div><h4>Written up</h4><ul>{items(guide.docs)}</ul></div></div>')


def inactive_html(summary: dict) -> str:
    """The classes of the citations of repealed and expired targets, and their sample."""

    info = summary["scope"]["inactive"]
    overall, stale = info["sample"]["overall"], info["sample"]["stale"]
    low, high = overall["wilson95"]
    rows = [[f"({key}) {esc(info['classes'][key])}", esc(INACTIVE_CLASS_NOTES[key]), num(info["repealed"][key]),
             num(info["expired"][key])] for key in INACTIVE_CLASS_NOTES]
    rows.append(["All", "", num(info["repealed"]["total"]), num(info["expired"]["total"])])
    return f"""<h4 id="classes">The words around each citation, sorted by rule</h4>
<p>{repo_link('tools/nzlaw/inactive.py')} sorts each citation of a repealed or expired target into one of five classes by the words and headings around it. The first rule that fires decides. The classes are mechanical, a reading aid and not a finding of their own.</p>
{table(["Class", "What the words show", "Repealed targets", "Expired targets"], rows, numeric=(2, 3), caption="Citations of repealed and expired targets, by class")}
<p>A seeded sample of {num(overall['sampled'])} rows (seed {esc(info['sample']['seed'])}), drawn away from the instruments the rules were developed on, was read by hand: the class was right for {num(overall['correct'])} of {num(overall['sampled'])} ({overall['precision'] * 100:.0f}%, Wilson 95% interval {low * 100:.0f}–{high * 100:.0f}%), and for {num(stale['correct'])} of {num(stale['sampled'])} rows of class (a). Class (a) is where a stale reference is most likely, and it still holds deliberate citations: read each row before drawing anything from it.</p>"""


def guide_entry(entry: dict, summary: dict, chain_checks: dict) -> str:
    """One category of the reading guide."""

    category, guide = BY_KEY[entry["key"]], GUIDE[entry["key"]]
    badges = " ".join(badge(key, entry["evidence"][key]) for key in ("proved", "mechanical")
                      if entry["evidence"].get(key))
    flag = "" if category.finding else '<p class="not-finding">Not findings</p>\n'
    extra = ""
    if entry["key"] in ("repealed_provision_refs", "expired_provision_refs"):
        extra = ('<p>The words around these citations are sorted by rule into five classes: see '
                 '<a href="#classes">the classes</a>, below the references to expired provisions.</p>'
                 if entry["key"] == "repealed_provision_refs" else inactive_html(summary))
    if entry["key"] == "amendment_chain_findings":
        versions = chain_checks["checks"]["versions"]
        extra = (f"<p>Of the {num(versions['after_version_date'])} notes dated after their version's as-at date, "
                 f"{num(versions['after_version_date_editorial'])} record an editorial change. The "
                 '<a href="amendment-chains.html">amendment chains</a> page sets out every check.</p>')
    if entry["key"] == "te_reo_parity":
        extra = '<p>The <a href="te-reo.html">te reo Māori parity</a> page lists every finding by instrument.</p>'
    sample = (f"<p>{sample_sentence(summary['samples_by_category'][entry['key']])}</p>" if category.finding else "")
    return f"""<section class="guide-entry" id="guide-{category.code}" aria-labelledby="guide-{category.code}-title">
<h3 id="guide-{category.code}-title">{esc(category.label)} <span class="guide-count">{num(entry['rows'])}</span></h3>
{flag}<p class="badges">{badges}</p>
<p class="card-text">{esc(category.summary)}</p>
<dl class="guide-points">
<dt>What is checked</dt><dd>{esc(guide.checked)}</dd>
<dt>{'When a row is worth a look' if category.finding else 'Why these are not findings'}</dt><dd>{esc(guide.defect)}</dd>
<dt>{'When it is deliberate' if category.finding else 'What most of them cite'}</dt><dd>{esc(guide.deliberate)}</dd>
</dl>
{sample}
{kinds_table(entry, category)}
{extra}
{code_and_docs(guide)}
<p class="card-links"><a href="explorer.html#cat={category.code}">The {num(entry['rows'])} rows in the explorer</a> · <a href="#categories">All categories</a></p>
</section>"""


def guide_main(summary: dict, chain_checks: dict) -> str:
    lean, verify, scope = summary["lean"], summary["verification"], summary["scope"]
    version = ".".join(lean["toolchain"].lstrip("v").split(".")[:2])
    findings = [entry for entry in summary["categories"] if entry["finding"]]
    unverified = next(entry for entry in summary["categories"] if not entry["finding"])
    proved = [entry for entry in findings if entry["evidence"].get("proved")]
    second, pooled = verify["second_reader"], verify["pooled_after_fixes"]
    samples = verify["samples"]
    toc = "".join(f'<li><a href="#guide-{entry["code"]}">{esc(entry["label"])}</a></li>' for entry in findings)
    sample_rows = []
    for entry in findings:
        counts = summary["samples_by_category"][entry["key"]]
        sample_rows.append([f'<a href="#guide-{entry["code"]}">{esc(entry["label"])}</a>', num(entry["rows"]),
                            num(counts["read"]), num(counts["true"]), num(counts["deliberate"]),
                            num(counts["false_positive"]),
                            f"{num(counts['second_reader_same_verdict'])} of {num(counts['second_reader_rows'])}"])
    for kind, counts in summary["samples_other_types"].items():
        sample_rows.append([esc(capitalised(UNSHOWN_SAMPLE_TYPES[kind])) + " (a list of the report this site does "
                            "not show)", "", num(counts["read"]), num(counts["true"]), num(counts["deliberate"]),
                            num(counts["false_positive"]),
                            f"{num(counts['second_reader_same_verdict'])} of {num(counts['second_reader_rows'])}"])
    lean_items = "".join(f"<li>{repo_link(path)}: {esc(what)}</li>" for path, what in LEAN_CODE)
    u, arbor, nonop = scope["unverified"], scope["arbor"], summary["non_operative"]
    status = ", ".join(f"{esc(name.replace('_', ' '))} {num(count)}"
                       for name, count in sorted(u["named_status"].items(), key=lambda item: -item[1]))
    places = arbor["places"]
    added = [f"{num(count)} {esc(ARBOR_NAMES[key][0] if count == 1 else ARBOR_NAMES[key][1])}"
             for key, count in arbor["if_read"].items() if count]
    added_text = ", ".join(added[:-1]) + " and " + added[-1] if len(added) > 1 else "".join(added)
    manifest = scope["inactive"]["manifest"]
    outside = chain_checks["notes_outside_provisions"]
    blocks = [f"{esc(BLOCK_PLURALS[block])} ({num(nonop['provisions_by_block'][block])})"
              for block in BLOCK_ORDER if nonop["provisions_by_block"].get(block)]
    blocks_text = ", ".join(blocks[:-1]) + " and " + blocks[-1] if len(blocks) > 1 else "".join(blocks)
    docs = "".join(f"<li>{repo_link(path)}: {esc(what)}</li>" for path, what in DOC_LINKS.items())
    return f"""<h1>How to read the findings</h1>
<p class="lede">What each category checks in the published XML, how to tell a row worth a drafter's attention from deliberate drafting, what the hand-checked samples found, and what the checks leave out. A finding is a structural fact about the published text and its markup. It is never a statement of what the law means or how it applies, and many findings are deliberate drafting.</p>
<nav class="toc" aria-label="On this page"><ul>
<li><a href="#tiers">Proved and mechanical</a></li><li><a href="#reading">Reading a row</a></li>
<li><a href="#samples">What the samples found</a></li><li><a href="#categories">The categories</a></li>
<li><a href="#scope">What the findings do not cover</a></li><li><a href="#sources">Code and documents</a></li>
</ul></nav>

<h2 id="tiers">Two kinds of evidence</h2>
<div class="tiers">
<div class="tier"><h3>{badge('proved')} The Lean kernel</h3>
<p>Each instrument becomes Lean {esc(version)} modules: its reference targets as data, and a check module whose theorems state the status of every internal reference (an <code>IntRef</code> claim), of every external reference or Act citation whose target the corpus holds (an <code>ExtRef</code> claim), and the instrument's lists of dangling references and of references to repealed or expired provisions. The kernel recomputes every status from the data when the module is built: {num(lean['claims']['IntRef'])} <code>IntRef</code> and {num(lean['claims']['ExtRef'])} <code>ExtRef</code> claims in {num(lean['modules'])} modules, with {tactics_text(verify['crosscheck'])}. A proved row is an entry of one of those lists ({esc(', '.join(BY_KEY[entry['key']].label.lower() for entry in proved))}), and it names its theorem.</p>
<p>What the kernel does not prove: that the parser read the XML correctly, extracted every reference or chose the right target instrument, or that the corpus is complete. Those are checked another way: by a second, independently written parser, by recounts and by reading rows by hand (<a href="methodology.html#readers">independent checks</a>).</p>
<ul>{lean_items}</ul></div>
<div class="tier"><h3>{badge('mechanical')} Deterministic code</h3>
<p>The other checks are deterministic Python code, run over the same parsed text: type mismatches, duplicate labels, amendment chains, amendment links, defined-term links, te reo Māori parity and references below section level. Their rows are reproducible and tested, and they are not Lean claims. Each category below names the file whose code makes its rows.</p></div>
</div>

<h2 id="reading">Reading a row</h2>
<dl class="guide-points">
<dt>Instrument and where</dt><dd>The instrument, and where in it the row is: a provision path such as 89(3)(c), or the checker's locator for other places (schedule items, forms, enacting words). The link opens legislation.govt.nz at the nearest element with an id, which may be the section rather than its paragraph.</dd>
<dt>Finding</dt><dd>The category, the row's kind within it, and the checker's reason.</dd>
<dt>Link text or note</dt><dd>The words of the link, or the text of the history note, as published.</dd>
<dt>Target</dt><dd>The id the link points at, the instrument that holds it, and that element's kind and status. A target in no corpus file has no instrument.</dd>
<dt>Evidence</dt><dd>Proved or mechanical, as above.</dd>
<dt>How it is checked, and the code</dt><dd>This guide's entry for the category, and the file of the repository on GitHub whose code makes the row.</dd>
</dl>
<p>To check a row: open the provision on legislation.govt.nz, find the words, and follow the link the published text gives. Compare where it lands with what the words say, and read the target's own history note. The status of a provision (repealed, expired, in force) is the status the PCO's XML gives it on {esc(date_text(summary['corpus']['date']))}.</p>

<h2 id="samples">What the samples found</h2>
<p>Two seeded, stratified samples of 50 report rows each (seeds {esc(samples[0]['seed'])} and {esc(samples[1]['seed'])}) were read by hand in the XML. Each row was judged <strong>true</strong> (the structural fact holds and is worth a look), <strong>deliberate</strong> (the fact holds and is expected drafting, such as an amending provision naming what it repealed) or a <strong>false positive</strong> (the fact does not hold). The first sample found {plural(samples[0]['false_positive'], 'false positive')}; their causes were fixed and the rows left the report, and the second sample, drawn after the fixes, found {plural(samples[1]['false_positive'], 'false positive')}: {num(pooled['correct'])} of {num(pooled['of'])} rows true or deliberate after the fixes. A second reader made the same choice between a finding and a false positive for {num(second['same_decision'])} of {num(second['rows'])} rows, and gave the same verdict for {num(second['same_verdict'])} of {num(second['rows'])}.</p>
{table(["Category", "Rows in the report", "Read", "True", "Deliberate", "False positive", "Second reader, same verdict"], sample_rows, numeric=(1, 2, 3, 4, 5, 6), caption="The two samples' rows by category (the first reader's verdicts)")}
<p class="small">A sample holds a few rows of each category, so a category's own figures show what kinds of row it holds, not a rate. The samples are written up in {repo_link('docs/FINDINGS-SAMPLE.md')} and {repo_link('docs/astra/SECOND-READER.md')}.</p>

<h2 id="categories">The categories</h2>
<nav class="toc" aria-label="Categories"><ul>{toc}<li><a href="#guide-{unverified['code']}">{esc(unverified['label'])}</a></li></ul></nav>
{chr(10).join(guide_entry(entry, summary, chain_checks) for entry in findings)}

<h2 id="scope">What the findings do not cover</h2>
<p>The checks read the operative text of the in-force XML. Four things are counted apart from the findings, or not read at all, and the site says so rather than leave them out silently.</p>
{guide_entry(unverified, summary, chain_checks)}
<section class="guide-entry" aria-labelledby="scope-unverified-title">
<h3 id="scope-unverified-title">What the unverified references cite</h3>
<p>{num(u['nowhere'])} cite an id in no corpus file ({num(u['distinct_ids_nowhere'])} distinct ids), and {num(u['web_addresses'])} are web addresses. For {num(u['named'])} of the {num(u['nowhere'])}, the cited work can be named (by the text of an Act citation, by the Act named in the words after the link, or by a history note's link), and the PCO's manifest gives its status: {status}. The repealed and revoked ones ({num(manifest['total'])}) are sorted into the classes above: (a) {num(manifest['a'])}, (b) {num(manifest['b'])}, (c) {num(manifest['c'])}, (d) {num(manifest['d'])}, (e) {num(manifest['e'])}. The other {num(u['not_named'])} cannot be named that way, so the status of what they cite is unknown ({repo_link('docs/INACTIVE-REFS.md')}).</p>
</section>
<section class="guide-entry" id="scope-non-operative" aria-labelledby="scope-non-operative-title">
<h3 id="scope-non-operative-title">Non-operative text</h3>
<p>{num(nonop['provisions'])} provisions in {num(nonop['instruments_with_provisions'])} instruments, and {num(nonop['references'])} references, are not the instrument's own operative text. The provisions are {blocks_text}. The checker does not read them as host text, so no count of findings includes them. They are counted and listed on <a href="non-operative.html">their own page</a>.</p>
</section>
<section class="guide-entry" id="scope-arbortext" aria-labelledby="scope-arbortext-title">
<h3 id="scope-arbortext-title">Arbortext links</h3>
<p>Some instruments, most of them amending instruments, record their cross-references only as links of the Arbortext link manager (<code>atidlm:link</code>), with no reference element. No check reads these {num(arbor['host_links'])} links in {num(arbor['instruments_with_host_links'])} instruments, so none of them is a finding or in any count here. In the {num(arbor['instruments_with_links_only'])} instruments whose only host cross-references are such links, the {num(arbor['links_in_those_instruments'])} links point at a live element ({num(places.get('live', 0))}), at a repealed or expired one ({num(places.get('repealed or expired', 0))}), at an id in no corpus file ({num(places.get('nowhere', 0))}) or elsewhere ({num(places.get('other', 0))}: a history note, a defined term or text outside host text). Read as references under the report's rules, they would add {added_text}, the last citing {num(arbor['distinct_unverified_ids'])} distinct ids. A hand-checked sample should come before any of that is counted; what reading them would take is in {repo_link('docs/ARBOR-LINKS.md')}.</p>
</section>
<section class="guide-entry" id="scope-notes" aria-labelledby="scope-notes-title">
<h3 id="scope-notes-title">History notes outside provisions, and other limits</h3>
<p>The amendment-chain checks read the {num(outside['on_provisions'])} history notes on host provisions. The other {num(outside['outside_provisions'])} of the {num(outside['history_notes'])} notes, on Parts, schedules, forms and front matter, are not read.</p>
<ul>
<li>Meaning is never compared, in English or in Māori. A te reo Māori parity finding is about structure.</li>
<li>The corpus is the in-force public Acts and PCO-drafted secondary legislation as published on {esc(date_text(summary['corpus']['date']))}. Works that are not in force, and instruments drafted by agencies rather than the PCO, are not in it, so a reference to them cannot be checked.</li>
<li>The links to legislation.govt.nz were made from the PCO's metadata and the published ids, not visited.</li>
<li>Only the sampled rows were read by hand. The others are as the checks report them.</li>
</ul>
</section>

<h2 id="sources">Code and documents</h2>
<p>Everything the site states comes from files of the {gh_link(REPO_URL, 'lean-nz-law repository')}: the checks, the Lean library, the committed results and these write-ups.</p>
<ul class="doc-links">{docs}</ul>"""


def explorer_markup(fixed: str = "") -> str:
    """The explorer's controls; assets/explorer.js fills them in."""

    category_field = ("" if fixed else
                      '<div class="field field-wide"><label for="f-cat">Category</label>'
                      '<select id="f-cat" name="cat"></select></div>\n')
    return f"""<div id="explorer" class="explorer" data-category="{esc(fixed)}">
<form class="filters" id="filters" role="search" aria-label="Filter the rows">
<div class="field field-search"><label for="f-q">Search</label><input id="f-q" name="q" type="search" placeholder="Title, citation, DLM id or words" autocomplete="off" spellcheck="false"></div>
{category_field}<div class="field field-wide"><label for="f-facet" id="f-facet-label">Kind</label><select id="f-facet" name="facet"></select></div>
<div class="field"><label for="f-ev">Evidence</label><select id="f-ev" name="ev"><option value="">Proved and mechanical</option><option value="proved">Proved</option><option value="mechanical">Mechanical</option></select></div>
<div class="field"><label for="f-type">Instrument type</label><select id="f-type" name="type"><option value="">Acts and secondary legislation</option><option value="act">Acts</option><option value="sl">Secondary legislation</option></select></div>
<div class="field field-year"><label for="f-from">Year from</label><input id="f-from" name="from" type="number" inputmode="numeric" min="1800" max="2100" step="1"></div>
<div class="field field-year"><label for="f-to">Year to</label><input id="f-to" name="to" type="number" inputmode="numeric" min="1800" max="2100" step="1"></div>
<div class="field"><label for="f-site">Site</label><select id="f-site" name="site"><option value="">All sites</option><option value="live">Live provisions only</option></select></div>
<div class="field"><label for="f-sort">Order</label><select id="f-sort" name="sort"><option value="">Report order</option><option value="title">Instrument title</option><option value="new">Newest instruments first</option><option value="old">Oldest instruments first</option></select></div>
<div class="field field-actions"><button type="button" id="f-reset">Clear filters</button></div>
</form>
<div class="results-bar">
<p id="status" class="results-status" role="status" aria-live="polite">Loading the rows…</p>
<div class="results-actions"><label for="f-size">Rows per page</label> <select id="f-size"><option value="25">25</option><option value="50" selected>50</option><option value="100">100</option></select> <button type="button" id="download-view">Download this view (CSV)</button></div>
</div>
<div class="table-wrap">
<table class="rows" id="rows">
<caption class="visually-hidden">Report rows matching the filters</caption>
<thead><tr><th scope="col">Instrument</th><th scope="col">Where</th><th scope="col">Finding</th><th scope="col">Link text or note</th><th scope="col">Target</th><th scope="col">Evidence</th></tr></thead>
<tbody></tbody>
</table>
</div>
<nav class="pager" id="pager" aria-label="Pages of rows"></nav>
</div>
<noscript><p class="notice">The explorer needs JavaScript. Every row is also in the downloads on the <a href="data.html">Data page</a>.</p></noscript>"""


def explorer_main(summary: dict) -> str:
    unverified = next(entry for entry in summary["categories"] if not entry["finding"])
    return f"""<h1>Explorer</h1>
<p class="lede">Every row of the corpus report: {num(summary['findings'])} findings in {NUMBER_WORDS[sum(1 for entry in summary['categories'] if entry['finding'])]} categories, and {num(unverified['rows'])} external references the corpus cannot check, which are not findings. Filter and search the rows, and open each provision on legislation.govt.nz.</p>
<p class="help">“Where” is the provision path, as 89(3)(c), or the checker's locator for other places (schedule items, forms, enacting words). Its link goes to the nearest element with an id. Each row links to its category's entry in <a href="guide.html">How to read the findings</a>, which says what is checked and when a row is deliberate drafting, and to the code that made it, on GitHub. Rows in non-operative text are not here; they are on <a href="non-operative.html">their own page</a>.</p>
{explorer_markup()}"""


def table(head: list[str], rows: list[list[str]], numeric=(), caption: str = "", cls: str = "data") -> str:
    """An HTML table from cells already escaped; ``numeric`` are column numbers."""

    def cell(tag, number, value, extra=""):
        klass = ' class="num"' if number in numeric else ""
        return f"<{tag}{klass}{extra}>{value}</{tag}>"

    head_html = "".join(cell("th", number, value, ' scope="col"') for number, value in enumerate(head))
    body = "\n".join("<tr>" + "".join(cell("td", number, value) for number, value in enumerate(row)) + "</tr>"
                     for row in rows)
    caption_html = f"<caption>{caption}</caption>" if caption else ""
    return (f'<div class="table-wrap"><table class="{cls}">{caption_html}<thead><tr>{head_html}</tr></thead>'
            f"<tbody>\n{body}\n</tbody></table></div>")


def instrument_heading(entry: dict) -> str:
    return (f"{ext_link(entry['url'], esc(entry['title']))} "
            f"<span class=\"citation\">{esc(entry['citation'])}</span>")


def tereo_main(summary: dict, records: list[dict], tereo: dict, examples: list[dict], by_work: dict) -> str:
    rows = [rec for rec in records if rec["category"] == BY_KEY["te_reo_parity"].code]
    info = summary["te_reo"]
    classes = collections.defaultdict(lambda: [0, set()])
    for rec in rows:
        classes[rec["facet"]][0] += 1
        classes[rec["facet"]][1].add(rec["work_id"])
    class_rows = [[esc(name), num(count), num(len(works))]
                  for name, (count, works) in sorted(classes.items(), key=lambda item: (-item[1][0], item[0]))]
    titles = [entry["title"] for entry in tereo["per_instrument"]]
    settlements = sum("Claims Settlement" in title for title in titles)
    by_instrument = collections.defaultdict(list)
    for rec in rows:
        by_instrument[rec["work_id"]].append(rec)
    sections = []
    for work_id in sorted(by_instrument, key=lambda key: (by_work[key]["year"], by_work[key]["title"])):
        entry = by_work[work_id]
        body = [[ext_link(rec["link"], esc(rec["site_label"])) if rec["anchor"] else esc(rec["site_label"]),
                 esc(rec["facet"]), esc(rec["detail"])] for rec in by_instrument[work_id]]
        sections.append(f'<section class="instrument"><h3>{instrument_heading(entry)}</h3>\n'
                        + table(["Pair", "Class", "Particulars"], body, cls="data data-compact") + "</section>")
    undetermined = "".join(f"<li>{esc(item['title'])}: {plural(item['unpaired_marked_elements'], 'marked element')} "
                           "with no partner</li>" for item in tereo["summary"]["undetermined_instruments"])
    shown_examples = [example for example in examples if "te-reo" in example["pages"]]
    return f"""<h1><span lang="mi">Te reo Māori</span> parity</h1>
<p class="lede">Some Acts set out their text in Māori and in English. Where the XML holds the two texts as paired runs, this check compares their structure: numbering, headings, paragraph breaks and empty elements. It never compares meaning. The two texts may differ in what they say, and this check would not see it.</p>
<dl class="stats">
<div class="stat"><dt>Instruments with paired texts</dt><dd class="stat-number">{num(info['instruments'])}</dd><dd class="stat-note">{num(settlements)} of them claims settlement Acts</dd></div>
<div class="stat"><dt>Pairs compared</dt><dd class="stat-number">{num(info['pairs'])}</dd><dd class="stat-note">a Māori run and its English run</dd></div>
<div class="stat"><dt>Pairs whose labels match</dt><dd class="stat-number">{num(info['lean_claims'])}</dd><dd class="stat-note">each a Lean claim the kernel checks, in {num(info['lean_modules'])} modules</dd></div>
<div class="stat"><dt>Findings</dt><dd class="stat-number">{num(info['findings'])}</dd><dd class="stat-note">all mechanical</dd></div>
</dl>
<h2>Findings by class</h2>
{table(["Class", "Findings", "Instruments"], class_rows, numeric=(1, 2))}
<p>{num(info['undetermined_instruments'])} instruments are undetermined and have no findings: they mark Māori or English text that has no partner run.</p>
<ul>{undetermined}</ul>
{''.join(example_html(example) for example in shown_examples)}
<h2>Every finding, by instrument</h2>
<p>A pair is numbered within its instrument. The link goes to the pair's first element with an id. “First difference” gives the item where the two runs first differ, as the check records it.</p>
{chr(10).join(sections)}
<h2>How the texts are compared</h2>
<p class="small">{esc(tereo['rule'])}</p>
<p class="small">{esc(tereo['notice'])}</p>
<p><a href="explorer.html#cat=te-reo">These rows in the explorer</a>.</p>"""


def chains_main(summary: dict, chain_checks: dict, examples: list[dict]) -> str:
    entry = next(item for item in summary["categories"] if item["key"] == "amendment_chain_findings")
    counts = summary["amendment_chain_findings_by_check"]
    rows =[[f'<a href="{esc(hash_link(facet=facet_name("amendment_chain_findings", check)))}">'
             f'{esc(facet_name("amendment_chain_findings", check))}</a>',
             esc(capitalised(chain_checks["check_text"].get(check, ""))), num(count)]
            for check, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]
    shown_examples = [example for example in examples if "chains" in example["pages"]]
    outside = (chain_checks.get("notes_outside_provisions") or {}).get("note", "")
    return f"""<h1>Amendment-chain consistency</h1>
<p class="lede">A history note records how a provision was changed: by which instrument, in what way, and from when. These checks read {num(summary['corpus']['history_notes_read'])} history notes on host provisions against the amending instruments' assent and signature dates, the version's date and the text itself, and look for a note recording the deletion of each of {num(summary['corpus']['deleted_provisions_checked'])} deleted host provisions.</p>
<dl class="stats">
<div class="stat"><dt>Rows</dt><dd class="stat-number">{num(entry['rows'])}</dd><dd class="stat-note">all mechanical; report only, not Lean claims</dd></div>
<div class="stat"><dt>Instruments</dt><dd class="stat-number">{num(entry['instruments'])}</dd><dd class="stat-note">with at least one row</dd></div>
<div class="stat"><dt>History notes read</dt><dd class="stat-number">{num(summary['corpus']['history_notes_read'])}</dd><dd class="stat-note">on host provisions</dd></div>
</dl>
<p class="callout">{esc(chain_checks['note'])}</p>
<h2>The checks</h2>
{table(["Check", "What it finds", "Rows"], rows, numeric=(2,))}
<h2>{capitalised(NUMBER_WORDS[len(shown_examples)])} examples, checked by hand</h2>
<div class="examples">
{chr(10).join(example_html(example) for example in shown_examples)}
</div>
<h2>All {num(entry['rows'])} rows</h2>
{explorer_markup(fixed=BY_KEY['amendment_chain_findings'].code)}
<h2>What these checks do not read</h2>
<p class="small">{esc(outside)}</p>"""


def nonop_main(summary: dict, nonop_records: list[dict], by_work: dict) -> str:
    info = summary["non_operative"]
    by_block = [[esc(BLOCK_NAMES[block]), num(info["provisions_by_block"].get(block, 0)),
                 num(info["references_by_block"].get(block, 0))]
                for block in BLOCK_ORDER]
    kinds = sorted(set(info["provisions_by_kind"]) | set(info["references_by_kind"]))
    by_kind = [[f"<code>{esc(kind)}</code>", num(info["provisions_by_kind"].get(kind, 0)),
                num(info["references_by_kind"].get(kind, 0))] for kind in kinds]
    host = info["if_read_as_host"]
    as_host = [[esc(BY_KEY[key].label), num(count)] for key, count in host["checks"].items() if count and key in BY_KEY]
    per = collections.defaultdict(lambda: collections.Counter())
    for rec in nonop_records:
        per[rec["work_id"]][rec["row"]] += 1
        per[rec["work_id"]]["block:" + rec["block"]] += 1
    rows = []
    for work_id in sorted(per, key=lambda key: (-sum(per[key][kind] for kind in ("provision", "reference")),
                                                by_work[key]["title"])):
        entry, counter = by_work[work_id], per[work_id]
        blocks = ", ".join(BLOCK_NAMES[block].lower() if index else BLOCK_NAMES[block]
                           for index, block in enumerate(block for block in BLOCK_ORDER
                                                         if counter["block:" + block]))
        rows.append([instrument_heading(entry), esc(TYPE_NAMES[entry["type"]]), num(counter["provision"]),
                     num(counter["reference"]), esc(blocks)])
    instruments_with_refs = sum(1 for counter in per.values() if counter["reference"])
    return f"""<h1>Non-operative text, counted apart</h1>
<p class="lede">Some published text is not the instrument's own operative text: the end matter of a convention set out in a schedule, signature blocks, provisions marked as skeletons and words an amendment struck out. The checker does not read it as host text, so the counts on the other pages leave it out. It is counted here, on its own.</p>
<dl class="stats">
<div class="stat"><dt>Rows</dt><dd class="stat-number">{num(info['provisions'] + info['references'])}</dd><dd class="stat-note">in {num(info['instruments'])} instruments</dd></div>
<div class="stat"><dt>Provisions</dt><dd class="stat-number">{num(info['provisions'])}</dd><dd class="stat-note">in {num(info['instruments_with_provisions'])} instruments</dd></div>
<div class="stat"><dt>References</dt><dd class="stat-number">{num(info['references'])}</dd><dd class="stat-note">in {num(instruments_with_refs)} instruments</dd></div>
</dl>
<p class="callout">{esc(info.get('note') or '')}</p>
<h2>By block</h2>
{table(["Block", "Provisions", "References"], by_block, numeric=(1, 2))}
<h2>By element</h2>
{table(["Element", "Provisions", "References"], by_kind, numeric=(1, 2))}
<h2>If it were read as host text</h2>
<p>The same checks, reading this text alone as if it were host text, would add these rows. None of them is in the counts elsewhere on the site.</p>
{table(["List", "Rows"], as_host, numeric=(1,))}
<h2>The instruments</h2>
{table(["Instrument", "Type", "Provisions", "References", "Blocks"], rows, numeric=(2, 3))}
<p>Every row is in the <a href="data.html">downloads</a> (<code>non-operative.csv</code> and <code>non-operative.jsonl</code>).</p>"""


def crosscheck_html(summary: dict, info: dict) -> str:
    """Astra 12's cross-check and the version 3 recount (queue 13)."""

    verify = summary["verification"]
    checked, v3 = verify["crosscheck"], verify["extract_v3"]
    run = ("the run this site shows" if checked["commit"] == (info["report_commit"] or "")[:7]
           else "an earlier run than the one this site shows")
    tactics = ("<code>sorry</code>, <code>admit</code>, <code>native_decide</code> or <code>decide +native</code>")
    uses = checked["forbidden_tactic_uses"] + checked["repository_hits"]
    found = f"no use of {tactics} as a tactic" if uses == 0 else f"{num(uses)} uses of {tactics}"
    strings = checked["admit_strings"]
    places = sorted({item["file"] for item in strings})
    how_many = NUMBER_WORDS[len(strings)] if len(strings) < len(NUMBER_WORDS) else num(len(strings))
    killed = ("none was killed" if checked["lean_modules_killed"] == 0
              else f"{num(checked['lean_modules_killed'])} were killed")
    admits = ("" if not strings else
              f" The word <code>admit</code> appears only in {how_many} English "
              f"{'string' if len(strings) == 1 else 'strings'} of "
              + " and ".join(f"<code>{esc(place)}</code>" for place in places) + ": "
              + " and ".join(f"“{esc(item['literal'])}”" for item in strings) + ".")
    rebuilt = "and recompiled the corpus" if checked["recompiled"] else "without recompiling the corpus"
    rows = {entry["key"]: entry["rows"] for entry in summary["categories"]}
    recount_rows = [[esc(BY_KEY[key].label), num(rows[key]), num(count)] for key, count in v3["lists"].items()]
    return f"""<h3 id="crosscheck">Astra's cross-check of the corpus run</h3>
<p>Astra cross-checked the corpus run of commit <code>{esc(checked['commit'])}</code>, {run}, with tools of its own. Its extract writer and this project's agree on {num(checked['rows'])} of {num(checked['rows'])} rows over the {num(checked['files'])} files (file records, ids, language records, history notes, provisions and references), with {num(checked['differences'])} differences, and its recount of the report's headline counts found {num(checked['recount_discrepancies'])} discrepancies.</p>
<p>Astra also audited the records of the Lean build, {rebuilt}: {num(checked['lean_modules_built'])} of {num(checked['lean_modules'])} module records show a build that exited 0, {killed}, and every module's proof key, recomputed from its source and the keys of its imports, matched its record. In those modules and the repository's {num(checked['repository_lean_files'])} Lean files it found {found}.{admits} The kernel rejected {num(checked['forgeries_rejected'])} of {num(checked['forgeries_run'])} forged claims written into generated modules and accepted {num(checked['controls_accepted'])} of {num(checked['controls_run'])} controls.</p>
<h3 id="recount">The report's counts, recounted from the extract</h3>
<p>The report's reference counts were recounted from this project's version {num(v3['version'])} extract of the {num(v3['files'])} files alone, with no XML and no normalized JSON read (<code>tools/extract_recount.py</code>; the counts are in <code>results/extract/recount.json</code>). The recount equals the report's counts byte for byte: {num(v3['bytes_compared'])} bytes of counts, put in one shape on both sides. The build of this site checks it again.</p>
{table(["Count", "Report", "Recount from the extract"], recount_rows, numeric=(1, 2))}"""


def second_reading_html(second: dict) -> str:
    """Astra 12's second reading of the samples (queue 13)."""

    rows = [[f"Sample {entry['sample']}", num(entry["true"]), num(entry["deliberate"]), num(entry["false_positive"]),
             f"{num(entry['same_verdict'])} of {num(entry['rows'])}",
             f"{num(entry['same_decision'])} of {num(entry['rows'])}"] for entry in second["samples"]]
    differences = second["differences"]
    listed = "; ".join(f"sample {item['sample']}, row {item['row']}: {esc(item['first'])} for the first reader and "
                       f"{esc(item['second'])} for the second" for item in differences)
    text = ""
    if differences:
        text = (" The one difference is " if len(differences) == 1 else " The differences are ") + listed + "."
        if second["differences_both_findings"]:
            text += f" Both readers count {'it' if len(differences) == 1 else 'each'} right."
    corrected = second["reasons_corrected"]
    if corrected:
        text += (" The second reading also corrected the written reason of "
                 + "; ".join(f"sample {item['sample']}, row {item['row']}" for item in corrected)
                 + ("; its verdict stands." if len(corrected) == 1 else "; their verdicts stand."))
    return f"""<h3 id="second-reader">A second reader</h3>
<p>Astra later read the same {num(second['rows'])} rows again in the XML, at commit <code>{esc(second['commit'])}</code>. It made the same choice as the first reader between a finding (true or deliberate) and a false positive for {num(second['same_decision'])} of {num(second['rows'])} rows, and gave the same verdict for {num(second['same_verdict'])} of {num(second['rows'])}.{text} The second reading was independent of this project's parser and normalized data, but the first reader's verdicts were in view during it, so the two are not blind readings. The agreement is on these two stratified samples; it does not estimate the precision of the whole report (docs/astra/SECOND-READER.md).</p>
{table(["Sample", "True", "Deliberate", "False positive", "Same verdict", "Same finding or false positive"], rows, numeric=(1, 2, 3, 4, 5), caption="The second reader's verdicts")}"""


def methodology_main(summary: dict, info: dict) -> str:
    corpus, lean, verify = summary["corpus"], summary["lean"], summary["verification"]
    version = lean["toolchain"].lstrip("v")
    samples = verify["samples"]
    sample_rows = [[f"Sample {number}", esc(sample["seed"]), num(sample["true"]), num(sample["deliberate"]),
                    num(sample["false_positive"]),
                    num(sample["true"] + sample["deliberate"]) + " of " + num(
                        sample["true"] + sample["deliberate"] + sample["false_positive"])]
                   for number, sample in enumerate(samples, start=1)]
    pooled = verify["pooled_after_fixes"]
    low, high = pooled["wilson95"]
    chain_rows = [[f"<code>{esc(case)}</code>", esc(CHAIN_MUTATIONS.get(case, "")), num(result["applied"]),
                   num(result["caught"]), num(result["exact"])]
                  for case, result in verify["chain_mutations"].items()]
    subdiv_rows = [[f"<code>{esc(case)}</code>", esc(SUBDIV_MUTATIONS.get(case, "")), num(result["applied"]),
                    num(result["caught"])] for case, result in verify["subdivision_mutations"].items()]
    v2, runner = verify["extract_v2"], verify["runner_equivalence"]
    forged = verify["forged_claims"]
    outside = corpus["works_listed"] - corpus["works_with_xml"]
    return f"""<h1>Methodology</h1>
<p class="lede">How the findings are made, what the Lean kernel proves and what it does not, how the findings were checked, and how to rebuild this site from the repository. <a href="guide.html">How to read the findings</a> takes the categories one by one.</p>
<nav class="toc" aria-label="On this page"><ul>
<li><a href="#source">The source</a></li><li><a href="#evidence">Proved and mechanical</a></li>
<li><a href="#readers">Independent checks</a></li><li><a href="#samples">Hand-checked samples</a></li>
<li><a href="#mutation">Mutation tests</a></li><li><a href="#limits">Limits</a></li><li><a href="#reproduce">Reproduce</a></li>
<li><a href="#verify">Check it yourself</a></li>
</ul></nav>

<h2 id="source">The source</h2>
<p>The corpus is the published XML of every in-force public Act and PCO-drafted instrument the Parliamentary Counsel Office listed, downloaded on {esc(date_text(corpus['date']))}: {num(corpus['instruments'])} files, {num(corpus['acts'])} Acts and {num(corpus['secondary_legislation'])} pieces of secondary legislation. The download planned 8,891 files and 8,890 arrived; the missing one is a short regulation. The PCO's manifest lists {num(corpus['works_listed'])} works in all; the {num(outside)} outside the corpus are not in force, are drafted by agencies rather than the PCO, or (that one regulation) could not be downloaded. The parser read every file and refused {"none" if corpus['refused'] == 0 else num(corpus['refused'])}; it refuses a file with markup it has not been checked against, rather than guess. It read {num(corpus['host_cross_references'])} host cross-references and {num(corpus['history_notes_read'])} history notes on host provisions.</p>
<p>Building this site makes no request to legislation.govt.nz or any other server. The links to legislation.govt.nz are made from the PCO's metadata for each work (its page address) and the id of the element in the published XML. They were not checked against the live site.</p>

<h2 id="evidence">What the Lean kernel proves, and what is mechanical</h2>
<p>Each instrument becomes Lean {esc(version)} modules: its targets as data, and a check module whose theorems state the status of each internal reference (an <code>IntRef</code> claim), of each external reference or Act citation whose target the corpus holds (an <code>ExtRef</code> claim), and the instrument's lists of dangling references and of references to repealed or expired provisions. The kernel recomputes each status from the data when the module is built. Over the corpus: {num(lean['modules'])} modules, {num(lean['failures'])} failures, {num(lean['claims']['IntRef'])} <code>IntRef</code> and {num(lean['claims']['ExtRef'])} <code>ExtRef</code> claims. The largest Lean process used {num(lean['largest_process_mb'])} MiB.</p>
<ul class="defs">
<li>{badge('proved')} A row that is an entry of a fault list one of those theorems states. The row names its theorem.</li>
<li>{badge('mechanical')} A row from deterministic Python code, not a Lean claim: duplicate labels, type mismatches, references below section level, defined-term links, amendment links, amendment chains and te reo parity.</li>
</ul>
<p>The kernel does not prove that the parser chose the right instrument, extracted every reference or read the XML correctly, or that the corpus is complete. Those are checked in other ways, below.</p>
<p>The Lean side is in the repository: {repo_link('NzLaw/Basic.lean')} holds the types, the lookup and the checks the kernel runs; {repo_link('tools/nzlaw/generate.py')} writes each instrument's modules; {repo_link('Gen/Check/DlmSynHost.lean')} is a generated check module, on synthetic text, that <code>lake build</code> checks. The {num(lean['modules'])} corpus modules are generated from the corpus and not committed; {repo_link('docs/CORPUS-RUNNER.md')} says how they are made and checked. What each row's evidence label means is in {repo_link('docs/EVIDENCE-LABELS.md')}.</p>

<h2 id="readers">Independent checks</h2>
<h3>Two parsers</h3>
<p>This project's parser (Claude) and Astra's direct extractor were written independently. Over all {num(v2['files'])} files their extracts (file records, ids, provisions, references, history notes and language records: {num(v2['rows'])} rows) agree with {num(v2['differences'])} differences. A positive control of {num(v2['control_changes_detected'])} isolated changes found every one as a true disagreement. The comparison ran with this project's parser at commit <code>6094348</code> of 15 December 2026; later changes to the parser are outside it.</p>
<p>The corpus runner and the separate tools were compared on the same {num(runner['normalized_json'])} files: the normalized JSON is byte-identical for every file, and so are all {num(runner['lean_modules'])} Lean modules.</p>
{crosscheck_html(summary, info)}

<h2 id="samples">Hand-checked samples</h2>
<p>Two seeded, stratified samples of 50 report rows each were read by hand in the XML. A row is right when it is a true structural finding or a deliberate one (an amending provision that names what it repealed is both deliberate and right). The first sample found three false-positive patterns, which were then fixed; the second was drawn after the fixes.</p>
{table(["Sample", "Seed", "True", "Deliberate", "False positive", "Right"], sample_rows, numeric=(1, 2, 3, 4), caption="The first reader's verdicts")}
<p>Pooled after the fixes: {num(pooled['correct'])} of {num(pooled['of'])} right, Wilson 95% interval {low * 100:.1f}–{high * 100:.0f}%. With a few rows of each category in a sample, each category's own interval is wide.</p>
{second_reading_html(verify['second_reader'])}

<h2 id="mutation">Mutation tests</h2>
<p>Two of the checks were run on deliberately changed copies of real files, to see that each notices the change and nothing else, and the kernel was given forged claims.</p>
<h3>Amendment chains</h3>
{table(["Case", "Change", "Applied", "Caught", "Exact"], chain_rows, numeric=(2, 3, 4))}
<p class="small">“Exact” counts cases where the expected change was the only one. In each of the three others the extra row is a true consequence of the change (docs/CHAIN-MUTATIONS.md).</p>
<h3>References below section level</h3>
{table(["Case", "Change", "Applied", "As expected"], subdiv_rows, numeric=(2, 3))}
<h3>Forged Lean claims</h3>
<p>{num(forged['false_claims_rejected'])} false claims written into generated modules were each rejected by the kernel. {num(forged['controls_accepted'])} control runs, honest modules and true claims with a wrong position hint, were each accepted.</p>

<h2 id="limits">Limits</h2>
<ul>
<li>These are structural checks of published text. They are not legal advice, and a finding says nothing about what the law means or how it applies.</li>
<li>Meaning is never compared, in either language.</li>
<li>An external reference whose target is in no in-force instrument cannot be checked; those {num(next(entry['rows'] for entry in summary['categories'] if not entry['finding']))} references are counted and listed, not treated as findings.</li>
<li>The site's links were made, not visited. A link's fragment is the id of the element in the published XML. Where a history note names a work the corpus holds but none of that work's elements has the target id, the target link is the work's page alone.</li>
<li>Only the sampled rows were read by hand: two samples of 50, which hold the examples, each row read by two readers. The rest are as the checks report them.</li>
</ul>

<h2 id="reproduce">Reproduce</h2>
<p>This site was built at commit <code>{esc(info['commit'])}</code>. Its data, <code>results/corpus/explorer/</code>, was extracted from the corpus report written at commit <code>{esc(info['report_commit'])}</code>, report sha256 <code>{esc(info['report_sha256'])}</code>. Every count is checked against <code>results/corpus/</code> when the site is built.</p>
<pre><code># 1. Read the corpus and prove it (outside the repository; C holds the PCO XML and manifest)
python3 tools/corpus_run.py C/xml W --manifest C/manifest.jsonl --lean

# 2. Write the corpus report
python3 tools/report.py W/norm --corpus-index W/ids.json.gz --parity results/corpus/tereo-parity.json -o R

# 3. Extract the explorer's data (committed in results/corpus/explorer/)
python3 tools/build_site.py extract --report R/report.json --index W/ids.json.gz \\
    --manifest C/manifest.jsonl --normalized W/norm --report-commit {esc(info['report_commit'])}

# 4. Build the site into site/ (not committed), and test it
python3 tools/build_site.py
python3 -m unittest tests.test_build_site</code></pre>
<p>Step 4 needs only the repository. The same commit gives the same bytes.</p>

<h2 id="verify">Check it yourself</h2>
<p>Everything here can be checked from a clone of the {gh_link(REPO_URL, 'repository')}, with Python 3 and the Lean toolchain the repository names (<code>lean-toolchain</code>, {esc(lean['toolchain'])}). None of these steps needs an account or a key, or makes a request to legislation.govt.nz.</p>
<pre><code># The Lean library and its synthetic check modules, checked by the kernel
lake build

# Every test of the parser, the checks, the report and this site
python3 -m unittest discover -s tests

# This site, from the committed results
python3 tools/build_site.py</code></pre>
<p>To check a single finding, open its row in the <a href="explorer.html">explorer</a>, follow the link to the provision on legislation.govt.nz and read it there. Its category's entry in <a href="guide.html">How to read the findings</a> says what was checked, and the row links to the code that made it. The committed results the site is built from are in {gh_link(repo_url('results/corpus/report-summary.json'), '<code>results/corpus/</code>')}; the {repo_link('README.md', 'README')} explains the rest.</p>"""


def data_main(summary: dict, downloads: list[dict]) -> str:
    rows = [[f'<a href="{esc(item["path"])}" download>{esc(item["name"])}</a>', esc(item["what"]),
             num(item["rows"]), num(item["bytes"]), f'<code class="hash">{esc(item["sha256"])}</code>']
            for item in downloads]
    summary_rows = [[esc(entry["label"]), num(entry["rows"]), num(entry["evidence"].get("proved", 0)),
                     num(entry["evidence"].get("mechanical", 0)),
                     "" if entry["live_sites"] is None else num(entry["live_sites"]), num(entry["instruments"])]
                    for entry in summary["categories"]]
    fields = [[f"<code>{esc(field)}</code>", esc(FIELD_NOTES[field])] for field in ROW_FIELDS]
    return f"""<h1>Data</h1>
<p class="lede">The site's rows as CSV and JSON Lines, and every count it shows. The CSV files start with a byte-order mark so spreadsheet programs read them as UTF-8.</p>
<h2>Downloads</h2>
{table(["File", "What it holds", "Rows", "Bytes", "sha256"], rows, numeric=(2, 3), cls="data data-files")}
<h2>Counts</h2>
{table(["Category", "Rows", "Proved", "Mechanical", "At live sites", "Instruments"], summary_rows, numeric=(1, 2, 3, 4, 5))}
<h2>Row fields</h2>
<p>Findings and unverified references have these fields; the non-operative rows have most of them. <code>link</code> and <code>target_link</code> are pages on legislation.govt.nz made from the PCO's metadata, with the element's id as the fragment. A target link is the page alone where the corpus holds the work a history note names but none of its elements has the target id. They were not checked against the live site. <code>guide</code> is the row's category in <a href="guide.html">How to read the findings</a>, at the site's published address, and <code>checked_by</code> is a file of the {gh_link(REPO_URL, 'repository')} on GitHub.</p>
{table(["Field", "What it holds"], fields)}
<h2>Where the counts come from</h2>
<p>Every count on this site is checked, when the site is built, against the committed results in the repository: {repo_link('results/corpus/report-summary.json')} (the corpus report's counts), {repo_link('results/corpus/lean-build-summary.json')} (the Lean build) and the explorer's data in <code>results/corpus/explorer/</code>, with the reviews in <code>results/review/</code> and <code>results/astra/</code>. The build stops if any differs. <code>summary.json</code> above holds every count the pages show.</p>"""


def page_descriptions(summary: dict) -> dict:
    """Each page's description, for search results and a link's preview."""

    corpus, lean = summary["corpus"], summary["lean"]
    version = ".".join(lean["toolchain"].lstrip("v").split(".")[:2])
    findings = sum(1 for entry in summary["categories"] if entry["finding"])
    chains = next(entry for entry in summary["categories"] if entry["key"] == "amendment_chain_findings")
    nonop = summary["non_operative"]
    lead = (f"Structural checks of the published XML of {num(corpus['instruments'])} in-force New Zealand Acts and "
            "PCO-drafted secondary legislation")
    return {
        "index.html": (f"{lead}: {num(summary['findings'])} findings in {NUMBER_WORDS[findings]} categories, "
                       f"{num(lean['claims_total'])} claims checked by the Lean {version} kernel. Not legal advice. "
                       "Not an official version."),
        "guide.html": ("How to read the findings: what each category checks, when a row is deliberate drafting, what "
                       "the hand-checked samples found, and what the checks leave out."),
        "explorer.html": (f"Search and filter all {num(summary['findings'] + summary['not_findings'])} rows of the "
                          "corpus report, each linked to its provision on legislation.govt.nz."),
        "te-reo.html": (f"Te reo Māori parity: the structure of {num(summary['te_reo']['pairs'])} paired Māori and "
                        f"English texts in {num(summary['te_reo']['instruments'])} instruments compared. Meaning is "
                        "never compared."),
        "amendment-chains.html": (f"Amendment-chain consistency: {num(corpus['history_notes_read'])} history notes "
                                  f"checked against dates and the text, {num(chains['rows'])} findings."),
        "non-operative.html": (f"Non-operative text, counted apart: {num(nonop['provisions'])} provisions and "
                               f"{num(nonop['references'])} references in {num(nonop['instruments'])} instruments."),
        "methodology.html": (f"How the findings are made and checked: {num(lean['modules'])} Lean {version} modules, two "
                             "independent parsers, hand-checked samples, mutation tests, and how to reproduce it."),
        "data.html": ("Every row and count as CSV and JSON Lines, with the fields explained and each file's sha256."),
    }


# ----------------------------------------------------------------- build

def clear_site(out: Path) -> None:
    """Empty a site folder this tool wrote; refuse any other non-empty folder."""

    if out.exists():
        if any(out.iterdir()) and not (out / "assets" / "explorer.js").exists():
            raise SystemExit(f"{out} is not empty and is not a site this tool built; not touching it")
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    (out / "data").mkdir()


def build(out: Path, commit: str, data_dir: Path = DATA) -> int:
    inputs = load_inputs(data_dir)
    problems = check_inputs(inputs, data_dir)
    summary = site_summary(inputs, commit)
    by_root = {entry["id"]: entry for entry in inputs.instruments if entry["in_corpus"]}
    by_work = works(inputs.instruments)
    order = {category.key: number for number, category in enumerate(CATEGORIES)}
    rows = sorted(inputs.rows, key=lambda row: (order[row["list"]], row["n"]))
    records = [record(row, by_root, by_work) for row in rows]
    nonop = [nonop_record(row, by_root) for row in inputs.nonop]
    problems += link_problems(records, nonop, inputs.instruments)
    problems += [f"evidence label {label!r} is neither proved nor mechanical"
                 for label in sorted({rec["evidence"] for rec in records} - set(EVIDENCE_NAMES))]
    examples, example_problems = resolve_examples(inputs.examples, records, by_work)
    problems += example_problems + example_sample_problems(inputs.examples, inputs.review, by_work)
    bugs, bug_problems = resolve_bugs(records)
    problems += bug_problems
    works_rows = instrument_rows(records, by_work)
    payload = explorer_payload(records, by_work, summary)
    problems += output_problems(summary, works_rows, payload)
    if problems:
        for problem in problems[:40]:
            print("problem:", problem, file=sys.stderr)
        return 1

    clear_site(out)
    for name in ("site.css", "explorer.js"):
        shutil.copyfile(ASSETS / name, out / "assets" / name)
    # GitHub Pages runs Jekyll on a folder unless it holds .nojekyll; the site
    # is plain files, served as they are.
    (out / ".nojekyll").write_bytes(b"")
    info = {"commit": commit, "report_commit": summary["build"]["report_commit"] or "unknown",
            "report_sha256": summary["build"]["report_sha256"], "scope": scope_sentence(summary)}

    findings = [rec for rec in records if rec["is_finding"]]
    unverified = [rec for rec in records if not rec["is_finding"]]
    summary["examples"] = [{"id": example["id"], "category": example["record"]["category"],
                            "report_row": example["record"]["report_row"], "title": example["title"],
                            "headline": example["headline"], "link": example["record"]["link"]}
                           for example in examples]
    files = [
        ("summary.json", "Every count the site shows, with its sources", len(summary["categories"]),
         (json.dumps(summary, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8")),
        ("summary.csv", "The counts of each category", len(summary["categories"]), summary_csv(summary)),
        ("findings.csv", "Every finding row, in the ten categories", len(findings), csv_bytes(ROW_FIELDS, findings)),
        ("findings.jsonl", "The same, one JSON object a line", len(findings), jsonl_bytes(ROW_FIELDS, findings)),
        ("unverified-external-refs.csv", "External references the corpus cannot check (not findings)",
         len(unverified), csv_bytes(ROW_FIELDS, unverified)),
        ("unverified-external-refs.jsonl", "The same, one JSON object a line", len(unverified),
         jsonl_bytes(ROW_FIELDS, unverified)),
        ("non-operative.csv", "Non-operative provisions and references, counted apart", len(nonop),
         csv_bytes(NONOP_FIELDS, nonop)),
        ("non-operative.jsonl", "The same, one JSON object a line", len(nonop), jsonl_bytes(NONOP_FIELDS, nonop)),
        ("instruments.csv", "The corpus instruments with their PCO metadata and row counts, and the works "
                            "named outside the corpus", len(works_rows),
         csv_bytes(INSTRUMENT_FIELDS, works_rows)),
    ]
    downloads = []
    for name, what, count, data in files:
        (out / "data" / name).write_bytes(data)
        downloads.append({"name": name, "path": f"data/{name}", "what": what, "rows": count, "bytes": len(data),
                          "sha256": sha256_bytes(data)})
    (out / "data" / "explorer-data.js").write_text(
        f"/* {HEADER} Written by tools/build_site.py; do not edit. */\nwindow.NZLAW_DATA = {dumps(payload)};\n",
        encoding="utf-8")

    chain_checks = inputs.summary["amendment_chains"]["chain_checks"]
    data_scripts = ("data/explorer-data.js", "assets/explorer.js")
    pages = {
        "index.html": ("Overview", overview_main(summary, examples, bugs), ()),
        "guide.html": ("How to read the findings", guide_main(summary, chain_checks), ()),
        "explorer.html": ("Explorer", explorer_main(summary), data_scripts),
        "te-reo.html": ("Te reo Māori parity", tereo_main(summary, records, inputs.tereo, examples, by_work), ()),
        "amendment-chains.html": ("Amendment chains", chains_main(summary, chain_checks, examples), data_scripts),
        "non-operative.html": ("Non-operative text", nonop_main(summary, nonop, by_work), ()),
        "methodology.html": ("Methodology", methodology_main(summary, info), ()),
        "data.html": ("Data", data_main(summary, downloads), ()),
    }
    descriptions = page_descriptions(summary)
    for page, (title, main, scripts) in pages.items():
        (out / page).write_text(shell(page, title, main, info, scripts, descriptions[page]), encoding="utf-8")
    print(f"site written to {out}: {len(pages)} pages, {len(records)} rows "
          f"({len(findings)} findings, {len(unverified)} not findings), {len(nonop)} non-operative rows; "
          f"commit {commit}")
    return 0


# ----------------------------------------------------------------- main

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="step")
    ex = sub.add_parser("extract", help="write results/corpus/explorer/ from a local corpus run")
    ex.add_argument("--report", required=True, help="the full report.json of tools/report.py")
    ex.add_argument("--index", required=True, help="the corpus id index (ids.json.gz)")
    ex.add_argument("--manifest", required=True, help="the PCO manifest of the corpus (manifest.jsonl)")
    ex.add_argument("--normalized", required=True, help="the folder of normalized instrument JSON")
    ex.add_argument("--report-commit", default=None, help="the commit whose tools/report.py wrote the report")
    ex.add_argument("--parity", default=str(CORPUS / "tereo-parity.json"),
                    help="the te reo parity results the report read (for the pairs' run starts)")
    ex.add_argument("--out", default=str(DATA), help="where to write the explorer data")
    bu = sub.add_parser("build", help="write the static site from committed files (the default)")
    for target in (parser, bu):
        target.add_argument("--out", dest="site_out", default=str(DEFAULT_OUT), help="the site folder")
        target.add_argument("--commit", default=None, help="the commit to name in the site (default: git)")
        target.add_argument("--data", default=str(DATA), help="the explorer data folder")
    args = parser.parse_args(argv)
    if args.step == "extract":
        return extract(args)
    return build(Path(args.site_out), commit=args.commit or git_commit(), data_dir=Path(args.data))


if __name__ == "__main__":
    sys.exit(main())
