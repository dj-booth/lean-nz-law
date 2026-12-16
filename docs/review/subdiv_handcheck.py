"""Re-check the report's rows below section level in the raw XML (brief 2 item 3).

For every row of ``subdivision_refs`` and ``subdivision_readings`` in a
report, this reads the raw XML with ElementTree alone (not the pipeline's
parser): the target provision's labelled subdivisions with their
deletion-status, and the words around the link. It says whether the raw
XML agrees with the row's outcome, and records the words that follow the
link (``of the ... Act``, ``of Schedule N``), which show when a link's
words name another instrument or schedule than its href.

``HAND`` (the pilot report) and ``CORPUS_HAND`` (a seeded sample of the
corpus report) record the rows read by hand on 15 December 2026, each
against the raw XML: the target provision's outline and the sentence
around the link. A verdict starting "true" means the row's structural
statement holds in the published text: the designation is, or is not, in
the target provision, with that status. Not legal advice; not an official
version.

With ``--sample N`` it takes, by a fixed seed, up to N rows from each
group of list, reference kind and outcome, instead of every row (for the
full corpus, where reading every row's files would be slow).

usage: subdiv_handcheck.py XML_DIR REPORT_JSON OUT_JSON [--sample N] [--seed S]
"""

from __future__ import annotations

import argparse
import json
import random
import re
import xml.etree.ElementTree as ET
from pathlib import Path

INVISIBLE = re.compile(r"[﻿​‌‍⁠]")
# deletion-status as PCO documents it, read the way the parser reads it
# (secondary legislation is revoked or spent where an Act is repealed or
# expired); an empty value is live.
DELETION_STATUS = {"": "live", "repealed": "repealed", "revoked": "repealed", "expired": "expired",
                   "spent": "expired", "not-in-force": "not-in-force"}
SUBDIVISION_TAGS = {"subprov", "label-para"}
LINKS = {"intref", "extref"}
BLOCKS = {"text", "para", "heading", "empowering-prov"}

ITA, LGA, RMA, EA = "DLM1512300", "DLM170872", "DLM230264", "DLM307518"
CA, ERA, HSWA, LA = "DLM319569", "DLM58316", "DLM5976602", "DLM7298104"
PA, NEA, ETA = "LMS1035805", "LMS1520773", "LMS170674"
ONLY_IN_1 = "true: the provision has this designation only in subsection (1)"

