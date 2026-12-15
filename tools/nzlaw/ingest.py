"""Ingest PCO XML into normalized JSON.

``--source files`` reads local XML. ``--source api`` uses
``LegislationClient``, which requires ``NZ_LEGISLATION_API_KEY`` and does
not call the network until then. The API's XML format URL may answer
HTTP 202 to this client; that is reported and not retried.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

from nzlaw.fetch import (
    LegislationClient,
    choose_latest_version,
    xml_format_url,
)
from nzlaw.parse_xml import UnknownMarkup, local, parse_instrument, xml_lang


class IngestError(Exception):
    """Ingest refused to continue (for example, two inputs collide)."""


def instrument_path(document: dict, out_dir: Path) -> Path:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", document["id"]).strip("._") or "instrument"
    return out_dir / f"{name}.json"


def dump_instrument(document: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = instrument_path(document, out_dir)
    path.write_text(
        json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return path


def iter_xml_files(inputs: list[Path], recursive: bool = False) -> list[Path]:
    files: list[Path] = []
    for item in inputs:
        if item.is_dir():
            pattern = "**/*.xml" if recursive else "*.xml"
            files.extend(sorted(path for path in item.glob(pattern) if path.is_file()))
        else:
            files.append(item)
    return files


def _portable_path(path: Path) -> str:
    # The repository root comes first, so a file inside the repository gets
    # the same source_path whatever directory ingest is run from.
    resolved = path.resolve()
    roots = [Path(__file__).resolve().parents[2], Path.cwd().resolve()]
    for root in roots:
        try:
            return resolved.relative_to(root).as_posix()
        except ValueError:
            continue
    return path.name


def _refusal(path: Path, reason: str, message: str, ident: str | None = None, root: dict | None = None) -> dict:
    own = {"reason": reason, "elements": [], "attributes": [], "id": ident, "message": message}
    return {"file": _portable_path(path), **own, "reasons": [own], **(root or _root_of(None))}


def _root_of(text: str | None) -> dict:
    """The root element's kind, id and own ``xml:lang`` of a refused file,
    for its record in the canonical extract (queue 07 item 2); all None if
    the file is not well-formed."""

    try:
        root = ET.fromstring(text) if text is not None else None
    except ET.ParseError:
        root = None
    if root is None:
        return {"root": None, "root_id": None, "root_lang": None}
    return {"root": local(root.tag), "root_id": root.get("id") or None, "root_lang": xml_lang(root)}


def ingest_files(
    inputs: list[Path],
    out_dir: Path,
    classification: str | None = None,
    refusals: list[dict] | None = None,
    recursive: bool = False,
) -> list[Path]:
    """Normalize every XML file in ``inputs``.

    With ``refusals`` (a list), every file is read: a file the parser
    refuses (``UnknownMarkup``), XML that is not well formed, and a file
    that would overwrite another's JSON are each recorded there as ``file``,
    ``reason``, ``elements``, ``attributes``, ``id`` and ``message`` (the
    first reason) and ``reasons`` (every reason the file has, each with the
    same fields; AUDIT-5 item 2), and the run goes on (AUDIT-3 item 7).
    Without it, the first such file raises, as before.
    """

    written = []
    sources: dict[Path, Path] = {}
    for path in iter_xml_files(inputs, recursive):
        try:
            text = path.read_text(encoding="utf-8")
            document = parse_instrument(text, _portable_path(path), classification)
        except UnknownMarkup as error:
            if refusals is None:
                raise
            refusals.append({"file": _portable_path(path), **error.record(), **_root_of(text)})
            continue
        except (ET.ParseError, UnicodeDecodeError) as error:
            if refusals is None:
                raise
            refusals.append(_refusal(path, "not-well-formed", str(error)))
            continue
        target = instrument_path(document, out_dir)
        if target in sources:
            # Two inputs would write the same JSON file (the same root id,
            # an empty id, or ids that differ only in punctuation). The
            # second would silently replace the first.
            message = (
                f"{path} and {sources[target]} both normalize to {target.name} "
                f"(root id {document['id']!r}); refusing to overwrite one instrument with another"
            )
            if refusals is None:
                raise IngestError(message)
            refusals.append(_refusal(path, "collision", message, document["id"],
                                     {"root": document["kind"], "root_id": document["id"] or None,
                                      "root_lang": document.get("lang_attr")}))
            continue
        sources[target] = path
        written.append(dump_instrument(document, out_dir))
    return written


def refusal_summary(files_read: int, written: int, refusals: list[dict]) -> dict:
    """Counts for a corpus run: files read, normalized, refused, and how
    many refused files name each reason, element and attribute. A file
    with several reasons counts once under each of them."""

    by_reason: dict[str, int] = {}
    by_element: dict[str, int] = {}
    by_attribute: dict[str, int] = {}
    for row in refusals:
        reasons = row.get("reasons") or [row]
        for reason in sorted({item["reason"] for item in reasons}):
            by_reason[reason] = by_reason.get(reason, 0) + 1
        for name in sorted({name for item in reasons for name in item["elements"]}):
            by_element[name] = by_element.get(name, 0) + 1
        for name in sorted({name for item in reasons for name in item["attributes"]}):
            by_attribute[name] = by_attribute.get(name, 0) + 1
    return {
        "files_read": files_read,
        "normalized": written,
        "refused": len(refusals),
        "refused_by_reason": dict(sorted(by_reason.items())),
        "refused_files_by_element": dict(sorted(by_element.items(), key=lambda item: (-item[1], item[0]))),
        "refused_files_by_attribute": dict(sorted(by_attribute.items(), key=lambda item: (-item[1], item[0]))),
    }


def ingest_api_work(
    work_id: str,
    out_dir: Path,
    cache_dir: Path,
    client: LegislationClient | None = None,
    classification: str | None = None,
) -> Path:
    """Fetch the latest version of one work and parse its XML.

    ``client`` is injected by tests. The default client reads the key from
    the environment and uses the real transport.
    """

    if client is None:
        client = LegislationClient.from_env(cache_dir)
    # A document fetched from the API is PCO data, whatever its text says.
    classification = classification or "pco"
    listing = client.list_versions(work_id)
    chosen = choose_latest_version(listing.get("results") or [])
    version, xml = client.fetch_version_xml(chosen["version_id"])
    document = parse_instrument(
        xml,
        xml_format_url(version),
        classification,
        api={
            "work_id": version.get("work_id") or work_id,
            "version_id": version.get("version_id"),
            "legislation_status": version.get("legislation_status"),
            "xml_url": xml_format_url(version),
        },
    )
    return dump_instrument(document, out_dir)
