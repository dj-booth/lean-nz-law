#!/usr/bin/env python3
"""Change scenarios for the incremental corpus runner (backlog B9).

  python3 docs/review/runner_scenarios.py PILOT_XML_DIR SCRATCH_DIR OUT_JSON

Copies the pilot XML to SCRATCH_DIR/xml and runs ``tools/corpus_run.py
--lean`` on it (work folder SCRATCH_DIR/work, which must not exist yet)
after each change:

  0 cold; 1 warm (nothing changed); 2 an XML comment added to the first
  file (no content change); 3 the live section cited by the most other
  pilot Acts marked repealed; 4 the Act cited by the most other pilot Acts
  removed; 5 every original restored.

For each run it records what each stage did and checks, from the proof
journal and the Lean files before and after, that the modules proved are
exactly those whose proof key changed, and that every module whose text
changed was proved. At the end the Lean modules and normalized JSON must
be byte for byte those of the cold run. Local files only; one Lean
process at a time (the runner's own rule).

Structural checks of published text, not legal advice. Not an official version.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def snapshot(work: Path) -> tuple[dict, dict, dict]:
    """Each module's proof key in the journal; the sha256 of each Lean
    module's text and of each normalized JSON file."""

    keys = {}
    journal = work / "proofs.jsonl"
    if journal.exists():
        for line in journal.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            keys[row["path"]] = row.get("key")

    def hashes(folder: Path, pattern: str) -> dict:
        return {path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in sorted(folder.rglob(pattern))} if folder.exists() else {}

    return keys, hashes(work / "proj" / "Gen", "*.lean"), hashes(work / "norm", "*.json")


def run(label: str, xml: Path, work: Path, change: dict | None) -> dict:
    keys_before, texts_before, _ = snapshot(work)
    start = time.time()
    with open(work.parent / f"run-{label.split()[0]}.log", "w", encoding="utf-8") as log:
        proc = subprocess.Popen([sys.executable, "tools/corpus_run.py", str(xml), str(work), "--lean"], cwd=ROOT,
                                stdout=log, stderr=subprocess.STDOUT)
        _, status, usage = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status)
    stages = json.loads((work / "run.json").read_text(encoding="utf-8"))["stages"]
    keys_after, texts_after, _ = snapshot(work)
    text_changed = sorted(path for path in texts_after if texts_before.get(path) != texts_after[path])
    key_changed = sorted(path for path in keys_after if keys_before.get(path) != keys_after[path])
    gen = {f"Gen/{path[:-5]}" for path in text_changed}
    return {
        "label": label,
        "change": change,
        "rc": proc.returncode,
        "wall_s": round(time.time() - start, 1),
        "peak_rss_mb_runner": round(usage.ru_maxrss / (1 << 20) if sys.platform == "darwin" else usage.ru_maxrss / 1024),
        "ingest": {key: stages["ingest"][key] for key in ("parsed", "cached", "refused", "removed_json", "seconds")},
        "index": {key: stages["index"][key] for key in ("rebuilt", "seconds")},
        "generate": {key: stages["generate"].get(key) for key in ("regenerated", "written", "unchanged", "removed",
                                                                  "modules", "seconds")},
        "prove": {key: stages["prove"][key] for key in ("modules", "proved_now", "cached", "not_proved", "rc_0",
                                                        "max_peak_rss_mb", "seconds")},
        "check": {
            "modules_whose_text_changed_or_is_new": len(text_changed),
            "modules_removed": len(set(texts_before) - set(texts_after)),
            "modules_whose_proof_key_changed_or_is_new": len(key_changed),
            "of_which_text_unchanged_and_an_import_changed": len(set(key_changed) - gen),
            "proved_now_equals_key_changed": stages["prove"]["proved_now"] == len(key_changed),
            "every_text_change_proved": gen <= set(key_changed),
            "import_only": sorted(set(key_changed) - gen),
        },
    }


def most_cited(work: Path) -> tuple[dict, dict, dict]:
    """The pilot instruments by id; each live host provision's owner; and,
    for each provision another pilot Act cites by extref, who cites it."""

    documents = {}
    for path in (work / "norm").glob("*.json"):
        document = json.loads(path.read_text(encoding="utf-8"))
        documents[document["id"]] = dict(document, json=path.name)
    owner = {target["id"]: ident for ident, document in documents.items() for target in document["targets"]
             if target.get("host", True) and target["kind"] == "prov" and target["status"] == "live"}
    cited: dict[str, set[str]] = {}
    for ident, document in documents.items():
        for ref in document["refs"]:
            if ref["host"] and ref["kind"] == "extref" and owner.get(ref.get("href")) not in (None, ident):
                cited.setdefault(ref["href"], set()).add(ident)
    return documents, owner, cited


