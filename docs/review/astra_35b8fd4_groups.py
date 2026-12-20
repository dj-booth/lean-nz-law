"""Queue 06 item 6: Astra's 12 disagreeing repeated-label groups, read in the XML, and the pilot's 276 / 7 against Astra's E5.

Review evidence for `docs/review/ASTRA-35b8fd4.md`, section 12 (queue 06
item 6). Read-only on Astra's side: its committed results at 35b8fd4 are
taken with `git show` into a scratch folder and only read.

Part 1. Astra's E4 (`results/astra/alignment.json`, `claude_groups`)
compares the two members of each of Claude's 213 `parallel-text`
duplicate groups, label by label: 201 have the same labels in the same
order and the same element counts, 3 differ in counts only, 9 in both.
For each of the 12, this script reads the corpus XML and gives, per
member: the element, its ancestors (tag, id, label, `deletion-status`,
`xml:lang`), its heading or first words, whether it or an ancestor is
deleted, the run of section labels in its container, and its own history
notes (first 160 characters). It gives Claude's own reading too: the
duplicate row (`nzlaw.faults.duplicate_labels`), each member's status and
parallel run, and the kind Claude's rule would give if the parallel run
were left out. Last, it counts every parallel-text row of Claude's in
those works by its members' statuses.

Part 2. Astra's E5 (`results/astra/repealed-provisions-001.json`) lists
every host reference to a repealed, revoked, expired or spent provision
in the corpus. The 25 pilot files are byte-identical to their corpus
copies, so the rows whose source is a pilot work compare directly with
Claude's pilot report (`repealed_provision_refs`, 276, and
`expired_provision_refs`, 7). Claude reads revoked as repealed and spent
as expired. Claude's report checks an extref's status only when the
target's instrument is loaded, so Astra's rows into works outside the 25
are counted apart. Rows are joined by citing work, reference kind and
target id, as multisets.

usage (repo root), offline:
  git show 35b8fd4:results/astra/alignment.json > S/alignment.json
  git show 35b8fd4:results/astra/repealed-provisions-001.json > S/repealed-provisions-001.json
  python3 tools/ingest.py P -o S/pilot-norm --quiet
  python3 tools/report.py S/pilot-norm --corpus-index IDS.json.gz -o S/pilot-rep
  python3 docs/review/astra_35b8fd4_groups.py C P S/alignment.json S/repealed-provisions-001.json \
      S/pilot-rep/report.json results/review/astra-35b8fd4-groups.json

C is the corpus XML folder, P the pilot XML folder. The output holds
names, ids, labels, statuses and at most the first 80 characters of a
heading or of an element's text, no XML.

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import collections
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.corpus import work_id_of  # noqa: E402
from nzlaw.faults import duplicate_kind, duplicate_labels  # noqa: E402
from nzlaw.parse_xml import parse_instrument  # noqa: E402

LANG = "{http://www.w3.org/XML/1998/namespace}lang"
SECTION_HOLDERS = {"part", "subpart", "body", "schedule", "head1", "head2"}


def words(element: ET.Element, limit: int = 80) -> str:
    return " ".join("".join(element.itertext()).split())[:limit]


def label_of(element: ET.Element) -> str | None:
    label = element.find("label")
    return " ".join("".join(label.itertext()).split()) if label is not None else None


def step(element: ET.Element) -> dict:
    return {"tag": element.tag, "id": element.get("id"), "label": label_of(element),
            "deletion_status": element.get("deletion-status"), "lang": element.get(LANG)}


def corpus_file(corpus: Path, work: str) -> Path:
    found = sorted(path for path in corpus.rglob(f"{work}_en_*.xml"))
    if len(found) != 1:
        raise SystemExit(f"{work}: {len(found)} corpus files")
    return found[0]


def members_in_xml(root: ET.Element, parent: dict, record_ids: list[str], path: list[str], kind: str) -> list:
    """The XML elements of a group's members: by id, or (no ids) by tag and
    label under the section of the path's first label, in document order."""

    if all(record_ids):
        return [root.find(f".//*[@id='{ident}']") for ident in record_ids]
    found = []
    for element in root.iter(kind):
        if label_of(element) != path[-1]:
            continue
        above, node = [], parent.get(element)
        while node is not None:
            above.append(node)
            node = parent.get(node)
        if any(node.tag == "prov" and label_of(node) == path[0] for node in above):
            found.append(element)
    return found


