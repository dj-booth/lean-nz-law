"""Duplicate XML IDs and provision numbers. Structural checks only, never legal advice."""
import argparse
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nzlaw.amend import text
from nzlaw.parity import LANG, MI, prose_mi
from verify.corpus import NOTICE, dump, inputs, records
from verify.links import source_scope, walk


def number(node):
    raw = unicodedata.normalize("NFC", text(node.find("label")))
    if node.tag in ("part", "schedule", "subpart"):
        raw = re.sub(r"^(?:(?:te )?(?:āpitihanga|wāhanga)|schedule|part|subpart)\s+", "", raw, flags=re.I)
    return raw


def location(stack, serial):
    schedule = next((i for i, n in enumerate(stack) if n.tag == "schedule"), None)
    if schedule is None:
        return "body" if any(n.tag == "body" for n in stack) else "other"
    steps = []
    for n in stack[schedule:]:
        if n.tag in ("schedule", "part", "subpart", "head1", "head2", "head3", "head4", "head5",
                     "head6", "form", "entry", "conv"):
            unit = number(n) or "#" + str(serial[n])
            steps.append(n.tag + " " + unit)
    return "/".join(steps)


def groups(index):
    for (area, key), entries in index.items():
        if len(entries) < 2:
            continue
        by_language = defaultdict(list)
        for language, value in entries:
            by_language[language].append(value)
        if set(by_language) == {"en", "mi-NZ"} and len(entries) == 2:
            yield "parallel_only", area, key, dict(by_language)
        else:
            for lang, values in sorted(by_language.items()):
                if len(values) > 1:
                    yield "within_language", area, key, {lang: values}


def inspect(root):
    ids, labels = defaultdict(list), defaultdict(list)
    serial = {n: i for i, n in enumerate(root.iter(), 1)}
    counts = Counter()
    for n, stack, lang, _, deletion, block in walk(root, {"prov"}, ids=True):
        lang = "en" if lang in ("en", "en-NZ") else lang
        if n.get("id"):
            ids["document", n.get("id")].append((lang, [n.tag, serial[n]]))
            counts["ids"] += 1
        if n.tag != "prov":
            continue
        site = source_scope(block, deletion)
        label = number(n)
        counts[site + (".labelled" if label else ".unlabelled")] += 1
        if not label:
            continue
        location_key = location(stack, serial)
        labels[location_key, label].append((lang, [n.get("id"), serial[n], site]))
    rows = []
    for kind, records_ in (("id", ids), ("prov", labels)):
        for result, scope, key, values in groups(records_):
            if kind == "prov":
                # Live host groups are recomputed below so a third, quoted copy
                # cannot hide a pair or turn a cross-language pair into a collision.
                if all(v[2] == "host" for vs in values.values() for v in vs):
                    continue
                result = "includes_excluded." + result
            rows.append([kind, result, scope, key, values])
            counts[kind + "." + result] += 1
    live = {k: [(lang, v) for lang, v in values if v[2] == "host"]
            for k, values in labels.items() if len(values) > 1}
    for result, scope, key, values in groups(live):
        counts["prov." + result] += 1
        counts["prov." + result + (".body" if scope == "body" else ".other")] += 1
        rows.append(["prov", result, scope, key, values])
    return counts, rows


def unmarked(root, rows):
    """Independent evidence on same-key pairs. Do not overwrite inherited language."""
    nodes = list(root.iter())
    parent = {child: n for n in nodes for child in n}
    for _, result, scope, key, values in rows:
        if result != "within_language" or scope != "body" or len(values.get("en", [])) != 2:
            continue
        signals = {}
        for ident, pos, _ in values["en"]:
            prov = nodes[pos - 1]
            heading = text(prov.find("heading"))
            part = parent[prov]
            if any(n.get(LANG) == MI for n in prov.iter()):
                basis = "mi-NZ descendant"
            elif any(prose_mi(" ".join(n.itertext())) for n in prov.iter("text")):
                basis = "prose screen"
            elif part.tag == "part" and text(part.find("label")).startswith("Wāhi "):
                basis = "Wāhi label"
            else:
                continue
            signals[ident or str(pos)] = [heading, basis]
        if len(signals) == 1:
            yield [key, signals]


def build(corpus, out):
    names = {r["version_id"]: r["work_id"] for r in records(corpus) if r["xml_path"]}
    totals, affected, evidence = Counter(), Counter(), {}
    candidates = {}
    files = inputs(corpus)
    for path in files:
        root = ET.parse(path).getroot()
        counts, rows = inspect(root)
        totals.update(counts)
        if counts["prov.within_language.body"]:
            signals = list(unmarked(root, rows))
            if signals:
                candidates[names[path.stem]] = signals
        if rows:
            evidence[names[path.stem]] = rows
            affected.update({k: 1 for k in counts if k.startswith(("id.", "prov."))})
    for kind in ("id", "prov"):
        for result in ("parallel_only", "within_language"):
            totals[kind + "." + result] += 0
    dump(out / "duplicates.json", dict(files=len(files), totals=totals, affected=affected,
         possible_untagged_parallel=candidates,
         omitted="All other scanned works have zero groups.", per_instrument=evidence), compact=True)
    print(NOTICE, totals)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--out", type=Path, default=Path("results/astra"))
    args = ap.parse_args()
    build(args.corpus, args.out)
