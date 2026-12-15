"""Cross-review harness: Astra's resolver and duplicate scopes (imported
unchanged from the scratch checkout of codex/astra-tooling) against Claude's
current pilot report, per host reference.

usage: xreview.py ASTRA_TOOLS CORPUS PILOT_XML NORM_DIR REPORT_JSON OUT_JSON

Structural checks only, never legal advice.

Committed unchanged from work2/run5/xreview.py (queue 05 item 0).
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

ASTRA_TOOLS, CORPUS, PILOT, NORM, REPORT, OUT = map(Path, sys.argv[1:7])
sys.path.insert(0, str(ASTRA_TOOLS))
from verify.links import walk  # noqa: E402
from verify.pilot_review import cause, duplicate_groups, host, raw_windows, resolve, scan, work  # noqa: E402
from verify.recount import REFS  # noqa: E402

REASON_SUB = {
    "target id in an unloaded corpus instrument": "unloaded",
    "target id nowhere in the corpus": "nowhere",
    "web address, not a legislation id": "web",
    "target id is a host target of several instruments": "clash",
}
LISTS = {
    "dangling_refs": "dangling",
    "repealed_provision_refs": "repealed",
    "expired_provision_refs": "expired",
    "type_mismatch_refs": "mismatch",
    "external_unverified_refs": "unverified",
    "repealed_instrument_refs": "repealed_instrument",
}
METRICS = ("dangling", "repealed", "expired", "mismatch", "unverified", "unloaded", "nowhere", "web", "clash",
           "named", "unresolved", "unloaded_repealed", "unloaded_expired", "repealed_instrument")
CHECKED = ("intref", "extref", "leg-title", "pageref")

report = json.loads(REPORT.read_text())
mine = defaultdict(set)
my_rows = defaultdict(list)
for key, metric in LISTS.items():
    for row in report.get(key, []):
        k = (row["instrument_id"], row["ref_index"])
        mine[k].add(metric)
        my_rows[k].append({f: row.get(f) for f in ("scope", "reason", "target_id", "site", "holder_work_id",
                                                     "holder_element", "named_instrument")})
        if metric == "unverified":
            sub = REASON_SUB[row["reason"]]
            mine[k].add(sub)
            if sub == "nowhere":
                mine[k].add("named" if row.get("named_instrument") else "unresolved")
            if sub == "unloaded":
                st = (row.get("holder_element") or {}).get("status")
                if st in ("repealed", "expired"):
                    mine[k].add("unloaded_" + st)

pilot = sorted(PILOT.glob("*.xml"))
loaded = {work(p) for p in pilot}
copies, roots, links, hits, index_summary = scan(CORPUS, pilot, None)
print("scan done", index_summary["files"], index_summary["ids"], file=sys.stderr, flush=True)

acts = {}
host_disagreements = []
for path in pilot:
    root = ET.parse(path).getroot()
    iid = root.get("id")
    source = work(path)
    title = " ".join("".join(root.find("cover/title").itertext()).split())
    norm = json.loads((NORM / f"{iid}.json").read_text())
    serial = {n: i for i, n in enumerate(root.iter(), 1)}
    parents = {c: p for p in root.iter() for c in p}
    counts = {"claude": Counter(), "astra": Counter(), "astra_on_claude_scope": Counter()}
    host_refs = {"claude": Counter(), "astra": Counter()}
    groups = defaultdict(list)  # (metric, category, detail) -> [(i, node, a_out, why)]
    i = -1
    for n, stack, lang, _, deleted, block in walk(root, set(REFS)):
        i += 1
        nref = norm["refs"][i]
        assert (n.tag, n.get("href", "")) == (nref["kind"], nref["href"]), (iid, i)
        a_host = host(stack + [n])
        why = cause(stack, block, deleted)
        c_host = bool(nref["host"])
        if n.tag in CHECKED:
            host_refs["claude"][n.tag] += c_host
            host_refs["astra"][n.tag] += a_host and not why
            if a_host != c_host:
                host_disagreements.append((iid, i, n.tag, a_host, c_host))
        if n.tag not in ("intref", "extref", "leg-title"):
            continue
        k = (iid, i)
        c_out = mine.get(k, set()) if c_host else set()
        a_out = None if n.tag == "leg-title" else set(resolve(source, n, copies, loaded, links))
        own = a_out is not None and a_host and not why
        for m in METRICS:
            c_has = m in c_out
            counts["claude"][m] += c_has
            if a_out is not None and c_host:
                counts["astra_on_claude_scope"][m] += m in a_out
            a_has = own and m in a_out
            counts["astra"][m] += a_has
            if c_has == a_has:
                continue
            if a_out is None:
                category, detail = "not resolved by Astra", "leg-title"
            elif (m in a_out) == c_has:
                category, detail = "scope", why or ("host" if not a_host else "")
            else:
                category, detail = "resolution", ""
            groups[(m, category, detail)].append((i, n, sorted(a_out) if a_out is not None else None, why))

    # Duplicate labels: Astra's numbering scopes and language split.
    labels = {}
    for n, stack, lang, _, deleted, block in walk(root, {"prov", "subprov", "label-para"}):
        labels[n] = (host(stack + [n]), lang, block or deleted)
    astra_live = []
    for (ctx, scope), group in duplicate_groups(root).items():
        nodes = [n for n in group if labels[n][0]]
        if len(nodes) < 2:
            continue
        live = defaultdict(list)
        for n in nodes:
            _, lang, skip = labels[n]
            code = "en" if lang in ("en", "en-NZ") else lang
            if not skip:
                live[code].append(n)
        for language, members in live.items():
            if len(members) > 1:
                astra_live.append({"ctx": ctx, "scope": "/".join(scope), "language": language,
                                   "ids": [m.get("id") for m in members],
                                   "labels": [m.findtext("label") for m in members]})
    my_dups = [r for r in report["duplicate_labels"] if r["instrument_id"] == iid]
    my_live = [r for r in my_dups if r["kind"] == "live"]
    matched_astra, matched_mine = set(), set()
    for a_i, g in enumerate(astra_live):
        for m_i, r in enumerate(my_dups):
            if set(g["ids"]) & set(r["ids"]):
                matched_astra.add(a_i)
                matched_mine.add(m_i)
    dup = {
        "astra_live_groups": len(astra_live),
        "claude_rows": len(my_dups),
        "claude_live_rows": len(my_live),
        "claude_rows_by_kind": dict(Counter(r["kind"] for r in my_dups)),
        "astra_groups_without_claude_row": [g for a_i, g in enumerate(astra_live) if a_i not in matched_astra],
        "claude_live_rows_without_astra_group": [
            {f: r[f] for f in ("ctx", "lang", "scope", "path", "ids", "statuses")}
            for m_i, r in enumerate(my_dups) if r["kind"] == "live" and m_i not in matched_mine],
        "astra_groups_matched_to_claude_kind": dict(Counter(
            my_dups[m_i]["kind"] for m_i in matched_mine)),
    }

    # Examples: up to 3 per group, distinct hrefs first, with 3-line excerpts.
    wanted = {}
    out_groups = []
    for (m, category, detail), items in sorted(groups.items()):
        picked, seen = [], set()
        for item in items:
            href = item[1].get("href")
            if href in seen:
                continue
            seen.add(href)
            picked.append(item)
            if len(picked) == 3:
                break
        examples = []
        for i, n, a_out, why in picked:
            anc = n
            while not anc.get("id") and anc in parents:
                anc = parents[anc]
            wanted[serial[n]] = None
            examples.append({"ref_index": i, "element": n.tag, "href": n.get("href"), "anchor_id": anc.get("id"),
                             "position": serial[n], "astra_outcome": a_out, "astra_scope_exclusion": why or None,
                             "claude_rows": my_rows.get((iid, i), [])})
        out_groups.append({"metric": m, "category": category, "detail": detail, "count": len(items),
                           "astra_has": sum(1 for it in items if it[2] is not None and m in it[2] and not it[3]),
                           "examples": examples})
    windows = raw_windows(path, set(wanted)) if wanted else {}
    for g in out_groups:
        for e in g["examples"]:
            e["excerpt"] = windows[e.pop("position")]
    acts[source] = {"instrument_id": iid, "title": title, "file": path.name, "host_refs": host_refs,
                    "counts": {k: dict(v) for k, v in counts.items()}, "differences": out_groups,
                    "duplicates": dup}
    print(source, "done", file=sys.stderr, flush=True)

# Shared ids.
shared_astra = {k: v for k, v in copies.items() if len(v) > 1 and any(c[0] in loaded for c in v)}
shared_mine = {r["id"]: r for r in report["shared_ids"]}
shared = {"astra": len(shared_astra), "claude": len(shared_mine),
          "astra_only": sorted(set(shared_astra) - set(shared_mine)),
          "claude_only": sorted(set(shared_mine) - set(shared_astra)), "class_differences": []}
diff_kinds = Counter()
for ident in sorted(set(shared_astra) & set(shared_mine)):
    a = sorted((roots[w], tag, cls, st) for w, tag, cls, st in shared_astra[ident])
    c = sorted((x["instrument"], x["kind"], x["class"], x["status"]) for x in shared_mine[ident]["copies"])
    if a != c:
        kind = " + ".join(sorted({f"{x[2]}->{y[2]}" for x, y in zip(a, c) if x != y})) or "copy list"
        diff_kinds[kind] += 1
        shared["class_differences"].append({"id": ident, "astra": a, "claude": c,
                                            "claude_decision": shared_mine[ident]["decision"]})
shared["class_difference_kinds"] = dict(diff_kinds)

totals = {field: Counter() for field in ("claude", "astra", "astra_on_claude_scope")}
for act in acts.values():
    for field in totals:
        totals[field].update(act["counts"][field])
result = {
    "notice": "Structural checks only, never legal advice.",
    "index": {k: v for k, v in index_summary.items() if k not in ("history_checks",)},
    "totals": {k: dict(v) for k, v in totals.items()},
    "host_ref_disagreements": host_disagreements,
    "shared_ids": shared,
    "acts": acts,
}
OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False, default=list) + "\n", encoding="utf-8")
print(json.dumps(result["totals"], indent=1))
print("host disagreements", len(host_disagreements))
print("shared", {k: (v if isinstance(v, int) else len(v)) for k, v in shared.items() if k != "class_difference_kinds"},
      shared["class_difference_kinds"])
