#!/usr/bin/env python3
"""Arbortext links read as the references they stand for (queue 12 item 2;
docs/ARBOR-LINKS.md). A measurement, not findings and not a Lean claim.

  python3 docs/review/arbor_links.py EXTRACT_V3 NORM OUT_JSON [CORPUS_MANIFEST]

EXTRACT_V3 is a version 3 canonical extract (tools/extract.py), NORM the
normalized JSON it was written from (tools/ingest.py), for each link's
markupType (``link_kind``), which the extract does not carry. With the
corpus manifest.jsonl, the instruments named are given their titles.

1. The instruments with Arbortext links in host text, and those whose host
   text has no intref, extref or leg-title (the report's coverage warning
   counts 1,912).
2. Where each host link's target id is (the citing instrument, one other,
   several, nowhere in the corpus) and what the first element holding it is,
   as docs/review/atidlm_targets.py measures it from the corpus index
   (results/review/atidlm-targets.json): here from the extract's target
   facts alone.
3. Three recounts in one streaming pass (nzlaw.extract_recount, which equals
   the report byte for byte): the extract as it is; with every host link
   whose kind is intref, extref or leg-title read as that kind; and with only
   the links of the instruments in (1) read so. The differences are what the
   report's existing rules would count for the links. The three
   amending-provision links stay unread: the amendment-link check reads
   history notes.
4. The links counted as unverified, by occurrence and by distinct target id
   (queue 14, after Astra 13): links read as extref or leg-title whose
   target id no corpus file holds, which must equal the recounts' added
   unverified references.

The target facts come from the extract; each link's kind comes from the
normalized JSON, as version 3 does not carry it, so none of this is a count
from the extract alone. Two streaming passes over the extract; no file's
rows are kept once read.
Structural checks of published text, not legal advice. Not an official
version.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw import DISCLAIMER  # noqa: E402
from nzlaw import extract_recount as R  # noqa: E402
from nzlaw.extract_format import iter_rows  # noqa: E402

LINKS = ("atidlm:link", "resourcepair")
READ_AS = ("intref", "extref", "leg-title")


def xml_name(path: str) -> str:
    return PurePosixPath(path.replace("\\", "/")).name


def link_kinds(norm: Path) -> dict[str, dict[int, str]]:
    """XML file name -> {ref ordinal in the extract: link_kind}, for the files
    with links. The extract numbers a file's references in document order."""

    found = {}
    for path in sorted(norm.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        refs = sorted(document["refs"], key=lambda item: item["order"])
        kinds = {n: ref.get("link_kind") or "unknown" for n, ref in enumerate(refs, 1) if ref["kind"] in LINKS}
        if kinds:
            found[xml_name(document["source_path"])] = kinds
    return found


def files_of(source: Path):
    """(header, file record, rows by type) per file, streaming."""

    header, record, rows = None, None, {}
    for row in iter_rows(source):
        if row["type"] == "header":
            header = row
            continue
        if row["type"] == "file":
            if record is not None:
                yield header, record, rows
            record, rows = row, {}
            continue
        rows.setdefault(row["type"], []).append(row)
    if record is not None:
        yield header, record, rows


def deltas(after: dict, before: dict) -> dict:
    """What reading the links added to each count of the report's summary."""

    a, b = after["summary"], before["summary"]
    out = {name: a[name] - b[name] for name in R.LISTS + ("references_with_findings",)}
    out["by_reference_kind"] = {}
    for name in R.ROW_LISTS:
        scopes = sorted(set(a["by_reference_kind"][name]) | set(b["by_reference_kind"][name]))
        table = {scope: a["by_reference_kind"][name].get(scope, 0) - b["by_reference_kind"][name].get(scope, 0)
                 for scope in scopes}
        out["by_reference_kind"][name] = {scope: number for scope, number in table.items() if number}
    out["external_unverified_by_reason"] = {
        reason: a["external_unverified_by_reason"][reason] - b["external_unverified_by_reason"][reason]
        for reason in a["external_unverified_by_reason"]}
    out["live_sites"] = {name: a["live_sites"][name] - b["live_sites"][name]
                         for name in R.LISTS + ("references_with_findings",)}
    out["host_id_clashes"] = a["host_id_clashes"] - b["host_id_clashes"]
    return out


def measure(extract: Path, norm: Path, titles: dict[str, str]) -> dict:
    kinds = link_kinds(norm)
    # Pass 1: the host links, and the instruments whose host cross-references
    # are all links.
    links = []  # (file, root id, ordinal, target id, link kind)
    with_links, only_links = set(), set()
    header = None
    for header, record, rows in files_of(extract):
        refs = rows.get("ref", ())
        host_links = [ref for ref in refs if ref["host"] and ref["kind"] in LINKS]
        if not host_links:
            continue
        name = record["file"]
        with_links.add(name)
        if not any(ref["host"] and ref["kind"] in R.CROSS_REFERENCE_KINDS for ref in refs):
            only_links.add(name)
        for ref in host_links:
            links.append((name, record["root_id"], ref["ordinal"], ref["href"] or "", kinds[name][ref["ordinal"]]))
    wanted = {link[3] for link in links if link[3]}

    # Pass 2: who holds the links' targets, and the three recounts.
    holders: dict[str, list[tuple]] = collections.defaultdict(list)
    base, every, subset = R.Recount(), R.Recount(), R.Recount()
    read = collections.Counter()
    for _, record, rows in files_of(extract):
        name = record["file"]
        seen = set()
        for row in rows.get("id", ()):
            if row["id"] in wanted and row["id"] not in seen:
                seen.add(row["id"])
                holders[row["id"]].append((record["root_id"], row["class"], row["scope"], row["status"], name,
                                           record["status"]))
        base.add_file(record, rows)
        if name not in with_links:
            every.add_file(record, rows)
            subset.add_file(record, rows)
            continue
        refs = []
        for ref in rows.get("ref", []):
            kind = kinds[name].get(ref["ordinal"]) if ref["kind"] in LINKS else None
            if ref["host"] and kind in READ_AS:
                refs.append({**ref, "kind": kind})
                read[f"all {kind}"] += 1
                if name in only_links:
                    read[f"subset {kind}"] += 1
            else:
                refs.append(ref)
        every.add_file(record, {**rows, "ref": refs})
        subset.add_file(record, {**rows, "ref": refs} if name in only_links else rows)

    def place_and_holder(own: str, ident: str) -> tuple[str, str]:
        if not ident:
            return "no target id", "none"
        found = holders.get(ident, [])
        if not found:
            return "nowhere in the corpus", "none"
        mine = [item for item in found if item[0] == own]
        others = {item[0] for item in found if item[0] != own}
        if mine:
            place = "own instrument and others" if others else "own instrument only"
        else:
            place = "one other instrument" if len(others) == 1 else "several other instruments"
        first = (mine or found)[0]
        cls = "non-target" if first[1] == "non-target" else ("non-host" if first[2] == "non-host" else "host")
        return place, f"{cls}, {first[3]}"

    by_place, by_holder, subset_by_holder = collections.Counter(), collections.Counter(), collections.Counter()
    holder_status, into = collections.Counter(), collections.Counter()
    for name, root, _, ident, kind in links:
        place, holder = place_and_holder(root, ident)
        by_place[f"{kind} | {place}"] += 1
        by_holder[f"{kind} | {place} | {holder}"] += 1
        if name not in only_links:
            continue
        subset_by_holder[f"{kind} | {place} | {holder}"] += 1
        found = holders.get(ident, []) if ident else []
        hosts = [item for item in found if item[1] == "target" and item[2] != "non-host"]
        if kind in ("extref", "leg-title") and len(hosts) == 1:
            holder_status[f"{kind} | {hosts[0][5]}"] += 1
            into[hosts[0][4]] += 1
        elif kind == "intref" and found:
            holder_status[f"{kind} | own instrument {found[0][5]}"] += 1

    counts = {"base": base.finish(), "every": every.finish(), "subset": subset.finish()}
    committed = json.loads((ROOT / "results/extract/recount.json").read_text(encoding="utf-8"))
    added = {"all_instruments": deltas(counts["every"], counts["base"]),
             "those_instruments_only": deltas(counts["subset"], counts["base"])}

    def unverified(group: str) -> dict:
        idents = [ident for name, _, _, ident, kind in links
                  if kind in ("extref", "leg-title") and ident and not holders.get(ident)
                  and (group == "all_instruments" or name in only_links)]
        return {"occurrences": len(idents), "distinct_ids": len(set(idents)),
                "occurrences_equal_the_added_unverified_references":
                    len(idents) == added[group]["external_unverified_refs"]}

    return {
        "kind": "arbortext-links-read-as-references",
        "disclaimer": DISCLAIMER,
        "note": ("Host Arbortext links (atidlm:link, and one resourcepair outside a link) read as the reference "
                 "kind their resource pair names, under the report's existing rules: the targets' facts from the "
                 "version 3 extract, and each link's kind (link_kind, the pair's markupType) from the normalized "
                 "JSON, since version 3 does not carry it, so this is not a count from the extract alone. A "
                 "measurement of what no check reads: not findings, not a Lean claim, and no headline count "
                 "changes."),
        "extract": {key: header[key] for key in ("version", "parser_revision", "corpus_files")},
        "base_recount_equals_results_extract_recount": R.compare(counts["base"], committed)["equal"],
        "instruments_with_host_links": len(with_links),
        "instruments_whose_host_cross_references_are_all_links": len(only_links),
        "host_links": len(links),
        "host_links_in_those_instruments": sum(1 for link in links if link[0] in only_links),
        "by_kind_and_place": dict(sorted(by_place.items())),
        "by_kind_place_and_holder": dict(sorted(by_holder.items())),
        "those_instruments_by_kind_place_and_holder": dict(sorted(subset_by_holder.items())),
        "read_as_references": {
            "links_read": dict(sorted(read.items())),
            "all_instruments": added["all_instruments"],
            "those_instruments_only": added["those_instruments_only"],
        },
        "those_instruments_by_holding_instrument_status": dict(sorted(holder_status.items())),
        "those_instruments_external_links_into": {
            "instruments": len(into),
            "links": sum(into.values()),
            "most": [{"file": name, "title": titles.get(name), "links": number}
                     for name, number in into.most_common(15)],
        },
        "unverified_links": {
            "note": ("Links read as extref or leg-title whose target id no corpus file holds: occurrences, and the "
                     "distinct target ids they refer to (queue 14, after Astra 13)."),
            "all_instruments": unverified("all_instruments"),
            "those_instruments_only": unverified("those_instruments_only"),
        },
    }


def main(argv: list[str]) -> int:
    if len(argv) not in (3, 4):
        print(__doc__, file=sys.stderr)
        return 2
    extract, norm, out = Path(argv[0]), Path(argv[1]), Path(argv[2])
    titles: dict[str, str] = {}
    if len(argv) == 4:
        with open(argv[3], encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                if row.get("xml_path"):
                    titles[xml_name(row["xml_path"])] = row.get("title")
    result = measure(extract, norm, titles)
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "base_recount_equals_results_extract_recount", "instruments_with_host_links",
        "instruments_whose_host_cross_references_are_all_links", "host_links",
        "host_links_in_those_instruments")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
