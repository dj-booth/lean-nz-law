"""Run only with an isolated, extracted Claude tree. Structural checks only, never legal advice."""
import json
import sys
from collections import defaultdict
from pathlib import Path


def collect(pipeline, corpus, output, ungated=False):
    # Keep Claude's nzlaw modules out of the independent XML review process.
    sys.path.insert(0, str(pipeline / "tools"))
    from nzlaw.parse_xml import UnknownMarkup, parse_instrument
    from nzlaw.faults import duplicate_labels

    options = {"vocabulary": False} if ungated else {}
    files = sorted((corpus / "xml").rglob("*.xml"))
    refusals, affected = [], {}
    for path in files:
        name = path.relative_to(corpus).as_posix()
        try:
            doc = parse_instrument(path.read_bytes(), name, "pco", **options)
        except UnknownMarkup as exc:
            refusals.append([name, str(exc)])
            continue
        rows = duplicate_labels([doc])
        if not rows:
            continue
        indexes = defaultdict(list)
        for i, item in enumerate(doc["provisions"]):
            indexes[item["ctx"], item["lang"], "/".join(item["scope"])].append(i)
        for row in rows:
            positions = indexes[row["ctx"], row["lang"], row["scope"]]
            assert [doc["provisions"][i]["id"] for i in positions] == row["ids"]
            row["members"] = positions
        affected[name] = dict(rows=rows, provisions=len(doc["provisions"]))
    output.write_text(json.dumps(dict(notice="Structural checks only, never legal advice.",
                                      files=len(files), refused=refusals, affected=affected),
                                 ensure_ascii=False, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pipeline", "corpus", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--ungated", action="store_true", help="compare a newer tree to the pre-gate corpus")
    collect(**vars(parser.parse_args()))