# (instrument id, site, link text, designation): verdict.
HAND = {
    (ITA, "body:CZ 31/1", "section CE 1(1B)", "(1B)"): "true: CE 1(1B) is repealed",
    (ITA, "body:DQ 4/3/b", "section EK 16(3)(b)", "(3)(b)"): "true: EK 16(3) has no paragraphs",
    (ITA, "body:ED 1/5B/e/ii", "section ED 1B(3)(a)", "(3)(a)"): "true: ED 1B(3) has no paragraphs",
    (ITA, "body:EK 4/6/a", "EK 16(3)(b)", "(3)(b)"): "true: EK 16(3) has no paragraphs",
    (ITA, "body:EK 4/6/b", "section EK 16(3)(a)", "(3)(a)"): "true: EK 16(3) has no paragraphs",
    (ITA, "body:EZ 77/1", "section FA 2(5)", "(5)"): "true: FA 2(5) is repealed (the words say a later Act repeals it)",
    (ITA, "body:EZ 77/4", "section FA 2(5)", "(5)"): "true: FA 2(5) is repealed",
    (ITA, "body:IT 1/1", "section IA 7(3)", "(3)"): "true: IA 7(3) is repealed",
    (ITA, "body:OA 9/1/a", "sections OA 2(1)(a) to (d), and (f)", "(1)(f)"): "true: OA 2(1)(f) is repealed",
    (ITA, "body:YA 1", "section MD 11(1)(b)(i)", "(1)(b)(i)"): "true: MD 11(1)(b) has no subparagraphs",
    (LGA, "body:153/1/b", "section 146(a)(iv)", "(a)(iv)"): ("true: s 146 has (1) live and (2) to (4) repealed; "
                                                             "(1)(a)(iv) exists"),
    (LGA, "body:244/1", "section 259(a)", "(a)"): "true: s 259 has (a) in (1), (3), (4A) and (4C), none at its first level",
    (LGA, "sch1AA:21/4/a", "clause 19(2)", "(2)"): "true: the href is Schedule 3 cl 19, which has one unlabelled subclause",
    (LGA, "sch3:49/1/b", "clause 43(j)", "(j)"): ONLY_IN_1,
    (LGA, "body:72", "section 2(3) and (4)", "(4)"): "true: Companies Act 1993 s 2(4) is repealed",
    (RMA, "body:104DA/2/e", "section 123(aa) and (ab)", "(aa)"): ONLY_IN_1,
    (RMA, "body:104DA/2/e", "section 123(aa) and (ab)", "(ab)"): ONLY_IN_1,
    (RMA, "body:355/3/b", "section 245(5)(a)(ii) or (5)(b)(ii)", "(5)(a)(ii)"): ("true: s 245(5)(a) has no "
                                                                                "subparagraphs; (5)(b)(ii) exists"),
    (RMA, "sch12:14/3/c", "clause 46(2)(a)", "(2)(a)"): "true: cl 46(2) has no paragraphs",
    (RMA, "sch12:36/1/a", "clause 33(2)(b)", "(2)(b)"): "true: cl 33 has one unlabelled subclause",
    (EA, "body:35/2/b", "section 77(5)", "(5)"): "true: s 77 has (1) to (3)",
    (EA, "body:45/2/b", "section 77(5)", "(5)"): "true: s 77 has (1) to (3)",
    (EA, "body:269/3", "section 77(6)", "(6)"): "true: s 77 has (1) to (3)",
    (EA, "body:188/1", "section 187(1)(b)", "(1)(b)"): "true: s 187(1) has no paragraphs; (1A)(b) exists",
    (EA, "body:172/3A", "section 143(3A) and (4)", "(3A)"): "true: s 143(3A) is repealed",
    (EA, "body:111E/3/e", "section 267(c)", "(c)"): ONLY_IN_1,
    (EA, "body:176/1/a/iii", "section 123(b)", "(b)"): ONLY_IN_1,
    (EA, "sch2#empowering-prov", "174F(3)", "(3)"): "true: s 174F(3) is repealed",
    (EA, "sch2#empowering-prov", "s 129(2)(c)", "(2)(c)"): "true: s 129(2) has no paragraphs",
    (CA, "body:220/1/c", "section 12(2)(b)(ii) and (iii)", "(2)(b)(iii)"): "true: s 12(2)(b)(iii) is repealed",
    (CA, "body:292/4", "section 32(1) or (5)", "(5)"): ("true: the href is this Act's s 32, which has (1) to (4); "
                                                        "the words go on 'of the Receiverships Act 1993'"),
    (CA, "body:373/1/28", "section 243(10)", "(10)"): "true: s 243(10) is repealed",
    (ERA, "sch1AA:8/2", "161(1)(cba)", "(1)(cba)"): "true: s 161(1)(cba) is repealed (the words say 'as they were')",
    (ERA, "body:108/1", "123(d)", "(d)"): ONLY_IN_1,
    (ERA, "body:108/2", "123(d)", "(d)"): ONLY_IN_1,
    (ERA, "body:109", "123(d)", "(d)"): ONLY_IN_1,
    (HSWA, "sch2:12/2", "section 214(b)(vi)", "(b)(vi)"): ONLY_IN_1,
    (LA, "sch1:14/1", "section 74(1)(a)", "(1)(a)"): "true: s 74(1) has no paragraphs",
    (PA, "sch3:11/2/d", "section 106(3)", "(3)"): ("true: the href is this Act's s 106, which has (1) and (2); the "
                                                   "words go on 'of the Natural Environment Act 2026'"),
    (PA, "sch3:43/1/a", "section 61(2)", "(2)"): "true: s 61 has one unlabelled subsection",
    (PA, "sch5:1/b/i", "clause 7(5)(a)", "(5)(a)"): ("true: the href is Schedule 5 cl 7, which has one unlabelled "
                                                     "subclause; the words go on 'of Schedule 3'"),
    (NEA, "body:334/3", "section 331(1)(d)(iii)", "(1)(d)(iii)"): "true: s 331(1)(d) has no subparagraphs",
    (ETA, "body:2/3", "127(1)(d)", "(1)(d)"): "true: s 127(1) has no paragraphs",
    (ETA, "body:212U/2", "section 212M(2)(f)", "(2)(f)"): "true: s 212M(2) has (a) and (b)",
    (ETA, "body:362/2/b/ii", "clause 131(1)(b)", "(1)(b)"): ("true: the href is section 131 of the body, which "
                                                             "has (1) and (2), no paragraphs; the words go on "
                                                             "'or 172(1)(b) of Schedule 1'"),
    (ETA, "body:639/2/l/i", "section 90(1)(c)", "(1)(c)"): "true: s 90(1) has (a) and (b)",
    (ETA, "body:669/1/a", "section 654(3)", "(3)"): "true: s 654(3) is repealed",
    (ETA, "sch1#empowering-prov", "363(2)(b)(ii)", "(2)(b)(ii)"): ("true: s 363 has one unlabelled subsection, "
                                                                    "with (a) and (b)"),
    (ETA, "sch1:39/1", "section 320(1)(a), (b), and (c)", "(1)(a)"): "true: s 320 has (1) and (2), no paragraphs",
    (ETA, "sch1:39/1", "section 320(1)(a), (b), and (c)", "(1)(b)"): "true: s 320 has (1) and (2), no paragraphs",
    (ETA, "sch1:39/1", "section 320(1)(a), (b), and (c)", "(1)(c)"): "true: s 320 has (1) and (2), no paragraphs",
    (ETA, "sch1:51/a", "clause 45(3)(a)", "(3)(a)"): "true: cl 45(3) has no paragraphs",
    (ETA, "sch1:128/2/b", "section 320(1)(a) to (d)", "(1)(a)"): ("true: s 320(1) has no paragraphs (the words say "
                                                                   "'as in force before commencement')"),
    (ETA, "sch1:128/2/b", "section 320(1)(a) to (d)", "(1)(d)"): "true: s 320(1) has no paragraphs",
    (ETA, "sch1:198/1", "section 475(1)(b)(iv)", "(1)(b)(iv)"): "true: s 475(1) has no paragraphs",
    (ETA, "sch1:199/1", "section 475(1)(a)", "(1)(a)"): "true: s 475(1) has no paragraphs",
    (ETA, "sch1:209/1", "section 475(1)(b)", "(1)(b)"): "true: s 475(1) has no paragraphs",
    (ETA, "sch3#empowering-prov", "479(1)(d), (e), (l)", "(1)(l)"): "true: s 479(1) has (a) to (i)",
    (ETA, "sch18#empowering-prov", "375(3)", "(3)"): "true: s 375 has (1) and (2)",
    (ETA, "sch20#empowering-prov", "204(9)", "(9)"): "true: s 204 has (1) to (7)",
}


