"""Incremental corpus runner (backlog B9).

Four stages, each skipped when its inputs and its code are unchanged:

1. ingest: every XML file, one at a time. The file's content hash (sha256),
   the ingest code's hash and the classification key a cache entry; a file
   whose key is unchanged and whose JSON is still there is not parsed again.
   (A stage's code hash covers the source of the nzlaw modules it runs:
   ``stage_modules``, listed in run.json.)
   Normalized JSON goes to ``WORK/norm/<version_id>.json`` (the file's name
   without ``.xml``), byte for byte what tools/ingest.py writes; refusals go
   to ``WORK/norm.refusals.json`` in tools/ingest.py's format, beside the
   folder, where tools/report.py finds them. A second file with a root id
   already seen is refused (``collision``), as tools/ingest.py does. JSON of
   versions that are gone is removed.
2. index: the global id index (``nzlaw.corpus.CorpusIds``) of every file,
   ``WORK/ids.json.gz``, rebuilt only when a file, the corpus manifest or the
   index code changed. Root ids are unique (step 1 refuses a second one);
   ids held by more than one file are counted, with those that are host
   targets in more than one file, and listed in ``WORK/shared-ids.json``.
3. generate (``lean=True``): each instrument's Lean data and check modules,
   one instrument in memory at a time, with the generator's own functions,
   into ``WORK/proj/Gen``. A file is written only when its bytes change, and
   the modules of instruments that are gone are removed. Skipped when the
   normalized JSON, the index and the generator code are unchanged and the
   Lean files on disk are still the ones it wrote.
4. prove (``lean=True``): each module in its own ``lean`` process, one at a
   time, killed past ``limit_mb`` of resident memory or ``timeout`` seconds
   (``guarded_run``: its wall time is the process's own, taken when it is
   reaped, and the guard does not hold up the next module; where ``ps``
   cannot read memory, each record says ``"memory_guard": "unavailable"``
   and the timeout alone applies):
   data modules, then check parts, then check modules, smallest first
   (the generator splits a large check module into parts). A module's proof
   key is the sha256 of its text, the proof keys of the Gen modules it
   imports, and the toolchain key (lean-toolchain, lake-manifest.json,
   lakefile.toml, NzLaw/Basic.lean and ``lean --version``). A module whose
   key has a recorded return code 0 and whose ``.olean`` is there is not
   proved again; the generator's code is not in the key, only the text it
   wrote. The ``.olean`` files of modules no longer generated are removed.

Each result is appended to a journal as it finishes (``WORK/ingest.jsonl``,
``WORK/proofs.jsonl``), so a run stopped by ``max_hours`` or ``batch``
resumes where it stopped. ``WORK/manifest.jsonl`` has one line per XML file
(version_id, sha256, code commit, counts); ``WORK/run.json`` has the run:
code commit, the code and toolchain keys, timings, sizes, counts, the
runner's own peak memory after each stage, the index's uniqueness check,
the Lean results, and the corpus manifest's works with no XML, out of scope
and logged as metadata.

Standard library only. Never runs two Lean processes at once. Structural
checks of published text, not legal advice. Not an official version.
"""

from __future__ import annotations

import ast
import gzip
import hashlib
import json
import os
import platform
import re
import resource
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from xml.etree import ElementTree as ET

from nzlaw import DISCLAIMER
from nzlaw.ingest import _portable_path, _refusal, _root_of, refusal_summary
from nzlaw.parse_xml import UnknownMarkup, parse_instrument

ROOT = Path(__file__).resolve().parents[2]
NZLAW = Path(__file__).resolve().parent
# Entry modules of each stage; a stage's code key covers their nzlaw import
# closure, the package's __init__ and this module's own source (``code_key``;
# this module's imports are not followed, so that a change to the generator
# does not make the ingest cache stale).
STAGE_MODULES = {
    "ingest": ("parse_xml", "ingest"),
    "index": ("corpus",),
    "generate": ("generate", "faults", "corpus"),
}
# What the Lean modules are checked against, besides their own text.
TOOLCHAIN_FILES = ("lean-toolchain", "lake-manifest.json", "lakefile.toml", "NzLaw/Basic.lean")
SKELETON = ("lakefile.toml", "lean-toolchain", "lake-manifest.json", "NzLaw.lean", "NzLaw/Basic.lean")
SLIM_KEYS = ("id", "kind", "title", "status", "classification", "targets", "non_targets")
IMPORT = re.compile(r"^import (Gen\.[A-Za-z0-9_.]+)\s*$", re.MULTILINE)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def key_of(*parts) -> str:
    return sha256_bytes(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def nzlaw_imports(source: str) -> set[str]:
    """The nzlaw modules a module's source imports, at any depth of the
    file (function-level imports included), read with ``ast``."""

    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[1] for alias in node.names if alias.name.startswith("nzlaw."))
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level == 0 and module.startswith("nzlaw."):
                found.add(module.split(".")[1])
            elif (node.level == 0 and module == "nzlaw") or (node.level == 1 and not module):
                found.update(alias.name for alias in node.names)  # names that are not modules are dropped below
            elif node.level == 1:
                found.add(module.split(".")[0])
    return found


