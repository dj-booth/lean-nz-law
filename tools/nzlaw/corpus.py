"""A full-corpus id index (AUDIT-3 items 2 and 3).

The report checks references against the instruments it loads. To say
whether an external reference's target id belongs to a corpus instrument
that is not loaded, or exists nowhere in the corpus, it needs every id of
every corpus file, including ids on non-target elements and in non-host
text, so that an id some corpus file carries is never reported as "nowhere"
(AUDIT-3 item 2c).

For each id the index records, per file that carries it, the element kind
and its class:

* ``host``: a structural target in host text (what a reference may resolve to);
* ``non-host``: a structural target inside quoted or amending text (the
  copy of a provision an amending instrument inserts, for example);
* ``non-target``: a history note, a reference, a defined term, a table;
* ``unparsed``: the class is unknown. Ingest refuses a file with markup
  outside the parser's vocabulary (``UnknownMarkup``, AUDIT-3 item 7). The
  index still classifies such a file's ids by the checked rules, except the
  ids in or under the unseen markup (``parse_xml.unvetted_ids``): those are
  unparsed. A file refused for another reason (an unseen attribute value, a
  link on an element the parser does not read) is read by a plain scan, and
  all its ids are unparsed.

History links (AUDIT-3 item 2b). Every history note's ``amending-provision``
href is recorded with the one "(YYYY No N)", "(SR YYYY/N)" or "(LI YYYY/N)"
identifier its note carries. That names, from the note's structure alone,
the instrument a provision id belongs to, even when the instrument is not
in the corpus (a repealed amending Act). A note with no identifier or
several names nothing, and an href two notes give different identifiers
names nothing. Citation words are never read.

Amending-leg titles (queue 09 item 6, the M13 title route). With the
manifest, the index also records, for each title that could name an
amending instrument, the manifest works that carry it (``titles``, folded
by ``nzlaw.cite.fold``). Such a title is the text of the one
``amending-leg`` element of a history note that has an
``amending-provision`` href and no identifier. ``title_work`` gives the
one work a title names, or None when no work or several carry it.

The index is written as gzip JSON outside the repository; it is derived
from the corpus XML, which is not committed.
"""

from __future__ import annotations

import gzip
import json
import re
import time
from pathlib import Path
from xml.etree import ElementTree as ET

from nzlaw import SCHEMA_VERSION
from nzlaw.cite import fold
from nzlaw.parse_xml import UnknownMarkup, local, note_identifiers, parse_instrument, unvetted_ids

HOST = "host"
NON_HOST = "non-host"
ROOT_DATES = (("assent", "date.assent"), ("signed", "date.signed"), ("first_valid", "date.first.valid"),
              ("as_at", "date.as.at"))
NON_TARGET = "non-target"
UNPARSED = "unparsed"

__all__ = ["CorpusIds", "act_form_secondary", "act_form_variant", "identifier_series", "identifier_work_id",
           "normal_work_id", "note_identifiers", "work_id_of"]


def work_id_of(path: Path) -> str:
    """``act_public_1961_43_en_2026-09-23.xml`` -> ``act_public_1961_43``."""

    stem = Path(path).stem
    return stem.split("_en_", 1)[0] if "_en_" in stem else stem


def normal_work_id(work_id: str) -> str:
    """Drop leading zeros from a work id's number: the manifest writes both
    ``..._2001_007`` and ``..._1887_1``."""

    head, _, number = work_id.rpartition("_")
    return f"{head}_{number.lstrip('0') or '0'}" if head else work_id


def identifier_work_id(identifier: str) -> str | None:
    """The manifest work id an identifier would have: ``Act 1993 No 126`` ->
    ``act_public_1993_126``; ``SR 2019/7`` -> ``secondary-legislation_pco-drafted_2019_7``
    (LI and SL numbers likewise: ``SL 2025/260`` is the manifest's
    ``secondary-legislation_pco-drafted_2025_260``)."""

    match = re.fullmatch(r"Act (\d{4}) No (\S+)", identifier)
    if match:
        return normal_work_id(f"act_public_{match.group(1)}_{match.group(2)}")
    # A local or private Act keeps its series: "Act 1996 No 1 (P)" is
    # act_private_1996_1, never the public act_public_1996_1. The corpus
    # holds public Acts only (queue 06 item 5).
    match = re.fullmatch(r"Act (\d{4}) No (\S+) \(([LP])\)", identifier)
    if match:
        series = "local" if match.group(3) == "L" else "private"
        return normal_work_id(f"act_{series}_{match.group(1)}_{match.group(2)}")
    match = re.fullmatch(r"(?:SR|LI|SL) (\d{4})/(\S+)", identifier)
    if match:
        return normal_work_id(f"secondary-legislation_pco-drafted_{match.group(1)}_{match.group(2)}")
    return None


def identifier_series(identifier: str) -> str:
    """``Act``, ``Act (L)``, ``Act (P)``, ``SR``, ``LI`` or ``SL``."""

    if identifier.startswith("Act "):
        return f"Act {identifier[-3:]}" if identifier.endswith(("(L)", "(P)")) else "Act"
    return identifier.split(" ", 1)[0]


