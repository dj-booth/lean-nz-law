"""Offline AUDIT-6 replay in hash-verified archives. Structural checks only."""
import argparse
import gzip
import hashlib
import json
import re
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from mutation.audit6 import scope_control, title_probes
from mutation.review import measure
from verify.archives import PINS, extract, revision, tree_hash
from verify.corpus import NOTICE, dump, inputs, records
from verify.history_join import normal
from verify.pilot_review import IDENTIFIER
from verify.review import execute, python, read
from verify.review_duplicates import classify, join
from verify.round5 import digest

REVS = ("35e8ac5", "15e0550", "42db77e", "3a6ed75")
RESULTS = ROOT / "results/astra"
INDEX_SHA = "b1e44aed67eccad906275cb55de86d65bc650897d51932266f277a25fe57806d"


def fold(title):
    chars = unicodedata.normalize("NFKD", title.replace("\ufeff", ""))
    return " ".join("".join(c for c in chars if not unicodedata.combining(c)).lower().split())


def title_evidence(corpus, loaded):
    """Independent raw note screen. Never let a holder break a title tie."""
    titles = defaultdict(set)
    for r in records(corpus):
        if r["title"]:
            titles[fold(r["title"])].add(normal(r["work_id"]))
    available = defaultdict(set)
    for r in loaded:
        if r["title"]:
            available[fold(r["title"])].add(normal(r["work_id"]))
    ids = defaultdict(set)
    candidates = {"manifest": [], "loaded": []}
    links = 0
    for path in inputs(corpus):
        work = normal(path.stem.split("_en_")[0])
        root = ET.parse(path).getroot()
        for n in root.iter():
            if n.get("id"):
                ids[n.get("id")].add(work)
        for note in root.iter("history-note"):
            refs = list(note.iter("amending-provision"))
            links += len(refs)
            if not refs or IDENTIFIER.search(" ".join("".join(note.itertext()).split())):
                continue
            names = [" ".join("".join(n.itertext()).split()) for n in note.iter("amending-leg")]
            for key, index, legs in [("manifest", titles, names), ("loaded", available, set(names) - {""})]:
                if len(legs) != 1:
                    continue
                matches = index.get(fold(next(iter(legs))), set())
                if len(matches) == 1:
                    for ref in refs:
                        candidates[key].append([work, note.get("id"), ref.get("href"), next(iter(matches))])
    result = dict(links=links, columns=["source", "note", "href", "named", "outcome"])
    for key, rows in candidates.items():
        outcomes = Counter(match=0, mismatch=0, nowhere=0)
        for row in rows:
            owners = ids.get(row[2])
            outcome = "nowhere" if not owners else "match" if row[3] in owners else "mismatch"
            outcomes[outcome] += 1
            row.append(outcome)
        result[key] = dict(named=len(rows), outcomes=outcomes, rows=rows)
    return result


def indexed(tree, corpus, cache):
    if not cache:
        cache = tree.parent / "index.gz"
        python(tree, "tools/corpus_index.py", corpus / "xml", "--manifest", corpus / "manifest.jsonl",
               "-o", cache)
    with gzip.open(cache) as stream:
        data = json.load(stream)
    data.pop("source", None)
    sha = hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if sha != INDEX_SHA:
        raise ValueError("Changed AUDIT-6 index")
    return cache.resolve(), data["files"], len(data["history"])


def groups(data, corpus):
    """Use one-based XML positions, including for groups with empty or nonunique IDs."""
    found = {}
    for name, doc in sorted(data["affected"].items()):
        for row, members in join(ET.parse(corpus / name).getroot(), doc):
            key = name, tuple(m.position for m in members)
            if key in found:
                raise ValueError("Duplicate position group")
            found[key] = dict(kind=row["kind"], path=row["path"], cause=classify(members),
                              members=row["members"], ids=row["ids"])
    return found


def transition(old, new):
    kinds = Counter(r["kind"] for r in new.values())
    prior = Counter(r["kind"] for r in old.values())
    causes = Counter(r["cause"] for r in old.values() if r["kind"] == "live")
    by_member = {}
    for (name, positions), row in new.items():
        for pos in positions:
            if (name, pos) in by_member:
                raise ValueError("Overlapping new groups")
            by_member[name, pos] = positions
    seen, mapping, counts = set(), [], Counter()
    for (name, positions), row in old.items():
        parts = sorted({by_member[name, pos] for pos in positions if (name, pos) in by_member})
        if parts and tuple(sorted(p for part in parts for p in part)) != positions:
            raise ValueError("Partial overlap or unexpected merge")
        seen.update((name, part) for part in parts)
        kinds_here = [new[name, part]["kind"] for part in parts]
        outcome = "no counterpart" if not parts else "split" if len(parts) > 1 else kinds_here[0]
        counts[row["kind"], outcome] += 1
        if row["kind"] == "live" or outcome != row["kind"]:
            mapping.append(dict(work=Path(name).stem.split("_en_")[0], label=row["path"],
                                positions=positions, before=row["kind"], cause=row["cause"],
                                outcome=outcome, after=list(zip(kinds_here, parts))))
    if seen != new.keys():
        raise ValueError("Unexplained new groups")
    return dict(prior=prior, causes=causes, head=kinds,
                net_gap=prior["live"] - sum(kinds[k] for k in ("live", "note-mark", "alternatives", "unlabelled")),
                changes=[[a, b, n] for (a, b), n in sorted(counts.items())], mapping=mapping)


