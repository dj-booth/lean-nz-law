"""Hand-check Astra's absent-from-corpus extref sample against the XML and say
what Claude's pipeline does with each (fail-closed run, and with the gate off
as a diagnostic). Writes JSON; prints a table.

Committed from work2/run5/hand_absent.py (queue 05 item 0). The only change is
that the repository's tools are imported relative to this file.
"""
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.faults import defect_lists  # noqa: E402
from nzlaw.parse_xml import UnknownMarkup, parse_instrument  # noqa: E402

sample = json.loads(Path(sys.argv[1]).read_text())
corpus_root = Path(sys.argv[2])          # ~/lean-nz-law-context/corpus
index = CorpusIds.load(Path(sys.argv[3]))
refusals = json.loads(Path(sys.argv[4]).read_text())
out = Path(sys.argv[5])
refused = {r["file"]: r for r in refusals["refusals"]}

rows = [r for r in sample["rows"] if r["outcome"] != "undetermined"][:20]
results = []
for r in rows:
    path = corpus_root / r["file"]
    raw = path.read_text(encoding="utf-8")
    root = ET.fromstring(raw)
    # Astra's ordinal: 1-based position among the file's extrefs, document order.
    extrefs = list(root.iter("extref"))
    el = extrefs[r["ordinal"] - 1] if r["ordinal"] <= len(extrefs) else None
    found = el is not None and el.get("href") == r["href"] and el.get("id") == r["id"]
    # Three-line excerpt: 80 chars before the start tag, the tag, 80 after.
    tags = list(re.finditer(r"<extref\b[^>]*>", raw))
    m = tags[r["ordinal"] - 1] if r["ordinal"] <= len(tags) else None
    excerpt = [raw[max(0, m.start() - 80):m.start()], m.group(0), raw[m.end():m.end() + 80]] if m else None
    absent = r["href"] not in index
    citation = None
    if el is not None:
        parent = next((p for p in root.iter() if el in list(p)), None)
        if parent is not None and parent.tag == "citation":
            citation = " ".join("".join(parent.itertext()).split())[:160]
    gate = refused.get(path.name)
    entry = {"file": r["file"], "ref_id": r["id"], "href": r["href"], "astra_outcome": r["outcome"],
             "astra_owner": r.get("owner"), "astra_evidence": r.get("evidence"),
             "xml_extref_found": found, "href_absent_from_all_8890_files": absent,
             "citation_text": citation, "excerpt": excerpt,
             "claude_ingest": "refused" if gate else "normalized",
             "claude_refusal_names": (gate["elements"] + gate["attributes"])[:6] if gate else None}
    # What Claude's resolver says, loading the citing instrument alone with the corpus index.
    try:
        doc = parse_instrument(raw, path.name, "pco", vocabulary=not gate)
        lists = defect_lists([doc], index)
        hit = []
        for key in ("dangling_refs", "external_unverified_refs", "type_mismatch_refs", "repealed_provision_refs"):
            for row in lists[key]:
                if row["target_id"] == r["href"]:
                    named = row.get("named_instrument")
                    hit.append({"list": key, "reason": row["reason"],
                                "named": named.get("identifier") if named else None,
                                "site_status": row.get("site_status")})
        host_ref = any(ref["href"] == r["href"] and ref["host"] for ref in doc["refs"] if ref["kind"] == "extref")
        entry["claude_resolution"] = hit or ("no row (not a host reference)" if not host_ref else "no row")
        entry["claude_resolution_basis"] = "gate off, diagnostic" if gate else "fail-closed run"
    except UnknownMarkup as error:
        entry["claude_resolution"] = f"refused even with the gate off: {error.reason}"
    results.append(entry)
    res = entry["claude_resolution"]
    res_s = res if isinstance(res, str) else "; ".join(f"{h['list']}: {h['reason']}" + (f" ({h['named']})" if h['named'] else "") for h in res)
    print(f"{path.name[:60]:60s} {r['href']:11s} astra={r['outcome']:26s} found={found} absent={absent} ingest={entry['claude_ingest']:10s} -> {res_s}")
out.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
