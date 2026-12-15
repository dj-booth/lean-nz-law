"""Render compact tables and bounded source evidence from the machine-readable review."""
from html import escape


def table(header, rows):
    yield "| " + " | ".join(header) + " |"
    yield "|" + "---|" * len(header)
    for row in rows:
        yield "| " + " | ".join(str(value).replace("|", "&#124;") for value in row) + " |"
    yield ""


def cell(act, k):
    a, b = act["claude"][k], act["astra"][k]
    return str(a) if a == b else f"{a} / {b}"


def example(row, pos):
    x = row["examples"][str(pos)]
    label = x["id"] or x["href"] or x["anchor"]
    if not x["id"]:
        label += " (href)" if x["href"] else " (ancestor)"
    detail = f"<b>#{pos}</b> <code>{escape(label)}</code>"
    if "label" in x:
        detail += " · " + escape(x["language"]) + " · " + escape(x["label"] or "unlabelled")
        if x["exclusion"]:
            detail += " · " + escape(x["exclusion"])
    lines = "<br>".join(escape(s, quote=False) for s in x["excerpt"])
    return detail + "<br><code>" + lines + "</code>"


def render(data):
    acts = list(data["acts"].values())
    out = ["## Per-Act counts", "",
           "A single number means both counts agree. A pair gives Claude first and Astra second. "
           "The independent replay under Claude’s rules equals the first number in every cell. "
           "The second applies Astra’s live source and language filters to the same target universe. "
           "All 25 Acts have zero duplicate XML ID groups and zero external host clashes.", ""]
    for heading, keys in [
        ("Host references and findings",
         ["intref", "extref", "leg-title", "pageref", "dangling", "repealed", "expired", "mismatch", "unverified", "duplicate_labels"]),
        ("Unverified external references",
         ["unloaded", "nowhere", "web", "clash", "named", "unresolved", "unloaded_repealed", "unloaded_expired"]),
    ]:
        out.extend(["### " + heading, ""])
        out.extend(table(["Act", *(key.replace("_", " ") for key in keys)],
                         [[a["title"], *(cell(a, k) for k in keys)] for a in acts] +
                         [["**Total**", *(cell(data["totals"], k) for k in keys)]]))
    out.extend(["## Mutations", "",
                "Caught means the expected change or control behaviour occurred. M1–M14 measure list deltas against the same Crimes Act control. "
                "M15–M34 check specific fields in small synthetic cases. A miss on a negative control is a false positive. "
                "The observations preserve the actual values, including absent fields.", ""])
    out.extend(table(["Case", "Probe", "Result", "Caught / tested", "Observation"], (
        [r["id"], r["mutation"], "missed" if r["missed"] else "caught",
         f'{r["caught"]} / {r["injected"]}', r["observation"]] for r in data["mutations"])))
    out.extend(["## All differences and source evidence", "",
                "Each table names its Act and pilot XML file. The diagnosis gives the number of rows or groups affected by each rule. "
                "For references, a deletion label describes the source. For duplicate groups it describes an excluded member. "
                "The XML is often minified. Each excerpt gives the preceding bytes, exact start tag and following bytes on three lines. "
                "The number after # is the one-based element position in document order. ID-less tags use their href or nearest ancestor ID, marked explicitly. "
                "Each row gives three examples where available. Smaller differences show all available occurrences or group members. "
                "A reference can contribute to several metrics.", ""])
    for a in acts:
        if not a["differences"]:
            continue
        title = a["title"]
        out.extend(["<details>", f'<summary>{escape(title)} · {len(a["differences"])} differences</summary>', "",
                    f'File `{a["file"]}`', ""])
        rows = []
        for d in a["differences"]:
            reason = ", ".join(f"{v} {k}" for k, v in d["reasons"].items())
            evidence = "<br><br>".join(example(a, pos) for pos in d["examples"])
            rows.append([title, d["metric"], d["claude"], d["astra"], d["diagnosis"] + " · " + reason, evidence])
        out.extend(table(["Act", "Metric", "Claude", "Astra", "Diagnosis", "IDs and source windows"], rows))
        out.extend(["</details>", ""])
    return "\n".join(out)