def module_closure(names) -> list[str]:
    """The nzlaw modules ``names`` import, directly or not, and themselves,
    with the package's ``__init__``."""

    seen: set[str] = set()
    stack = list(names) + ["__init__"]
    while stack:
        name = stack.pop()
        path = NZLAW / f"{name}.py"
        if name in seen or not path.is_file():
            continue
        seen.add(name)
        stack.extend(nzlaw_imports(path.read_text(encoding="utf-8")))
    return sorted(seen)


def stage_modules(stage: str) -> list[str]:
    """The nzlaw modules whose source keys a stage: the import closure of its
    entry modules (``STAGE_MODULES``), and this module."""

    return sorted(set(module_closure(STAGE_MODULES[stage])) | {"runner"})


def code_key(stage: str) -> str:
    """The sha256 of the source of a stage's modules (``stage_modules``)."""

    return key_of(stage, [(name, sha256_file(NZLAW / f"{name}.py")) for name in stage_modules(stage)])


def code_commit() -> dict:
    """The checkout's commit and whether tools/ has uncommitted changes."""

    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()

    return {"commit": git("rev-parse", "HEAD") or None,
            "tools_dirty": bool(git("status", "--porcelain", "--", "tools"))}


def version_id_of(path: Path) -> str:
    return Path(path).name[:-4] if Path(path).name.endswith(".xml") else Path(path).name


def xml_files(xml_dir: Path) -> list[Path]:
    return sorted(path for path in Path(xml_dir).rglob("*.xml") if path.is_file())


def read_journal(path: Path, key: str) -> dict[str, dict]:
    """The last line for each ``key`` value of a JSON-lines journal."""

    found: dict[str, dict] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                found[row[key]] = row
    return found


def write_jsonl(path: Path, rows: list[dict]) -> None:
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    temporary.replace(path)


def corpus_manifest(path: Path | None) -> dict[str, dict]:
    """The corpus manifest (``manifest.jsonl``) by version_id, if given."""

    rows: dict[str, dict] = {}
    if path is not None:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                rows[row.get("version_id") or row.get("work_id") or ""] = row
    return rows


def out_of_scope(manifest: dict[str, dict], present: set[str]) -> dict:
    """The manifest's works with no XML file here, by group and status:
    metadata only (backlog B9: agency-drafted secondary legislation is
    published as HTML and PDF only, and is out of scope)."""

    by_group: dict[str, dict[str, int]] = {}
    in_force_without_xml = []
    tilde = 0
    for version_id, row in manifest.items():
        if version_id in present:
            continue
        group, status = row.get("group") or "unknown", row.get("status") or "unknown"
        by_group.setdefault(group, {})[status] = by_group.setdefault(group, {}).get(status, 0) + 1
        tilde += "~" in version_id
        if status == "in_force" and group != "secondary-legislation-agency-drafted":
            in_force_without_xml.append({"version_id": version_id, "title": row.get("title"), "group": group})
    return {
        "works_listed": len(manifest),
        "with_an_xml_file_here": len(present & set(manifest)),
        "without_an_xml_file_here_by_group_and_status": {group: dict(sorted(found.items()))
                                                         for group, found in sorted(by_group.items())},
        "version_ids_with_a_tilde": tilde,
        "in_force_without_xml_other_than_agency_drafted": sorted(in_force_without_xml,
                                                                 key=lambda row: row["version_id"]),
        "note": "Works the corpus manifest lists that have no XML file here: repealed and revoked works, works "
                "not yet in force, and agency-drafted secondary legislation (HTML and PDF only). Out of scope; "
                "logged as metadata.",
    }


def document_counts(document: dict) -> dict:
    refs = document.get("refs", [])
    return {
        "provisions": len(document.get("provisions", [])),
        "non_host_provisions": len(document.get("non_host_provisions", [])),
        "targets": len(document.get("targets", [])),
        "non_targets": len(document.get("non_targets", [])),
        "references": len(refs),
        "host_references": sum(1 for ref in refs if ref.get("host")),
        "history_notes": len(document.get("notes", [])),
    }


