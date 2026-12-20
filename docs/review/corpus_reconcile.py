"""Reconcile Claude's full-corpus report with Astra's dangling baseline at
8600dd4, one reference at a time.

Astra's resolver (tools/verify/links.py at 8600dd4: Index, walk,
source_scope) is imported unchanged from `git archive 8600dd4 tools` and run
over the corpus as Astra's tools/verify/baseline.py runs it. Claude's
normalized instruments give Claude's scope for each reference (host flag,
block, site_status). Claude's report gives Claude's finding for each
reference (its rows carry instrument_id and ref_index). The two sides are
joined in document order: Astra's walk over intref and extref, and Claude's
refs of those two kinds, must agree on tag and href at every position. A
file where they do not is listed and left out of the join.

Per metric it gives three counts:
  claude                 Claude's own count;
  astra                  Astra's own count, checked against
                         dangling-baseline.json at 8600dd4 when it is given;
  astra_on_claude_scope  Astra's outcome over exactly the references Claude
                         puts in that metric's scope.
Every reference counted by one side only gets a cause. It is a scope cause
when the sides put the reference in different scopes (named by Astra's block
or deletion status, or Claude's block or site_status). Otherwise it is a
finding cause (same scope, different finding, named by the finding of the
side that does not count it). Each cause gets up to three examples.

Claude's scope for a metric is "host": a host reference at a site whose
status is live or not-in-force. "deleted" is a host reference at a repealed
or expired site (Claude reads revoked as repealed and spent as expired).
Astra's scopes are its own: host, deleted_site (any deletion-status) and
nonhost.

usage: corpus_reconcile.py ASTRA_TOOLS CORPUS NORM REPORT_JSON OUT_JSON [BASELINE_JSON]

Structural checks only, never legal advice.
"""
import collections
import json
import re
import sys
import time
from pathlib import Path
from xml.etree import ElementTree as ET

ASTRA_TOOLS, CORPUS, NORM, REPORT, OUT = map(Path, sys.argv[1:6])
BASELINE = Path(sys.argv[6]) if len(sys.argv) > 6 else None
sys.path.insert(0, str(ASTRA_TOOLS))
from verify.links import Index, source_scope, walk  # noqa: E402

TAGS = ("intref", "extref")
CLAUDE_DELETED = {"repealed", "expired"}
ABSENT = "absent"
ELSEWHERE = "direction mismatch: intref target is in another"
NOWHERE = "target id nowhere in the corpus"
WEB = "web address, not a legislation id"


def has(findings, name, test=lambda reason: True):
    return any(n == name and test(reason) for n, reason in findings)


# name: (tag, Claude scope, Astra scope, Claude finding, Astra finding, baseline path)
METRICS = [
    ("host intref", "intref", "host", "host", lambda f: True, lambda a: True,
     ("totals", "host.intref")),
    ("host intref: truly absent", "intref", "host", "host",
     lambda f: has(f, "dangling", lambda r: r == ABSENT),
     lambda a: a["outcome"] == "truly_absent", ("results", "host.intref", "truly_absent")),
    ("host intref: absent locally, found elsewhere", "intref", "host", "host",
     lambda f: has(f, "dangling", lambda r: r.startswith(ELSEWHERE)),
     lambda a: a["outcome"] == "absent_locally_found_elsewhere",
     ("results", "host.intref", "absent_locally_found_elsewhere")),
    ("host intref: repealed target", "intref", "host", "host",
     lambda f: has(f, "repealed"), lambda a: a["outcome"] == "repealed",
     ("results", "host.intref", "repealed")),
    ("host intref: repealed or revoked target", "intref", "host", "host",
     lambda f: has(f, "repealed"), lambda a: a["outcome"] in ("repealed", "revoked"), None),
    ("host intref: expired or spent target", "intref", "host", "host",
     lambda f: has(f, "expired"), lambda a: a["outcome"] in ("expired", "spent"), None),
    ("host intref: quoted or amending target", "intref", "host", "host",
     lambda f: has(f, "dangling", lambda r: r == "target is quoted/amending text"),
     lambda a: a["outcome"] == "quoted_or_amending", ("results", "host.intref", "quoted_or_amending")),
    ("host intref: non-target element", "intref", "host", "host",
     lambda f: has(f, "dangling", lambda r: r.startswith("href points at a non-target element")),
     lambda a: a["outcome"] == "non_target_id", ("results", "host.intref", "non_target_id")),
    ("host extref", "extref", "host", "host", lambda f: True, lambda a: True,
     ("totals", "host.extref")),
    ("host extref: absent from corpus", "extref", "host", "host",
     lambda f: has(f, "unverified", lambda r: r in (NOWHERE, WEB)),
     lambda a: a["missing"], ("absent_from_corpus", "host.extref", "total")),
    ("host extref: repealed or revoked target", "extref", "host", "host",
     lambda f: has(f, "repealed"), lambda a: a["outcome"] in ("repealed", "revoked"), None),
    ("deleted-site intref", "intref", "deleted", "deleted_site", lambda f: True, lambda a: True,
     ("totals", "deleted_site.intref")),
    ("deleted-site extref", "extref", "deleted", "deleted_site", lambda f: True, lambda a: True,
     ("totals", "deleted_site.extref")),
]

