"""Te reo parity: compare the labels of a Māori run with its English run.

The pairs are Astra's (tools/verify/parallels.py at 8600dd4): which nodes form
the Māori run and which the English run, named by anchor (an element's id, or
``tag#n`` for the n-th element in document order). docs/review/tereo_runs.py
records them in ``results/corpus/tereo-runs.json``. Nothing here decides
where a language run starts.

For each run this module lists every element with a non-empty ``label`` child,
in document order: its depth (labelled ancestors inside the run), tag, label
text (NFC, spaces collapsed), whether it is shown as written
(``denominator="no"``; otherwise the stylesheet decorates it) and the number
compared. The number is the label less a container word ("Te Wāhanga 1" and
"Part 1" are both "1"); a language label ("Whakaritenga ki te reo Māori",
"Provisions in English") is one shared number; and a subsection or paragraph
label written with its brackets ("(b)", ``denominator="no"``) is the bare
label the stylesheet brackets ("b"). Nothing else is normalized: "(b)" not
shown as written is not "b". Labels inside a definition (``def-para``) are
kept per definition, and definitions are compared in any order, because
each language lists its definitions in its own alphabetical order.
Editorial matter (notes, history, contents, footnotes, editorial notes) is
skipped.

``labels_match`` is the Python twin of ``labelsMatch`` in NzLaw/TeReo.lean.
Each pair whose labels match gets a Lean theorem the kernel checks. Labels
are compared, never text: the Māori and English texts may differ in meaning.
Structural checks only, never legal advice.
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from xml.etree import ElementTree as ET

from nzlaw import DISCLAIMER
from nzlaw.generate import OPTIONS, chunks, lean_string, module_name

SKIP = frozenset({"notes", "history", "history-note", "contents", "footnote", "editorial-note"})
CONTAINER_WORDS = ("Te Wāhanga ", "Wāhanga ", "Te Āpitihanga ", "Āpitihanga ", "Part ", "Schedule ")
LANGUAGE_LABELS = ("Whakaritenga ki te reo Māori", "Provisions in English")
LANGUAGE_NUMBER = "(language)"
BRACKETED = ("subprov", "label-para")
CHUNK = 250
# The rules a number can come from (Label.sound), for the per-pair counts.
CONTAINER, LANGUAGE, BRACKETS = "container word", "language label", "brackets written"

MATCH = "labels match"
REORDERED = "labels match; definitions in another order"
NO_LABELS = "no labels on either side"
DIFFER = "labels differ"


def plain(element) -> str:
    return unicodedata.normalize("NFC", " ".join("".join(element.itertext()).split()))


def number_rule(raw: str, tag: str = "", written: bool = False) -> tuple[str, str | None]:
    """The number compared for a label, and the rule of ``Label.sound`` that gives it (None: the label)."""

    if raw in LANGUAGE_LABELS:
        return LANGUAGE_NUMBER, LANGUAGE
    for word in CONTAINER_WORDS:
        if raw.startswith(word) and len(raw) > len(word):
            return raw[len(word):], CONTAINER
    if written and tag in BRACKETED and len(raw) > 2 and raw[0] == "(" and raw[-1] == ")":
        return raw[1:-1], BRACKETS
    return raw, None


def number_of(raw: str, tag: str = "", written: bool = False) -> str:
    return number_rule(raw, tag, written)[0]


def anchors(root) -> dict:
    """Astra's anchor for every element: its id, else ``tag#n`` (1-based, document order)."""

    found = {}
    for serial, element in enumerate(root.iter(), 1):
        found.setdefault(element.get("id") or f"{element.tag}#{serial}", element)
    return found


def run_labels(nodes) -> dict:
    """``main``: [depth, tag, raw, written, number] outside definitions; ``defs``: [after, labels] per
    definition."""

    main, defs = [], []

    def walk(element, depth, block):
        if element.tag in SKIP:
            return
        if element.tag == "def-para" and block is None:
            block = [len(main), []]
            defs.append(block)
        label = element.find("label")
        raw = plain(label) if label is not None else ""
        if raw:
            written = label.get("denominator") == "no"
            row = [depth, element.tag, raw, written, number_of(raw, element.tag, written)]
            (block[1] if block is not None else main).append(row)
            depth += 1
        for child in element:
            walk(child, depth, block)

    for node in nodes:
        walk(node, 0, None)
    return {"main": main, "defs": defs}


def _key(row) -> tuple:
    return (row[0], row[1], row[4])


def rules_used(run: dict) -> Counter:
    """How many labels of a run take their number from each rule other than the label itself."""

    rows = run["main"] + [row for block in run["defs"] for row in block[1]]
    return Counter(rule for row in rows if (rule := number_rule(row[2], row[1], row[3])[1]))


def _definition_key(block) -> tuple:
    return (block[0], tuple(_key(row) for row in block[1]))


