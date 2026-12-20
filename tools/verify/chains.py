"""Manifest status and history-note evidence. Structural checks only, never legal advice."""
import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nzlaw.amend import clean, folded, text
from verify.corpus import NOTICE, dump, pages
from verify.links import Index, enclosing, source_scope, walk

DLM = "{http://www.arbortext.com/namespace/atidlm}"
PAIR = DLM + "resourcepair"
REFS = {"extref", "leg-title", PAIR, "amending-leg", "history-note", "amending-provision"}
INACTIVE = {"repealed", "revoked", "expired"}
TRANSITION = re.compile(r"^(?:transitional\b|savings? (?:and |or )?transitional\b|"
                        r"savings? provisions?\b|savings?$|savings? and consequential\b)", re.I)
HEADS = {"schedule", "part", "subpart", "head1", "head2", "head3", "head4", "head5",
         "head6", "prov", "crosshead", "subprov.crosshead", "label-para.crosshead"}


def context(stack, scope):
    if scope == "host":
        for n in reversed(stack):
            if n.tag in HEADS:
                heading = text(n) if n.tag.endswith("crosshead") else text(n.find("heading"))
                if TRANSITION.search(heading):
                    return "transitional/savings", [n.get("id"), heading[:120]]
    return "undetermined", None


def series_keys(index):
    keys = defaultdict(set)
    for work in index.metadata:
        matched = re.fullmatch(r"(act_public|secondary-legislation_pco-drafted)_(\d{4})_(\d+)", work)
        if matched:
            kind = "act" if matched[1] == "act_public" else "secondary"
            keys[kind, matched[2], int(matched[3])].add(work)
    return keys


def number(name):
    """Only a complete annual reference adjacent to this title, including series qualifiers."""
    pattern = r"\((?:(\d{4}) No (\d+)(?:\s*\(([LP])\))?|(?:SR|SL) (\d{4})/(\d+))\)"
    match = re.match(pattern, clean(name.tail)) or re.search(pattern + "$", text(name))
    if not match:
        return None
    if match[4]:
        return "secondary", match[4], int(match[5])
    return match[3] or "act", match[1], int(match[2])


def identify(index, keys, name, note):
    title = text(name)
    candidate = number(name)
    numbered = keys.get(candidate, set())
    titled = index.titles.get(folded(title), set()) if title else set()
    links = list(note.iter("amending-provision"))
    owners = set()
    if len(list(note.iter("amending-leg"))) == 1:
        for ref in links:
            owners.update(t.work for t in index.ids.get(ref.get("href"), ()))
    if not title:
        return None, "undetermined_empty", candidate
    if candidate and candidate[0] in ("P", "L"):
        reason = "outside_series" if not titled and not owners else "undetermined_conflict"
        return None, reason, candidate
    if candidate and not numbered:
        reason = "absent_title_and_number" if not titled and not owners else "undetermined_conflict"
        return None, reason, candidate
    signals = [v for v in (titled, numbered, owners) if v]
    if not signals:
        return None, "undetermined_title_only", candidate
    common = set.intersection(*signals)
    if not common:
        return None, "undetermined_conflict", candidate
    if len(common) != 1:
        return None, "undetermined_ambiguous", candidate
    evidence = "number" if numbered else "title" if titled else "loaded_href"
    return next(iter(common)), evidence, candidate


def legacy(index, node, stack):
    """Read only legacy metadata fields. Never dereference file locators."""
    kind = node.get(DLM + "markupType")
    target = node.get(DLM + "targetXmlId")
    if target in index.ids:
        matches = index.ids[target]
        if len(matches) == 1:
            return matches[0].work, "id"
        return None, "multiple_targets"
    if kind == "leg-title":
        return index.by_title(node.get(DLM + "targetName", ""), target)
    if kind == "extref":
        citation = enclosing(stack, "citation")
        if citation is not None and citation.get("jurisdiction", "nz") == "nz":
            labels = {(x.get(DLM + "targetName", ""), x.get(DLM + "targetXmlId"))
                      for x in citation.iter(PAIR) if x.get(DLM + "markupType") == "leg-title"}
            if len(labels) == 1 and citation.find(".//leg-title") is None:
                return index.by_title(*next(iter(labels)))
    return None, "undetermined"


