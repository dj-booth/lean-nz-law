"""Review five pinned Claude snapshots offline. Structural checks only, not legal advice."""
import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from verify.archives import extract, revision
from verify.corpus import NOTICE, dump
from verify.review import python, read

REVS = ("1177a5c", "82b56a1", "53123f5", "faede67", "1edf99b")
RESULTS = ROOT / "results/astra"


def digest(folder, pattern):
    h = hashlib.sha256()
    files = sorted(folder.rglob(pattern))
    for path in files:
        h.update(path.relative_to(folder).as_posix().encode() + b"\0")
        h.update(hashlib.sha256(path.read_bytes()).digest())
    if not files:
        raise ValueError("Empty output")
    return h.hexdigest()


def cross_review(folder, corpus):
    review = read(folder / "results/review/astra-9a9b678.json")
    checks = review["hand_checks"]
    rows = read(RESULTS / "extref-sample.json")["rows"]
    parity = read(RESULTS / "parity.json")["per_instrument"]
    dup = read(RESULTS / "duplicates.json")["per_instrument"]
    for row in checks["absent_extrefs"]:
        source = next(r for r in rows if (r["file"], r["href"], r["id"], r["outcome"]) ==
                      (row["file"], row["href"], row["ref_id"], row["astra_outcome"]))
        rows.remove(source)
        ref = list(ET.parse(corpus / row["file"]).iter("extref"))[source["ordinal"] - 1]
        assert ref.get("href") == row["href"] and ref.get("id") == row["ref_id"]
    for row in checks["parity"]:
        assert row["category"] in parity[row["work"]]["classes"]
    for row in checks["duplicate_groups"]:
        assert any(g[1] == row["category"] and row["label"] in g[:4] for g in dup[row["work"]])
    return dict(astra=review["astra_commit"], matched={k: len(v) for k, v in checks.items()},
                reported_host_disagreements=review["host_ref_disagreements"])


def review(folder, corpus, pilot, archives):
    trees = extract(ROOT, folder, list(map(revision, REVS)), archives)
    previous = None
    for key in REVS:
        tree = folder / key
        tests = python(tree, "-m", "unittest", "discover", "-s", "tests")
        assert tests.strip().endswith("OK")
        python(tree, "tools/ingest.py", pilot, "--classification", "pco", "-o", "norm")
        python(tree, "tools/report.py", "norm", "-o", "pilot")
        python(tree, "tools/generate.py", "norm", "-o", "generated")
        report = read(tree / "pilot/report.json")
        lease = next((corpus / "xml/act-public").glob("act_public_1969_141_en*"))
        python(tree, "tools/ingest.py", lease, "--classification", "pco", "-o", "lease")
        python(tree, "tools/report.py", "lease", "-o", "lease-report")
        group, = [g for g in read(tree / "lease-report/report.json")["duplicate_labels"]
                  if set(g["ids"]) == {"DLM4340917", "DLM4340918"}]
        assert group["kind"] == ("alternatives" if key in REVS[-2:] else "live")
        assert report["corpus"]["loaded"] == 25
        data = dict(revision=revision(key), tree=trees[revision(key)],
                    tests=int(re.search(r"Ran (\d+) tests", tests)[1]), clause17=group["kind"],
                    normalized=digest(tree / "norm", "*.json"), generated=digest(tree / "generated", "*.lean"),
                    summary=report["summary"], amendment_links=report["amendment_chains"]["links"])
        if key == "82b56a1":
            bench = read(tree / "results/pilot/lean-build-1177a5c.json")
            assert len(bench["acts"]) == 25
            assert all(a[k]["rc"] == 0 for a in bench["acts"] for k in ["check", "data"])
            data["reported_peak_mib"] = max(a["check"]["peak_rss_mb"] for a in bench["acts"])
        if key in REVS[2:]:
            data["archived_gate"] = read(tree / "results/corpus/refusals.json")["summary"]
            assert data["archived_gate"]["refused"] == read(RESULTS / "failclosed-53123f5.json")["refused"]
        if key == REVS[-1]:
            data["cross_review"] = cross_review(tree, corpus)
        if previous:
            data["same_normalized"] = data["normalized"] == previous["normalized"]
            data["same_generated"] = data["generated"] == previous["generated"]
            data["previous"] = previous["revision"]
        previous = data
        print(NOTICE, key, data["tests"], data["clause17"], flush=True)
        yield key, data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("pilot", type=Path)
    ap.add_argument("--archives", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if not __debug__:
        raise SystemExit("Assertions required")
    with tempfile.TemporaryDirectory() as tmp:
        for key, data in review(Path(tmp), args.corpus.resolve(), args.pilot.resolve(), args.archives):
            target = RESULTS / f"review-claude-{key}.json"
            saved = Path(tmp) / target.name
            dump(saved, data)
            if args.check:
                if saved.read_bytes() != target.read_bytes():
                    raise SystemExit("Changed " + target.name)
            else:
                target.write_bytes(saved.read_bytes())


if __name__ == "__main__":
    main()