def labels_match(mi: dict, en: dict) -> bool:
    """The Python twin of ``labelsMatch`` (NzLaw/TeReo.lean)."""

    return ([_key(r) for r in mi["main"]] == [_key(r) for r in en["main"]]
            and Counter(map(_definition_key, mi["defs"])) == Counter(map(_definition_key, en["defs"])))


def label_count(run: dict) -> int:
    return len(run["main"]) + sum(len(block[1]) for block in run["defs"])


def compare(mi: dict, en: dict) -> dict:
    """Status of one pair, with the first difference when the labels differ."""

    if not label_count(mi) and not label_count(en):
        return {"status": NO_LABELS}
    if labels_match(mi, en):
        same_order = [_definition_key(b) for b in mi["defs"]] == [_definition_key(b) for b in en["defs"]]
        return {"status": MATCH if same_order else REORDERED}
    left, right = [_key(r) for r in mi["main"]], [_key(r) for r in en["main"]]
    at = next((i for i, (a, b) in enumerate(zip(left, right)) if a != b), min(len(left), len(right)))
    first = {"where": "outside definitions", "position": at,
             "mi": mi["main"][at] if at < len(left) else None, "en": en["main"][at] if at < len(right) else None}
    if left == right:
        first = {"where": "definitions", "mi_definitions": len(mi["defs"]), "en_definitions": len(en["defs"])}
    return {"status": DIFFER, "first_difference": first}


def pair_labels(root, pair: dict) -> tuple[dict, dict]:
    found = anchors(root)
    return (run_labels([found[a] for a in pair["mi"]]), run_labels([found[a] for a in pair["en"]]))


def check_instrument(root, instrument: dict) -> list[dict]:
    """Every pair of one instrument (an entry of tereo-runs.json), with its labels."""

    rows = []
    for pair in instrument["pairs"]:
        mi, en = pair_labels(root, pair)
        rows.append({**{k: v for k, v in pair.items() if k not in ("mi", "en")},
                     "mi_nodes": len(pair["mi"]), "en_nodes": len(pair["en"]),
                     "mi_labels": label_count(mi), "en_labels": label_count(en),
                     "mi_definitions": len(mi["defs"]), "en_definitions": len(en["defs"]),
                     "mi_rules": dict(sorted(rules_used(mi).items())), "en_rules": dict(sorted(rules_used(en).items())),
                     **compare(mi, en), "labels": {"mi": mi, "en": en}})
    return rows


def theorem_name(pair: dict) -> str:
    return f"pair{pair['number']}_labels_match"


def _label(row) -> str:
    written = "true" if row[3] else "false"
    return f"⟨{row[0]}, {lean_string(row[1])}, {lean_string(row[2])}, {written}, {lean_string(row[4])}⟩"


def _run_lines(name: str, run: dict) -> list[str]:
    lines, parts = [], []
    for index, chunk in enumerate(chunks(run["main"], CHUNK)):
        part = f"{name}_main{index}"
        parts.append(part)
        lines += [f"def {part} : List Label :=", "  [" + ",\n   ".join(_label(r) for r in chunk) + "]"]
    defs = ",\n   ".join(f"⟨{b[0]}, [" + ", ".join(_label(r) for r in b[1]) + "]⟩" for b in run["defs"])
    lines += [f"def {name} : Run :=",
              f"  {{ main := {' ++ '.join(parts) if parts else '[]'},",
              f"    defs := [{defs}] }}", ""]
    return lines


def lean_module(instrument: dict, rows: list[dict]) -> tuple[str, str, list[str]]:
    """(module name, Lean text, theorem names) for the matching pairs of one instrument."""

    module = module_name(instrument["work_id"])
    claimed = [row for row in rows if row["status"] in (MATCH, REORDERED)]
    lines = [
        "-- Generated by tools/tereo_parity.py. Do not edit.",
        f"-- {DISCLAIMER}",
        f"-- Labels of the Māori and English runs of {instrument['title']} ({instrument['work_id']}),",
        "-- paired by Astra's tools/verify/parallels.py at 8600dd4. Labels only, never text.",
        "",
        "import NzLaw.TeReo",
        "",
        *OPTIONS,
        "",
        f"namespace Gen.TeReo.{module}",
        "open NzLaw.TeReo",
        "",
    ]
    names = []
    for row in claimed:
        stem = f"pair{row['number']}"
        astra = "same structure" if row["astra_same_structure"] else "differences in " + ", ".join(row["astra_classes"])
        lines.append(f"-- Pair {row['number']} ({row['basis']}; Astra: {astra}), runs from "
                     f"{row['starts'][0]} and {row['starts'][1]}: {row['status']}.")
        lines += _run_lines(f"{stem}_mi", row["labels"]["mi"])
        lines += _run_lines(f"{stem}_en", row["labels"]["en"])
        names.append(theorem_name(row))
        lines += [f"theorem {names[-1]} : labelsMatch {stem}_mi {stem}_en = true := by", "  decide +kernel", ""]
    lines += [f"end Gen.TeReo.{module}", ""]
    return module, "\n".join(lines), names


def parse(path) -> ET.Element:
    return ET.parse(path).getroot()
