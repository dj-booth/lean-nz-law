"""Run the explorer's duplicate-work regression tests against older builds (queue 14).

usage (repo root): python3 docs/review/site_dup_regression.py OUT.json

Astra 13 checked the private explorer built at 1cdeb57, whose data listed
the Māori Purposes (Wi Pere Trust) Act 1991 twice (in the corpus and as a
work named outside it). tests/test_build_site.py's
DuplicateWorkRegressionTests put that second entry back in a copy of the
committed data and build the site from it. This script runs those tests,
and measures what the build writes from that copy, with three versions of
tools/build_site.py:

- 1cdeb57, the build Astra 13 checked;
- 3a1f449, the last commit of queue 13 (works() and the re-extracted data);
- the working tree (queue 14).

Each run copies tools/, tests/, results/ and lean-toolchain of the working
tree to a temporary folder, puts that version's tools/build_site.py in
place, and runs there; nothing in the repository changes. It also checks
that the tests' copy of queue 11's data equals 48cf27e's
instruments.jsonl.gz. Standard library and git only. Structural checks of
published text, not legal advice.
"""

from __future__ import annotations

import gzip
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CLASS = "tests.test_build_site.DuplicateWorkRegressionTests"
VERSIONS = (("1cdeb57", "the build Astra 13 checked"), ("3a1f449", "the last commit of queue 13"),
            ("working tree", "queue 14"))

# Run inside a copied tree: the test class's own set-up, then what the site holds.
MEASURE = """
import csv, io, json, sys
from pathlib import Path
root = Path.cwd()
sys.path[:0] = [str(root / "tools"), str(root / "tests")]
import test_build_site as t
cls = t.DuplicateWorkRegressionTests
cls.setUpClass()
try:
    works = list(csv.DictReader(io.StringIO((cls.site / "data" / "instruments.csv").read_text(encoding="utf-8")[1:])))
    with open(cls.site / "data" / "unverified-external-refs.jsonl", encoding="utf-8") as handle:
        records = {record["report_row"]: record for record in map(json.loads, handle)}
    print(json.dumps({
        "instruments_csv_rows": len(works), "distinct_works": len({work["work_id"] for work in works}),
        "findings_column_sum": sum(int(work["findings"]) for work in works), "findings_shown": cls.summary["findings"],
        "not_findings_column_sum": sum(int(work["not_findings"]) for work in works),
        "not_findings_shown": cls.summary["not_findings"],
        "named_outside_the_corpus_shown": cls.summary["corpus"]["named_outside_the_corpus"],
        "explorer_root_ids_of_the_act": [entry[0] for entry in cls.payload["instruments"] if entry[1] == t.WI_PERE],
        "search_DLM229597": t.search(cls.payload, "DLM229597"),
        "rows_7343_7344": {str(n): {key: records[n][key] for key in ("target_link", "detail")} for n in (7343, 7344)},
    }, ensure_ascii=False))
finally:
    cls.tearDownClass()
"""


def git_show(rev: str, path: str) -> bytes:
    return subprocess.run(["git", "show", f"{rev}:{path}"], cwd=REPO, check=True, capture_output=True).stdout


def fidelity() -> dict:
    """The tests' copy of queue 11's data against queue 11's committed file."""

    sys.path[:0] = [str(REPO / "tools"), str(REPO / "tests")]
    import build_site
    import test_build_site

    rebuilt = test_build_site.with_queue_11_duplicate(build_site.read_jsonl_gz(build_site.DATA / "instruments.jsonl.gz"))
    committed = git_show("48cf27e", "results/corpus/explorer/instruments.jsonl.gz")
    queue_11 = [json.loads(line) for line in gzip.decompress(committed).decode("utf-8").splitlines() if line]
    written = build_site.gzip_bytes("".join(build_site.dumps(row) + "\n" for row in rebuilt).encode("utf-8"))
    return {"entries": len(rebuilt), "queue_11_entries": len(queue_11), "entries_equal": rebuilt == queue_11,
            "file_bytes_equal": written == committed}


def run(version: str) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "tree"
        for name in ("tools", "tests", "results"):
            shutil.copytree(REPO / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(REPO / "lean-toolchain", root / "lean-toolchain")
        if version != "working tree":
            (root / "tools" / "build_site.py").write_bytes(git_show(version, "tools/build_site.py"))
        tests = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", CLASS], cwd=root, capture_output=True,
                               text=True, timeout=900)
        measure = Path(tmp) / "measure.py"
        measure.write_text(MEASURE, encoding="utf-8")
        measured = subprocess.run([sys.executable, "-B", str(measure)], cwd=root, capture_output=True, text=True,
                                  timeout=900)
    results = dict(re.findall(r"^(test_\w+) \(.*?\) \.\.\. (ok|FAIL|ERROR)$", tests.stderr, re.M))
    reasons = re.findall(r"^(?:AssertionError|AttributeError): (.*)$", tests.stderr, re.M)
    lines = [line for line in measured.stdout.splitlines() if line.startswith("{")]
    return {
        "tests": results, "tests_passed": sum(result == "ok" for result in results.values()),
        "tests_run": len(results), "unittest_exit": tests.returncode,
        "first_reasons": [reason[:240] for reason in reasons],
        "site_from_the_copy": json.loads(lines[-1]) if lines else {"error": measured.stderr[-600:]},
    }


def main() -> None:
    out = Path(sys.argv[1])
    report = {
        "kind": "site-duplicate-work-regression", "note": __doc__.split("\n\n")[1].replace("\n", " "),
        "class": CLASS, "copy_of_queue_11_data": fidelity(), "versions": {},
    }
    print("copy of queue 11's data:", report["copy_of_queue_11_data"])
    for version, what in VERSIONS:
        report["versions"][version] = outcome = {"what": what, **run(version)}
        print(f"\n{version} ({what}): {outcome['tests_passed']} of {outcome['tests_run']} pass, "
              f"unittest exit {outcome['unittest_exit']}")
        for test, result in outcome["tests"].items():
            print(f"  {result:5s} {test}")
        print("  site from the copy:", json.dumps(outcome["site_from_the_copy"], ensure_ascii=False))
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
