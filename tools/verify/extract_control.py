#!/usr/bin/env python3
"""Positive control using a temporary copy of the entire Astra extract."""
import argparse
from collections import Counter
from itertools import groupby
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import NOTICE
from verify.extract_compare import ACCEPTANCE, DISAGREEMENT, UNKNOWN, cause_counts, classes, compare
from verify.extract_io import Shards, metadata, read_rows


def inject(rows):
    """Keep ordinal gaps so a single removal does not relabel the rest of a file."""
    edits = {
        "file": [("root_id", "injected-root")],
        "id": [("kind", "injected"), ("class", "unparsed")],
        "provision": [("id", "injected"), ("label", "injected"), ("status", "injected"),
                      ("host", None), ("lang", "injected")],
        "ref": [("href", "injected"), ("kind", "injected"), ("host", None),
                ("ref_id", "injected"), ("site_id", "injected")],
        "note": [("identifiers", ["injected"]), ("provision_id", "injected"),
                 ("titles", ["injected"]), ("dates", ["injected"])],
        "lang": [("kind", "injected")],
    }
    drop = {"id", "note", "ref", "provision"}
    extra = drop.copy()
    first = None
    header = next(rows)
    if header["version"] == 2:
        for kind in ("ref", "provision"):
            edits[kind].append(("non_operative", None))
    yield header
    for (filename, kind), group in groupby(rows, lambda r: (r["file"], r["type"])):
        if first is None:
            first = filename
        if filename == first:
            for row in group:
                yield dict(row, accepted=False, reasons=["control"]) if kind == "file" else row
            continue
        for row in group:
            if kind in drop:
                drop.remove(kind)
                continue
            if edits[kind]:
                key, value = edits[kind][0]
                if key in ("host", "non_operative"):
                    other = "non_operative" if key == "host" else "host"
                    if row.get(other):
                        yield row
                        continue
                    value = not row[key]
                edits[kind].pop(0)
                yield dict(row, **{key: value})
            else:
                yield row
        if kind in extra:
            extra.remove(kind)
            added = dict(row, ordinal=row["ordinal"] + 1)
            if kind in ("id", "note"):
                added["id"] = "injected-extra"
            yield added
    if drop or extra or any(edits.values()):
        raise ValueError("Insufficient records to exercise every class")


def control(source):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        writer = Shards(folder / "copy")
        for row in inject(read_rows(source)):
            writer.add(row)
        writer.finish({})
        result = compare(folder / "copy", source, folder / "diff")
    expected = Counter(dict.fromkeys(classes(result["astra"]["version"]), 1))
    expected[UNKNOWN] = 0
    if result["counts_all"] != expected:
        raise ValueError("Injected changes were not isolated")
    expected[ACCEPTANCE] = 0
    if result["counts_both_accepted"] != expected:
        raise ValueError("Wrong common population")
    for field, count in (("cause", sum(result["counts_all"].values())),
                         ("cause_both_accepted", sum(result["counts_both_accepted"].values()))):
        causes = cause_counts()
        causes[DISAGREEMENT] = count
        if result[field] != causes:
            raise ValueError("Injected change misclassified as a projection or scope difference")
    return dict(notice=NOTICE, source=result["astra"], populations=result["populations"],
                cause=result["cause"], cause_both_accepted=result["cause_both_accepted"],
                counts_all=result["counts_all"], counts_both_accepted=result["counts_both_accepted"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("extract", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=Path("results/astra/extract-direct-v2"))
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    result = control(args.extract)
    if not args.check:
        args.out.mkdir(parents=True, exist_ok=True)
    metadata(args.out, "control.json", result, args.check)
    print(NOTICE, sum(result["counts_all"].values()), "isolated changes")
