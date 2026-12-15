#!/usr/bin/env python3
"""Independent XML census, lexical cross-check and optional pipeline comparison."""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from contextlib import closing
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

LANG = "{http://www.w3.org/XML/1998/namespace}lang"
REFS = ("intref", "extref", "leg-title", "term", "amending-provision", "pageref")
BLOCKS = set(("amend amend.in quote quote.in schedule.amendments history history-note "
              "editorial-note amends-note notes example footnote cf skeletons skeleton.act "
              "reprint.note reprint.notes cover.reprint-note end.reprint-note cover front").split())
COLUMNS = ["intref", "extref", *(x + "@href" for x in REFS[2:]), "history-note",
           "host.intref", "host.extref", "ids"]
FAULTS = ("dangling_refs", "repealed_provision_refs", "expired_provision_refs",
          "repealed_instrument_refs", "external_unverified_refs", "type_mismatch_refs",
          "duplicate_ids", "shared_ids")
TAG = re.compile(rb'''<([A-Za-z_][\w.:-]*)(?=[\s/>])((?:[^>"']|"[^"]*"|'[^']*')*)>''')
HREF = re.compile(rb'''\shref\s*=\s*["']''')


def lexical(raw):
    # Deliberately independent of XML traversal, namespaces and attribute maps.
    raw = re.sub(rb"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>", b"", raw, flags=re.S)
    out = Counter()
    for match in TAG.finditer(raw):
        tag = match[1].split(b":")[-1].decode("ascii")
        if tag in REFS or tag == "history-note":
            out[tag] += 1
            if HREF.search(match[2]):
                out[tag + "@href"] += 1
    return out


def differences(source, actual, expected):
    return [f"{source} {k} computed={actual.get(k, 0)} supplied={expected.get(k, 0)}"
            for k in sorted(actual.keys() | expected.keys()) if actual.get(k, 0) != expected.get(k, 0)]


def raw_act(path, ids, links, roots):
    raw = path.read_bytes()
    grep = lexical(raw)
    root = ET.fromstring(raw)
    key = path.stem
    counts = Counter(files=1)
    local_ids = Counter()
    roots[key] = (root.get("id"), root.get("date.terminated") not in (None, "", "nulldate"))

    def walk(e, block="", quoted=False, amended=False, labelled=False, deleted=""):
        tag = e.tag.rsplit("}", 1)[-1]
        if deleted not in ("repealed", "expired"):
            deleted = e.get("deletion-status", deleted)
            deleted = {"revoked": "repealed", "spent": "expired"}.get(deleted, deleted)
        if "id" in e.attrib:
            counts["id." + tag] += 1
            if e.get("id"):
                local_ids[e.get("id")] += 1
                ids.append((e.get("id"), key, tag, deleted))
                counts["ids"] += 1
        for attr, name in [("quote", "quote_attr"), ("in.amend", "in_amend_attr"),
                           (LANG, "xml:lang"), ("deletion-status", "deletion_status")]:
            if attr in e.attrib:
                val = e.get(attr)
                if attr == "deletion-status":
                    val = tag + ":" + val
                counts[name + "." + val] += 1
        if e.get(LANG) == "mi-NZ":
            counts["mi_tagged." + key.split("_en_")[0] + ":" + tag] += 1
        if "href" in e.attrib:
            counts[tag + "@href"] += 1
        if tag == "history-note":
            counts[tag] += 1
            number = sum(a.tag.rsplit("}", 1)[-1] == "amending-provision" for a in e.iter())
            counts["history_note_amending_provision_count." + str(min(3, number))] += 1
        if tag in REFS:
            counts[tag] += 1
            reason = block or ("quote-attr" if quoted else "in.amend" if amended else "")
            site = "nonhost" if reason else "host"
            counts[site + "." + tag] += 1
            if reason:
                counts["nonhost_reason_" + tag + "." + reason] += 1
            if quoted:
                counts["quoted." + tag] += 1
            if amended:
                counts["amending." + tag] += 1
            if site == "host" and not labelled:
                counts["unlabelled." + tag] += 1
            if tag in ("intref", "extref"):
                links.append((key, tag, e.get("href", ""), site, e.get("document"), labelled))
                names = sorted(k.rsplit("}", 1)[-1] for k in e.attrib)
                counts[tag + "_attrs." + ",".join(names)] += 1

        if tag in ("prov", "subprov", "label-para"):
            labelled |= any(c.tag.rsplit("}", 1)[-1] == "label" and "".join(c.itertext()).strip()
                            for c in e)
        quoted |= tag in ("quote", "quote.in") or e.get("quote", "").strip() not in ("", "0")
        amended |= tag in ("amend", "amend.in", "schedule.amendments") or (
            e.get("in.amend", "").lower() in ("1", "true", "yes"))
        for child in e:
            walk(child, tag if tag in BLOCKS else block, quoted, amended, labelled, deleted)

    walk(root)
    counts["duplicate_ids"] = sum(n > 1 for n in local_ids.values())
    return counts, grep