# Reparse only the affected documents in an isolated interpreter. A group
# disappearing from the duplicate report need not mean any member was lost.
SCOPE_CHECK = """
import json, sys
from pathlib import Path
sys.path.insert(0, "tools")
from nzlaw.parse_xml import parse_instrument
for name, lost in json.loads(Path(sys.argv[2]).read_bytes()).items():
    doc = parse_instrument((Path(sys.argv[1])/name).read_bytes(), name, "pco", vocabulary=False)
    for indexes, ids in lost:
        rows = [doc["provisions"][i] for i in indexes]
        spaces = {tuple(s for s in p["scope"] if s.startswith("unnumbered:")) for p in rows}
        if [p["id"] for p in rows] != ids or len(spaces) != len(rows):
            raise ValueError("Missing member or unexplained loss in " + name)
"""


def check_losses(tree, corpus, old, new):
    present = {(name, p) for name, positions in new for p in positions}
    lost = defaultdict(list)
    for (name, positions), row in old.items():
        if not any((name, p) in present for p in positions):
            lost[name].append([row["members"], row["ids"]])
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp) / "lost.json"
        source.write_text(json.dumps(lost))
        python(tree, "-I", "-c", SCOPE_CHECK, corpus, source)


def duplicates(folder, corpus):
    versions = []
    for key in ("c88297e", "3a6ed75"):
        target = folder / (key + ".json")
        extra = ["--ungated"] if key == "3a6ed75" else []
        execute(folder, sys.executable, "-IB", ROOT / "tools/verify/duplicate_source.py",
                folder / key, corpus, target, *extra)
        data = read(target)
        if data["files"] != 8890 or len(data["refused"]) != 1 or "2016_225_" not in data["refused"][0][0]:
            raise ValueError("Changed duplicate coverage")
        versions.append(groups(data, corpus))
        print(key, len(versions[-1]), "groups", flush=True)
    check_losses(folder / "3a6ed75", corpus, *versions)
    return dict(baseline=revision("c88297e"), baseline_tree=PINS[revision("c88297e")],
                head_revision=revision("3a6ed75"), **transition(*versions))


def replay(folder, corpus, pilot, archives, cache):
    extract(ROOT, folder, [revision(k) for k in ("c88297e", *REVS)], archives)
    last = folder / REVS[-1]
    tools = {key: tree_hash(folder / key / "tools").hex() for key in REVS}
    if len({tools[key] for key in REVS[1:]}) != 1:
        raise ValueError("Cannot share a replay across different tools")
    cache, files, links = indexed(last, corpus, cache)
    pipelines = {}
    for key in REVS:
        tree = folder / key
        log = python(tree, "-m", "unittest", "discover", "-s", "tests")
        if not log.strip().endswith("OK"):
            raise ValueError("Test suite failed")
        tests = int(re.search(r"Ran (\d+) tests", log)[1])
        print(key, tests, "tests passed", flush=True)
        source = pipelines.setdefault(tools[key], key)
        if source == key:
            python(tree, "tools/ingest.py", pilot, "--classification", "pco", "-o", "norm")
            python(tree, "tools/report.py", "norm", "--corpus-index", cache, "-o", "indexed")
            python(tree, "tools/generate.py", "norm", "-o", "generated")
        base = folder / source
        report = read(base / "indexed/report.json")
        chains = report["amendment_chains"]
        result = dict(revision=revision(key), tree=PINS[revision(key)], tests=tests, tools_tree=tools[key],
                      pipeline=source, index_revision=revision(REVS[-1]), index_sha256=INDEX_SHA,
                      history_links=links, normalized=digest(base / "norm", "*.json"),
                      generated=digest(base / "generated", "*.lean"),
                      pilot_duplicates=report["summary"]["duplicate_labels_by_kind"],
                      chains={k: chains[k] for k in ("links", "named_by", "findings", "outcomes")})
        if key == REVS[0]:
            result["probes"] = title_probes(tree, folder)
            result["title_evidence"] = title_evidence(corpus, files)
        elif key == REVS[1]:
            result["duplicates"] = duplicates(folder, corpus)
        elif key == REVS[2]:
            result["scope_removal"] = scope_control(tree)
        else:
            result["mutations"] = measure(tree, pilot, folder, numbering=True)
        yield key, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("--archives", type=Path)
    parser.add_argument("--index", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Assertions required for source joins")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for key, data in replay(folder, args.corpus.resolve(), args.pilot.resolve(), args.archives, args.index):
            target = RESULTS / f"review-claude-{key}.json"
            fresh = folder / target.name
            dump(fresh, data)
            if fresh.stat().st_size >= 1_000_000:
                raise ValueError("Review requires pagination")
            if args.check:
                if fresh.read_bytes() != target.read_bytes():
                    raise ValueError("Changed " + target.name)
            else:
                target.write_bytes(fresh.read_bytes())
            print(NOTICE, target.name, flush=True)


if __name__ == "__main__":
    main()
