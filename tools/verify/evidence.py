"""Render absence and bilingual evidence. Structural checks only, never legal advice."""
import argparse
import json
import sys
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.amend import text
from verify.corpus import NOTICE
from verify.parallels import analyse
from verify.review_tables import table


def defect(row):
    hint = row.get("label_hint", row.get("renumbering_hint"))
    ids, flags = [], []
    for match in hint["matches"]:
        ids.append(match["id"] or "no ID")
        flags.append(match["deletion_status"] or "none")
    for container in hint.get("label_reuse", []):
        ids.append("**Label-reuse match** · ambiguous " + container["unit"] + " " + container["label"])
        flags.append(" / ".join((c["id"] or "no ID") + " " + (c["deletion_status"] or "live")
                                for c in container["candidates"]))
    return [f'`{Path(row["file"]).name}`', row["ordinal"], row["href"],
            escape(hint["text"]) or "empty", "<br>".join(ids) or "—", "<br>".join(flags) or "—"]


def defects(corpus, results):
    meta = json.loads((results / "dangling-baseline.json").read_bytes())
    rows = [row for page in meta["absent_pages"] for row in json.loads((results / page).read_bytes())["rows"]
            if row["scope"] == "host"]
    for kind in ("intref", "extref"):
        selected = [r for r in rows if r["kind"] == kind]
        assert len(selected) == sum(n for k, n in meta["results"]["host." + kind].items()
                                    if k.startswith("truly_absent"))
        yield f"### {len(selected)} host {kind} occurrences"
        yield ""
        previous = None
        for row in selected:
            if previous != row["file"]:
                previous = row["file"]
                refs = list(ET.parse(corpus / previous).iter(kind))
            ref = refs[row["ordinal"] - 1]
            assert (ref.get("href"), ref.get("id")) == (row["href"], row["id"])
            assert row.get("label_hint", row.get("renumbering_hint"))["text"] == text(ref)
        yield from table(["File", "Ordinal", "Href", "Cited label", "Label-matched ID", "Deletion"],
                         map(defect, selected))


def line(node, serial):
    """Quote the opening words of one item without merging nested labels into prose."""
    number = text(node.find("label"))
    body = node.find(".//text")
    words = text(body) if body is not None else text(node)
    if len(words) > 124:
        words = words[:124].rsplit(" ", 1)[0] + "…"
    mark = f"({number})" if number else "[unlabelled]"
    return f"#{serial[node]} {mark} {escape(words)}"


def excerpts(root, pair):
    """Use each recorded pair boundary. Select three source lines per side and location."""
    serial = {n: i for i, n in enumerate(root.iter(), 1)}
    by_anchor = {n.get("id") or f"{n.tag}#{i}": n for n, i in serial.items()}
    site = by_anchor[pair["site"]]
    starts = [by_anchor[k] for k in pair["starts"]]
    if site.tag == "para":
        items = site.findall("label-para")
        assert items[:2] == starts and len(items) == 6
        yield "Alternating list entries", [[line(n, serial) for n in items[i::2]] for i in (0, 1)]
        return
    body = list(site.find("prov.body"))
    left, right = [body.index(n) for n in starts]
    runs = [[n for n in nodes if n.tag == "subprov" and text(n.find("label"))]
            for nodes in (body[left:right], body[right:])]
    if pair["basis"] == "language runs":
        labels = [[text(n.find("label")) for n in side] for side in runs]
        assert [len(side) for side in runs] == [len(pair["differences"][0][k]) for k in ("mi", "en")]
        desc = " and ".join(f"{side[0]}–{side[-1]}" for side in labels)
        yield "Numbering " + desc, [[line(n, serial) for n in side[:3]] for side in runs]
        return
    for number in ("7", "11"):
        sub = [next(n for n in side if text(n.find("label")) == number) for side in runs]
        items = [list(n.iter("label-para")) for n in sub]
        if number == "7":
            mi, en = items
            assert [text(n.find("label")) for n in en] == ["a", "i", "ii", "iii", "b"]
            selected = [mi[:3], en[1:4]]
            desc = "(7) has (a)–(d) in Māori and (a)(i)–(iii), (b) in English"
        else:
            selected = [items[0], [sub[1], *items[1]]]
            desc = "(11) has (a)–(c) in Māori and a lead-in plus (a)–(b) in English"
        yield desc, [[line(n, serial) for n in side] for side in selected]


def bilingual(corpus, results):
    parity = json.loads((results / "parity.json").read_bytes())
    for doc in parity["per_instrument"].values():
        if "numbered_structure" not in doc["classes"]:
            continue
        root = ET.parse(corpus / doc["file"]).getroot()
        assert analyse(root)["pairs"] == doc["pairs"]
        yield "### " + doc["title"]
        yield ""
        yield f'`{doc["file"]}`'
        yield ""
        for pair in doc["pairs"]:
            if any(d["category"] == "numbered_structure" for d in pair["differences"]):
                for description, sides in excerpts(root, pair):
                    assert list(map(len, sides)) == [3, 3]
                    yield f'`{pair["site"]}` · {description}'
                    yield ""
                    yield from table(["Te reo Māori", "English"], zip(*sides))


def render(corpus, results):
    return "\n".join([
        "# Missing IDs and numbered parallel passages", "", NOTICE, "",
        "## Absent IDs in identifiable loaded works", "",
        "Each ordinal counts all elements of that kind in document order, starting at one. "
        "Act filenames are under `xml/act-public`, instruments under `xml/secondary-legislation-pco-drafted`. "
        "Cited labels are the visible reference text with whitespace normalized. "
        "Deletion describes the label match, including inherited status. Multiple results line up in order. "
        "A dash means no match. A label can lack an ID. "
        "Matching a number cannot establish identity. No replacement is proposed.", "",
        "[Complete matches, owner evidence and numbering scopes](../../results/astra/absent-001.json)", "",
        *defects(corpus, results),
        "## Numbered parallel passages", "",
        "Three opening fragments per language and location. # counts XML elements from one in document order. "
        "Parentheses show the direct label. Whitespace is normalized and an ellipsis marks truncation. "
        "Rows show structure only. Their alignment makes no claim about translation or legal effect.", "",
        *bilingual(corpus, results)])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Use ordinary Python for verification")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    doc = ROOT / "docs/astra/EVIDENCE.md"
    payload = render(args.corpus, ROOT / "results/astra").encode()
    if args.check:
        if doc.read_bytes() != payload:
            raise SystemExit("Evidence changed")
    else:
        doc.write_bytes(payload)
    print(NOTICE, doc.name)
