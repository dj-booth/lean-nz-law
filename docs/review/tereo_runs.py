"""Recover the node runs behind Astra's 115 te reo parity pairs at 8600dd4.

Review evidence for AUDIT-5 item 7. Astra's pairing (tools/verify/parallels.py
at 8600dd4) is imported unchanged from `git archive 8600dd4 tools` and run
read-only. Its module-level `compare(mi, en)` is wrapped so that each pair's
two node lists are recorded before Astra compares them. Each node is named as
Astra names it: its id, or "tag#n" where n is its 1-based position in
document order (root.iter()).

The run is checked against Astra's committed results/astra/parity.json at
8600dd4: every instrument's pairs (site, basis, starts, counts,
differences), undetermined list and outcome must come out identical, or the
script stops. With --all, every corpus file is analysed, as Astra's build()
does, and the instrument set and totals must match too.

Writes OUT_JSON (one line per pair): per instrument, its pairs in Astra's
order with the anchors of both runs, whether Astra found no differences
("same structure"), and Astra's difference records with their classes. It
writes no text of the legislation: anchors, and Astra's records (tags, labels
and positions). tools/tereo_parity.py reads it.

usage: tereo_runs.py ASTRA_TOOLS CORPUS PARITY_JSON OUT_JSON [--all]

ASTRA_TOOLS is the extracted tools/ directory, CORPUS the directory holding
manifest.jsonl and xml/. Imports only Astra's code (its nzlaw package shares
this repository's package name). Structural checks only, never legal advice.
"""
import json
import sys
import time
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ASTRA_TOOLS, CORPUS, PARITY, OUT = map(Path, sys.argv[1:5])
ALL = "--all" in sys.argv[5:]
sys.path.insert(0, str(ASTRA_TOOLS))
from verify import parallels  # noqa: E402
from verify.corpus import inputs, records  # noqa: E402

ASTRA_COMMIT = "8600dd4cdfd788a252f3afd573c1480e14389afe"
captured = []
original = parallels.compare


def spy(left, right):
    captured.append((list(left), list(right)))
    return original(left, right)


parallels.compare = spy


def plain(value):
    return json.loads(json.dumps(value, ensure_ascii=False))


def runs(path):
    """Astra's result for one file, with the two runs of each pair."""
    root = ET.parse(path).getroot()
    captured.clear()
    result = parallels.analyse(root)
    if not result:
        return None, []
    serial = {n: i for i, n in enumerate(root.iter(), 1)}

    def anchor(n):
        return n.get("id") or f"{n.tag}#{serial[n]}"

    if len(captured) != len(result["pairs"]):
        raise SystemExit(f"{path.name}: {len(captured)} comparisons for {len(result['pairs'])} pairs")
    sides = []
    for (mi, en), pair in zip(captured, result["pairs"]):
        if [anchor(mi[0]), anchor(en[0])] != pair["starts"]:
            raise SystemExit(f"{path.name}: recorded runs do not start at {pair['starts']}")
        sides.append(([anchor(n) for n in mi], [anchor(n) for n in en]))
    return result, sides


def write(path, data):
    """JSON with one line per pair, so a diff shows which pair changed."""

    lines, items = ["{"], list(data.items())
    for i, (key, value) in enumerate(items):
        end = "," if i < len(items) - 1 else ""
        if key != "per_instrument":
            lines.append(f" {json.dumps(key)}: {json.dumps(value, ensure_ascii=False)}{end}")
            continue
        lines.append(f" {json.dumps(key)}: [")
        for j, instrument in enumerate(value):
            head = {k: v for k, v in instrument.items() if k != "pairs"}
            lines.append("  " + json.dumps(head, ensure_ascii=False)[:-1] + ', "pairs": [')
            pairs = instrument["pairs"]
            lines += ["   " + json.dumps(p, ensure_ascii=False) + ("," if n < len(pairs) - 1 else "")
                      for n, p in enumerate(pairs)]
            lines.append("  ]}" + ("," if j < len(value) - 1 else ""))
        lines.append(" ]" + end)
    lines.append("}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    started = time.time()
    astra = json.loads(PARITY.read_text(encoding="utf-8"))
    per = astra["per_instrument"]
    instruments, problems = [], []
    for work_id, entry in sorted(per.items()):
        path = CORPUS / entry["file"]
        result, sides = runs(path)
        mine = plain(dict(title=entry["title"], file=entry["file"], **result))
        if mine != entry:
            problems.append(work_id)
            continue
        pairs = []
        for number, (pair, (mi, en)) in enumerate(zip(result["pairs"], sides), 1):
            classes = Counter(d["category"] for d in pair["differences"])
            pairs.append(dict(
                number=number, site=pair["site"], basis=pair["basis"], starts=pair["starts"],
                astra_same_structure=not pair["differences"], astra_classes=dict(sorted(classes.items())),
                astra_differences=plain(pair["differences"]), mi=mi, en=en))
        instruments.append(dict(work_id=work_id, title=entry["title"], file=entry["file"],
                                outcome=entry["outcome"], undetermined=len(entry["undetermined"]),
                                pairs=pairs))
    if problems:
        raise SystemExit(f"Astra's 8600dd4 code does not reproduce parity.json for {problems}")
    checked_all = None
    if ALL:
        names = {r["version_id"]: r for r in records(CORPUS) if r["xml_path"]}
        files = inputs(CORPUS)
        found = {}
        for path in files:
            root = ET.parse(path).getroot()
            result = parallels.analyse(root)
            if result:
                found[names[path.stem]["work_id"]] = result
        totals = Counter(r["outcome"] for r in found.values())
        same = (len(files) == astra["files"] and set(found) == set(per)
                and dict(totals) == astra["outcomes"]
                and sum(len(r["pairs"]) for r in found.values()) == astra["pairs"]
                and sum(r["explicit"] for r in found.values()) == astra["explicit"])
        if not same:
            raise SystemExit("the full corpus run does not give Astra's 38 instruments and totals")
        checked_all = dict(files=len(files), instruments=len(found), outcomes=dict(sorted(totals.items())))
    pairs = [p for i in instruments for p in i["pairs"]]
    data = dict(
        notice="Structural checks only, never legal advice. Anchors from Astra's pairing at 8600dd4.",
        astra_commit=ASTRA_COMMIT,
        astra_code="tools/verify/parallels.py (with tools/nzlaw/parity.py, tools/nzlaw/amend.py, "
                   "tools/verify/corpus.py), imported unchanged",
        reproduces_parity_json=True,
        full_corpus_check=checked_all,
        instruments=len(instruments),
        pairs=len(pairs),
        astra_same_structure=sum(p["astra_same_structure"] for p in pairs),
        astra_classes={k: dict(instruments=sum(any(p["astra_classes"].get(k) for p in i["pairs"])
                                               for i in instruments),
                               differences=sum(p["astra_classes"].get(k, 0) for p in pairs))
                       for k in parallels.CLASSES},
        per_instrument=instruments,
    )
    write(OUT, data)
    print(f"{len(instruments)} instruments, {len(pairs)} pairs, {data['astra_same_structure']} same structure; "
          f"reproduces parity.json; full corpus {checked_all}; {time.time() - started:.0f} s")


if __name__ == "__main__":
    main()
