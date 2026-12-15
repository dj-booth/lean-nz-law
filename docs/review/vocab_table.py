"""Write the vocabulary decision tables of docs/DESIGN.md.

usage: vocab_table.py SURVEY_AUDIT4_JSON [DESIGN_MD]

SURVEY_AUDIT4_JSON is the output of ``vocab_survey.py CORPUS OUT
--vocabulary audit4`` (the names as they were before AUDIT-5 item 2, with
their files and the references under them). The decisions come from
``parse_xml.DECIDED_ELEMENTS`` and ``DECIDED_ATTRIBUTES``; host or not,
target or not, and whether text is read follow from each rule. Prints the
two markdown tables. With DESIGN_MD, checks that the file holds them
verbatim and exits 1 if not.

Names and counts only. Structural checks only, not legal advice.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw import parse_xml as P  # noqa: E402

CITATIONS = ("intref", "extref", "leg-title")


def host_column(name: str, rule: str) -> str:
    if rule in {"root", "host"}:
        return "host"
    if rule == "non-host":
        return f"non-host (`{P.NON_HOST_TAGS[name]}`)"
    if rule == "metadata":
        return "no text"
    return "as enclosing element"


def text_column(name: str, rule: str) -> str:
    if rule == "metadata":
        return "no"
    if rule == "link":
        return {P.LINK_TAG: "kind and target from its pair", P.LINK_CONTENT_TAG: "yes (the link's text)"}.get(
            name, "no (link data)")
    return "yes"


def target_column(name: str, rule: str) -> str:
    if rule == "root":
        return "yes (root id)"
    return "yes" if name in P.STRUCTURAL_TARGETS else "no"


def number(value: int) -> str:
    return f"{value:,}"


def tables(survey: dict) -> str:
    lines = [
        "| Element | Rule | Host | Target | Text read | Files | Citation refs under | Links under | Note |",
        "|---|---|---|---|---|---:|---:|---:|---|",
    ]
    for name, (rule, note) in P.DECIDED_ELEMENTS.items():
        readable = P.readable_name(name)
        entry = survey["elements"].get(readable, {"files": 0, "refs": {}})
        refs = entry.get("refs", {})
        cites = sum(refs.get(kind, 0) for kind in CITATIONS)
        lines.append(f"| `{readable}` | {rule} | {host_column(name, rule)} | {target_column(name, rule)} | "
                     f"{text_column(name, rule)} | {number(entry['files'])} | {number(cites)} | "
                     f"{number(refs.get('atidlm:link', 0))} | {note} |")
    lines += [
        "",
        "| Attribute | Rule | On | Files | Citation refs under | Note |",
        "|---|---|---|---:|---:|---|",
    ]
    for name, (rule, note) in P.DECIDED_ATTRIBUTES.items():
        readable = P.readable_name(name)
        entry = survey["attributes"].get(readable, {"files": 0, "refs": {}, "on": {}})
        cites = sum(entry.get("refs", {}).get(kind, 0) for kind in CITATIONS)
        on = ", ".join(f"`{element}`" for element in list(entry.get("on", {}))[:4])
        lines.append(f"| `{readable}` | {rule} | {on} | {number(entry['files'])} | {number(cites)} | {note} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    survey = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if survey.get("vocabulary") != "audit4":
        print("expected a survey made with --vocabulary audit4", file=sys.stderr)
        return 2
    text = tables(survey)
    if len(sys.argv) > 2:
        design = Path(sys.argv[2]).read_text(encoding="utf-8")
        if text not in design:
            print(f"{sys.argv[2]} does not hold the generated tables", file=sys.stderr)
            return 1
        print("tables match")
        return 0
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
