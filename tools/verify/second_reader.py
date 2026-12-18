#!/usr/bin/env python3
"""Second reading of the two B7 draws. Only XML and manifest metadata supply evidence."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from verify.archives import extract
from verify.b12 import TIP, read
from verify.corpus import inputs, records
from verify.extract import DLM, LANG, PROVISIONS, TARGETS, is_reference, scope

NOTICE = "Structural checks of published text. Not legal advice. Not an official version."
TRUE, DESIGN, FALSE = "true", "deliberate", "false-positive"
SCOPE = {"internal": "intref", "external": "extref", "act-citation": "leg-title",
         "defined-term": "term", "amendment-link": "amending-provision"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(node):
    return "" if node is None else " ".join("".join(node.itertext()).replace("\ufeff", "").split())


def label(node):
    return text(node.find("label"))


def date(value):
    return datetime.strptime(value, "%d %B %Y").date().isoformat()


def findings(tree):
    """Check the saved draw and three presentations of the first reader's decisions."""
    folder = tree / "results/review"
    table = [line.split("|") for line in (tree / "docs/FINDINGS-SAMPLE.md").read_text().splitlines()
             if re.match(r"^\| \d+ \| ", line)]
    require(len(table) == 100, "Sample tables changed")
    keys = set()
    for number, seed in enumerate((20261218, 20261219), 1):
        prefix = f"findings-sample-{number}"
        draw = read(folder / (prefix + ".json"))
        verdicts = read(folder / (prefix + "-verdicts.json"))
        scored = read(folder / (prefix + "-scored.json"))
        rows = draw["rows"]
        require(draw["seed"] == scored["seed"] == seed and len(rows) == len(scored["rows"]) == 50
                and Counter(r["type"] for r in rows) == draw["quota"], "Wrong draw or quotas")
        require(set(verdicts) == {r["key"] for r in rows}, "Unmatched verdicts")
        for i, (r, s) in enumerate(zip(rows, scored["rows"]), 1):
            key = r["key"]
            v = verdicts[key]
            line = table[(number - 1) * 50 + i - 1]
            require(key not in keys and key == s["key"] and r["where"] == s["where"]
                    and v["reason"] == s["reason"] and v["verdict"] == s["verdict"] == line[7].strip()
                    and line[1].strip() == str(i) and line[2].strip() == r["type"] and r["xml"] in line[6],
                    f"Inconsistent sample {number} row {i}")
            keys.add(key)
            yield number, i, r, v["verdict"]


class Document:
    def __init__(self, path):
        self.path = path
        self.root = ET.parse(path).getroot()
        self.name = path.name
        self.id = self.root.attrib["id"]
        self.parents = {child: parent for parent in self.root.iter() for child in parent}
        self.ids = {e.get("id"): e for e in self.root.iter() if e.get("id")}
        self.refs = [e for e in self.root.iter() if is_reference(e, False)
                     and (e.tag not in ("resourcepair", DLM + "resourcepair")
                          or all(a.tag != DLM + "link" for a in self.line(e)[:-1]))]

    def line(self, e):
        path = []
        while e is not None:
            path.append(e)
            e = self.parents.get(e)
        return path[::-1]

    def facts(self, e):
        live, block, status, lang, excluded = True, None, "live", "en-NZ", None
        labels = []
        for a in self.line(e):
            lang = a.get(LANG, lang)
            live, block = scope(a, live, block)
            if not live and not excluded:
                excluded = a.tag
            if a.tag == "schedule":
                labels = []
            if a.tag in PROVISIONS and label(a):
                labels.append(label(a))
            if status not in {"repealed", "expired"} and a.get("deletion-status"):
                v = a.get("deletion-status")
                status = {"revoked": "repealed", "spent": "expired"}.get(v, v)
        result = dict(tag=e.tag, id=e.get("id"), path="/".join(labels), status=status,
                      scope="excluded" if excluded else "non-operative" if block else "host")
        if excluded or block:
            result["block"] = excluded or block
        if e.get("deletion-status"):
            result["deletion-status"] = e.get("deletion-status")
        if lang != "en-NZ":
            result["lang"] = lang
        return result

    def matches(self, path, within=None):
        for e in (self.root if within is None else within).iter():
            if e.tag in PROVISIONS and label(e) == path.split("/")[-1] and self.facts(e)["path"] == path:
                yield e


