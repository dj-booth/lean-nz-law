"""Exact raw XML counts and pilot vocabulary delta. Structural checks only, never legal advice."""
import argparse
import hashlib
import heapq
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.parsers import expat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import NOTICE, dump, inputs, pages, records

KINDS = ("prov", "subprov", "label-para", "part", "subpart", "schedule",
         "head1", "head2", "head3", "head4", "head5", "crosshead", "form", "preamble",
         "schedule.amendments.group1", "schedule.amendments.group2",
         "schedule.amendments.group3", "def-para")
STATIC = ("ids", *KINDS, "intref", "extref", "leg-title", "leg-title@href", "xml:lang=mi-NZ")
FLAGS = ("deletion-status", "quote", "in.amend")
NUMBER = re.compile(r"([A-Za-z]*)([0-9]+)$")


class Vocabulary:
    def __init__(self):
        self.tags = Counter()
        self.attributes = defaultdict(Counter)
        self.pairs = set()

    def count(self, path):
        row = Counter()

        def start(tag, attrs):
            self.tags[tag] += 1
            row[tag] += 1
            if "id" in attrs:
                row["ids"] += 1
                row["id." + tag] += 1
            if tag == "leg-title" and "href" in attrs:
                row["leg-title@href"] += 1
            if attrs.get("xml:lang") == "mi-NZ":
                row["xml:lang=mi-NZ"] += 1
            for key, value in attrs.items():
                self.attributes[key][value] += 1
                self.pairs.add((tag, key))
                if key in FLAGS:
                    row[key + "=" + value] += 1

        parser = expat.ParserCreate()
        parser.StartElementHandler = start
        try:
            with path.open("rb") as data:
                parser.ParseFile(data)
        except expat.ExpatError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        return row


def encode(values):
    """Group only consecutive equal-width decimal suffixes. Never fill gaps."""
    last = None
    for value in sorted(values):
        match = NUMBER.fullmatch(value) if len(values) > 100 else None
        if match:
            prefix, digits = match.groups()
            number = int(digits)
            if last and (prefix, len(digits), number) == (last[0], last[1], last[3] + 1):
                last[3] = number
                continue
        if last:
            yield last
            last = None
        if match:
            last = [prefix, len(digits), number, number]
        else:
            yield value
    if last:
        yield last


def decode(entry):
    if isinstance(entry, str):
        yield entry
    else:
        prefix, width, lo, hi = entry
        for number in range(lo, hi + 1):
            yield prefix + str(number).zfill(width)


def summary(counts):
    digest = hashlib.sha256()
    for value in sorted(counts):
        digest.update((json.dumps([value, counts[value]], ensure_ascii=False) + "\n").encode())
    return dict(distinct=len(counts), occurrences=sum(counts.values()), sha256=digest.hexdigest(),
                top_10=[list(t) for t in heapq.nsmallest(10, counts.items(), key=lambda pair: (-pair[1], pair[0]))])


def difference(pilot, full, full_values=None):
    delta = dict(new_elements=sorted(full.tags.keys() - pilot.tags.keys()),
                 new_attributes=sorted(full.attributes.keys() - pilot.attributes.keys()),
                 new_element_attributes=sorted(full.pairs - pilot.pairs),
                 new_values={}, distinct_new_values={}, large_values={})
    def additions(attr):
        known = pilot.attributes.get(attr, {})
        return {v: count for v, count in full.attributes[attr].items() if v not in known}

    for attr in sorted(full.attributes):
        counts = additions(attr)
        if counts:
            delta["distinct_new_values"][attr] = len(counts)
            if len(counts) <= 100:
                delta["new_values"][attr] = sorted(counts)
            else:
                delta["large_values"][attr] = summary(counts)
    if full_values is not None:
        pages(full_values, "values", ([attr, entry] for attr in delta["large_values"]
                                      for entry in encode(additions(attr))))
    delta["encoding"] = ("Large sets have the ten most frequent new values, ties in lexical order. "
                         "SHA-256 covers all [value, count] JSON lines in value order. "
                         "Use --full-values outside the checkout for complete value pages.")
    return delta


def build(corpus, pilot_dir, out, full_values=None):
    pilot, full = Vocabulary(), Vocabulary()
    pilot_files = sorted(pilot_dir.rglob("*.xml"))
    if not pilot_files:
        raise ValueError("empty pilot")
    for path in pilot_files:
        pilot.count(path)
    names = {r["version_id"]: r["work_id"] for r in records(corpus) if r["xml_path"]}
    total, rows, anchors = Counter(), {}, {}
    for path in inputs(corpus):
        key = names.pop(path.stem)
        if key in rows:
            raise ValueError("duplicate work " + key)
        raw = full.count(path)
        total.update(raw)
        rows[key] = {k: n for k, n in raw.items() if k in STATIC or "=" in k}
        anchors[key] = [raw["id." + tag] for tag in KINDS]
    if names:
        raise ValueError("missing XML " + repr(sorted(names)))
    columns = [*STATIC, *sorted(k for k in total if "=" in k and k not in STATIC)]
    vectors = {key: [row.get(k, 0) for k in columns] for key, row in rows.items()}
    assert len(set(columns)) == len(columns)
    assert list(map(sum, zip(*vectors.values()))) == [total[k] for k in columns]
    delta = difference(pilot, full, full_values)
    dump(out / "markup.json", dict(pilot_files=len(pilot_files), elements=full.tags, **delta))
    dump(out / "target-ids.json", dict(columns=KINDS,
         totals={k: total["id." + k] for k in KINDS}, per_instrument=anchors), compact=True)
    dump(out / "census.json", dict(files=len(rows), columns=columns,
         totals={k: total[k] for k in columns}, per_instrument=vectors,
         id_bearing_kinds="target-ids.json", pilot_delta="markup.json"), compact=True)
    print(NOTICE, len(rows), "instruments,", len(delta["new_elements"]), "new elements")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("pilot_xml", type=Path)
    ap.add_argument("--out", type=Path, default=Path("results/astra"))
    ap.add_argument("--full-values", type=Path, help="optional local pages for large value sets")
    args = ap.parse_args()
    if args.full_values and args.full_values.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        ap.error("full value pages must stay outside the checkout")
    build(args.corpus, args.pilot_xml, args.out, args.full_values)
