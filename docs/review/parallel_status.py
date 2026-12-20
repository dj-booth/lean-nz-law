"""Queue 09 item 2: parallel text only between containers of one status, measured.

Review evidence for `docs/PILOT-claude.md`, "Queue 09 (AUDIT-7) item 2".
Structural checks of published text, not legal advice.

Inputs are two runs of `docs/review/dup_corpus.py` over the same corpus
(before and after the fix) and Astra's E4 (`results/astra/alignment.json`,
`claude_groups`). E4 compares the two members of each of Claude's 213
`parallel-text` groups at fcf050a, label by label, and finds 12 different
(9 in order and counts, 3 in counts only): see
`docs/review/ASTRA-35b8fd4.md`, section 12.1.

Prints, and writes to OUT.json:

- the parallel-text rows before and after, and the members' statuses of
  each (a group is "mixed" when its members' statuses differ);
- every row that leaves parallel-text, with its new kind and E4's verdict;
- E4's 213 groups joined to the new parallel-text rows by work and label
  path: how many are still parallel text, and E4's verdicts on those. A
  disagreement is a group whose members E4 finds different (order or
  counts). The cross-review expects 1 (Maniapoto Claims Settlement Act
  2022 s 10(g), a Māori text and its English text), not 12.

A work is the corpus file name up to "_en_" (the corpus names files
`<work id>_en_<date>.xml`).

usage (repo root), offline:
  python3 docs/review/dup_corpus.py C S/dup-before.json --commit SHA_BEFORE
  python3 docs/review/dup_corpus.py C S/dup-after.json
  python3 docs/review/parallel_status.py S/dup-before.json S/dup-after.json \
      results/astra/alignment.json [--out OUT.json]
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path


def work_of(file_name: str) -> str:
    return file_name.split("_en_")[0]


def verdict(group: dict) -> str:
    if group["same_order"] and group["same_counts"]:
        return "agree"
    return "counts only" if group["same_order"] else "order and counts"


def parallel(rows: list[dict]) -> dict[tuple, dict]:
    """The parallel-text rows of one run, by (work, ctx, lang, scope, path)."""

    found = {}
    for row in rows:
        if row["kind"] == "parallel-text":
            key = (work_of(row["file"]), row["ctx"], row["lang"], row["scope"], row["path"])
            if key in found:
                raise SystemExit(f"two parallel-text rows with one key: {key}")
            found[key] = row
    return found


def statuses(row: dict) -> str:
    return " + ".join(sorted(set(row["statuses"])))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("alignment", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    before = json.loads(args.before.read_text(encoding="utf-8"))
    after = json.loads(args.after.read_text(encoding="utf-8"))
    groups = json.loads(args.alignment.read_text(encoding="utf-8"))["claude_groups"]
    e4 = {}
    for group in groups:
        e4.setdefault((group["work"], group["path"]), []).append(verdict(group))

    old, new = parallel(before["rows"]), parallel(after["rows"])
    after_by_member = {}
    for row in after["rows"]:
        for ident in row["ids"]:
            if ident:
                after_by_member[(work_of(row["file"]), ident)] = row
    left = []
    for key in sorted(set(old) - set(new)):
        row = old[key]
        now = {after_by_member.get((key[0], ident), {}).get("kind") for ident in row["ids"] if ident}
        left.append({"work": key[0], "title": row["instrument_title"], "path": row["path"], "ids": row["ids"],
                     "statuses": row["statuses"], "kind_now": sorted(kind for kind in now if kind),
                     "e4": e4.get((key[0], row["path"]))})
    arrived = sorted(set(new) - set(old))

    still = collections.Counter()
    disagreeing = []
    new_paths = collections.Counter((key[0], key[4]) for key in new)
    for (work, path), verdicts in sorted(e4.items()):
        if not new_paths[(work, path)]:
            still["no longer parallel text"] += len(verdicts)
            continue
        for result in verdicts:
            still[result] += 1
            if result != "agree":
                row = next(new[key] for key in new if key[0] == work and key[4] == path)
                disagreeing.append({"work": work, "title": row["instrument_title"], "path": path,
                                    "e4": result, "statuses": row["statuses"]})
    out = {
        "note": "Structural checks of published text, not legal advice. Names, labels, ids and statuses only.",
        "runs": {"before": before["summary"]["code"], "after": after["summary"]["code"]},
        "parallel_text_rows": {"before": len(old), "after": len(new)},
        "members_statuses": {
            "before": dict(collections.Counter(statuses(row) for row in old.values())),
            "after": dict(collections.Counter(statuses(row) for row in new.values())),
        },
        "left_parallel_text": left,
        "arrived_in_parallel_text": [list(key) for key in arrived],
        "e4_groups": len(groups),
        "e4_verdicts_before": dict(collections.Counter(verdict(group) for group in groups)),
        "e4_groups_now": dict(still),
        "e4_disagreeing_now": disagreeing,
    }
    print(json.dumps({key: value for key, value in out.items() if key not in {"left_parallel_text"}},
                     ensure_ascii=False, indent=1))
    for row in left:
        print(f"  left: {row['work']} {row['title'][:50]} {row['path']} {row['statuses']} -> {row['kind_now']}"
              f" (E4: {row['e4']})")
    if args.out:
        args.out.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