LISTS = {
    "dangling_refs": "dangling",
    "repealed_provision_refs": "repealed",
    "expired_provision_refs": "expired",
    "type_mismatch_refs": "mismatch",
    "external_unverified_refs": "unverified",
    "repealed_instrument_refs": "repealed_instrument",
}


def claude_scope(ref):
    if ref is None:
        return "unread"
    if not ref["host"]:
        return "nonhost"
    return "deleted" if (ref.get("site_status") or "live") in CLAUDE_DELETED else "host"


def claude_place(ref):
    if ref is None:
        return "file not read by Claude (the gate refuses it)"
    if not ref["host"]:
        return "Claude non-host (%s)" % ref.get("block")
    return "Claude host, site %s" % (ref.get("site_status") or "live")


def astra_place(a):
    if a["scope"] == "nonhost":
        return "Astra non-host (%s)" % a["block"]
    if a["scope"] == "deleted_site":
        return "Astra deleted site (%s)" % a["deleted"]
    return "Astra host"


def finding_name(findings):
    if not findings:
        return "no finding"
    return "; ".join(sorted({"%s: %s" % (n, r) for n, r in findings}))


def astra_finding(a):
    text = "%s (%s)" % (a["outcome"], a["why"])
    if a["tag"] == "extref":
        text += ", href %s the corpus" % ("absent from" if a["missing"] else "in")
    return text


def site_kind(ref):
    """Claude's citing site without numbers or ids: "body#pursuant",
    "body:<label>" (a labelled provision or paragraph), "sch#entry"."""
    if ref is None:
        return "unread"
    site, _, label = (ref.get("site") or "").partition(":")
    site = re.sub(r"#(?:DLM|LMS)[\w.-]+", "", site) or "none"
    return site + (":<label>" if label else "")


def front_part(stack):
    """The child of <front> that holds a reference, or None outside front."""
    for i, node in enumerate(stack[:-1]):
        if node.tag == "front":
            return stack[i + 1].tag
    return None


def target_tags(index, source, a):
    """The tags of the elements the href names, in Astra's index: in the
    source file for an intref, anywhere for an extref."""
    found = [t for t in index.ids.get(a["href"], ()) if a["tag"] == "extref" or t.work == source]
    return "+".join(sorted({t.tag + (" (embedded)" if t.embedded else "") for t in found})) or "none"


def lookup(data, path):
    for key in path:
        data = data.get(key, 0) if isinstance(data, dict) else 0
    return data


