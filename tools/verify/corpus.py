"""Shared IO for independent, offline checks. One input document at a time."""
import hashlib
import json
import resource
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.parsers import expat

NOTICE = "Structural checks only, never legal advice."


def dump(path, data, compact=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as out:
        options = dict(separators=(",", ":")) if compact else dict(indent=2)
        json.dump(dict(notice=NOTICE, **data), out, ensure_ascii=False, **options)
        out.write("\n")


def peak_bytes():
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss if sys.platform == "darwin" else rss * 1024


def records(corpus):
    with (corpus / "manifest.jsonl").open(encoding="utf-8") as rows:
        for line in rows:
            yield json.loads(line)


def inputs(corpus):
    files = sorted((corpus / "xml").rglob("*.xml"))
    if not files or len(files) != len(set(p.stem for p in files)):
        raise ValueError("missing XML or duplicate version names")
    return files


def error_row(path, error):
    # Replay to recover the innermost open element at the parse error.
    stack = []
    parser = expat.ParserCreate(namespace_separator="}")
    parser.StartElementHandler = lambda name, attrs: stack.append(name)
    parser.EndElementHandler = lambda name: stack.pop()
    try:
        with path.open("rb") as xml:
            parser.ParseFile(xml)
    except (OSError, expat.ExpatError):
        pass
    return dict(file=str(path), error=str(error), element=stack[-1] if stack else "undetermined")


def word_markers(root, counts):
    """Audit raw marker contents separately from any decision about host scope."""
    inserted = set(root.iter("insertwords"))
    enclosing = {"amend", "amend.in", "quote", "quote.in", "schedule.amendments"}
    nested = {child for tag in enclosing for parent in root.iter(tag)
              for child in parent.iter("insertwords")}
    struck = list(root.iter("struckoutwords"))
    counts.update(insertwords=len(inserted), inside_amend_or_quote=len(nested),
                  struckoutwords=len(struck),
                  struck_with_children=sum(bool(len(n)) for n in struck),
                  struck_with_text=sum(bool("".join(n.itertext()).strip()) for n in struck))


def preflight(corpus, files):
    expected, unavailable, stats = {}, [], Counter()
    for r in records(corpus):
        stats[(r["group"], r["status"])] += 1
        if r["xml_path"]:
            expected[r["version_id"]] = r
        elif r["fetch_state"] == "http_404":
            unavailable.append(dict(work_id=r["work_id"], title=r["title"],
                                    reason="XML unavailable (HTTP 404)", status=r["status"]))
    errors, differences, markers = [], [], Counter()
    for path in files:
        item = expected.pop(path.stem, None)
        try:
            raw = path.read_bytes()
            if not item or item["sha256"] != hashlib.sha256(raw).hexdigest():
                differences.append(str(path))
            root = ET.fromstring(raw)
            if b"insertwords" in raw or b"struckoutwords" in raw:
                word_markers(root, markers)
            del root
        except (ET.ParseError, OSError, LookupError, ValueError) as exc:
            errors.append(error_row(path, exc))
    return dict(files=len(files), groups=dict(Counter(p.parent.name for p in files)),
                word_markers=markers, manifest_works=sum(stats.values()), unavailable=unavailable, errors=errors,
                unexpected_or_changed=differences, missing_downloads=sorted(expected))


def pages(directory, name, rows, limit=900000):
    """Write small, individually readable JSON pages with deterministic boundaries."""
    current, size, files = [], 0, []
    def flush():
        path = directory / f"{name}-{len(files) + 1:03d}.json"
        dump(path, dict(rows=current), compact=True)
        files.append(path.name)
        current.clear()
    for row in rows:
        width = len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode()) + 1
        if current and size + width > limit:
            flush()
            size = 0
        current.append(row)
        size += width
    if current:
        flush()
    return files


def compare_reports(fresh, saved, prefix):
    """Compare one report family, including unexpected or missing pages."""
    def members(folder):
        return {p.name for p in folder.glob(prefix + "-*.json")} | {prefix + ".json"}
    if members(fresh) != members(saved):
        raise ValueError("Page set changed for " + prefix)
    for name in sorted(members(fresh)):
        payload = (fresh / name).read_bytes()
        if len(payload) >= 1_000_000 or (saved / name).read_bytes() != payload:
            raise ValueError("Changed or oversized report " + name)