def xml_of(xml: Path, document: dict) -> Path:
    return xml / f"{document['json'][:-5]}.xml"


def main() -> int:
    pilot, scratch, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    xml, work, removed = scratch / "xml", scratch / "work", scratch / "removed"
    if work.exists():
        raise SystemExit(f"{work} exists: give a new SCRATCH_DIR")
    for folder in (xml, removed):
        folder.mkdir(parents=True, exist_ok=True)
    originals = sorted(pilot.glob("*.xml"))
    for path in originals:
        shutil.copy2(path, xml / path.name)
    rows = [run("0 cold", xml, work, {"files": len(originals)})]
    _, cold_texts, cold_norm = snapshot(work)
    rows.append(run("1 warm, nothing changed", xml, work, None))

    first = sorted(xml.glob("*.xml"))[0]
    text = first.read_text(encoding="utf-8")
    at = text.index("?>") + 2 if text.startswith("<?xml") else 0  # the file may be one line
    first.write_text(text[:at] + "<!-- runner scenario: a comment only -->" + text[at:], encoding="utf-8")
    rows.append(run("2 a comment added to one file", xml, work, {"file": first.name}))

    documents, owner, cited = most_cited(work)
    target, citers = sorted(cited.items(), key=lambda item: (-len(item[1]), item[0]))[0]
    holder = documents[owner[target]]
    source = xml_of(xml, holder)
    text = source.read_text(encoding="utf-8")
    marker = f'<prov id="{target}"'
    if text.count(marker) != 1:
        raise SystemExit(f"{marker} is in {source.name} {text.count(marker)} times")
    source.write_text(text.replace(marker, marker + ' deletion-status="repealed"'), encoding="utf-8")
    rows.append(run("3 the most-cited live section marked repealed", xml, work, {
        "file": source.name, "instrument": holder["id"], "title": holder["title"], "provision": target,
        "cited_by_titles": sorted(documents[ident]["title"] for ident in citers)}))

    documents, owner, cited = most_cited(work)
    by_act: dict[str, set[str]] = {}
    for href, sources in cited.items():
        by_act.setdefault(owner[href], set()).update(sources)
    act, sources = sorted(by_act.items(), key=lambda item: (-len(item[1]), item[0]))[0]
    gone = xml_of(xml, documents[act])
    gone.rename(removed / gone.name)
    rows.append(run("4 the most-cited Act removed", xml, work, {
        "file": gone.name, "instrument": act, "title": documents[act]["title"], "cited_by": len(sources)}))

    for path in xml.glob("*.xml"):
        path.unlink()
    for path in originals:
        shutil.copy2(path, xml / path.name)
    rows.append(run("5 every original restored", xml, work, {"files": len(originals)}))
    _, final_texts, final_norm = snapshot(work)

    result = {
        "kind": "runner-scenarios",
        "note": "tools/corpus_run.py --lean after each change to a scratch copy of the pilot XML "
                "(docs/review/runner_scenarios.py). Structural checks of published text, not legal advice. "
                "Not an official version.",
        "code": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
        "scenarios": rows,
        "every_check_holds": all(row["rc"] == 0 and row["check"]["proved_now_equals_key_changed"]
                                 and row["check"]["every_text_change_proved"] for row in rows),
        "restored_equals_cold": {"lean_modules": final_texts == cold_texts, "normalized_json": final_norm == cold_norm},
    }
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for row in rows:
        print(row["label"], "| ingest", row["ingest"]["parsed"], "parsed |", "index rebuilt" if row["index"]["rebuilt"]
              else "index kept", "| generate", row["generate"]["written"], "written |", row["prove"]["proved_now"],
              "proved,", row["prove"]["cached"], "cached |", row["wall_s"], "s | checks",
              row["check"]["proved_now_equals_key_changed"], row["check"]["every_text_change_proved"])
    print("every check holds:", result["every_check_holds"], "| restored equals cold:", result["restored_equals_cold"])
    return 0 if result["every_check_holds"] and all(result["restored_equals_cold"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