def main():
    start = time.time()
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    findings = collections.defaultdict(list)
    for key, name in LISTS.items():
        for row in report.get(key, []):
            findings[row["instrument_id"], row["ref_index"]].append((name, row["reason"]))
    del report

    index = Index(CORPUS)
    print("index", len(index.files), "files", len(index.ids), "ids",
          round(time.time() - start), "s", file=sys.stderr, flush=True)

    counts = {m[0]: collections.Counter() for m in METRICS}
    causes = {m[0]: {"only_claude": collections.defaultdict(list), "only_astra": collections.defaultdict(list)}
              for m in METRICS}
    examples = collections.defaultdict(list)
    sites = collections.defaultdict(collections.Counter)
    parts = collections.defaultdict(collections.Counter)
    misaligned, unread = [], []
    site_status, deletion = collections.Counter(), collections.Counter()
    absent_pairs = {"claude": [], "astra": []}
    joined = 0
    for n, (source, path) in enumerate(sorted(index.files.items())):
        root = ET.parse(path).getroot()
        astra = []
        for node, stack, _, _, deleted, block in walk(root, set(TAGS)):
            outcome, owner, why = index.resolve(source, node, stack)
            href = node.get("href")
            astra.append(dict(tag=node.tag, href=href or "", id=node.get("id"), outcome=outcome, why=why,
                              owner=owner, scope=source_scope(block, deleted), block=block, deleted=deleted,
                              missing=node.tag == "extref" and bool(href) and href not in index.ids,
                              part=front_part(stack)))
        norm_path = NORM / ("%s.json" % root.get("id"))
        mine = None
        if norm_path.exists():
            norm = json.loads(norm_path.read_text(encoding="utf-8"))
            if norm.get("source_path") == path.name:
                mine = [(i, r) for i, r in enumerate(norm["refs"]) if r["kind"] in TAGS]
                iid = norm["id"]
        if mine is None:
            unread.append(path.name)
            refs = [None] * len(astra)
        elif len(mine) != len(astra) or any(
                (r["kind"], r.get("href") or "") != (a["tag"], a["href"]) for (_, r), a in zip(mine, astra)):
            misaligned.append(path.name)
            refs = [None] * len(astra)
        else:
            joined += 1
            refs = [dict(r, findings=findings.get((iid, i), [])) for i, r in mine]
        for ref, a in zip(refs, astra):
            if ref is not None and ref["host"]:
                site_status[ref.get("site_status") or "live"] += 1
            if a["deleted"]:
                deletion[a["deleted"]] += 1
            c_scope = claude_scope(ref)
            found = ref["findings"] if ref is not None else []
            for name, tag, c_want, a_want, c_test, a_test, _ in METRICS:
                if a["tag"] != tag:
                    continue
                c_in = c_scope == c_want and c_test(found)
                a_found = a_test(a)
                a_in = a["scope"] == a_want and a_found
                counts[name]["claude"] += c_in
                counts[name]["astra"] += a_in
                counts[name]["astra_on_claude_scope"] += c_scope == c_want and a_found
                if c_in == a_in:
                    continue
                if c_in:
                    side = "only_claude"
                    cause = astra_place(a) if a["scope"] != a_want else "Astra finding: " + astra_finding(a)
                else:
                    side = "only_astra"
                    cause = claude_place(ref) if c_scope != c_want else "Claude finding: " + finding_name(found)
                bucket = causes[name][side][cause]
                bucket.append(target_tags(index, source, a))
                sites[name, side, cause][site_kind(ref)] += 1
                if a["part"]:
                    parts[name, side, cause][a["part"]] += 1
                if len(bucket) <= 3:
                    examples[name, side, cause].append(dict(
                        file=path.name, ref_id=a["id"], href=a["href"],
                        claude_site=ref.get("site") if ref else None, claude_findings=finding_name(found),
                        astra=astra_finding(a), astra_place=astra_place(a), target_tags=bucket[-1]))
            if a["tag"] == "intref":
                if c_scope == "host" and has(found, "dangling", lambda r: r == ABSENT):
                    absent_pairs["claude"].append((path.name, a["id"], a["href"]))
                if a["scope"] == "host" and a["outcome"] == "truly_absent":
                    absent_pairs["astra"].append((path.name, a["id"], a["href"]))
        if n % 1000 == 0:
            print(n, round(time.time() - start), "s", file=sys.stderr, flush=True)

    baseline = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE else None
    out = {"notice": "Structural checks only, never legal advice.",
           "files": len(index.files), "joined_files": joined, "unread_files": unread,
           "misaligned_files": misaligned, "claude_host_site_status": dict(site_status),
           "astra_deletion_status": dict(deletion), "metrics": {}}
    for name, *_, path in METRICS:
        c = counts[name]
        entry = {"claude": c["claude"], "astra": c["astra"], "astra_on_claude_scope": c["astra_on_claude_scope"]}
        if baseline is not None and path is not None:
            entry["astra_baseline_8600dd4"] = lookup(baseline, path)
            entry["astra_reproduces_baseline"] = entry["astra_baseline_8600dd4"] == c["astra"]
        for side in ("only_claude", "only_astra"):
            entry[side] = {cause: {"count": len(tags),
                                   "target_tags": dict(collections.Counter(tags).most_common()),
                                   "claude_sites": dict(sites[name, side, cause].most_common()),
                                   "front_parts": dict(parts[name, side, cause].most_common()),
                                   "examples": examples[name, side, cause]}
                           for cause, tags in sorted(causes[name][side].items(), key=lambda kv: -len(kv[1]))}
        out["metrics"][name] = entry
    # Rows, not distinct keys: a file can hold the same id-less reference twice.
    claude_absent = collections.Counter(absent_pairs["claude"])
    astra_absent = collections.Counter(absent_pairs["astra"])
    out["truly_absent"] = {
        side: [[*key, n] for key, n in sorted(rows.items(), key=lambda kv: (kv[0][0], kv[0][2], kv[0][1] or ""))]
        for side, rows in (("both", claude_absent & astra_absent), ("only_claude", claude_absent - astra_absent),
                           ("only_astra", astra_absent - claude_absent))
    }
    out["truly_absent"]["rows"] = {"claude": sum(claude_absent.values()), "astra": sum(astra_absent.values()),
                                   "both": sum((claude_absent & astra_absent).values())}
    out["seconds"] = round(time.time() - start)
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for name, entry in out["metrics"].items():
        print("%-46s claude %7d  astra %7d  astra_on_claude_scope %7d  baseline %s" % (
            name, entry["claude"], entry["astra"], entry["astra_on_claude_scope"],
            entry.get("astra_baseline_8600dd4", "-")))
        for side in ("only_claude", "only_astra"):
            for cause, item in entry[side].items():
                tags = ", ".join("%s %d" % kv for kv in list(item["target_tags"].items())[:4])
                where = ", ".join("%s %d" % kv for kv in list(item["claude_sites"].items())[:4])
                front = ", ".join("%s %d" % kv for kv in item["front_parts"].items())
                print("    %-11s %6d  %s  [targets: %s] [Claude sites: %s]%s" % (
                    side, item["count"], cause, tags, where, " [front: %s]" % front if front else ""))
    print("truly absent rows", out["truly_absent"]["rows"])
    print("joined", joined, "unread", len(unread), "misaligned", len(misaligned), "seconds", out["seconds"])


if __name__ == "__main__":
    main()
