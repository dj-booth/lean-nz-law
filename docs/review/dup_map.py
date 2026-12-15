"""Map the duplicate-label rows of one corpus run to another: old kind to new kind, with groups merged or split.

Review evidence for queue 06 item 4 (AUDIT-6 discrepancy 2). Each input is
the OUT.json of `docs/review/dup_corpus.py`, one row per duplicate group,
over the same corpus at two commits.

Rows are joined in two passes:

1. **Same group.** File, context, language, label path and ids are the
   same (as `dup_join.py`). Scope is left out of the key, because a scope
   rule can add a step without changing the group. Rows with the same key
   are paired in order.
2. **Regrouped.** The rows left over are grouped by file, context, language
   and label path. An old row and a new row there are the same label's
   group with other members. One old row against several new rows is a
   split; several old rows against one new row is a merge; one against one
   is a regrouping. Old rows with no new row at that label path are no
   longer duplicates; new rows with no old row are new duplicates.

Prints, and writes to OUT.json if given:

- the kinds of each run;
- one table from old kind to new kind, with every old row in exactly one
  cell ("no longer a duplicate" included) and every new row accounted for;
- the counts of groups regrouped, split and merged, and the new rows;
- every row of pass 2, with file, label path, ids and kinds;
- AUDIT-6's coarser join, by file and id list only: the distinct keys
  found on one side only (AUDIT-6 gave 18 and 1 for c88297e and
  3a6ed75), and the rows behind them.

With more than two runs (oldest first) it maps each run to the next, then
the first to the last, so a change can be pinned to the commit that made
it. A run is named by the commit `dup_corpus.py --commit` recorded.

usage (repo root), offline:
  python3 docs/review/dup_corpus.py CORPUS_XML_DIR S/dup-c88297e.json --commit c88297e   (one per commit)
  python3 docs/review/dup_map.py S/dup-c88297e.json S/dup-3a6ed75.json [--out OUT.json]
  python3 docs/review/dup_map.py S/dup-c88297e.json S/dup-53123f5.json ... S/dup-40f0660.json \
      [--out OUT.json] [--no-details]

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

GONE = "no longer a duplicate"
NEW = "new duplicate"
KIND_ORDER = ("live", "note-mark", "unlabelled", "alternatives", "reused-after-repeal", "all-repealed",
              "parallel-text")


def load(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["rows"] if isinstance(data, dict) else data


def full_key(row: dict) -> tuple:
    return (row["file"], row.get("ctx"), row.get("lang"), row.get("path"), tuple(row["ids"]))


def label_key(row: dict) -> tuple:
    return (row["file"], row.get("ctx"), row.get("lang"), row.get("path"))


def brief(row: dict) -> dict:
    return {"file": row["file"], "ctx": row.get("ctx"), "lang": row.get("lang"), "path": row.get("path"),
            "scope": row.get("scope"), "ids": row["ids"], "kind": row["kind"]}


def mapping(old: list[dict], new: list[dict]) -> dict:
    """The two-pass join. ``fate[i]`` is what old row ``i`` became: a new
    kind, "(merged in)" or "no longer a duplicate"."""

    cells: collections.Counter = collections.Counter()
    events: collections.Counter = collections.Counter()
    detail: list[dict] = []
    fate: list[str] = [""] * len(old)
    by_old, by_new = collections.defaultdict(list), collections.defaultdict(list)
    for i, row in enumerate(old):
        by_old[full_key(row)].append(i)
    for row in new:
        by_new[full_key(row)].append(row)
    left_old, left_new = [], []
    for key in sorted(set(by_old) | set(by_new), key=str):
        a, b = by_old.get(key, []), by_new.get(key, [])
        for i in range(max(len(a), len(b))):
            if i < len(a) and i < len(b):
                cells[(old[a[i]]["kind"], b[i]["kind"], "same group")] += 1
                fate[a[i]] = b[i]["kind"]
            elif i < len(a):
                left_old.append(a[i])
            else:
                left_new.append(b[i])
    groups_old, groups_new = collections.defaultdict(list), collections.defaultdict(list)
    for i in sorted(left_old):
        groups_old[label_key(old[i])].append(i)
    for row in left_new:
        groups_new[label_key(row)].append(row)
    for key in sorted(set(groups_old) | set(groups_new), key=str):
        a, b = groups_old.get(key, []), groups_new.get(key, [])
        if a and b:
            event = "regrouped" if len(a) == len(b) == 1 else "split" if len(a) == 1 else \
                "merged" if len(b) == 1 else "regrouped, several to several"
            events[event] += 1
            if len(a) <= len(b):
                # Each old row goes to one new row; the extra new rows are its split parts.
                for i, index in enumerate(a):
                    cells[(old[index]["kind"], b[i]["kind"], event)] += 1
                    fate[index] = b[i]["kind"]
                for row in b[len(a):]:
                    cells[("(split part)", row["kind"], event)] += 1
            else:
                for i, row in enumerate(b):
                    cells[(old[a[i]]["kind"], row["kind"], event)] += 1
                    fate[a[i]] = row["kind"]
                for index in a[len(b):]:
                    cells[(old[index]["kind"], "(merged in)", event)] += 1
                    fate[index] = "(merged in)"
        elif a:
            for index in a:
                cells[(old[index]["kind"], GONE, GONE)] += 1
                fate[index] = GONE
        else:
            for row in b:
                cells[(NEW, row["kind"], NEW)] += 1
                events[NEW] += 1
        if a or b:
            detail.append({"event": event if a and b else (GONE if a else NEW),
                           "old": [brief(old[index]) for index in a], "new": [brief(row) for row in b]})
    assert all(fate), "every old row has a fate"
    return {"cells": cells, "events": events, "detail": detail, "fate": fate}


CAUSE_ORDER = ("note-mark", "form", "explnote", "schedule", "body", "other")


def class_table(classes: Path, old: list[dict], fate: list[str]) -> dict:
    """Astra's classes of the first run's live rows (``duplicates.live`` of
    `results/astra/review-claude-fcf050a.json`, read with `git show`), each
    followed to what it became. Joined by file name, label path and scope,
    in order."""

    data = json.loads(classes.read_text(encoding="utf-8"))
    rows = data["duplicates"]["live"] if isinstance(data, dict) else data
    ours = collections.defaultdict(list)
    for index, row in enumerate(old):
        if row["kind"] == "live":
            ours[(Path(row["file"]).name, row.get("path"), row.get("scope"))].append(index)
    seen: collections.Counter = collections.Counter()
    cells: collections.Counter = collections.Counter()
    files = collections.defaultdict(set)
    unmatched = []
    for row in rows:
        key = (Path(row["file"]).name, row.get("path"), row.get("scope"))
        position = seen[key]
        seen[key] += 1
        if position < len(ours.get(key, [])):
            cells[(row["cause"], fate[ours[key][position]])] += 1
            files[row["cause"]].add(key[0])
        else:
            unmatched.append({"file": key[0], "path": key[1], "scope": key[2], "cause": row["cause"]})
    causes = [c for c in CAUSE_ORDER if any(k[0] == c for k in cells)] + \
        sorted({k[0] for k in cells} - set(CAUSE_ORDER))
    fates = [k for k in KIND_ORDER if any(c[1] == k for c in cells)] + \
        sorted({c[1] for c in cells} - set(KIND_ORDER))
    return {"causes": causes, "fates": fates, "cells": cells, "files": {c: len(files[c]) for c in causes},
            "astra_rows": len(rows), "our_live_rows": sum(len(v) for v in ours.values()), "unmatched": unmatched}


def class_lines(result: dict, name_old: str, name_new: str) -> list[str]:
    fates = result["fates"]
    lines = [f"| Astra's class (live rows at {name_old}) | rows | files | " +
             " | ".join(f"{f} at {name_new}" for f in fates) + " |",
             "|---|---:|---:|" + "---:|" * len(fates)]
    for cause in result["causes"]:
        counts = [result["cells"].get((cause, f), 0) for f in fates]
        lines.append(f"| {cause} | {sum(counts):,} | {result['files'][cause]:,} | " +
                     " | ".join(f"{n:,}" if n else "" for n in counts) + " |")
    totals = [sum(n for (c, f), n in result["cells"].items() if f == fate) for fate in fates]
    lines.append(f"| total | {sum(totals):,} | | " + " | ".join(f"{n:,}" for n in totals) + " |")
    return lines


def id_join(old: list[dict], new: list[dict]) -> dict:
    """AUDIT-6's join: file and id list only, as distinct keys and as rows."""

    def key(row: dict) -> tuple:
        return (row["file"], tuple(row["ids"]))

    a, b = collections.Counter(map(key, old)), collections.Counter(map(key, new))
    return {"distinct keys": {"old": len(a), "new": len(b), "old only": len(set(a) - set(b)),
                              "new only": len(set(b) - set(a))},
            "rows": {"old only": sum((a - b).values()), "new only": sum((b - a).values())}}


