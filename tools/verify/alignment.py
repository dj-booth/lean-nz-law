"""Full-corpus bilingual structure, including untagged candidates. Not legal advice."""
import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.parity import alignment, ordered_structure, prose_mi, untagged_runs
from verify.archives import extract, revision
from verify.corpus import NOTICE, compare_reports, dump, inputs, records
from verify.duplicates import inspect, signals
from verify.parallels import analyse, has_marker
from verify.review import execute, read
from verify.review_duplicates import join

REV = revision("fcf050a")
RESULTS = ROOT / "results/astra"


def archived(corpus, archives):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        extract(ROOT, folder, [REV], archives)
        target = folder / "groups.json"
        execute(folder, sys.executable, "-IB", ROOT / "tools/verify/duplicate_source.py",
                folder / REV[:7], corpus.resolve(), target)
        return read(target)


def group_alignment(root, document, source):
    for row, group in join(root, document):
        if row["kind"] != "parallel-text":
            continue
        members = []
        for m in group:
            signal = ("mi-NZ" if has_marker(m.node) else
                      "prose screen" if any(prose_mi(" ".join(t.itertext())) for t in m.node.iter("text"))
                      else "undetermined")
            members.append(dict(position=m.position, id=m.node.get("id"), signal=signal,
                                **ordered_structure([m.node])))
        yield dict(work=source, path=row["path"], members=members,
                   same_order=all(m["labels"] == members[0]["labels"] for m in members),
                   same_counts=all(m["counts"] == members[0]["counts"] for m in members))


def possible(root, rows):
    nodes = list(root.iter())
    parents = {child: n for n in nodes for child in n}
    for _, kind, scope, label, values in rows:
        if kind != "possible_untagged_parallel":
            continue
        evidence = signals(scope, values, nodes, parents)
        ordered = sorted(values["en"], key=lambda x: (x[0] or str(x[1])) not in evidence)
        mi, en = [nodes[pos-1] for _, pos, _ in ordered]
        yield dict(label=label, site=scope, basis=next(iter(evidence.values()))[1],
                   starts=[mi.get("id"), en.get("id")], positions=[x[1] for x in ordered],
                   **alignment([mi], [en]))


def build(corpus, out, data):
    tagged = read(RESULTS / "parity.json")
    old = tagged["per_instrument"]
    versions = {m["version_id"]: m["work_id"] for m in records(corpus) if m["xml_path"]}
    paired, candidates, groups, undetermined = [], [], [], []
    files = inputs(corpus)
    total = 0
    for path in files:
        work = versions.pop(path.stem)
        root = ET.parse(path).getroot()
        details = []
        report = analyse(root, lambda mi, en: details.append(alignment(mi, en)))
        if report:
            previous = old.pop(work)
            if report["pairs"] != previous["pairs"] or report["explicit"] != previous["explicit"]:
                raise ValueError("Tagged replay changed " + work)
            total += report["explicit"]
            if not details:
                undetermined.append(work)
            for pair, evidence in zip(report["pairs"], details):
                paired.append(dict(work=work, site=pair["site"], starts=pair["starts"],
                                   basis=pair["basis"], **evidence))
        counts, rows = inspect(root)
        if counts["prov.possible_untagged_parallel"]:
            candidates.extend(dict(work=work, **r) for r in possible(root, rows))
        candidates.extend(dict(work=work, **r) for r in untagged_runs(root))
        doc = data["affected"].get(path.relative_to(corpus).as_posix())
        if doc and any(r["kind"] == "parallel-text" for r in doc["rows"]):
            groups.extend(group_alignment(root, doc, work))
    if versions or old or total != tagged["explicit"] or len(paired) != tagged["pairs"] or len(groups) != 213:
        raise ValueError("Missing source coverage")
    joined = {(g["work"], tuple(m["position"] for m in g["members"])) for g in groups}
    for candidate in candidates:
        candidate["claude_group"] = (candidate["work"], tuple(sorted(candidate.get("positions", [])))) in joined
    result = dict(files=len(files), revision=REV, explicit=total, instruments=tagged["instruments"],
                  classes=tagged["classes"], undetermined=undetermined, tagged=paired,
                  candidates=candidates, basis=Counter(r["basis"] for r in candidates),
                  claude_groups=groups, overlaps=sum(c["claude_group"] for c in candidates))
    dump(out / "alignment.json", result, compact=True)
    if (out / "alignment.json").stat().st_size >= 1000000:
        raise ValueError("Page required")
    print(NOTICE, total, len(paired), len(groups), result["basis"], result["overlaps"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--archives", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if not __debug__:
        raise SystemExit("Use ordinary Python")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        build(args.corpus, folder, archived(args.corpus, args.archives))
        if args.check:
            compare_reports(folder, RESULTS, "alignment")
        else:
            (RESULTS / "alignment.json").write_bytes((folder / "alignment.json").read_bytes())


if __name__ == "__main__":
    main()