def index(corpus, wanted):
    """Scan every raw ID, including non-targets, in every hash-checked XML file."""
    paths = {p.stem: p for p in inputs(corpus)}
    titles, owners = defaultdict(list), defaultdict(list)
    seen = set()
    for r in records(corpus):
        titles[r["title"]].append(dict(work=r["work_id"], status=r["status"], loaded=bool(r["xml_path"])))
        if not r["xml_path"]:
            continue
        path = paths.pop(r["version_id"])
        data = path.read_bytes()
        require(hashlib.sha256(data).hexdigest() == r["sha256"], "Manifest mismatch " + path.name)
        root = ET.fromstring(data)
        require(root.get("id") and root.get("id") not in seen, "Missing or duplicate root")
        seen.add(root.get("id"))
        for node in root.iter():
            if node.get("id") in wanted:
                owners[node.get("id")].append(path)
    require(not paths and len(seen) == 8890, "Incomplete corpus")
    return owners, titles


def target(doc, e):
    facts = doc.facts(e)
    facts.update(file=doc.name, root=doc.id, addressable=(e is doc.root or e.tag in TARGETS)
                 and facts["scope"] != "excluded")
    notes = [x for x in e.findall("notes/history/history-note")
             if re.search(r"repeal|revok|expir|replace|spent", text(x), re.I)]
    if notes:
        facts["history"] = [dict(id=x.get("id"), text=text(x)[:175]) for x in notes[-2:]]
    return facts


def duplicate(doc, w, evidence):
    within = doc.root
    for step in evidence["scope"].split("/"):
        if ":" in step:
            tag, ident = step.split(":", 1)
            within = doc.ids[ident]
            require(within.tag == tag, "Unexpected numbering boundary")
    nodes = [x for x in doc.matches(w["path"], within) if doc.facts(x)["scope"] == "host"]
    copies = [dict(doc.facts(x), opening=text(x)[:65]) for x in nodes]
    statuses = [c["status"] for c in copies]
    require(len(nodes) >= 2 and [x.get("id", "") for x in nodes] == w["ids"]
            and statuses == evidence["statuses"], "Different duplicate members")
    siblings = [label(x) for x in doc.parents[nodes[0]] if x.tag in PROVISIONS and label(x)]
    half = len(siblings) // 2
    same_parent = all(doc.parents[x] is doc.parents[nodes[0]] for x in nodes)
    if same_parent and half >= 2 and siblings[:half] == siblings[half:]:
        kind = "parallel-text"
    elif statuses.count("live") == 1:
        kind = "reused-after-repeal"
    else:
        kind = "live"
    require(evidence["kind"] == kind, "Different duplicate pattern")
    return (TRUE if kind == "live" else DESIGN), dict(copies=copies, pattern=kind,
                                                     sibling_labels=siblings if same_parent else None)


