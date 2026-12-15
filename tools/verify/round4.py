"""Numbering review of two pinned revisions. Structural checks only, never legal advice."""
import gzip
import json
import sys
from pathlib import Path

from mutation.review import measure
from verify.archives import PINS, extract
from verify.corpus import NOTICE
from verify.pilot_review import review
from verify.review import ROOT, execute, python, read, run_suite
from verify.review_duplicates import analyse

REVISIONS = tuple(rev for rev in PINS if rev.startswith(("c88297e", "fcf050a")))
TIP = REVISIONS[-1]


def replay(folder, corpus, pilot, archives=None):
    trees = extract(ROOT, folder, REVISIONS, archives)
    earlier, tip = [folder / rev[:7] for rev in REVISIONS]
    paths = {f.relative_to(d) for d in (earlier, tip) for f in d.rglob("*") if f.is_file()}
    delta = sorted(p.as_posix() for p in paths if (earlier / p).read_bytes() != (tip / p).read_bytes())
    if delta != ["docs/PILOT-claude.md"]:
        raise ValueError("Recheck scope of shared corpus replay")
    # The two archives have identical programs. Build the full index once.
    index = folder / "ids.gz"
    print("Indexing corpus", flush=True)
    python(tip, "tools/corpus_index.py", corpus / "xml", "--manifest", corpus / "manifest.jsonl", "-o", index)
    with gzip.open(index) as stream:
        parsed = json.load(stream)
    history = parsed["history"]
    refused = [r for r in parsed["files"] if not r["parsed"]]
    del parsed
    tests, probes = {}, {}
    for d in (earlier, tip):
        print("Checking", d.name, flush=True)
        python(d, "tools/ingest.py", pilot, "--classification", "pco", "-o", "norm")
        python(d, "tools/report.py", "norm", "-o", "indexed", "--corpus-index", index)
        tests[d.name] = run_suite(d)
        probes[d.name] = measure(d, pilot, d, numbering=True)
    assert probes[earlier.name] == probes[tip.name]
    report = read(tip / "indexed/report.json")
    assert report == read(earlier / "indexed/report.json")
    print("Recounting raw XML", flush=True)
    independent = review(corpus, pilot, tip / "norm", report, history, numbering=True)
    print("Replaying whole-corpus duplicate check", flush=True)
    output = folder / "duplicates.json"
    execute(tip, sys.executable, "-IB", Path(__file__).with_name("duplicate_source.py").resolve(),
            tip, corpus, output)
    numbers = analyse(read(output), corpus, pilot, report, ROOT / "results/astra")
    assert numbers["refused"] == [["xml/" + r["path"], r["refusal"]] for r in refused]
    markup = read(ROOT / "results/astra/markup.json")
    assert ["quote.in", "href"] in markup["new_element_attributes"]
    assert independent["index"]["quote_in_href"] == [[r["work_id"], "DLM6955623"] for r in refused]
    return dict(notice=NOTICE, tip=TIP, base=REVISIONS[0], trees=trees, changed=delta,
                tests=tests, identical_indexed_report=True, refusals=refused,
                mutations=probes[tip.name], identical_mutations=True, duplicates=numbers, **independent)