def resolve(acts, db, roots):
    by_root = {v[0]: k for k, v in roots.items() if v[0]}
    for key, tag, href, site, document, labelled in db.execute("SELECT * FROM links"):
        counts = acts[key]
        owners = db.execute("SELECT source, tag, deleted FROM ids WHERE id=?", (href,)).fetchall()
        target = next((x for x in owners if x[0] == key), owners[0] if owners else None)
        location = ("same-act" if target[0] == key else "other-pilot-act") if target else (
            "url" if href.startswith("http") else "outside-corpus")
        counts[f"{tag}_target_location_{site}.{location}"] += 1
        if site != "host":
            continue
        if not labelled:
            outcome = target[2] or "live" if target else "unresolved"
            counts["unlabelled_target." + tag + "." + outcome] += 1
        if target:
            suffix = "" if key == target[0] else "(other act)"
            counts[f"{tag}_host_target_tag.{target[1]}{suffix}"] += 1
        if tag == "intref" and location != "same-act":
            counts["type_mismatch_refs" if target else "dangling_refs"] += 1
            continue
        if not target:
            explicit = document in by_root
            counts["dangling_refs" if explicit or not href else "external_unverified_refs"] += 1
            continue
        if tag == "extref":
            counts["type_mismatch_refs"] += target[0] == key
            counts["repealed_instrument_refs"] += roots[target[0]][1]
        if target[2] in ("repealed", "expired"):
            counts[target[2] + "_provision_refs"] += 1


def recount(paths):
    with closing(sqlite3.connect("")) as db:
        db.execute("PRAGMA temp_store=FILE")
        db.execute("PRAGMA cache_size=-65536")
        db.execute("CREATE TABLE ids(id,source,tag,deleted)")
        db.execute("CREATE TABLE links(source,tag,href,site,document,labelled)")
        return _recount(paths, db)


def _recount(paths, db):
    acts, grep, roots = {}, {}, {}
    mismatches = []
    for path in paths:
        if path.stem in acts:
            raise ValueError("duplicate file stem " + path.stem)
        ids, links = [], []
        raw, lex = raw_act(path, ids, links, roots)
        db.executemany("INSERT INTO ids VALUES(?,?,?,?)", ids)
        db.executemany("INSERT INTO links VALUES(?,?,?,?,?,?)", links)
        acts[path.stem], grep[path.stem] = raw, lex
        comparable = {k: raw[k] for tag in REFS for k in (tag, tag + "@href")}
        comparable["history-note"] = raw["history-note"]
        mismatches.extend(differences("regex " + path.stem, comparable, lex))
    db.execute("CREATE INDEX targets ON ids(id,source)")
    resolve(acts, db, roots)
    total = Counter()
    for counts in acts.values():
        total.update(counts)
    total["unique_ids"], total["shared_ids"] = db.execute(
        "SELECT count(*), coalesce(sum(shared),0) FROM "
        "(SELECT min(source) <> max(source) AS shared FROM ids GROUP BY id)").fetchone()
    return dict(per_act=acts, regex=grep, totals=total, roots=roots), mismatches


def census_diff(total, data):
    actual, expected = {}, {}
    for k in ("files", "ids"):
        if k in data:
            actual[k] = total["unique_ids" if k == "ids" else k]
            expected[k] = data[k]
    groups = ["deletion_status", "quote_attr", "mi_tagged", "in_amend_attr",
              "history_note_amending_provision_count"]
    for kind in ("intref", "extref"):
        groups += [kind + "_attrs", "nonhost_reason_" + kind, kind + "_host_target_tag",
                   kind + "_target_location_host", kind + "_target_location_nonhost"]
        if "host_ref_no_labelled_ancestor_" + kind in data:
            key = "unlabelled." + kind
            actual[key] = total[key]
            expected[key] = sum(data["host_ref_no_labelled_ancestor_" + kind].values())
    for group in groups:
        if group in data:
            prefix = group + "."
            actual.update({k: v for k, v in total.items() if k.startswith(prefix)})
            expected.update({prefix + k: v for k, v in data[group].items()})
    if "href_attr_on" in data:
        actual.update({k: v for k, v in total.items() if k.endswith("@href")})
        expected.update(data["href_attr_on"])
    for key in COLUMNS:
        if key != "ids" and type(data.get(key)) is int:
            actual[key], expected[key] = total[key], data[key]
    return differences("census", actual, expected)