def table(cells: collections.Counter, old: list[dict], new: list[dict]) -> tuple[list[str], dict]:
    olds = [k for k in KIND_ORDER if any(row["kind"] == k for row in old)]
    news = [k for k in KIND_ORDER if any(row["kind"] == k for row in new)]
    extra_old = sorted({c[0] for c in cells} - set(olds))
    extra_new = sorted({c[1] for c in cells} - set(news))
    cols = news + extra_new
    lines = ["| old kind \\ new kind | " + " | ".join(cols) + " | old rows |",
             "|---|" + "---:|" * (len(cols) + 1)]
    grid = {}
    for o in olds + extra_old:
        counts = [sum(v for (a, b, _), v in cells.items() if a == o and b == c) for c in cols]
        grid[o] = dict(zip(cols, counts))
        # "(split part)" and "new duplicate" rows are new rows with no old row of their own.
        last = "" if o in ("(split part)", NEW) else f"{sum(counts):,}"
        lines.append(f"| {o} | " + " | ".join(f"{n:,}" if n else "" for n in counts) + f" | {last} |")
    # The "no longer a duplicate" and "(merged in)" columns hold old rows only, so no new-row total.
    totals = [sum(v for (a, b, _), v in cells.items() if b == c) for c in cols]
    old_total = sum(sum(grid[o].values()) for o in grid if o not in ("(split part)", NEW))
    lines.append("| new rows | " + " | ".join("" if c in (GONE, "(merged in)") else f"{n:,}"
                                              for c, n in zip(cols, totals))
                 + f" | {old_total:,} old, "
                 + f"{sum(n for c, n in zip(cols, totals) if c not in (GONE, '(merged in)')):,} new |")
    return lines, grid


