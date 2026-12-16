"""Compare djcopp/nz-law-lean's faults with our corpus report, both ways.

Structural check of published text, not legal advice; not an official
version. Standard library only. Reads a local clone of djcopp's repository
and never writes to it (their tools are not run: they write build/).

For each of their faults (results/faults.csv):
  - the as-at file of the same instrument in our corpus, and the element
    their official URL anchors to;
  - whether their quoted words are in the XML text of that element:
      "verbatim"            after folding curly quotes and white space;
      "verbatim without U+FEFF"  once format characters (Unicode Cf, here
                            U+FEFF inside designations) are removed;
      "in order across elements" the quoted words occur in order, with no
                            more than GAP words between neighbours (labels,
                            headings or form numbers the quote leaves out),
                            reading the element's text nodes joined by a
                            space; the words left out are recorded;
      "not found";
  - our references whose nearest enclosing target is the anchor or inside
    it, and our report rows at those references' sites.
Their own explanations are not copied (their repository states no licence
for its own text); see their results/faults.csv by fault id.

For each of their instruments: our per-instrument findings (counts.json)
and the rows behind them (report.json).

usage: python3 docs/review/djcopp_overlap.py DJCOPP CORPUS_XML NORM REPORT_JSON COUNTS_JSON OUT_JSON
"""
import csv
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

GAP = 6
LISTS = ("dangling_refs", "repealed_provision_refs", "expired_provision_refs", "repealed_instrument_refs",
         "type_mismatch_refs", "external_unverified_refs", "defined_term_faults", "subdivision_refs",
         "subdivision_readings", "amendment_faults", "amendment_chain_findings", "duplicate_labels")
ROW_FIELDS = ("site", "site_status", "target_id", "text", "reason", "designation", "outcome", "subdivision_status",
              "under", "check", "kind", "ctx", "path", "scope", "statuses")
SPACES = re.compile(r"\s+")
WORD = re.compile(r"\w+")
FOLD = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})


def clean(text):
    return SPACES.sub(" ", text.translate(FOLD)).strip()


def no_format(text):
    return "".join(ch for ch in text if unicodedata.category(ch) != "Cf")


def in_order(words, text_words):
    """First match of words in text_words, in order, with gaps of at most GAP
    words; returns the words skipped, or None."""
    if not words:
        return None
    for start in (i for i, word in enumerate(text_words) if word == words[0]):
        at, skipped = start, []
        for word in words[1:]:
            window = text_words[at + 1:at + 2 + GAP]
            if word not in window:
                break
            step = window.index(word)
            skipped.extend(text_words[at + 1:at + 1 + step])
            at += 1 + step
        else:
            return skipped
    return None


def quote_check(element, quote):
    raw = "".join(element.itertext())
    words = clean(quote)
    if not words:
        return {"quote": "no quote"}
    if words in clean(raw):
        return {"quote": "verbatim"}
    if no_format(words) in clean(no_format(raw)):
        found = sorted({f"U+{ord(ch):04X}" for ch in raw if unicodedata.category(ch) == "Cf"})
        return {"quote": "verbatim without U+FEFF" if found == ["U+FEFF"] else "verbatim without " + " ".join(found)}
    spaced = clean(no_format(" ".join(element.itertext())))
    skipped = in_order(WORD.findall(no_format(words)), WORD.findall(spaced))
    if skipped is not None:
        return {"quote": "in order across elements", "words_left_out": " ".join(skipped)}
    return {"quote": "not found"}


def row_view(name, row):
    return {"list": name, **{key: row[key] for key in ROW_FIELDS if row.get(key) not in (None, "")}}