def member_evidence(element: ET.Element, parent: dict) -> dict:
    chain, node = [], element
    while node is not None:
        chain.append(node)
        node = parent.get(node)
    chain.reverse()
    heading = element.find("heading")
    holder = next((node for node in reversed(chain[:-1]) if node.tag in SECTION_HOLDERS), None)
    run = [label_of(child) for child in holder if child.tag == "prov"] if holder is not None else []

    def own(note: ET.Element) -> bool:
        node = parent.get(note)
        while node is not None and node is not element and node.tag not in {"prov", "subprov", "label-para"}:
            node = parent.get(node)
        return node is element

    notes = [words(note, 160) for note in element.iter("history-note") if own(note)]
    container_notes = [words(note, 160) for note in holder.iter("history-note")
                       if parent.get(note) is holder] if holder is not None else []
    return {
        "element": step(element),
        "ancestors": [step(node) for node in chain[1:-1]],
        "deleted_itself_or_above": [node.get("deletion-status") for node in chain if node.get("deletion-status")],
        "inherited_lang": next((node.get(LANG) for node in reversed(chain) if node.get(LANG)), None),
        "heading": words(heading) if heading is not None else None,
        "first_words": words(element),
        "container": step(holder) if holder is not None else None,
        "container_section_run": run,
        "own_history_notes": notes,
        "container_history_notes": container_notes,
    }


def groups(corpus: Path, alignment: Path) -> dict:
    data = json.loads(alignment.read_text(encoding="utf-8"))
    rows = data["claude_groups"]
    tally = collections.Counter(
        "agree" if row["same_order"] and row["same_counts"] else
        "counts only" if row["same_order"] else "order and counts" for row in rows)
    out = []
    for row in rows:
        if row["same_order"] and row["same_counts"]:
            continue
        path = corpus_file(corpus, row["work"])
        text = path.read_text(encoding="utf-8")
        document = parse_instrument(text, path.name, "pco")
        dup, = [dup for dup in duplicate_labels([document]) if dup["path"] == row["path"]
                and dup["kind"] == "parallel-text"]
        records = [prov for prov in document["provisions"] if prov["ctx"] == dup["ctx"]
                   and (prov.get("lang") or "") == dup["lang"]
                   and "/".join(prov.get("scope") or prov["path"]) == dup["scope"]]
        tree = ET.fromstring(text)
        parent = {child: node for node in tree.iter() for child in node}
        elements = members_in_xml(tree, parent, [record["id"] for record in records], row["path"].split("/"),
                                  records[0]["kind"])
        if len(elements) != len(records):
            raise SystemExit(f"{row['work']} {row['path']}: {len(elements)} elements, {len(records)} records")
        out.append({
            "work": row["work"],
            "title": document["title"],
            "path": row["path"],
            "astra": {"same_order": row["same_order"], "same_counts": row["same_counts"],
                      "members": [{"id": member["id"], "signal": member["signal"], "counts": member["counts"],
                                   "labels": len(member["labels"])} for member in row["members"]]},
            "claude": {"kind": dup["kind"], "scope": dup["scope"], "lang": dup["lang"], "ids": dup["ids"],
                       "statuses": dup["statuses"],
                       "parallel_runs": [record.get("parallel_run") for record in records],
                       "kind_without_the_parallel_run": duplicate_kind(dup["statuses"])},
            "members": [member_evidence(element, parent) for element in elements],
        })
    # Every parallel-text row of Claude's, in the works Astra's groups come
    # from (all 213 groups): which ones pair members of different status.
    statuses = collections.Counter()
    mixed = []
    for work in sorted({row["work"] for row in rows}):
        path = corpus_file(corpus, work)
        document = parse_instrument(path.read_text(encoding="utf-8"), path.name, "pco")
        for dup in duplicate_labels([document]):
            if dup["kind"] != "parallel-text":
                continue
            statuses[" + ".join(sorted(set(dup["statuses"])))] += 1
            if len(set(dup["statuses"])) > 1:
                mixed.append(f"{work} {dup['path']}")
    agreeing_mixed = sorted(set(mixed) - {f"{row['work']} {row['path']}" for row in out})
    return {"groups": len(rows), "by_member_check": dict(tally), "disagreeing": out,
            "claude_parallel_text_rows_by_status": dict(statuses), "mixed_status_rows": mixed,
            "mixed_status_rows_astra_agrees_with": agreeing_mixed}