def run_name(path: Path) -> str:
    """The commit a `dup_corpus.py` run was made at, else the file name."""

    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and data.get("summary", {}).get("code"):
        return str(data["summary"]["code"])
    return path.stem


def step(old_path: Path, new_path: Path, *, details: bool = True, classes: Path | None = None) -> dict:
    """Map one run to the next, print it, and return the JSON payload."""

    old, new = load(old_path), load(new_path)
    name_old, name_new = run_name(old_path), run_name(new_path)
    result = mapping(old, new)
    by_class = None
    if classes is not None:
        by_class = class_table(classes, old, result["fate"])
    print(f"== {name_old} -> {name_new}")
    print(f"{name_old}: {len(old)} rows {dict(collections.Counter(r['kind'] for r in old))}")
    print(f"{name_new}: {len(new)} rows {dict(collections.Counter(r['kind'] for r in new))}")
    lines, grid = table(result["cells"], old, new)
    print("\n".join(lines))
    print("how rows moved (old kind, new kind, join):")
    moved = [(key, n) for key, n in sorted(result["cells"].items(), key=lambda item: (-item[1], item[0]))
             if key[0] != key[1] or key[2] != "same group"]
    for (a, b, how), n in moved:
        print(f"   {n:5}  {a} -> {b}  ({how})")
    if not moved:
        print("   none: every row is the same group, of the same kind")
    print("groups:", dict(result["events"]))
    coarse = id_join(old, new)
    print("by file and id list only (AUDIT-6's join):", coarse)
    if by_class is not None:
        print(f"Astra's classes: {by_class['astra_rows']} rows, joined to {by_class['our_live_rows']} live rows "
              f"of {name_old}; unmatched {len(by_class['unmatched'])}")
        print("\n".join(class_lines(by_class, name_old, name_new)))
    if details:
        for item in result["detail"]:
            print(f"   [{item['event']}]")
            for side in ("old", "new"):
                for row in item[side]:
                    print(f"      {side}: {row['kind']:<20} {row['file'][:52]:<52} {row['ctx']} "
                          f"path={row['path']!r} ids={row['ids']}")
    return {
        "old": {"name": name_old, "rows": len(old), "by_kind": dict(collections.Counter(r["kind"] for r in old))},
        "new": {"name": name_new, "rows": len(new), "by_kind": dict(collections.Counter(r["kind"] for r in new))},
        "table": grid,
        "moves": [{"old": a, "new": b, "join": how, "rows": n}
                  for (a, b, how), n in sorted(result["cells"].items(), key=lambda item: (-item[1], item[0]))],
        "groups": dict(result["events"]),
        "by_file_and_ids": coarse,
        "astra_classes": None if by_class is None else {
            "rows": by_class["astra_rows"], "joined_to_live_rows": by_class["our_live_rows"],
            "unmatched": by_class["unmatched"], "files": by_class["files"],
            "table": {cause: {f: by_class["cells"].get((cause, f), 0) for f in by_class["fates"]}
                      for cause in by_class["causes"]},
        },
        "detail": result["detail"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("runs", type=Path, nargs="+",
                        help="two or more dup_corpus.py OUT.json files, oldest first")
    parser.add_argument("--out", type=Path, help="write the mapping (or every step of a chain) here")
    parser.add_argument("--no-details", action="store_true", help="print the tables only, not the pass-2 rows")
    parser.add_argument("--classes", type=Path,
                        help="Astra's review-claude-fcf050a.json: follow its classes of the first run's live rows")
    args = parser.parse_args()
    if len(args.runs) < 2:
        parser.error("give at least two runs")
    steps = [step(a, b, details=not args.no_details, classes=args.classes if i == 0 else None)
             for i, (a, b) in enumerate(zip(args.runs, args.runs[1:]))]
    if len(steps) > 1:
        print("== the whole chain, first run to last")
        steps.append(step(args.runs[0], args.runs[-1], details=False, classes=args.classes))
    if args.out:
        note = "Structural checks of published text, not legal advice. Names and ids only, no XML."
        payload = dict(steps[0], note=note) if len(steps) == 1 else {
            "note": note,
            "steps": steps[:-1],
            "whole": steps[-1],
        }
        args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                            encoding="utf-8")


if __name__ == "__main__":
    main()
