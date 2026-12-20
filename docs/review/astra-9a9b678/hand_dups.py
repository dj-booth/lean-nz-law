"""Hand-check 10 of Astra's duplicate-label groups against the XML and say what
Claude's duplicate check reports (fail-closed run; gate off as a diagnostic
when the file is refused).

Committed from work2/run5/hand_dups.py (queue 05 item 0). The only change is
that the repository's tools are imported relative to this file.
"""
import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
from nzlaw.faults import defect_lists  # noqa: E402
from nzlaw.parse_xml import UnknownMarkup, parse_instrument  # noqa: E402

LANG = "{http://www.w3.org/XML/1998/namespace}lang"
dups = json.loads(Path(sys.argv[1]).read_text())
corpus = Path(sys.argv[2])
refusals = json.loads(Path(sys.argv[3]).read_text())
out = Path(sys.argv[4])
refused = {r["file"] for r in refusals["refusals"]}
files = {p.name.split("_en_")[0]: p for p in (corpus / "xml").rglob("*.xml")}

# (work, category, label) picks: the three within-language groups, the
# alternatives group, two possible untagged parallels, one parallel-only,
# three that include excluded members.
wanted_categories = ["within_language", "alternatives", "possible_untagged_parallel", "parallel_only",
                     "includes_excluded.within_language"]
picks = []
per = dups["per_instrument"]
for cat, n in (("within_language", 3), ("alternatives", 1), ("possible_untagged_parallel", 2), ("parallel_only", 1),
               ("includes_excluded.within_language", 3)):
    got = 0
    for work in sorted(per):
        for g in per[work]:
            if g[1] == cat and got < n:
                if cat == "includes_excluded.within_language" and any(p[0] == work for p in picks):
                    continue
                if cat == "possible_untagged_parallel" and any(p[0] == work for p in picks):
                    continue
                picks.append((work, g))
                got += 1
                break
        if got >= n:
            break

results = []
cache = {}
for work, g in picks:
    unit, cat, where, label, members = g
    path = files[work]
    root = ET.parse(path).getroot()
    by_id = {e.get("id"): e for e in root.iter() if e.get("id")}
    xml = []
    for lang, items in members.items():
        for ident, pos, scope in items:
            e = by_id.get(ident)
            xml.append({"id": ident, "lang": lang, "astra_scope": scope, "found": e is not None,
                        "tag": e.tag if e is not None else None, "label": e.findtext("label") if e is not None else None,
                        "deletion": e.get("deletion-status") if e is not None else None,
                        "heading": (e.findtext("heading") or "")[:60] if e is not None else None})
    gate = path.name in refused
    if path not in cache:
        try:
            doc = parse_instrument(path.read_text(encoding="utf-8"), path.name, "pco", vocabulary=not gate)
            cache[path] = defect_lists([doc])["duplicate_labels"]
        except UnknownMarkup as error:
            cache[path] = f"refused even with the gate off: {error.reason}"
    rows = cache[path]
    ids = {x["id"] for x in xml}
    if isinstance(rows, str):
        claude = rows
    else:
        claude = [{"kind": r["kind"], "lang": r["lang"], "path": r["path"], "ids": r["ids"], "statuses": r["statuses"]}
                  for r in rows if ids & set(r["ids"])]
    title = " ".join("".join(root.find("cover/title").itertext()).split())
    entry = {"work": work, "title": title, "category": cat, "unit": unit, "where": where, "label": label,
             "xml": xml, "claude_ingest": "refused" if gate else "normalized",
             "claude_basis": "gate off, diagnostic" if gate else "fail-closed run", "claude_rows": claude}
    results.append(entry)
    print("==", work, title, "|", cat, where, "label", label, "| ingest", entry["claude_ingest"])
    for x in xml:
        print("    ", x)
    print("    claude:", claude if isinstance(claude, str) else (claude or "no row"))
out.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