def pilot_inactive(pilot: Path, astra_rows: Path, report: Path) -> dict:
    works = {}
    for path in sorted(pilot.glob("*.xml")):
        works[ET.parse(path).getroot().get("id")] = work_id_of(path)
    pilot_works = set(works.values())
    rows = json.loads(astra_rows.read_text(encoding="utf-8"))["rows"]
    claude = json.loads(report.read_text(encoding="utf-8"))
    status_class = {"repealed": "repealed", "revoked": "repealed", "expired": "expired", "spent": "expired"}
    kind_of = {"internal": "intref", "external": "extref"}

    def key(row: dict) -> tuple[str, str, str]:
        return works[row["instrument_id"]], kind_of.get(row["scope"], row["scope"]), row["target_id"]

    # Claude's pilot rows for an extref whose target is in a corpus work
    # outside the 25: unverified, with the reason (the target's status is
    # not read when its instrument is not loaded).
    unverified = collections.defaultdict(list)
    for row in claude["external_unverified_refs"]:
        unverified[key(row)].append(row["reason"])
    out = {}
    for name, cls in (("repealed_provision_refs", "repealed"), ("expired_provision_refs", "expired")):
        ours = claude[name]
        mine = collections.Counter(key(row) for row in ours)
        mine_live = collections.Counter(key(row) for row in ours if row.get("site_status", "live") == "live")
        mine_deleted_site = mine - mine_live
        theirs_all = [row for row in rows if row[0] in pilot_works and status_class[row[5]] == cls]
        inside = collections.Counter((row[0], row[1], row[3]) for row in theirs_all if row[4] in pilot_works)
        outside = collections.Counter((row[0], row[1], row[3]) for row in theirs_all if row[4] not in pilot_works)
        outside_in_claude = collections.Counter()
        for (work, kind, href), n in outside.items():
            reasons = unverified.get((work, kind, href)) or ["not in Claude's unverified list"]
            outside_in_claude[reasons[0]] += n
        out[name] = {
            "claude": len(ours),
            "claude_by_scope": dict(collections.Counter(row["scope"] for row in ours)),
            "claude_by_citing_site_status": dict(collections.Counter(row.get("site_status", "live") for row in ours)),
            "astra_pilot_rows": len(theirs_all),
            "astra_by_status": dict(collections.Counter(row[5] for row in theirs_all)),
            "astra_target_in_the_25": sum(inside.values()),
            "astra_target_outside_the_25": sum(outside.values()),
            "astra_outside_by_kind": dict(collections.Counter(row[1] for row in theirs_all if row[4] not in pilot_works)),
            "astra_outside_in_claudes_pilot_report": dict(outside_in_claude),
            "both": sum((mine & inside).values()),
            "claude_live_sites_equal_astra_in_the_25": mine_live == inside,
            "claude_at_deleted_sites": sorted(f"{work} {kind} {href}" for (work, kind, href), n
                                              in mine_deleted_site.items() for _ in range(n)),
            "claude_only": sorted(f"{work} {kind} {href}" for (work, kind, href), n in (mine - inside).items()
                                  for _ in range(n)),
            "astra_only_in_the_25": sorted(f"{work} {kind} {href}" for (work, kind, href), n in (inside - mine).items()
                                          for _ in range(n)),
        }
    return out


def main(corpus: str, pilot: str, alignment: str, astra_rows: str, report: str, out: str) -> None:
    result = {
        "note": "Structural checks of published text, not legal advice. Names, ids, labels and statuses; "
                "at most 80 characters of a heading or text; no XML.",
        "astra": "codex/astra-tooling 35b8fd4, results/astra/alignment.json and repealed-provisions-001.json",
        "repeated_label_groups": groups(Path(corpus), Path(alignment)),
        "pilot_inactive_targets": pilot_inactive(Path(pilot), Path(astra_rows), Path(report)),
    }
    Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    summary = result["repeated_label_groups"]
    print("groups:", summary["groups"], summary["by_member_check"])
    print("Claude's parallel-text rows by status:", summary["claude_parallel_text_rows_by_status"],
          "mixed:", len(summary["mixed_status_rows"]), "of which Astra agrees with:",
          summary["mixed_status_rows_astra_agrees_with"])
    for group in summary["disagreeing"]:
        claude = group["claude"]
        print(f"  {group['work']} {group['path']}: Astra order={group['astra']['same_order']} "
              f"counts={group['astra']['same_counts']}; Claude {claude['kind']} {claude['statuses']} "
              f"runs={claude['parallel_runs']} -> without the run: {claude['kind_without_the_parallel_run']}")
        for member in group["members"]:
            container = member["container"] or {}
            print(f"     {member['element']['tag']} {member['element']['id']} deleted={member['deleted_itself_or_above']}"
                  f" lang={member['inherited_lang']} in {container.get('tag')} {container.get('id')}"
                  f" '{container.get('label')}' [{container.get('deletion_status')}]"
                  f" run={member['container_section_run'][:12]} | {member['heading'] or member['first_words'][:60]}")
    for name, row in result["pilot_inactive_targets"].items():
        print(name, {key: value for key, value in row.items() if not isinstance(value, list)},
              "claude only", len(row["claude_only"]), "astra only (in the 25)", len(row["astra_only_in_the_25"]))


if __name__ == "__main__":
    if len(sys.argv) != 7:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