def act_form_secondary(identifier: str | None, citing_work: str) -> str | None:
    """The work id of the secondary legislation an Act-form number could
    stand for in a regulation's note: "(2005 No 171)" in secondary
    legislation may be SR 2005/171 (``secondary-legislation_pco-drafted_2005_171``).
    None in an Act's note, for any other identifier, and for a local or
    private Act's "(L)" or "(P)"."""

    match = re.fullmatch(r"Act (\d{4}) No (\S+)", identifier or "")
    if not match or not citing_work.startswith("secondary-legislation"):
        return None
    return normal_work_id(f"secondary-legislation_pco-drafted_{match.group(1)}_{match.group(2)}")


def act_form_variant(identifier: str | None, holder_work: str | None, citing_work: str) -> bool:
    """A regulation's note that gives its amending instrument's number in Act
    form, "(2005 No 171)", while the link's holder is the secondary
    legislation of that year and number (SR 2005/171): a named format
    variant, not a mismatch (queue 06 item 5). Only in secondary
    legislation's own notes, and never for a local or private Act's "(L)"
    or "(P)"."""

    variant = act_form_secondary(identifier, citing_work)
    return variant is not None and holder_work == variant


def _pack(file_no: int, kind: str, cls: str, status: str) -> str:
    return f"{file_no}\t{kind}\t{cls}\t{status}"