def parity(doc, w):
    site = doc.ids[w["site"]]
    items = list(site.find("prov.body"))
    starts = [i for i, e in enumerate(items) if label(e) == "1"]
    require(len(starts) == 2, "Expected two numbering runs")
    facts = dict(site=doc.facts(site), heading=text(site.find("heading")))
    require(facts["site"]["scope"] == "host", "Excluded parallel text")
    if w["category"] == "label sequence":
        cut, = [i for i, e in enumerate(items) if e.tag == "subprov.crosshead" and text(e) == "English"]
        for name, run in (("mi", items[:cut]), ("en", items[cut:])):
            facts[name] = {label(x): dict(opening=text(x)[:70], xml_lang=x.get(LANG),
                                           paragraphs=[label(y) for y in x.iter("label-para")])
                           for x in run if label(x) in ("4", "5", "6", "7")}
        require(facts["en"]["7"]["paragraphs"] != facts["mi"]["7"]["paragraphs"], "Labels now equal")
        if facts["en"].get("5", {}).get("xml_lang") == "mi-NZ":
            facts["reason_correction"] = "The English run contains (5), tagged mi-NZ. The two (7) structures differ."
            raw = doc.path.read_text(encoding="utf-8")
            start = raw.index('id="' + site.get("id") + '"')
            opening = "The Crown further acknowledges that Whakatōhea"
            pos = raw.index(opening, start)
            facts["xml"] = raw[raw.rindex("<subprov ", start, pos):pos + len(opening)]
        return TRUE, facts
    first, second = starts
    boundary = second
    while boundary > first and not label(items[boundary-1]) and text(items[boundary-1]):
        boundary -= 1

    def opening(nodes):
        return [dict(tag=x.tag, text=text(x)[:90]) for x in nodes]

    facts.update(first=opening(items[:first]), second=opening(items[boundary:second]),
                 empty=[i for i, x in enumerate(items) if not text(x)])
    if w["category"] == "empty_elements":
        require(facts["empty"] == [second-1], "Missing spacer")
        return DESIGN, facts
    if w["category"] == "paragraph_breaks":
        require(first == 1 and items[0].find("para") is not None
                and items[boundary].tag == "subprov.crosshead", "Expected a one-sided introduction")
        return TRUE, facts
    require(w["category"] == "headings" and facts["heading"] and boundary < second and
            (items[boundary].tag == "subprov.crosshead" or items[boundary].find('para/text/emphasis[@style="bold"]') is not None),
            "Missing second heading")
    return DESIGN, facts


def chain(doc, row, locate):
    ident = row["holder_id"]
    path = row["holder_path"].split(":")[-1]
    if ident:
        holder = doc.ids[ident]
    else:
        holder, = doc.matches(path)
    site = doc.facts(holder)
    require(site["path"] == path and site["scope"] == "host" and site["status"] == row["holder_status"],
            "Wrong history holder")
    facts = dict(holder=site, as_at=doc.root.get("date.as.at"))
    if row["check"] == "deleted-unrecorded":
        require(site["status"] == "repealed", "No repeal")
        # Address the labelled paragraph even when notes live on the enclosing provision.
        parts = path.split("/")
        address = "Section " + parts[0] + "".join(f"({x})" for x in parts[1:])
        notes = list(doc.root.iter("history-note"))
        matches = [e for e in notes if text(e.find("amended-provision")) == address]
        facts.update(notes_in_file=len(notes), addressed=[text(x) for x in matches])
        if not matches:
            require(not list(holder.iter("history-note")), "Unexamined local note")
            facts["note_subjects"] = [text(x)[:95] for x in notes]
            for x in notes:
                subject = text(x.find("amended-provision"))
                span = re.fullmatch(r"(\d+) to (\d+)", subject)
                require(subject != path and not (span and int(span[1]) <= int(path) <= int(span[2])),
                        "Possible deletion note elsewhere")
            return TRUE, facts
        note, = matches
        link, = [x for x in note.iter("amending-provision") if text(x) == "87(o)"]
        (_, authority), = locate(link.attrib["href"])
        clause, = [x for x in authority.iter("label-para") if label(x) == "o"]
        require("editorial change" in text(note) and "effect of any amendment or repeal" in text(clause),
                "Unsupported editorial exception")
        facts.update(note=note.get("id"), authority=link.get("href"), clause=text(clause)[:140])
        return FALSE, facts

    note = doc.ids[row["note_id"]]
    require(holder in doc.line(note) and note.tag == "history-note", "Misplaced history note")
    dates = [date(text(x)) for x in note.iter("amendment-date")]
    facts.update(note=note.get("id"), wording=text(note), dates=dates)
    if row["check"] == "commencement":
        require(not dates and not re.search(r"\d+ [A-Za-z]+ \d{4}", text(note)), "Note has a day")
        return TRUE, facts
    require(dates == [row["note_date"]], "Wrong note date")
    if row["check"] == "after-version":
        require(dates[0] > facts["as_at"] == row["version_as_at"], "Wrong version chronology")
        require(re.search("editorial change|brought into force", text(note)), "Unexplained later event")
        return DESIGN, facts
    link, = note.iter("amending-provision")
    (other, provision), = locate(link.attrib["href"])
    start, = [x for x in other.root.iter("prov") if label(x) == "2" and "Commencement" in text(x)]
    part = next(x for x in other.line(provision) if x.tag == "part")
    facts.update(source=target(other, provision), assent=other.root.get("date.assent"),
                 commencement=text(start), part=label(part))
    require(row["check"] == "assent" and dates[0] < facts["assent"] == row["amending_assent_date"]
            and label(part) == "1" and "Part 1 of this Act comes into force on 1 April 2019" in text(start)
            and dates[0] == "2019-04-01", "No retrospective start for the linked Part")
    return DESIGN, facts