class Runner:
    def __init__(self, xml_dir: Path, work: Path, classification: str | None = "pco", manifest: Path | None = None,
                 log=print):
        self.xml_dir, self.work = Path(xml_dir), Path(work)
        self.classification, self.manifest_path, self.log = classification, manifest, log
        self.norm = self.work / "norm"
        self.proj = self.work / "proj"
        self.commit = code_commit()
        self.keys = {stage: code_key(stage) for stage in STAGE_MODULES}
        self.run: dict = {
            "kind": "corpus-run",
            "disclaimer": DISCLAIMER,
            "code": self.commit,
            "keys": dict(self.keys),
            "keyed_modules": {stage: stage_modules(stage) for stage in STAGE_MODULES},
            "python": platform.python_version(),
            "platform": f"{sys.platform}-{platform.machine()}",
            "stages": {},
        }

    # -- 1. ingest ---------------------------------------------------------

    def ingest(self, batch: int | None = None) -> dict:
        started = time.time()
        self.norm.mkdir(parents=True, exist_ok=True)
        journal_path = self.work / "ingest.jsonl"
        journal = read_journal(journal_path, "version_id")
        listed = corpus_manifest(self.manifest_path)
        files = xml_files(self.xml_dir)
        # ``bases``: each file's own result, as the journal keeps it;
        # ``rows``: after the root-id check across files, done on every run
        # so that removing one of two files with one root id frees the other.
        rows, bases, refusals, roots = [], [], [], {}
        parsed = cached = 0
        stopped = None
        for path in files:
            version_id = version_id_of(path)
            data = path.read_bytes()
            xml_sha = sha256_bytes(data)
            key = key_of(xml_sha, self.keys["ingest"], self.classification)
            previous = journal.get(version_id)
            target = self.norm / f"{version_id}.json"
            reuse = (previous is not None and previous["ingest_key"] == key
                     and (previous["status"] == "refused"
                          or (target.is_file() and target.stat().st_size == previous["json_bytes"])))
            if not reuse and batch is not None and parsed >= batch:
                stopped = version_id
                break
            if reuse:
                base = dict(previous, file=path.relative_to(self.xml_dir).as_posix())  # it may have moved
                cached += 1
            else:
                base = self._ingest_one(path, data, version_id, xml_sha, key, target)
                parsed += 1
                with open(journal_path, "a", encoding="utf-8") as handle:
                    handle.write(json.dumps(base, ensure_ascii=False, sort_keys=True) + "\n")
            bases.append(base)
            row = dict(base, cached=reuse, seconds=0.0 if reuse else base["seconds"])
            # A root id already seen: refused, as tools/ingest.py does.
            if row["status"] == "normalized" and row["root_id"] in roots:
                message = (f"{row['file']} and {roots[row['root_id']]} have the same root id {row['root_id']!r}; "
                           "refusing to keep two instruments with one id")
                target.unlink(missing_ok=True)
                refusal = _refusal(path, "collision", message, row["root_id"],
                                   {"root": row["kind"], "root_id": row["root_id"], "root_lang": None})
                row = dict(row, status="refused", refusal=refusal, json=None, json_bytes=0, json_sha256=None)
            if row["status"] == "normalized":
                roots[row["root_id"]] = row["file"]
            else:
                refusals.append(row["refusal"])
            listing = listed.get(version_id)
            row["corpus_manifest"] = ("no manifest" if not listed else "not listed" if listing is None
                                      else "sha256 matches" if listing.get("sha256") == xml_sha
                                      else "sha256 differs" if listing.get("sha256") else "no sha256 listed")
            rows.append(row)
        present = {row["version_id"] for row in rows}
        removed = 0
        if stopped is None:
            # JSON of versions that are gone, or that are now refused.
            keep = {row["json"] for row in rows if row["status"] == "normalized"}
            for path in self.norm.glob("*.json"):
                if path.name not in keep:
                    path.unlink()
                    removed += 1
            for path in self.norm.glob("*.json.tmp"):  # left by a run that was stopped while writing
                path.unlink()
            write_jsonl(journal_path, bases)
        summary = refusal_summary(len(rows), sum(row["status"] == "normalized" for row in rows), refusals)
        (self.work / "norm.refusals.json").write_text(
            json.dumps({"kind": "ingest-refusals", "summary": summary, "refusals": refusals}, ensure_ascii=False,
                       indent=1) + "\n", encoding="utf-8")
        manifest_rows = [{
            "version_id": row["version_id"], "file": row["file"], "bytes": row["bytes"], "sha256": row["xml_sha256"],
            "code_commit": self.commit["commit"], "ingest_key": row["ingest_key"], "status": row["status"],
            "root_id": row.get("root_id"), "root": row.get("kind"), "title": row.get("title"),
            "classification": row.get("classification"), "json": row.get("json"),
            "json_bytes": row.get("json_bytes"), "json_sha256": row.get("json_sha256"), "counts": row.get("counts"),
            "corpus_manifest": row["corpus_manifest"],
        } for row in rows]
        write_jsonl(self.work / "manifest.jsonl", manifest_rows)
        roots_census: dict[str, int] = {}
        for row in rows:
            roots_census[row.get("kind") or "none"] = roots_census.get(row.get("kind") or "none", 0) + 1
        result = {
            "seconds": round(time.time() - started, 1),
            "files": len(files),
            "read": len(rows),
            "parsed": parsed,
            "cached": cached,
            "normalized": summary["normalized"],
            "refused": summary["refused"],
            "refused_by_reason": summary["refused_by_reason"],
            "removed_json": removed,
            "xml_bytes": sum(row["bytes"] for row in rows),
            "json_bytes": sum(row.get("json_bytes") or 0 for row in rows),
            "root_elements": dict(sorted(roots_census.items())),
            "corpus_manifest": {name: sum(row["corpus_manifest"] == name for row in rows)
                                for name in sorted({row["corpus_manifest"] for row in rows})},
            "stopped_before": stopped,
        }
        if listed:
            result["out_of_scope"] = out_of_scope(listed, present)
        result["runner_peak_rss_mb_so_far"] = runner_peak_rss_mb()
        self.rows = rows
        self.run["stages"]["ingest"] = result
        self.log(f"ingest: {parsed} parsed, {cached} cached, {summary['refused']} refused, {removed} removed, "
                 f"{result['seconds']} s")
        return result

    def _ingest_one(self, path: Path, data: bytes, version_id: str, xml_sha: str, key: str, target: Path) -> dict:
        started = time.time()
        row = {"version_id": version_id, "file": path.relative_to(self.xml_dir).as_posix(), "bytes": len(data),
               "xml_sha256": xml_sha, "ingest_key": key, "cached": False}
        text = None
        try:
            text = data.decode("utf-8")
            document = parse_instrument(text, _portable_path(path), self.classification)
        except UnknownMarkup as error:
            refusal = {"file": _portable_path(path), **error.record(), **_root_of(text)}
            return dict(row, status="refused", refusal=refusal, root_id=refusal.get("root_id"),
                        kind=refusal.get("root"), json=None, json_bytes=0, json_sha256=None,
                        seconds=round(time.time() - started, 3))
        except (ET.ParseError, UnicodeDecodeError) as error:
            refusal = _refusal(path, "not-well-formed", str(error))
            return dict(row, status="refused", refusal=refusal, root_id=None, kind=None, json=None, json_bytes=0,
                        json_sha256=None, seconds=round(time.time() - started, 3))
        # As nzlaw.ingest.dump_instrument writes it; written whole or not at all.
        payload = (json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
        temporary = target.with_name(target.name + ".tmp")
        temporary.write_bytes(payload)
        temporary.replace(target)
        return dict(row, status="normalized", root_id=document["id"], kind=document["kind"], title=document["title"],
                    classification=document.get("classification"), json=target.name, json_bytes=len(payload),
                    json_sha256=sha256_bytes(payload), counts=document_counts(document),
                    seconds=round(time.time() - started, 3))

    # -- 2. index ----------------------------------------------------------

    def index(self) -> dict:
        from nzlaw.corpus import CorpusIds

        started = time.time()
        path = self.work / "ids.json.gz"
        manifest_sha = sha256_file(self.manifest_path) if self.manifest_path else None
        # The index records each file's path and place in the list, so both
        # are in its key (``self.rows`` is in path order).
        key = key_of([(row["file"], row["xml_sha256"]) for row in self.rows], self.keys["index"], manifest_sha)
        previous = self._previous_stage("index")
        if previous and previous.get("key") == key and previous.get("content_sha256") and path.is_file():
            result = dict(previous, rebuilt=False, seconds=round(time.time() - started, 1),
                          runner_peak_rss_mb_so_far=runner_peak_rss_mb())
            self.run["stages"]["index"] = result
            self.log(f"index: unchanged ({result['stats']['ids']} ids)")
            return result
        # Gone until rebuilt, so that a run stopped half way cannot leave an
        # index that a later run takes for current.
        path.unlink(missing_ok=True)
        corpus = CorpusIds.build([self.xml_dir / row["file"] for row in self.rows], root=self.xml_dir,
                                 manifest=self.manifest_path)
        corpus.save(path)
        # The index's content, without the gzip header's time: what the
        # generate stage's key reads, so a rebuild that changes nothing
        # (a comment added to a file) leaves the Lean modules alone.
        with gzip.open(path, "rb") as handle:
            content = sha256_bytes(handle.read())
        shared = corpus.shared()
        clashes = {ident: holders for ident, holders in shared.items()
                   if len({holder["instrument"] for holder in holders if holder["class"] == "host"}) > 1}
        (self.work / "shared-ids.json").write_text(json.dumps({
            "note": "Ids held by more than one corpus file, with every holder. A host clash is an id that two or "
                    "more instruments hold as a host target. Structural checks of published text, not legal advice.",
            "shared_ids": len(shared), "host_clashes": sorted(clashes),
            "holders": {ident: shared[ident] for ident in sorted(shared)},
        }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        roots = [entry["root_id"] for entry in corpus.files if entry["root_id"]]
        result = {
            "key": key,
            "content_sha256": content,
            "rebuilt": True,
            "seconds": round(time.time() - started, 1),
            "bytes": path.stat().st_size,
            "stats": corpus.stats(),
            "uniqueness": {
                "root_ids": len(roots),
                "root_ids_in_more_than_one_file": len(roots) - len(set(roots)),
                "ids_in_more_than_one_file": len(shared),
                "ids_that_are_host_targets_in_more_than_one_file": len(clashes),
                "ids_with_a_tilde": sum(1 for ident in corpus.ids if "~" in ident),
            },
            "runner_peak_rss_mb_so_far": runner_peak_rss_mb(),
        }
        self.run["stages"]["index"] = result
        self.log(f"index: rebuilt, {result['stats']['ids']} ids, {len(shared)} shared, {result['seconds']} s")
        return result

    def _previous_stage(self, name: str) -> dict | None:
        path = self.work / "run.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8")).get("stages", {}).get(name)

    # -- 3. generate -------------------------------------------------------

    def generate(self) -> dict:
        from nzlaw import generate as G
        from nzlaw.corpus import CorpusIds
        from nzlaw.faults import CorpusIndex, host_targets, lean_ext_refs, resolve_instrument

        started = time.time()
        modules_path = self.work / "modules.json"
        normalized = [row for row in self.rows if row["status"] == "normalized"]
        key = key_of(sorted((row["json"], row["json_sha256"]) for row in normalized),
                     self.run["stages"]["index"]["content_sha256"], self.keys["generate"],
                     (G.PROV_CHUNK, G.REF_CHUNK, G.REF_CHUNKS_PER_MODULE))
        previous = self._previous_stage("generate")
        # Skipped only if the Lean files on disk are still the ones written
        # (a module deleted or edited by hand is written again).
        if (previous and previous.get("key") == key and modules_path.is_file()
                and previous.get("files_digest") == self._gen_digest()):
            result = dict(previous, regenerated=False, written=0, removed=0,
                          seconds=round(time.time() - started, 1), runner_peak_rss_mb_so_far=runner_peak_rss_mb())
            self.run["stages"]["generate"] = result
            self.log("generate: unchanged")
            return result
        # Gone until every module is written: a run stopped half way is
        # generated again, not taken for finished.
        modules_path.unlink(missing_ok=True)
        self._skeleton()
        paths = [self.norm / row["json"] for row in normalized]
        slim = []
        for path in paths:
            document = json.loads(path.read_text(encoding="utf-8"))
            slim.append({name: document.get(name) for name in SLIM_KEYS})
        G.check_unique_names(slim)
        index = CorpusIndex.build(slim, CorpusIds.load(self.work / "ids.json.gz"))
        del slim
        written = unchanged = 0
        keep: set[Path] = set()
        modules = []

        def put(relative: str, content: str) -> int:
            nonlocal written, unchanged
            target = self.proj / f"{relative}.lean"
            data = content.encode("utf-8")
            keep.add(target)
            if target.is_file() and target.read_bytes() == data:
                unchanged += 1
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                written += 1
            return len(data)

        for path in paths:
            instrument = json.loads(path.read_text(encoding="utf-8"))
            resolved = resolve_instrument(instrument, index)
            module = G.module_name(instrument["id"])
            header = G._header([instrument])
            data_bytes = put(f"Gen/Data/{module}", header + G.emit_data(instrument, G.PROV_CHUNK))
            parts, check_bytes = [], 0
            for lean_module, text in G.emit_check_modules(instrument, resolved, G.PROV_CHUNK, G.REF_CHUNK,
                                                          G.REF_CHUNKS_PER_MODULE):
                check_bytes += put(lean_module.replace(".", "/"), header + text)
                if lean_module != G.check_module(instrument["id"]):
                    parts.append(lean_module.rsplit(".", 1)[1])
            exts = lean_ext_refs(resolved)
            modules.append({
                "id": instrument["id"], "kind": instrument["kind"], "title": instrument["title"], "module": module,
                "rows": len(host_targets(instrument)), "int_refs": len(resolved["int_refs"]), "ext_refs": len(exts),
                "imports": sorted({ref["instr_target"] for ref in exts} - {instrument["id"]}),
                "data_bytes": data_bytes, "check_bytes": check_bytes, "check_parts": parts,
            })
        removed = 0
        gen = self.proj / "Gen"
        for stale in sorted(gen.rglob("*.lean")) if gen.is_dir() else []:
            if stale not in keep:
                stale.unlink()
                removed += 1
        modules_path.write_text(json.dumps(modules, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        result = {
            "key": key, "regenerated": True, "seconds": round(time.time() - started, 1),
            "instruments": len(modules), "modules": len(keep), "written": written, "unchanged": unchanged,
            "removed": removed, "lean_bytes": sum(path.stat().st_size for path in keep),
            "files_digest": self._gen_digest(),
            "claims": {"IntRef": sum(row["int_refs"] for row in modules),
                       "ExtRef": sum(row["ext_refs"] for row in modules)},
            "runner_peak_rss_mb_so_far": runner_peak_rss_mb(),
        }
        self.run["stages"]["generate"] = result
        self.log(f"generate: {written} written, {unchanged} unchanged, {removed} removed, {result['seconds']} s")
        return result

    def _gen_digest(self) -> str:
        """The sha256 of every Gen module's path and text on disk."""

        gen = self.proj / "Gen"
        return key_of(sorted((path.relative_to(self.proj).as_posix(), sha256_file(path))
                             for path in gen.rglob("*.lean")) if gen.is_dir() else [])

    def _skeleton(self) -> None:
        for name in SKELETON:
            source, target = ROOT / name, self.proj / name
            if source.is_file() and not (target.is_file() and target.read_bytes() == source.read_bytes()):
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)

    # -- 4. prove ----------------------------------------------------------

    def jobs(self) -> list[tuple[str, dict, str]]:
        """(kind, census row, module path below proj): data modules, then
        check parts, then check modules, smallest first."""

        rows = json.loads((self.work / "modules.json").read_text(encoding="utf-8"))
        jobs = [("data", row, f"Gen/Data/{row['module']}") for row in sorted(rows, key=lambda r: r["data_bytes"])]
        for row in sorted(rows, key=lambda r: r["check_bytes"]):
            jobs += [("check-part", row, f"Gen/Check/{row['module']}/{part}") for part in row["check_parts"]]
        jobs += [("check", row, f"Gen/Check/{row['module']}") for row in sorted(rows, key=lambda r: r["check_bytes"])]
        return jobs

    def toolchain_key(self, lean_version: str) -> str:
        return key_of([(name, sha256_file(ROOT / name)) for name in TOOLCHAIN_FILES if (ROOT / name).is_file()],
                      lean_version)

    def prove(self, limit_mb: int = 6144, timeout: int = 1800, max_hours: float | None = None,
              batch: int | None = None) -> dict:
        started = time.time()
        self._skeleton()
        lean = LeanProcess(self.proj, limit_mb, timeout)
        toolchain = self.toolchain_key(lean.version)
        journal_path = self.work / "proofs.jsonl"
        journal = read_journal(journal_path, "path")
        out = self.proj / ".lake" / "build" / "lib" / "lean"
        logs = self.work / "logs"
        logs.mkdir(exist_ok=True)
        keys: dict[str, str | None] = {}
        latest: dict[str, dict] = {}
        proved = cached = failed = unguarded = 0
        stopped = None
        jobs = self.jobs()
        for number, (kind, row, relative) in enumerate(jobs):
            text = (self.proj / f"{relative}.lean").read_bytes()
            imports = [name.replace(".", "/") for name in IMPORT.findall(text.decode("utf-8"))]
            missing = [name for name in imports if keys.get(name) is None]
            if missing:
                keys[relative] = None
                latest[relative] = {"path": relative, "rc": None, "skipped": f"import not proved: {missing[0]}"}
                failed += 1
                continue
            key = key_of(toolchain, sha256_bytes(text), sorted((name, keys[name]) for name in imports))
            previous = journal.get(relative)
            if (previous and previous.get("key") == key and previous.get("rc") == 0
                    and (out / f"{relative}.olean").is_file()):
                keys[relative] = key
                latest[relative] = previous
                cached += 1
                continue
            if (max_hours is not None and time.time() - started > max_hours * 3600) or (
                    batch is not None and proved >= batch):
                stopped = {"next_job": number, "of": len(jobs), "path": relative}
                break
            label = relative.replace("/", "_")
            result = lean.run(self.proj / f"{relative}.lean", out / f"{relative}.olean", logs / f"{label}.txt")
            if result.get("memory_guard") == "unavailable":
                if not unguarded:
                    self.log(f"prove: memory guard unavailable ({result.get('memory_guard_error')}): lean runs "
                             f"with the {timeout} s timeout only, not killed past {limit_mb} MB")
                unguarded += 1
            record = {"path": relative, "kind": kind, "id": row["id"], "title": row["title"], "key": key,
                      "bytes": len(text), **result}
            with open(journal_path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            latest[relative] = record
            proved += 1
            if result["rc"] == 0:
                keys[relative] = key
                (logs / f"{label}.txt").unlink(missing_ok=True)
            else:
                keys[relative] = None
                failed += 1
                self.log(f"prove: {relative} rc={result['rc']} {result.get('killed') or ''}")
        stale = 0
        if stopped is None:
            write_jsonl(journal_path, [latest[path] for path in sorted(latest) if "key" in latest[path]])
            # The .olean and .ilean of modules that are no longer generated.
            built = {out / f"{relative}{suffix}" for _, _, relative in jobs for suffix in (".olean", ".ilean")}
            for path in sorted((out / "Gen").rglob("*")) if (out / "Gen").is_dir() else []:
                if path.suffix in (".olean", ".ilean") and path not in built:
                    path.unlink()
                    stale += 1
        ran = [record for record in latest.values() if record.get("wall_s") is not None]
        result = {
            "seconds": round(time.time() - started, 1),
            "toolchain_key": toolchain,
            "lean": lean.version,
            "limit_mb": limit_mb,
            "timeout_s": timeout,
            "modules": len(jobs),
            "proved_now": proved,
            "cached": cached,
            "not_proved": failed,
            "rc_0": sum(record.get("rc") == 0 for record in latest.values()),
            "max_peak_rss_mb": max((record.get("peak_rss_mb", 0) for record in ran), default=0),
            "largest": sorted(({"path": record["path"], "peak_rss_mb": record.get("peak_rss_mb"),
                                "wall_s": record.get("wall_s"), "bytes": record.get("bytes")} for record in ran),
                              key=lambda item: -(item["peak_rss_mb"] or 0))[:5],
            "wall_s_recorded": round(sum(record.get("wall_s") or 0 for record in ran), 1),
            # Lean processes this run with no memory reading, so with the
            # timeout as their only guard (``guarded_run``).
            "memory_guard_unavailable": unguarded,
            "olean_bytes": sum(path.stat().st_size for path in out.rglob("*.olean")) if out.is_dir() else 0,
            "stale_build_files_removed": stale,
            "stopped": stopped,
            "runner_peak_rss_mb_so_far": runner_peak_rss_mb(),
        }
        self.run["stages"]["prove"] = result
        self.log(f"prove: {proved} proved, {cached} cached, {failed} not proved, {result['seconds']} s")
        return result

    def finish(self) -> Path:
        path = self.work / "run.json"
        self.run["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        path.write_text(json.dumps(self.run, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return path


POLL_S = 0.2


class MonitorUnavailable(RuntimeError):
    """A running process's memory cannot be read here: ``ps`` is missing or
    denied, or gives no figure even for the runner's own process."""


def _ps_rss_kb(pid: int) -> tuple[int | None, str]:
    """``ps``'s resident memory figure for ``pid`` in KiB, or None and why not."""

    try:
        done = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True)
    except OSError as error:  # PermissionError where a sandbox denies ps; FileNotFoundError where there is none
        return None, f"ps could not be run: {type(error).__name__}: {error}"
    out = done.stdout.strip()
    if out.isdigit():
        return int(out), ""
    detail = done.stderr.strip()[:200]
    return None, f"ps gave no figure (exit {done.returncode}{': ' + detail if detail else ''})"


def rss_kb(pid: int) -> int:
    """A process's resident memory in KiB, from ``ps``; 0 once it is gone.

    When ``ps`` gives no figure for ``pid``, it asks again for this process,
    which is surely running: a figure for it means ``pid`` is gone (0);
    none means memory cannot be read here, and ``MonitorUnavailable`` says
    so. Before queue 13 a denied ``ps`` raised ``PermissionError`` inside
    the guard thread, which ended it, and with it the timeout (Astra 12,
    docs/astra/B12-CROSSCHECK.md); and a ``ps`` that gave no figure read as
    0, which would have turned the memory guard off without a word."""

    kb, problem = _ps_rss_kb(pid)
    if kb is not None:
        return kb
    if pid != os.getpid() and _ps_rss_kb(os.getpid())[0] is not None:
        return 0
    raise MonitorUnavailable(problem)


def guarded_run(cmd: list[str], cwd: Path, env: dict | None, log: Path, limit_mb: int, timeout: float,
                poll: float = POLL_S) -> dict:
    """Run ``cmd`` with its output in ``log``, killed past ``limit_mb`` of
    resident memory (polled every ``poll`` seconds) or ``timeout`` seconds.

    The wall time is taken when the process is reaped, and the guard thread
    wakes as soon as it is (``Event.wait``). Before B9 part 2 the guard slept
    (``time.sleep``) and the wall time was taken after joining it, so every
    run lasted at least one poll; on macOS a 0.2 s sleep often lasted 0.3 s
    or more, and a module that ran for 0.12 s was recorded at 0.4 s, which
    over the corpus's 17,796 modules is most of an hour. Only the main thread
    reaps the process (``os.wait4``, which gives its own peak memory and CPU
    time); the guard sends SIGKILL with ``os.kill`` while it is not done, and
    ``killed`` is set only when that signal is what ended the process.

    When memory cannot be read (``MonitorUnavailable``), the guard stops
    polling it and goes on checking the time, so the timeout still kills;
    the result says ``"memory_guard": "unavailable"`` with the reason in
    ``memory_guard_error``, and ``peak_polled_mb`` is None. ``peak_rss_mb``
    needs no ``ps``: it comes from ``os.wait4``. Otherwise
    ``"memory_guard": "on"``. A kill the system refuses is recorded in
    ``kill_error``.
    """

    start = time.monotonic()
    peak_polled, reason, memory_error, kill_error = 0, None, None, None
    with open(log, "w", encoding="utf-8") as handle:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=handle, stderr=subprocess.STDOUT)
        done = threading.Event()

        def guard() -> None:
            nonlocal peak_polled, reason, memory_error, kill_error
            while not done.is_set():
                over = False
                if memory_error is None:
                    try:
                        kb = rss_kb(proc.pid)
                    except MonitorUnavailable as error:
                        memory_error = str(error)  # from here on, the timeout alone
                    else:
                        peak_polled = max(peak_polled, kb)
                        over = kb > limit_mb * 1024
                if over or time.monotonic() - start > timeout:
                    if not done.is_set():
                        reason = "memory-guard" if over else "timeout"
                        try:
                            os.kill(proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        except OSError as error:
                            kill_error = f"{type(error).__name__}: {error}"
                    return
                done.wait(poll)

        thread = threading.Thread(target=guard, daemon=True)
        thread.start()
        _, status, usage = os.wait4(proc.pid, 0)
        wall = time.monotonic() - start
        proc.returncode = os.waitstatus_to_exitcode(status)  # reaped here, not by Popen
        done.set()
        thread.join()
    signalled = os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL
    scale = 1 if sys.platform == "darwin" else 1024  # ru_maxrss: bytes on macOS, KiB on Linux
    result = {
        "rc": proc.returncode,
        "killed": reason if signalled else None,
        "wall_s": round(wall, 2),
        "peak_rss_mb": round(usage.ru_maxrss * scale / (1024 * 1024)),
        "peak_polled_mb": None if memory_error else round(peak_polled / 1024),
        "cpu_s": round(usage.ru_utime + usage.ru_stime, 2),
        "memory_guard": "unavailable" if memory_error else "on",
    }
    if memory_error:
        result["memory_guard_error"] = memory_error
    if kill_error:
        result["kill_error"] = kill_error
    return result


def runner_peak_rss_mb() -> int:
    """This process's peak resident memory so far, in MB."""

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024)


class LeanProcess:
    """One ``lean`` process at a time, through ``guarded_run``: killed past
    ``limit_mb`` of resident memory (polled every 0.2 s; where memory cannot
    be read, the result says so and the timeout alone applies) or
    ``timeout`` seconds; peak memory and CPU time from ``os.wait4``."""

    def __init__(self, proj: Path, limit_mb: int, timeout: int):
        self.proj, self.limit_mb, self.timeout = proj, limit_mb, timeout
        subprocess.run(["lake", "build", "NzLaw.Basic"], cwd=proj, check=True, capture_output=True)
        self.env = dict(os.environ)
        self.env["LEAN_PATH"] = subprocess.run(["lake", "env", "printenv", "LEAN_PATH"], cwd=proj, check=True,
                                               capture_output=True, text=True).stdout.strip()
        prefix = subprocess.run(["lean", "--print-prefix"], cwd=proj, check=True, capture_output=True,
                                text=True).stdout.strip()
        self.lean = str(Path(prefix) / "bin" / "lean")
        self.version = subprocess.run([self.lean, "--version"], cwd=proj, check=True, capture_output=True,
                                      text=True).stdout.strip()

    def run(self, src: Path, olean: Path, log: Path) -> dict:
        olean.parent.mkdir(parents=True, exist_ok=True)
        cmd = [self.lean, f"--root={self.proj}", "-o", str(olean), "-i", str(olean.with_suffix(".ilean")), str(src)]
        result = guarded_run(cmd, self.proj, self.env, log, self.limit_mb, self.timeout)
        text = log.read_text(encoding="utf-8", errors="replace")
        return dict(result, errors=[line for line in text.splitlines() if "error" in line][:5])