RAW = "true: the words read as this designation; the raw XML gives it this status"
# The corpus sample (--sample 8 --seed 20261215 over the corpus report),
# findings only: each absent row read against the target's raw outline and
# the words around the link; each other row's reading of the link words
# checked by hand, its status from the raw XML reader above.
CORPUS_HAND = {
    ("DLM372884", "body:7/4", "section 17T(4) and (5)", "(4)"): ("true: s 17T has (1) and (2); the amending Act "
                                                                "refers to it 'as so inserted' in 1996"),
    ("DLM1385746", "body:20/b", "regulation 10(3)", "(3)"): "true: reg 10 has (a) and (b) only",
    ("DLM142994", "body:47/1/a", "rule 137(2)", "(2)"): "true: r 137 has (a) to (l) only",
    ("LMS143382", "body:206", "section 189(8)(b)", "(8)(b)"): "true: s 189 has no (8) (an amending instruction)",
    ("DLM226229", "body:158/2/b", "48(1)(c)(i)", "(1)(c)(i)"): "true: s 48(1)(c) has no subparagraphs",
    ("LMS849085", "body:36/c", "section 217H(5)(b)", "(5)(b)"): "true: s 217H(5) is repealed and has no paragraphs",
    ("LMS114423", "body:5/1", "regulation 9(2)(a)", "(2)(a)"): ("true: reg 9(2) is revoked and has no paragraphs "
                                                                "(an amending instruction)"),
    ("DLM6516004", "body:220/5", "section 9(7)", "(7)"): "true: the target s 9 has (1) to (6) (an amending instruction)",
    ("DLM304211", "body:114/2/e", "section 11(2)(b)", "(2)(b)"): ("true: the href is this Act's s 11, whose (2) has "
                                                                  "no paragraphs; the words go on 'of that Act'"),
    ("DLM307518", "body:269/3", "section 77(6)", "(6)"): "true: s 77 has (1) to (3)",
    ("DLM5712731", "body:5/1", "regulation 4(2)(c), (3)(c), and (4)(b)", "(3)(c)"): ("true: reg 4(3) is revoked and "
                                                                                     "has no paragraphs"),
    ("DLM45426", "sch1AA:3/3/a", "section 4C(2)", "(2)"): "true: s 4C has (a) and (b) only",
    ("DLM7182700", "body:4/1", "regulation 6(1)", "(1)"): "true: reg 6 has (a) and (b) only",
    ("DLM2417500", "body:55/1/a", "section 20(2)", "(2)"): ("true: the href is Schedule 5 cl 20 of the Accident "
                                                            "Compensation Act 2001, one unlabelled subclause; the "
                                                            "words say 'section 20(2) of the principal Act'"),
    ("DLM347049", "body:56/1", "Section 329(b)", "(b)"): ("true: s 329 has (b) in (1) and (2), none at its first "
                                                          "level (an amending instruction)"),
    ("DLM99493", "sch1AA:6/2", "clauses 72(6) to (9)", "(6)"): ("true: cl 72 has (1) to (5); the words say 'as they "
                                                               "read immediately before' a commencement"),
    ("LMS382890", "body:40/2", "regulation 5AAC(1)(45) to (50)", "(1)(50)"): RAW,
    ("DLM6109801", "body:36/5", "section 63(k)", "(k)"): RAW,
    ("DLM6109801", "body:12", "section 13(b)", "(b)"): RAW,
    ("DLM144405", "sch4#empowering-prov", "7(d)", "(d)"): RAW,
    ("DLM1512300", "body:EZ 77/4", "section FA 2(5)", "(5)"): RAW,
    ("DLM3324002", "body:41/1", "Section EX 62(2)(a)", "(2)(a)"): RAW,
    ("DLM6391502", "body:151/2", "section EX 53(1) and (1B)", "(1B)"): RAW,
    ("DLM158583", "sch1AA:15/1", "section 233(4)", "(4)"): RAW,
    ("DLM170872", "body:242/5", "section 146(a)(iii)", "(a)(iii)"): RAW,
    ("DLM6712700", "sch1:40/1/a", "section 146(c)", "(c)"): RAW,
    ("DLM2136500", "body:254/5", "Section 336(5)", "(5)"): RAW,
    ("DLM5093228", "body:13", "regulation 59(b)", "(b)"): RAW,
    ("DLM2140700", "body:115/3/b", "section 153(b)", "(b)"): RAW,
    ("DLM7498715", "body#pursuant", "153(c) and (j)", "(c)"): RAW,
    ("DLM259350", "body:30/2/a", "regulation 3(a) to (e)", "(e)"): RAW,
    ("DLM6216900", "body:22/3", "clause 63(2)(f)", "(2)(f)"): RAW,
    ("DLM2938300", "body:99", "Regulation 19(1)(c)", "(1)(c)"): RAW,
    ("DLM6623700", "body:35", "section 156(2)(b)(ii)(A)", "(2)(b)(ii)(A)"): RAW,
    ("DLM2981000", "body:2/4/f", "96(6)", "(6)"): RAW,
    ("DLM307518", "body:191/8/b", "sections 127(3A)", "(3A)"): RAW,
    ("DLM4444202", "body:23/4", "Section 149(m)", "(m)"): RAW,
    ("DLM3179903", "sch6:20/1/b/ii", "section 215(b)", "(b)"): RAW,
    ("LMS991042", "body:59", "section 216B(7)", "(7)"): RAW,
    ("DLM345633", "body:169/1/a/vii", "section 170(2)", "(2)"): RAW,
    ("LMS342654", "body:25/7", "section 61(3)", "(3)"): RAW,
    ("DLM366813", "body:20A", "Section 20(c)", "(c)"): RAW,
    ("DLM5617003", "body:12", "section 187(a), (ca), (cb), and (cc)", "(cb)"): RAW,
    ("DLM7371502", "body:26", "section 36(b) and (e)", "(e)"): RAW,
    ("DLM5322300", "sch6:15/1/e", "section 58(1)(a)(ii)", "(1)(a)(ii)"): RAW,
    ("DLM75493", "sch1#empowering-prov", "rr 16(1)(a)(i), (3)", "(3)"): RAW,
}