def amendment(doc, note, hits, titles, facts):
    legislation = text(note.find(".//amending-leg"))
    works = titles.get(legislation, [])
    facts.update(note=note.get("id"), title=legislation, manifest=works)
    if not legislation:
        require(len(hits) == 1 and hits[0][0].id == doc.id and label(hits[0][1]) == "109A"
                and "section 109A and the" in text(note) and "(SR 2012/345)" in text(note),
                "Separate instrument citation not established")
        return FALSE
    if not hits:
        require(len(works) == 1, "Cannot identify work from title")
        if not works[0]["loaded"]:
            require(doc.root.tag == "regulation" and "(2017 No 29)" in text(note)
                    and works[0]["work"].endswith("pco-drafted_2017_29")
                    and works[0]["status"] == "revoked", "Unexplained absent work")
            return FALSE
        return TRUE
    (other, _), = hits
    work = other.name.split("_en_")[0]
    year, number = work.split("_")[-2:]
    annual = re.search(r"\((?:S[RL] )?(\d{4})(?: No |/)(\d+)( \(P\))?\)", text(note))
    require(annual and (annual.groups()[:2] != (year, str(int(number))) or
                        (annual[3] and work.startswith("act_public_"))), "No identifier conflict")
    facts.update(annual=annual[0], owner_work=work, owner_title=text(other.root.find("cover/title")))
    return TRUE


def subdivision(doc, e, row, facts):
    parts = re.findall(r"\(([^)]+)\)", row["designation"])
    base = doc.facts(e)["path"]
    path = "/".join([base, *parts])
    found = [doc.facts(x) for x in doc.matches(path, e) if doc.facts(x)["scope"] == "host"]
    facts.update(designation=row["designation"], members=found)
    if found:
        require(len(found) == 1 and found[0]["status"] == row["subdivision_status"] == "repealed"
                and row["outcome"] == "present", "Wrong subdivision status")
    else:
        facts["first_level"] = [label(x) for x in e.iter() if x.tag in PROVISIONS and label(x)
                                and doc.facts(x)["path"].startswith(base + "/")
                                and doc.facts(x)["path"].count("/") == base.count("/") + 1]
        require(row["outcome"] == "absent" and facts["first_level"] and parts[0] not in facts["first_level"],
                "Expected a missing first-level designation")
    require(re.search(r"revoke|repeal|replace|insert", facts["context"], re.I), "Review non-amendment")
    return DESIGN