def main(argv):
    djcopp, corpus_xml, norm, report_path, counts_path, out = map(Path, argv[1:7])
    head = (djcopp / ".git" / "HEAD").read_text().strip()
    commit = (djcopp / ".git" / head[5:]).read_text().strip() if head.startswith("ref: ") else head
    corpus = json.loads((djcopp / "corpus.json").read_text(encoding="utf-8"))
    summary = json.loads((djcopp / "results" / "summary.json").read_text(encoding="utf-8"))
    faults = list(csv.DictReader((djcopp / "results" / "faults.csv").open(encoding="utf-8")))
    report = json.loads(report_path.read_text(encoding="utf-8"))
    counts = json.loads(counts_path.read_text(encoding="utf-8"))

    instruments, trees, docs = {}, {}, {}
    for row in corpus:
        stem = row["path"].replace("/", "_")
        found = sorted(corpus_xml.rglob(stem + "_en_*.xml"))
        assert len(found) == 1, (row["key"], found)
        tree = ET.parse(found[0]).getroot()
        key = row["key"].upper()
        trees[key] = tree
        docs[key] = json.loads((norm / f"{tree.get('id')}.json").read_text(encoding="utf-8"))
        instruments[key] = {
            "key": row["key"], "id": tree.get("id"), "title": docs[key]["title"], "our_file": found[0].name,
            "their_as_at": summary["corpus"][row["key"]]["as_at"],
            "our_as_at": found[0].stem.split("_en_", 1)[1],
        }

    rows_by_instrument = {}
    for name in LISTS:
        for row in report.get(name, []):
            rows_by_instrument.setdefault(row["instrument_id"], []).append((name, row))

    results = []
    for fault in faults:
        key = fault["citation"].split(" ")[0]
        tree, doc, ident = trees[key], docs[key], instruments[key]["id"]
        anchor = fault["official_url"].rsplit("#", 1)[-1]
        element = next((el for el in tree.iter() if el.get("id") == anchor), None)
        entry = {
            "id": fault["id"], "basis": fault["basis"], "family": fault["family"], "kind": fault["kind"],
            "citation": fault["citation"], "target": fault["target_citation"], "anchor": anchor,
            "instrument_id": ident, "words": fault["words"],
        }
        if element is None:
            entry["quote"] = "anchor not found"
            results.append(entry)
            continue
        entry.update(quote_check(element, fault["words"]))
        inside = {el.get("id") for el in element.iter() if el.get("id")}
        sites = {ref["site"] for ref in doc["refs"] if ref.get("site_target") in inside}
        entry["our_references_at_anchor"] = sum(ref.get("site_target") in inside for ref in doc["refs"])
        entry["our_rows_at_anchor"] = [row_view(name, row) for name, row in rows_by_instrument.get(ident, [])
                                       if row.get("site") in sites]
        results.append(entry)

    ours, total = [], Counter()
    for key, info in instruments.items():
        per = counts["per_act"][info["id"]]
        findings = {name: number for name, number in per["findings"].items() if number}
        total.update(findings)
        ours.append({
            **info,
            "host_cross_references": sum(per["by_element"][kind]["host"] for kind in ("intref", "extref", "leg-title")),
            "findings": findings,
            "rows": [row_view(name, row) for name, row in rows_by_instrument.get(info["id"], [])
                     if name != "subdivision_readings"],
        })

    record = {
        "kind": "djcopp-overlap",
        "note": "Structural check of published text, not legal advice; not an official version.",
        "djcopp_commit": commit,
        "faults": len(results),
        "by_basis": dict(Counter(entry["basis"] for entry in results)),
        "quote": dict(Counter(entry["quote"] for entry in results)),
        "faults_with_our_rows_at_anchor": sum(bool(entry.get("our_rows_at_anchor")) for entry in results),
        "our_findings_in_their_instruments": dict(sorted(total.items())),
        "instruments": ours,
        "their_faults": results,
    }
    out.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("djcopp commit", commit[:12])
    for key, info in instruments.items():
        print(key, info["id"], "their as-at", info["their_as_at"], "ours", info["our_as_at"])
    for name in ("faults", "by_basis", "quote", "faults_with_our_rows_at_anchor", "our_findings_in_their_instruments"):
        print(name, record[name])
    for entry in results:
        if entry["quote"] not in ("verbatim",):
            print("quote", entry["quote"], entry["citation"], repr(entry.get("words_left_out", "")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