class CorpusIds:
    """Every id of every corpus file, its holders, and history links."""

    def __init__(self, files: list[dict], ids: dict, history: dict[str, str], works: dict | None = None,
                 source: str = "", titles: dict[str, list[str]] | None = None):
        self.files = files
        self.ids = ids
        self.history = history
        self.works = works or {}
        self.source = source
        self.titles = titles or {}
        self.roots = {entry["root_id"]: number for number, entry in enumerate(files) if entry["root_id"]}

    def __contains__(self, ident: str) -> bool:
        return ident in self.ids

    def holders(self, ident: str) -> list[dict]:
        """Every file that carries ``ident``, with what the element is there."""

        packed = self.ids.get(ident)
        if packed is None:
            return []
        if isinstance(packed, str):
            packed = [packed]
        out = []
        for item in packed:
            number, kind, cls, status = item.split("\t")
            entry = self.files[int(number)]
            out.append(
                {
                    "instrument": entry["root_id"],
                    "work_id": entry["work_id"],
                    "title": entry["title"],
                    "kind": kind,
                    "class": cls,
                    "status": status,
                    "instrument_status": entry["status"],
                    "loaded": False,
                }
            )
        return out

    def named_by_history(self, ident: str) -> dict | None:
        """The instrument a history note's structure names for ``ident``, if any."""

        identifier = self.history.get(ident)
        if not identifier:
            return None
        named = {"identifier": identifier, "evidence": "history-link", "work_id": None, "title": None,
                 "status": None}
        work = self.works.get(identifier_work_id(identifier) or "")
        if work:
            named.update(work_id=work["work_id"], title=work["title"], status=work["status"])
        return named

    def title_work(self, title: str) -> str | None:
        """The one manifest work (normalized id) that carries ``title``, an
        amending-leg's text, folded; None if no work or several do, or if the
        index was built without the manifest."""

        works = self.titles.get(fold(title or "")) or []
        return works[0] if len(works) == 1 else None

    def has_work(self, work_id: str) -> bool:
        """True if a corpus file holds a version of the work (normalized id)."""

        if not hasattr(self, "_works_present"):
            self._works_present = {normal_work_id(entry["work_id"]) for entry in self.files}
        return normal_work_id(work_id) in self._works_present

    def shared(self) -> dict[str, list[dict]]:
        """Ids two or more corpus files carry."""

        return {ident: self.holders(ident) for ident, packed in self.ids.items() if not isinstance(packed, str)}

    def stats(self) -> dict:
        refused = [entry for entry in self.files if not entry["parsed"]]
        unparsed = 0
        for packed in self.ids.values():
            for item in [packed] if isinstance(packed, str) else packed:
                unparsed += item.split("\t")[2] == UNPARSED
        return {
            "source": self.source,
            "files": len(self.files),
            "parsed": len(self.files) - len(refused),
            "refused": len(refused),
            "refused_but_classified": sum(1 for entry in refused if entry.get("classified")),
            "unparsed_copies": unparsed,
            "ids": len(self.ids),
            "shared_ids": sum(1 for packed in self.ids.values() if not isinstance(packed, str)),
            "history_links": len(self.history),
            "amending_leg_titles": len(self.titles),
        }

    def save(self, path: Path) -> Path:
        payload = {
            "schema_version": SCHEMA_VERSION,
            "kind": "corpus-id-index",
            "source": self.source,
            "files": self.files,
            "ids": self.ids,
            "history": self.history,
            "works": self.works,
            "titles": self.titles,
        }
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
        return path

    @classmethod
    def load(cls, path: Path) -> "CorpusIds":
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            payload = json.load(handle)
        if payload.get("kind") != "corpus-id-index":
            raise ValueError(f"{path} is not a corpus id index")
        return cls(payload["files"], payload["ids"], payload["history"], payload.get("works"), payload.get("source", ""),
                   payload.get("titles"))

    @classmethod
    def build(cls, paths: list[Path], root: Path | None = None, manifest: Path | None = None,
              progress=None) -> "CorpusIds":
        """Index ``paths``. ``root`` makes the recorded paths relative;
        ``manifest`` (the corpus ``manifest.jsonl``) names works for history links."""

        files: list[dict] = []
        ids: dict = {}
        votes: dict[str, set[str]] = {}
        wanted_titles: set[str] = set()
        started = time.time()
        for number, path in enumerate(paths):
            path = Path(path)
            text = path.read_text(encoding="utf-8")
            relative = path.relative_to(root).as_posix() if root else path.name
            entry = {"path": relative, "work_id": work_id_of(path), "root_id": "", "title": "",
                     "kind": "", "status": "", "parsed": True, "refusal": None}
            tree = ET.fromstring(text)
            # The root's dates: assent (Acts), signature (secondary
            # legislation), first valid and as-at (AUDIT-5 item 6).
            entry["dates"] = {key: tree.get(attr) for key, attr in ROOT_DATES
                              if tree.get(attr) not in (None, "", "nulldate")}
            unvetted: set[str] = set()
            try:
                document = parse_instrument(text, relative, "pco")
            except UnknownMarkup as error:
                entry["parsed"] = False
                entry["refusal"] = str(error)
                document = None
                if error.reason == "unseen-markup":
                    # Ingest refuses the file. The index still classifies the
                    # ids outside the unseen markup by the checked rules.
                    try:
                        document = parse_instrument(text, relative, "pco", vocabulary=False)
                        unvetted = unvetted_ids(tree)
                        entry["classified"] = "outside-unseen-markup"
                    except UnknownMarkup:
                        document = None
            if document is not None:
                entry.update(root_id=document["id"], title=document["title"], kind=document["kind"],
                             status=document["status"])
                for target in document["targets"]:
                    if target["id"] in unvetted:
                        packed = _pack(number, target["kind"], UNPARSED, "unknown")
                    else:
                        packed = _pack(number, target["kind"], HOST if target.get("host", True) else NON_HOST,
                                       target["status"])
                    _add(ids, target["id"], packed)
                for item in document["non_targets"]:
                    if item["id"] in unvetted:
                        packed = _pack(number, item["kind"], UNPARSED, "unknown")
                    else:
                        packed = _pack(number, item["kind"], NON_TARGET, item.get("status", "live"))
                    _add(ids, item["id"], packed)
            else:
                entry.update(root_id=tree.get("id") or "", kind=local(tree.tag))
                for el in tree.iter():
                    if el.get("id"):
                        _add(ids, el.get("id"), _pack(number, local(el.tag), UNPARSED, "unknown"))
            for note in tree.iter():
                if local(note.tag) != "history-note":
                    continue
                found = note_identifiers(" ".join("".join(note.itertext()).split()))
                hrefs = [el.get("href") for el in note.iter() if local(el.tag) == "amending-provision" and el.get("href")]
                for href in hrefs:
                    votes.setdefault(href, set()).add(found[0] if len(found) == 1 else "")
                legs = [" ".join("".join(el.itertext()).split()) for el in note.iter() if local(el.tag) == "amending-leg"]
                if hrefs and not found and len(legs) == 1 and legs[0]:
                    wanted_titles.add(fold(legs[0]))
            files.append(entry)
            if progress is not None and number % 500 == 0:
                progress(f"{number} files, {len(ids)} ids, {time.time() - started:.0f}s")
        history = {href: next(iter(names)) for href, names in votes.items() if len(names) == 1 and "" not in names}
        works: dict[str, dict] = {}
        titled: dict[str, set[str]] = {}
        if manifest is not None:
            wanted = {identifier_work_id(identifier) for identifier in history.values()}
            with open(manifest, encoding="utf-8") as handle:
                for line in handle:
                    row = json.loads(line)
                    key = normal_work_id(row.get("work_id") or "")
                    if key in wanted:
                        works[key] = {"work_id": row["work_id"], "title": row.get("title"),
                                      "status": row.get("status")}
                    title = fold(row.get("title") or "")
                    if title and title in wanted_titles:
                        titled.setdefault(title, set()).add(key)
        titles = {title: sorted(found) for title, found in sorted(titled.items())}
        source = root.name if root else ""
        return cls(files, ids, history, works, source, titles)


def _add(ids: dict, ident: str, packed: str) -> None:
    if not ident:
        return
    current = ids.get(ident)
    if current is None:
        ids[ident] = packed
    elif isinstance(current, str):
        ids[ident] = [current, packed]
    else:
        current.append(packed)