def inactive(context, hit):
    """Interpret intent narrowly from dates and the action in the referring clause."""
    deadline = re.search(r"not later than (\d+ [A-Za-z]+ \d{4})", context)
    if deadline:
        for note in hit.get("history", []):
            repeal = re.search(r"repealed, on (\d+ [A-Za-z]+ \d{4})", note["text"])
            if repeal and date(deadline[1]) < date(repeal[1]):
                return DESIGN, "The stated deadline precedes repeal of the referenced target."
    if re.search(r"\b(repeal|repealed|replace|insert|inserted|expires?|come into force)\b"
                 r"|as in force on|until the end of the transition period|at the close of 30 June 1993",
                 context, re.I):
        return DESIGN, "The clause amends, commences, ends or explicitly preserves earlier text."
    return TRUE, "No instruction or dated historical use of this inactive target established."


def reference(doc, w, row, kind, locate, titles):
    pos = w["ref_index"]
    require(0 <= pos < len(doc.refs), "Missing reference")
    e = doc.refs[pos]
    href = e.attrib["href"]
    require(e.tag == SCOPE[row["scope"]] and href == w["target_id"] == row["target_id"]
            and text(e) == row["text"] and pos == row["ref_index"], "Reference identity differs")
    site = doc.facts(e)
    history = kind == "amendment-link"
    require(site["scope"] == ("excluded" if history else "host") and site["status"] == row["site_status"],
            "Unexpected reference scope or status")
    if ":" in w["site"]:
        require(site["path"] == w["site"].split(":")[-1], "Site labels differ")
    line = doc.line(e)
    context = next((x for x in reversed(line) if x.tag in ("text", "history-note", "empowering-prov")), e)
    wording = text(context)
    hits = locate(href)
    targets = [target(other, x) for other, x in hits]
    facts = dict(ref_index=pos, source=site, href=href, text=text(e), context=wording, targets=targets)
    if history:
        note = next(x for x in line if x.tag == "history-note")
        facts["context"] = text(note)
        return amendment(doc, note, hits, titles, facts), facts
    if kind == "dangling":
        eligible = [t for t in targets if t["addressable"] and (e.tag != "intref" or t["root"] == doc.id)]
        require(not eligible, "Reference resolves")
        inserted = any(t.get("block") in ("amend", "amend.in", "schedule.amendments") for t in targets)
        facts["cause"] = ("missing" if not targets else "embedded" if inserted else
                          "wrong instrument" if any(t["addressable"] for t in targets) else "non-target")
        purpose = inserted or wording.startswith(("Repeal the Long Title", "Amendment(s) incorporated"))
        return (DESIGN if purpose else TRUE), facts
    if kind == "defined-term":
        require((not hits and row["reason"] == "absent") or
                (len(hits) == 1 and targets[0]["tag"] == row["target_kind"]
                 and targets[0]["status"] == "repealed"), "Unexpected definition")
        return TRUE, facts
    (other, node), = hits
    hit, = targets
    require(hit["addressable"] and (e.tag != "intref" or other.id == doc.id), "Invalid target owner")
    if kind == "type-mismatch":
        require((e.tag == "extref" and other.id == doc.id) or
                (e.tag == "leg-title" and node is not other.root), "No type mismatch")
        purpose = (wording.startswith("Amendment(s) incorporated") or "of the principal Act" in wording
                   or "Part 9 of the Financial Markets Conduct Regulations 2014" in wording
                   or ("Treaty of Waitangi" in wording and node.tag == "schedule"))
        return (DESIGN if purpose else TRUE), facts
    if kind == "subdivision":
        require(other.id == row["holder"], "Wrong subdivision holder")
        return subdivision(other, node, row, facts), facts
    require(kind == hit["status"] + "-target", "Wrong deletion status")
    verdict, reason = inactive(wording, hit)
    facts["reading"] = reason
    if "not later than" in wording:
        # Keep original nonbreaking spaces, attribute order and punctuation for the disputed reading.
        source = doc.path.read_text(encoding="utf-8")
        anchor = source.index('id="' + e.attrib["id"] + '"')
        raw = other.path.read_text(encoding="utf-8")
        start = raw.index('id="' + href + '"')
        facts["xml"] = [source[source.rindex("<text>", 0, anchor):source.index("</intref>", anchor) + len("</intref>")],
                        raw[raw.rindex("<prov ", 0, start):raw.index("</amendment-date>", start) + len("</amendment-date>")]]
        prov = next(x for x in reversed(line) if x.tag == "prov")
        facts["source_history"] = [text(x) for x in prov.findall("notes/history/history-note")]
    return verdict, facts


