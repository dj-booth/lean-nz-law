#!/usr/bin/env python3
"""Tabulate non-operative provisions, notes and incoming host references by file."""
import argparse
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.corpus import NOTICE, dump, inputs
from verify.extract_context import Context
from verify.extract_report import KINDS, documents


def inventory(source, corpus):
    paths = {p.name: p for p in inputs(corpus)}
    files, copies, incoming = {}, Counter(), Counter()
    for file, rows in documents(source):
        name = file["file"]
        path = paths.pop(name)
        provisions, notes, internal = [], Counter(), Counter()
        for row in rows:
            kind = row["type"]
            if kind == "id" and row["class"] == "target":
                copies[row["id"]] += 1
            elif kind == "provision":
                provisions.append(row)
            elif kind == "note" and row["provision_id"]:
                notes[row["provision_id"]] += 1
            elif kind == "ref" and row["host"] and row["href"]:
                if row["kind"] == "intref":
                    internal[row["href"]] += 1
                else:
                    incoming[row["href"], row["kind"]] += 1
        if not any(p["non_operative"] for p in provisions):
            continue

        context = Context(path)
        blocks, selected = Counter(), set()
        for p in provisions:
            block = context.provision(p)
            if block:
                blocks[block] += 1
                if p["id"]:
                    selected.add(p["id"])
                elif p["kind"] == "prov":
                    raise ValueError("Cannot locate notes on anonymous prov in " + name)
        if len(provisions) != len(context.provisions):
            raise ValueError("Provision count changed in " + name)
        targets = {ident for ident, (_, block) in context.targets.items() if block}
        if not selected <= targets:
            raise ValueError("Missing non-operative target in " + name)
        files[name] = dict(file=name, work=file["work"], title=context.title, series=context.series,
                           all=len(provisions),
                           non_operative=sum(blocks.values()), blocks=blocks,
                           notes=sum(notes[i] for i in selected), hits=Counter(), other_targets=Counter(),
                           targets={i: i in selected for i in sorted(targets)})
        for i in targets:
            key = "hits" if i in selected else "other_targets"
            if internal[i]:
                files[name][key]["intref"] += internal[i]
    if paths:
        raise ValueError("Extract omits XML files")
    external_kinds = {kind for _, kind in incoming}
    for item in files.values():
        for ident, direct in item.pop("targets").items():
            key = "hits" if direct else "other_targets"
            for kind in sorted(external_kinds):
                if incoming[ident, kind]:
                    if copies[ident] != 1:
                        raise ValueError("Ambiguous incoming link " + ident)
                    item[key][kind] += incoming[ident, kind]
    rows = sorted(files.values(), key=lambda r: (-r["non_operative"], r["work"]))
    return rows


def table(rows):
    lines = ["# Non-operative provisions by instrument", "",
             "Structural checks only, never legal advice. The table uses the 14 December 2026 corpus "
             "and the 15 December scope decision. Each row is one file with a non-operative provision.", "",
             "**All** includes every provision row, including quoted and amending text. **Notes** counts "
             "history notes with the same file and nearest enclosing non-operative `prov` ID.", "",
             "**Direct** counts host references to non-operative provision IDs. **Other** counts host "
             "references to other structural targets in those blocks, such as schedules. Each cell gives "
             "**all references (cross-references)**. Cross-references are intref, extref and leg-title. "
             "The remaining hits are Arbortext links and page references. Each occurrence counts at any "
             "site status. Internal links stay in their file.", "",
             "**Block** gives the outermost qualifying XML element or attribute. Struck words have no "
             "provision rows. LI and SL follow the XML series. Five regulations lack a series and are "
             "shown as SR using their sr.no. [File names and link kinds](../../results/astra/brief10/nonoperative.json)",
             "", "| Work | Non-operative | All | Notes | Direct | Other | Block |",
             "|---|---:|---:|---:|---:|---:|---|"]

    def cells(row):
        values = [f"{row[k]:,}" for k in ("non_operative", "all", "notes")]
        for key in ("hits", "other_targets"):
            hits = row[key]
            cross = sum(hits.get(k, 0) for k in KINDS)
            values.append(f"{sum(hits.values()):,} ({cross:,})" if hits else "0")
        return " | ".join(values)

    totals = dict(non_operative=0, all=0, notes=0, hits=Counter(), other_targets=Counter())
    for row in rows:
        series, year, number = row["work"].rsplit("_", 2)
        prefix = "Act" if series == "act_public" else {
            "secondary-legislation": "SL", "legislative-instrument": "LI", "statutory-regulation": "SR", None: "SR"
        }[row["series"]]
        blocks = ", ".join(f"`{key}`" for key in sorted(row["blocks"]))
        title = row["title"].replace("|", "&#124;")
        lines.append(f"| {prefix} {year}/{int(number)} · {title} | {cells(row)} | {blocks} |")
        for key in totals:
            if isinstance(totals[key], Counter):
                totals[key].update(row[key])
            else:
                totals[key] += row[key]
    lines.append(f"| **{len(rows)} files** | {cells(totals)} | |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--table", type=Path, required=True)
    ap.add_argument("--json", type=Path, required=True)
    args = ap.parse_args()
    rows = inventory(args.source, args.corpus)
    args.table.write_text(table(rows), encoding="utf-8")
    dump(args.json, dict(rows=rows))
    print(NOTICE, len(rows), "files")