def normalized(directory, result):
    """Independent counts from the normalized documents, including label scopes."""
    total, problems = Counter(), []
    by_root = {v[0]: k for k, v in result["roots"].items()}
    seen = set()
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_bytes())
        key = by_root.get(data.get("id"))
        if not key:
            problems.append("unmatched normalized file " + path.name)
            continue
        seen.add(key)
        count = Counter()
        for ref in data["refs"]:
            kind = ref["kind"]
            count[kind] += 1
            if ref["host"]:
                count["host." + kind] += 1
        scopes = Counter((p["ctx"], tuple(p.get("scope") or p["path"])) for p in data["provisions"])
        count["duplicate_labels"] = sum(n > 1 for n in scopes.values())
        total.update(count)
        raw = result["per_act"][key]
        raw["duplicate_labels"] = count["duplicate_labels"]
        for kind in (*REFS, *("host." + tag for tag in REFS)):
            if raw[kind] != count[kind]:
                problems.append(f"normalized {key} {kind} raw={raw[kind]} normalized={count[kind]}")
    problems.extend("missing normalized " + name for name in sorted(set(by_root.values()) - seen))
    result["totals"]["duplicate_labels"] = total["duplicate_labels"]
    result["normalized"] = total
    return problems


def report_diff(result, report):
    """Read fault lists and common flat or by-element denominator fields by name."""
    issues, checked = [], []
    total = result["totals"]
    roots = {v[0]: k for k, v in result["roots"].items()}
    keys = set(total) | set(FAULTS) | set(COLUMNS) | set(REFS)
    keys.update(site + "." + tag for tag in REFS for site in ("host", "nonhost"))
    for field, supplied in report.items():
        if field not in keys:
            continue
        value = len(supplied) if isinstance(supplied, list) else supplied
        if type(value) is not int:
            continue
        checked.append(f"{field}={value}")
        if value != total.get(field, 0):
            issues.append(f"report {field} computed={total.get(field, 0)} supplied={value}")
        if isinstance(supplied, list) and field in FAULTS and field != "shared_ids":
            if all(isinstance(row, dict) and "instrument_id" in row for row in supplied):
                observed = Counter(roots.get(row["instrument_id"], row["instrument_id"]) for row in supplied)
                actual = {a: counts[field] for a, counts in result["per_act"].items()}
                issues.extend(differences("report " + field, actual, observed))

    def denominators(data, expected, name):
        for key, value in data.items():
            if key in ("counts", "totals", "by_element", "refs_by_element", "refs") and isinstance(value, dict):
                denominators(value, expected, name)
            elif key in keys:
                if isinstance(value, dict):
                    for sub in ("total", "host", "nonhost"):
                        if sub in value:
                            denominators({key if sub == "total" else sub + "." + key: value[sub]},
                                         expected, name)
                elif type(value) is int:
                    checked.append(name + " " + key)
                    if expected.get(key, 0) != value:
                        issues.append(f"{name} {key} computed={expected.get(key, 0)} supplied={value}")

    for section in ("counts", "totals", "by_element", "refs_by_element", "refs"):
        if isinstance(report.get(section), dict):
            denominators(report[section], total, "counts")
    per_act = report.get("per_act", {})
    if isinstance(per_act, list):
        per_act = {row.get("version_id", row.get("instrument_id")): row for row in per_act}
    for key, block in per_act.items():
        stem = roots.get(key, key)
        if stem in result["per_act"]:
            denominators(block, result["per_act"][stem], str(stem))
        else:
            issues.append("unmatched report instrument " + str(key))
    return checked, issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path, help="directory containing XML files")
    for name in ("census", "report", "norm", "out"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    files = sorted(args.xml.rglob("*.xml"))
    if not files:
        parser.error("no XML files")
    result, issues = recount(files)
    print("Act", *COLUMNS, sep=" | ")
    for name, counts in list(result["per_act"].items()) + [("TOTAL", result["totals"])]:
        print(name.split("_en_")[0], *(counts[k] for k in COLUMNS), sep=" | ")
    print("regex mismatches", len(issues))
    if args.census:
        diff = census_diff(result["totals"], json.loads(args.census.read_bytes()))
        print("census mismatches", len(diff))
        issues.extend(diff)
    if args.norm:
        issues.extend(normalized(args.norm, result))
        print("normalized", dict(sorted(result["normalized"].items())))
        print("host gaps", {tag: result["totals"]["host." + tag] -
                            result["normalized"]["host." + tag] for tag in REFS})
        print("unlabelled targets", {k: v for k, v in sorted(result["totals"].items())
                                     if k.startswith("unlabelled_target.")})
    if args.report:
        path = args.report
        reports = [path] if path.is_file() else [path / "report.json", path / "counts.json"]
        if not any(p.exists() for p in reports):
            parser.error("no report.json or counts.json")
        for p in reports:
            if p.exists():
                data = json.loads(p.read_bytes())
                checked, diff = report_diff(result, data)
                print(p.name, ", ".join(checked) or "no comparable fields")
                print("not compared", ", ".join(k for k in data if k not in result["totals"]
                      and k not in FAULTS and isinstance(data[k], (list, dict))))
                issues.extend(diff)
    for issue in issues:
        print("MISMATCH", issue)
    if args.out:
        result["mismatches"] = issues
        args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