def norm(text: str) -> str:
    return " ".join(INVISIBLE.sub("", text or "").split())


def bare(label: str) -> str:
    label = norm(label)
    return label[1:-1].strip() if label.startswith("(") and label.endswith(")") else label


def label_of(element) -> str:
    label = element.find("label")
    return bare("".join(label.itertext())) if label is not None else ""


def outline(element, path=(), out=None) -> dict:
    """Label path -> deletion-status ('' when none), below a provision."""

    out = {} if out is None else out
    for child in element:
        if child.tag == "prov":
            continue
        if child.tag in SUBDIVISION_TAGS and label_of(child):
            here = path + (label_of(child),)
            out.setdefault(here, child.get("deletion-status") or "")
            outline(child, here, out)
        else:
            outline(child, path, out)
    return out


def parse_designation(text: str) -> tuple[str, ...]:
    return tuple(re.findall(r"\(([^()]+)\)", text))


def designation(path: tuple[str, ...]) -> str:
    return "".join(f"({label})" for label in path)


def group_of(kind: str, row: dict) -> str:
    return f"{kind}: {row['scope']}: {row['outcome']}" + (
        f", {row['subdivision_status']}" if row.get("subdivision_status") else "")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("xml_dir", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--sample", type=int)
    parser.add_argument("--seed", type=int, default=20261215)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    rows = [("finding", row) for row in report["subdivision_refs"]]
    rows += [("reading", row) for row in report["subdivision_readings"]]
    if args.sample:
        groups: dict[str, list] = {}
        for item in rows:
            groups.setdefault(group_of(*item), []).append(item)
        rng = random.Random(args.seed)
        rows = [item for name in sorted(groups)
                for item in rng.sample(groups[name], min(args.sample, len(groups[name])))]
    wanted = {row["instrument_id"] for _, row in rows} | {row.get("holder") for _, row in rows}
    files = {}
    for path in sorted(args.xml_dir.rglob("*.xml")):
        with path.open("rb") as handle:
            head = handle.read(4000).decode("utf-8", "replace")
        match = re.search(r"<(?!\?|!)[a-z][\w.-]*\b[^>]*?\bid=\"([^\"]+)\"", head)
        if match and match.group(1) in wanted:
            files.setdefault(match.group(1), path)
    roots: dict[str, tuple] = {}

    def root_of(ident: str):
        if ident not in roots:
            if len(roots) > 6:
                roots.pop(next(iter(roots)))
            root = ET.fromstring(files[ident].read_bytes())
            roots[ident] = (root, {child: parent for parent in root.iter() for child in parent})
        return roots[ident]

    rows.sort(key=lambda item: (item[1].get("holder") or item[1]["instrument_id"], item[1]["instrument_id"]))
    out = []
    for kind, row in rows:
        target = row["target_id"]
        holder = row.get("holder") or row["instrument_id"]
        element = None
        if holder in files:
            element = next((el for el in root_of(holder)[0].iter("prov") if el.get("id") == target), None)
        shape = outline(element) if element is not None else {}
        path = parse_designation(row["designation"])
        if row["outcome"] == "under (N)":
            path = (row["under"],) + path
        elif row["outcome"] == "implicit (1)":
            path = path[1:]
        status = shape.get(path)
        raw = "absent" if status is None else DELETION_STATUS.get(status, status)
        expected = "absent" if row["outcome"] == "absent" else row["subdivision_status"]
        # The words around the link, from the text block that holds it.
        before = after = ""
        root, parents = root_of(row["instrument_id"])
        text = norm(row["text"])
        for link in root.iter():
            if link.tag in LINKS and link.get("href") == target and norm("".join(link.itertext())) == text:
                block = link
                while block in parents and block.tag not in BLOCKS:
                    block = parents[block]
                words = norm("".join(block.itertext()))
                at = words.find(text)
                if at >= 0:
                    before = words[max(0, at - 100): at].strip()
                    after = words[at + len(text): at + len(text) + 60].strip()
                break
        key = (row["instrument_id"], row["site"], text, row["designation"])
        shown = " ".join(designation(path) + (f"[{state}]" if state else "") for path, state in shape.items())
        out.append({"list": kind, "instrument_id": row["instrument_id"], "title": row["instrument_title"],
                    "site": row["site"], "scope": row["scope"], "target_id": target, "holder": holder,
                    "target_label": label_of(element) if element is not None else None,
                    "target_outline": shown[:700], "text": text, "designation": row["designation"],
                    "outcome": row["outcome"], "under": row.get("under"), "status": row.get("subdivision_status"),
                    "raw_xml": raw, "raw_agrees": raw == expected, "words_before_link": before,
                    "words_after_link": after, "hand_checked": HAND.get(key) or CORPUS_HAND.get(key)})
    hand = [row for row in out if row["hand_checked"]]
    by_outcome: dict[str, dict[str, int]] = {}
    for row in out:
        key = f"{row['list']}: {row['outcome']}" + (f", {row['status']}" if row["status"] else "")
        entry = by_outcome.setdefault(key, {"rows": 0, "raw_agrees": 0, "hand_checked": 0, "hand_true": 0})
        entry["rows"] += 1
        entry["raw_agrees"] += row["raw_agrees"]
        entry["hand_checked"] += bool(row["hand_checked"])
        entry["hand_true"] += bool(row["hand_checked"]) and row["hand_checked"].startswith("true")
    sample = f" --sample {args.sample} --seed {args.seed}" if args.sample else ""
    payload = {
        "notice": "Structural checks of published text, not legal advice. Not an official version.",
        "command": f"python3 docs/review/subdiv_handcheck.py XML_DIR REPORT_JSON OUT_JSON{sample}",
        "rows": len(out),
        "raw_xml_agrees": sum(row["raw_agrees"] for row in out),
        "hand_checked_rows": len(hand),
        "hand_checked_true": sum(1 for row in hand if row["hand_checked"].startswith("true")),
        "by_list_and_outcome": dict(sorted(by_outcome.items())),
        "rows_detail": out,
    }
    # A recorded verdict whose row is not in this run (a typo in a key shows here).
    expected_keys = set(CORPUS_HAND if args.sample else HAND)
    payload["hand_keys_unmatched"] = sorted(" | ".join(key) for key in expected_keys - {
        (row["instrument_id"], row["site"], row["text"], row["designation"]) for row in out})
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in payload.items() if key != "rows_detail"}, ensure_ascii=False,
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