def build(corpus, out):
    index = Index(corpus)
    keys = series_keys(index)
    totals, history, missing, missing_titles = Counter(), Counter(), Counter(), set()
    decisions, contexts = defaultdict(Counter), defaultdict(Counter)
    edges, examples = Counter(), {}
    unmatched = defaultdict(list)
    unmatched_notes = set()
    missing_notes = set()
    for source, path in index.files.items():
        if index.metadata[source][0] != "in_force":
            raise ValueError("unexpected source status " + source)
        root = ET.parse(path).getroot()
        ordinal = Counter()
        for n, stack, _, _, deleted, block in walk(root, REFS):
            kind = n.tag
            if kind == "history-note":
                history["notes"] += 1
                if n.find(".//amending-leg") is None:
                    history["without_amending_leg"] += 1
                continue
            scope = source_scope(block, deleted)
            if kind == PAIR:
                kind = "legacy." + n.get(DLM + "markupType", "undetermined")
            ordinal[kind] += 1
            position = ordinal[kind]
            owner = None
            if kind == "amending-leg":
                note = enclosing(stack, "history-note")
                if note is None:
                    history["outside_history"] += 1
                    continue
                history["names"] += 1
                owner, why, annual = identify(index, keys, n, note)
                history[why] += 1
                name = text(n)
                if name and folded(name) not in index.titles:
                    missing[why] += 1
                    missing_titles.add(folded(name))
                    unmatched_notes.add((source, note))
                    if why in ("absent_title_and_number", "outside_series"):
                        missing_notes.add((source, note))
                    unmatched[name, annual, owner, why].append([source, note.get("id"), position])
                scope = "history"
            elif kind == "extref":
                _, owner, why = index.resolve(source, n, stack)
            elif kind == "leg-title":
                owner, why = index.by_title(text(n), n.get("href"))
            elif kind == "amending-provision":
                matches = index.ids.get(n.get("href"), ())
                if len(matches) == 1:
                    owner, why = matches[0].work, "id"
                else:
                    why = "undetermined"
            else:
                owner, why = legacy(index, n, stack)
            tag = scope + "." + kind
            totals[tag] += 1
            status = index.metadata[owner][0] if owner else None
            decisions[tag][status or "undetermined"] += 1
            if status not in INACTIVE:
                continue
            category, heading = context(stack, scope)
            contexts[status + "." + tag][category] += 1
            edge = (source, owner, status, tag, why, category)
            edges[edge] += 1
            if edge not in examples:
                examples[edge] = [position, n.get("id") or n.get(DLM + "sourceXmlId"),
                                  n.get("href") or n.get(DLM + "targetXmlId"), heading]
    for status in sorted(INACTIVE):
        for kind in ("extref", "leg-title"):
            counts = contexts[status + ".host." + kind]
            for category in ("stale", "transitional/savings", "undetermined"):
                counts[category] += 0
    missing_summary = dict(occurrences=sum(missing.values()), distinct_normalized=len(missing_titles),
                           notes=len(unmatched_notes), by_evidence=missing,
                           notes_with_absent_number_or_outside_series=len(missing_notes))
    data = dict(files=len(index.files), totals=totals, status=decisions, inactive_context=contexts,
                history=history, unmatched_title=missing_summary,
                inactive_pages=pages(out, "inactive", (
                    [*edge, count, examples[edge]] for edge, count in sorted(edges.items()))),
                history_pages=pages(out, "unmatched", (
                    [*key, occurrences] for key, occurrences in unmatched.items())))
    dump(out / "chains.json", data)
    print(NOTICE, missing_summary)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--out", type=Path, default=Path("results/astra"))
    args = ap.parse_args()
    build(args.corpus, args.out)