def assess(doc, entry, locate, titles):
    kind, where, row = entry["type"], entry["where"], entry["row"]
    require(doc.id == entry["instrument_id"], "Wrong instrument")
    if kind == "shared-id":
        hits = locate(where["id"])
        copies = [dict(target(owner, node), opening=text(node)[:70]) for owner, node in hits]
        require(sorted(c["root"] for c in copies) == sorted(where["instruments"]) and len(copies) == 2
                and sorted((c["root"], c["tag"], c["status"]) for c in copies) ==
                sorted((c["instrument"], c["kind"], c["status"]) for c in row["copies"]), "Wrong copies")
        return (DESIGN if any(c.get("block") == "amend" for c in copies) else TRUE), dict(copies=copies)
    if kind == "duplicate-label":
        return duplicate(doc, where, row)
    if kind == "amendment-chain":
        return chain(doc, row, locate)
    if kind == "parity":
        return parity(doc, where)
    return reference(doc, where, row, kind, locate, titles)


def audit(tree, corpus):
    sample = list(findings(tree))
    wanted = {r["where"].get("target_id") or r["where"].get("id") for _, _, r, _ in sample}
    wanted.discard(None)
    files = {p.name: p for p in inputs(corpus)}
    load = lru_cache(maxsize=3)(Document)
    for _, _, r, _ in sample:
        if r["type"] == "amendment-chain":
            doc = load(files[r["xml"]])
            if r["where"]["note_id"]:
                note = doc.ids[r["where"]["note_id"]]
                wanted.update(x.get("href") for x in note.iter("amending-provision") if x.get("href"))
    wanted.add("DLM7298379")  # Legislation Act s 87 cited by the editorial note.
    owners, titles = index(corpus, wanted)

    def locate(ident):
        require(ident in wanted, "ID was not searched")
        return [(load(p), load(p).ids[ident]) for p in owners[ident]]

    rows = []
    for n, i, r, original in sample:
        try:
            result, facts = assess(load(files[r["xml"]]), r, locate, titles)
        except (KeyError, ValueError, IndexError, StopIteration) as error:
            raise ValueError(f'Sample {n} row {i} {r["key"]}: {error}') from error
        rows.append(dict(sample=n, number=i, key=r["key"], file=r["xml"], type=r["type"], where=r["where"],
                         astra=result, claude=original, agree=result == original, evidence=facts))
    return dict(notice=NOTICE, commit=TIP, xml_files=len(files), seeds=[20261218, 20261219],
                checked=len(rows), agreed=sum(r["agree"] for r in rows),
                reason_corrections=[r["key"] for r in rows if "reason_correction" in r["evidence"]],
                by_sample=[dict(sample=n, counts=dict(Counter(r["astra"] for r in rows if r["sample"] == n)),
                                agreed=sum(r["agree"] for r in rows if r["sample"] == n)) for n in (1, 2)],
                disagreements=[r["key"] for r in rows if not r["agree"]], rows=rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--archives", type=Path)
    ap.add_argument("--expect", type=Path)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        extract(ROOT, Path(tmp), [TIP], args.archives)
        data = audit(Path(tmp) / TIP[:7], args.corpus)
    if args.expect:
        if read(args.expect) != data:
            raise SystemExit("Second reading changed")
    else:
        print(json.dumps(data, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
