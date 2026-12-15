"""Render compact tables and bounded source evidence from the machine-readable review."""
from html import escape


def table(header, rows):
    yield "| " + " | ".join(header) + " |"
    yield "|" + "---|" * len(header)
    for row in rows:
        yield "| " + " | ".join(str(value).replace("|", "&#124;") for value in row) + " |"
    yield ""


def cell(act, k, scope="claude"):
    second = {"claude": "live", "front": "front_live", "astra_all": "astra"}[scope]
    return f"{act[scope][k]} / {act[second][k]}"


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
    from verify.pilot_review import SITE_METRICS
    out = ["## Per-Act counts", "",
           "Every reference pair gives **all host sites / live citing sites**. A repealed or expired source "
           "drops out of the second count even when its target is live. Front matter is a subset of the first "
           "scope, counted separately below. The independent XML replay agrees with Claude on the first scope. "
           "Astra excludes front matter. These are differences in definition. Findings can overlap.", ""]
    totals = data["totals"]
    out.extend(table(["Metric", "Claude and replay, all / live", "Front, all / live", "Astra, all / live"],
                     [[k.replace("_", " "), cell(totals, k), cell(totals, k, "front"),
                       cell(totals, k, "astra_all")] for k in SITE_METRICS]))
    for heading, keys in [("Host references", SITE_METRICS[:4]), ("Findings", SITE_METRICS[4:9]),
                          ("Unverified external references", SITE_METRICS[9:])]:
        out.extend(["### " + heading, "",
                    "Counts include front matter. The last column lists its nonzero contributions by metric.", ""])
        rows = []
        for a in acts + [totals]:
            front = ", ".join(k + " " + cell(a, k, "front") for k in keys if a["front"][k])
            rows.append([a.get("title", "**Total**"), *(cell(a, k) for k in keys), front or "0 / 0"])
        out.extend(table(["Act", *(k.replace("_", " ") for k in keys), "Front, all / live"], rows))
    out.extend(["### Duplicate groups", "",
                "Groups count repeated numbers independently of reference sites. All pilot XML IDs are unique within each Act.", ""])
    out.extend(table(["Act", "All groups", "Live within language"], (
        [a.get("title", "**Total**"), a["claude"]["duplicate_labels"], a["astra"]["duplicate_labels"]]
        for a in acts + [totals] if a["claude"]["duplicate_labels"])))
    out.extend(["## Mutations", "",
                "Caught means the expected change or control behaviour occurred. M1–M14 measure list deltas against the same Crimes Act control. "
                "The remaining probes check specific fields in small synthetic cases. A miss on a negative control is a false positive. "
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
            k = d["metric"]
            counts = ([cell(a, k), cell(a, k, "front"), cell(a, k, "astra_all")] if k in SITE_METRICS
                      else [d["claude"], "—", d["astra"]])
            rows.append([title, k, *counts, d["diagnosis"] + " · " + reason, evidence])
        out.extend(table(["Act", "Metric", "Claude all / live", "Front all / live", "Astra all / live", "Diagnosis", "IDs and source windows"], rows))
        out.extend(["</details>", ""])
    if "duplicates" in data:
        out = numbering(data) + out
    return "\n".join(out)


def numbering(data):
    d = data["duplicates"]
    out = ["## Pinned input trees", ""]
    out.extend(table(["Original commit", "Verified tree", "Python tests", "Lake build"], (
        [f"`{rev}`", f"`{tree}`", data["tests"][rev[:7]]["tests"], data["tests"][rev[:7]]["lake_build"]]
        for rev, tree in data["trees"].items())))
    out.extend(["## Duplicate groups", "",
                "Counts are groups of repeated numbers. Reference-site filters apply to the pilot reference tables below.", ""])
    kinds = ["live", "reused-after-repeal", "all-repealed", "parallel-text"]
    out.extend(table(["Scope", "All", *kinds], (
        [key, sum(d[key].values()), *(d[key][k] for k in kinds)] for key in ("pilot", "corpus"))))
    out.extend(["### Classification of live rows", "",
                "Assign one category per row, in table order. A note mark is a label beginning with an asterisk or dagger, "
                "or a checkbox, bullet or dash used alone. For forms, explanatory notes and schedules, "
                "any member with that ancestor qualifies. Body requires all members there. "
                "File counts can overlap. The category locates a pattern and does not decide whether a number is erroneous.", ""])
    out.extend(table(["First matching XML feature", "Rows", "Files"], (
        [k, d["causes"][k], d["files_by_cause"][k]]
        for k in ("note-mark", "form", "explnote", "schedule", "body", "other"))))
    out.extend(["### Reconciliation with Astra C4", "",
                "C4 compares nonempty direct provision numbers within language. "
                "This partition uses element positions to match each retained C4 group to a complete Claude row.", ""])
    out.extend(table(["Membership or exclusion", "Rows"], sorted(d["c4_bridge"].items(), key=lambda x: -x[1])))
    out.extend(["### Twenty XML checks", "",
                "The sample deliberately includes all three C4 matches and examples across all six categories. "
                "True duplicate means the same number occurs twice in one structural list. "
                "Tool error means the grouping conflates separate numbering spaces or treats a marker as a number. "
                "Undetermined means the markup leaves both readings open. This selection cannot estimate a corpus error rate.", "",
                "Positions are one-based XML element numbers. Each pair of fragments shows the opening text of "
                "the first two members, with spacing normalized and a limit of 125 characters each. "
                "The JSON retains every member position, including larger groups.", ""])
    checked = []
    for record in d["live"]:
        if "assessment" in record:
            fragments = "<br>".join(f"#{pos} {escape(words)}" for pos, words in
                                   zip(record["positions"], record["excerpts"]))
            checked.append([record["title"], record["path"] or "(empty)", record["cause"],
                            record["assessment"], record["basis"], fragments])
    out.extend(table(["Instrument", "Path", "Category", "Assessment", "Reason", "Source"], checked))
    return out
