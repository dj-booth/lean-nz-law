"""Write docs/review/ASTRA-9a9b678.md and results/review/astra-9a9b678.json
from the outputs of the other scripts in this folder (see README.md).

usage: write_review.py WORK CLAUDE_SHA FIX_SHA [OUT_ROOT]

WORK holds xreview.json, xreview_dups.json, hand_absent.json,
parity_check.json, parity_pick.json, hand_dups.json, claude_only.json and
the extracted Astra tree astra-9a9b678/. OUT_ROOT defaults to the
repository root. Structural checks only, never legal advice."""
import html
import json
import sys
from collections import Counter
from pathlib import Path

W = Path(sys.argv[1])
REPO = Path(sys.argv[4]) if len(sys.argv) > 4 else Path(__file__).resolve().parents[3]
SHA = "9a9b678dc0ea7d5192a4dd22491f181003862941"
CLAUDE_SHA = sys.argv[2]
FIX_SHA = sys.argv[3]

xr = json.loads((W / "xreview.json").read_text())
xd = json.loads((W / "xreview_dups.json").read_text())
absent = json.loads((W / "hand_absent.json").read_text())
parity = json.loads((W / "parity_check.json").read_text())
parity_recs = json.loads((W / "parity_pick.json").read_text())
dups = json.loads((W / "hand_dups.json").read_text())
only = json.loads((W / "claude_only.json").read_text())

sample = json.loads((W / "astra-9a9b678/results/astra/extref-sample.json").read_text())["rows"]
kept = [row for row in sample if not row["outcome"].startswith("undetermined")]
assert len(kept) == len(absent) == 20
for row, astra_row in zip(absent, kept):
    assert row["file"].endswith(astra_row["file"].split("/")[-1]) and row["href"] == astra_row["href"]
    row["astra_ordinal"] = astra_row["ordinal"]

# Each cause: (diagnosis, what the references are). Direction comes from the
# data: a group Astra counts and Claude does not, or the other way round.
CAUSE = {
    "not resolved by Astra:leg-title": ("definitional", "Act citation{s} (`leg-title`), which Astra's resolver does not resolve"),
    "scope:insertwords": ("definitional", "reference{s} inside `insertwords`, which Astra's own count leaves out and Claude reads as the Act's current text"),
    "scope:repealed": ("definitional", "reference{s} at a repealed site, which Astra's own count leaves out and Claude counts with `site_status`"),
    "scope:expired": ("definitional", "reference{s} at an expired site, as for repealed sites"),
    "resolution": ("definitional", "reference{s} whose holder copy sits in markup Claude's gate refuses (item 7), so Claude reads the holder's status as `unknown` while Astra reads its `deletion-status`"),
}
METRIC_NAMES = {"unloaded_repealed": "unverified: unloaded, holder repealed", "unloaded": "unverified: unloaded",
                "unloaded_expired": "unverified: unloaded, holder expired", "clash": "unverified: two or more host copies (clash)",
                "nowhere": "unverified: nowhere", "unresolved": "unverified: nowhere, unnamed",
                "named": "unverified: nowhere, named by a history link", "unverified": "unverified (all)",
                "mismatch": "type mismatch", "repealed": "repealed target", "expired": "expired target",
                "dangling": "dangling"}


def esc(text):
    return html.escape(text or "", quote=False).replace("|", "&#124;").replace("\n", " ").replace("\r", " ")


def excerpt_cell(lines):
    return "<code>" + "<br>".join(esc(line[:110]) for line in lines) + "</code>"


def ref_example(e):
    ident = e["href"] and f"`{e['href']}`"
    anchor = f"`{e['anchor_id']}`" + ("" if e.get("anchor_id") else "")
    return f"{anchor} → {ident} ({e['element']}, ref {e['ref_index']})<br>{excerpt_cell(e['excerpt'])}"


lines = []
add = lines.append
acts = xr["acts"]
t = xr["totals"]

# ---------------------------------------------------------------- header
add(f"# Cross-review of Astra at {SHA[:7]}")
add("")
add("Structural checks only, never legal advice. Where something cannot be decided from the XML, this review says *undetermined*.")
add("")
add(f"- **Reviewed:** `origin/codex/astra-tooling` at `{SHA}`, its tip when this run started. Astra pushed `8600dd4` during the review; that commit is not reviewed here.")
add(f"- **Compared with:** `claude/pilot-real-data` at `{CLAUDE_SHA}` (AUDIT-3 items 1 to 7). The pilot report was built with a corpus id index from the same commit. The one Claude bug this review found is fixed in `{FIX_SHA}`, which changes no pilot number (section 5).")
add("- **Read-only:** Astra's tools ran unchanged in a scratch checkout (`git archive` of the reviewed commit, outside this repository). No Astra-owned path was edited, staged or committed. No XML is committed: the excerpts below are a few dozen characters of the published text around a start tag.")
add(f"- **Machine data:** `results/review/astra-{SHA[:7]}.json` has every number and example here.")
add("")
add("## Summary")
add("")
add("- **Astra's corpus numbers reproduce exactly.** `tools/verify/scale.py --check` rebuilt every Astra report and compared them byte for byte: \"All regenerated reports match\" (250 s). Astra's 57 unit tests pass.")
add(f"- **Per reference, Astra and Claude agree** on the 25 pilot Acts. Host or non-host: no disagreement on any reference. Astra's resolver, run on Claude's scope, gives Claude's numbers: dangling {t['astra_on_claude_scope']['dangling']}, repealed {t['astra_on_claude_scope']['repealed']}, expired {t['astra_on_claude_scope']['expired']}, type mismatch {t['astra_on_claude_scope']['mismatch']}, web {t['astra_on_claude_scope']['web']}, extref unverified {t['astra_on_claude_scope']['unverified']:,}. Every Act-by-metric difference has one of three definitional causes: Act citations (Astra does not resolve them), references inside inserted words or at deleted sites (Astra's own count leaves them out), and 7 holder statuses Claude's fail-closed index cannot read. None is a resolution bug on either side.")
add(f"- **Hand checks against the XML.** 20 of 20 absent-from-corpus extrefs, 10 of 10 parity differences and 10 of 10 duplicate-label groups are as Astra says. Claude's fail-closed run catches 4 of the 20 extrefs, as unverified, never as dangling: its vocabulary gate refuses the other 16 citing files. It catches none of the 10 parity differences, because te reo parity is a stub. At `{CLAUDE_SHA}` it agrees with Astra on 9 of the 10 duplicate groups (3 of them only with the gate off, because the fail-closed run refuses their files). On the 10th it was wrong: a *live* duplicate that is really two alternative clauses. After the fix (`{FIX_SHA}`) it agrees on all 10.")
add("- **What Astra misses:** defined-term link faults (63 in the pilot), amendment links whose note names another instrument (7, plus 1 undetermined), and the Act-citation type check. None of their target ids appears in any Astra result file.")
add("- **Claude bugs and gaps found:**")
add(f"  1. A false positive. Clause 17 of the Public Bodies Leases Act 1969 Sch 1 is two alternative clauses with an \"or\" line between them, and Claude reported it as a live duplicate. Fixed in a separate commit, `{FIX_SHA}`; see section 5.")
add("  2. An extref whose id is nowhere could be tied to its instrument by the root href of a sibling Act citation (Astra's `cited_root`, 1 host case in the corpus). Claude does not do this yet.")
add("  3. The fail-closed gate leaves most of Astra's corpus-wide findings outside Claude's run: 7,609 of 8,890 files are refused (item 7).")
add("")

# ---------------------------------------------------------------- 1 reproduction
add("## 1. Astra's corpus numbers, reproduced")
add("")
add("Commands, run from the scratch checkout with `C=~/lean-nz-law-context/corpus` and `P=$C/../pilot/xml`, as SUMMARY.md lists them:")
add("")
add("```sh")
add('python3 tools/verify/scale.py "$C" --pilot-xml "$P" --check   # exit 0, 249.8 s')
add("NZW_PILOT_DIR=~/lean-nz-law-context/pilot python3 -m unittest discover -v -s tests -p 'test_astra_*.py'   # 57 tests OK, 4.4 s")
add("```")
add("")
add("| Number in SUMMARY.md | Reproduced | Claude's own count |")
add("|---|---|---|")
add("| 35,913 manifest works; 8,890 files: 2,992 Acts and 5,898 PCO instruments; 1 unavailable (HTTP 404) | yes | 8,890 read by the item 7 ingest: 1,281 normalized Acts plus 1,711 refused Acts, and 5,898 refused PCO instruments |")
add("| 1,471,668 id attributes | yes | 1,471,522 distinct ids plus 146 second copies of shared ids = 1,471,668 |")
add("| 214,244 intrefs, 294,893 extrefs, 59,211 leg-titles | yes | not recounted |")
add("| Host extrefs absent from the corpus: 9,631 (11,325 before end matter moved); 50,213 in all scopes | yes | 20 sampled below; Claude's host scope differs, so its total is not comparable |")
add("| 71 host intrefs and 34 host extrefs absent in identifiable loaded works | yes | the pilot holds 1 dangling intref (both pipelines) |")
add("| Duplicates: 3 within-language groups, 1 alternatives group, 8 possible untagged parallel, 169 parallel only | yes | 10 groups checked below |")
add("| Parity: 38 instruments, 115 pairs, 54 difference records in 24 instruments | yes | 10 checked below; Claude has no parity check |")
add("| Markup outside the pilot: 54 elements, 51 attributes, 280 pairs | yes | item 7: Claude refuses 52 and 44 of them; the rest it handles by rule (docs/PILOT-claude.md, item 7) |")
add("| `quote.in` with an `href`: secondary-legislation_pco-drafted_2016_225, DLM6955623 | yes | the same file and id: Claude's parser refuses it (`unread-href`) |")
add("")

# ---------------------------------------------------------------- 2 per-act
add("## 2. The 25 pilot Acts: every host reference")
add("")
add("**Method** (`docs/review/astra-9a9b678/xreview.py`).")
add("")
add("- The harness imports Astra's `scan`, `resolve`, `host`, `cause` and `duplicate_groups` unchanged from the scratch checkout. It walks every reference of each pilot Act in document order, and checks that the reference's kind and href match Claude's normalized row at the same index. They match for every reference.")
add("- For each host intref and extref it compares Astra's outcome with Claude's report row at the same index.")
add("- **Astra** below means Astra's own convention. Astra leaves out references inside `insertwords` or `struckoutwords`, and references at a deleted site, and it does not resolve Act citations.")
add("- **Astra on Claude's scope** is Astra's resolver applied to exactly Claude's host references.")
add("")
add("| Metric | Claude | Astra | Astra on Claude's scope |")
add("|---|---:|---:|---:|")
for m in ("dangling", "repealed", "expired", "mismatch", "unverified", "unloaded", "unloaded_repealed", "unloaded_expired",
          "nowhere", "named", "unresolved", "web", "clash"):
    add(f"| {METRIC_NAMES.get(m, m)} | {t['claude'].get(m, 0):,} | {t['astra'].get(m, 0):,} | {t['astra_on_claude_scope'].get(m, 0):,} |")
add("")
add("How the columns relate:")
add("")
add("- **Unverified.** Claude's 7,471 unverified rows are 5,190 extrefs and 2,281 Act citations. On Claude's scope, Astra's 5,190 equals Claude's extref rows exactly.")
add("- **Named.** Claude's 3 extra *named* rows are Act citations.")
add("- **Unloaded, holder repealed.** On Claude's scope Astra has 7 more of these rows than Claude (158 against 151). In all 7, the copy that holds the target sits in markup Claude's gate refuses, so Claude reads its status as `unknown` (the RMA, Te Ture Whenua Maori Act and Legislation Act rows below).")
add("")
add("### Counts per Act (Claude / Astra; one number where they agree)")
add("")
add("| Act | intref | extref | leg-title | dangling | repealed | expired | mismatch | unverified | duplicate labels: Claude live rows / Astra live groups |")
add("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")


def pair(c, a):
    return f"{c:,}" if c == a else f"{c:,} / {a:,}"


for source, act in acts.items():
    hr = act["host_refs"]
    cc, ca = act["counts"]["claude"], act["counts"]["astra"]
    d = act["duplicates"]
    add(f"| {act['title']} | {pair(hr['claude'].get('intref', 0), hr['astra'].get('intref', 0))} | "
        f"{pair(hr['claude'].get('extref', 0), hr['astra'].get('extref', 0))} | "
        f"{pair(hr['claude'].get('leg-title', 0), hr['astra'].get('leg-title', 0))} | "
        + " | ".join(pair(cc.get(m, 0), ca.get(m, 0)) for m in ("dangling", "repealed", "expired", "mismatch", "unverified"))
        + f" | {pair(d['claude_live_rows'], d['astra_live_groups'])} |")
add("")
add("In the leg-title column, Astra's own count leaves out Act citations in inserted words and at deleted sites. It counts them but does not resolve them.")
add("")

# ---------------------------------------------------------------- disagreement table
add("### Every disagreement")
add("")
add("One row per Act and metric where the two tools count different references. In one row (Legislation Act 2019, *unloaded, holder repealed*) two differences cancel out, so the totals are equal. A reference can count under several metrics: an unloaded extref is also unverified.")
add("")
add("Each example shows the id of the reference (or of its nearest ancestor that has one), the href, and three lines of XML:")
add("")
add("1. the 76 to 110 characters before the start tag;")
add("2. the start tag;")
add("3. the characters after it.")
add("")
add("**Diagnosis.** *Definitional* means both tools are right under their own rules. There is no *Astra bug* or *Claude bug* row in reference resolution.")
add("")
add("| Act | Metric | Astra | Claude | Examples | Diagnosis |")
add("|---|---|---:|---:|---|---|")
rows_json = []


def who(group):
    them = "them" if group["count"] > 1 else "it"
    if group["astra_has"] == group["count"]:
        return f"only Astra counts {them}"
    if group["astra_has"] == 0:
        return f"only Claude counts {them}"
    return f"Astra counts {group['astra_has']} of them"


def cause_text(cause, count):
    return CAUSE[cause][1].format(s="s" if count > 1 else "")


for source, act in acts.items():
    ca, cc = act["counts"]["astra"], act["counts"]["claude"]
    metrics = sorted({g["metric"] for g in act["differences"]})
    for m in metrics:
        groups = sorted([g for g in act["differences"] if g["metric"] == m], key=lambda g: -g["count"])
        causes = [(g["category"] + (":" + g["detail"] if g["detail"] else ""), g["count"]) for g in groups]
        diag = "; ".join(f"{g['count']:,} {cause_text(c, g['count'])} ({who(g)})" for (c, _), g in zip(causes, groups))
        kind = " + ".join(sorted({CAUSE[c][0] for c, _ in causes}))
        examples = []
        for g in groups:
            for e in g["examples"]:
                if len(examples) < 3:
                    examples.append(e)
        add(f"| {act['title']} | {METRIC_NAMES.get(m, m)} | {ca.get(m, 0):,} | {cc.get(m, 0):,} | "
            + "<br><br>".join(ref_example(e) for e in examples) + f" | **{kind}**: {esc(diag)} |")
        rows_json.append({"act": act["title"], "work": source, "metric": m, "astra": ca.get(m, 0), "claude": cc.get(m, 0),
                          "diagnosis": kind,
                          "causes": [{"cause": c, "count": g["count"], "astra_counts": g["astra_has"]}
                                     for (c, _), g in zip(causes, groups)],
                          "examples": [{k: e[k] for k in ("ref_index", "element", "href", "anchor_id", "astra_outcome",
                                                          "astra_scope_exclusion", "excerpt")} for e in examples]})
    d = act["duplicates"]
    if d["claude_live_rows"] != d["astra_live_groups"]:
        groups = xd.get(source, [])
        examples = [e for g in groups for e in g["examples"][:1]][:3]
        diag = ("each is a second list under its own lead-in, or a run-on after a definition. None is a number used twice "
                "(Claude's item 4 hand check). Astra's own review (bb6f038) calls them undetermined. Claude's numbering scope "
                "restarts a list at a new lead-in; Astra's does not")
        add(f"| {act['title']} | duplicate labels (live) | {d['astra_live_groups']} | {d['claude_live_rows']} | " + "<br><br>".join(
                f"`{e['anchor_id']}` (ancestor), label ({esc(e['label'])})<br>{excerpt_cell(e['excerpt'])}" for e in examples)
            + f" | **definitional**: {esc(diag)} |")
        rows_json.append({"act": act["title"], "work": source, "metric": "duplicate labels (live)",
                          "astra": d["astra_live_groups"], "claude": d["claude_live_rows"], "diagnosis": "definitional",
                          "causes": {"numbering scope": d["astra_live_groups"]},
                          "examples": examples})
add("")
sh = xr["shared_ids"]
add("### Shared ids")
add("")
add(f"Both tools list the same {sh['claude']} ids that a pilot Act shares with another corpus file. Neither lists an id the other omits. The two tools class the copies differently for {len(sh['class_differences'])} ids:")
add("")
for k, v in sh["class_difference_kinds"].items():
    add(f"- {v} ids: {k.replace('->', ' (Astra) → ')} (Claude)")
add("")
add("Each of these copies sits in a file Claude's item 7 gate refuses, inside markup outside its vocabulary. Claude reports the class as `unparsed` (unknown) rather than guess. This is definitional on Claude's side, by design. No reference points at these ids, so no finding changes.")
add("")

# ---------------------------------------------------------------- 3 hand checks
add("## 3. Hand checks against the XML")
add("")
add("### 3.1 Twenty of Astra's absent-from-corpus external references")
add("")
add("The rows are the 20 of the 30 in `results/astra/extref-sample.json` for which Astra established an owner: every row except its 10 *undetermined*.")
add("")
add("For each row, the extref was found at Astra's ordinal with Astra's id and href. Its href is absent from every one of the 8,890 files (checked against Claude's corpus id index).")
add("")
add("*Claude* is what Claude's pipeline does with the citing file:")
add("")
add("- **normalized:** the citing file passes the gate, and the result is from the fail-closed run;")
add("- **refused:** the gate refuses the citing file, so the fail-closed run never checks it. The result shown was obtained with the gate off, as a diagnostic only.")
add("")
add("| # | Citing file | Extref (Astra's ordinal): id → href | Citation | Astra | Claude ingest | Claude's row |")
add("|---:|---|---|---|---|---|---|")
for i, r in enumerate(absent, 1):
    res = r["claude_resolution"]
    res_s = res if isinstance(res, str) else "; ".join(sorted({f"{h['reason']}" + (f" ({h['named']})" if h['named'] else "") for h in res}))
    ident = f"`{r['ref_id']}`" if r["ref_id"] else "(no id)"
    citation = esc(r["citation_text"]) + ("…" if len(r["citation_text"]) >= 160 else "")
    add(f"| {i} | {r['file'].split('/')[-1].split('_en_')[0]} | #{r['astra_ordinal']}: {ident} → `{r['href']}` | {citation} | "
        f"{r['astra_outcome']} ({r['astra_evidence']}{', owner ' + r['astra_owner'] if r['astra_owner'] else ''}) | "
        f"{r['claude_ingest']} | unverified: {esc(res_s)} |")
add("")
caught = sum(1 for r in absent if r["claude_ingest"] == "normalized")
add(f"**Does Claude catch them?** In the fail-closed run, {caught} of 20. Each of those is listed as *unverified: target id nowhere in the corpus*, never as dangling.")
add("")
add("- **Definitional.** Astra names an owner from the citation's words (`loaded_title_only`, `suffix`, `no_manifest_title`). Claude never resolves by citation words.")
add("- **Not caught.** The other 16 citing files are refused by Claude's vocabulary gate, so they are not checked at all. With the gate off, all 16 are unverified/nowhere too.")
add("- **Claude gap.** Row 3 (`cited_root`) is structural evidence: the citation's `leg-title` href is the root id of a corpus Act, the Maori Land Amendment and Maori Land Claims Adjustment Act 1926. Claude could use that href to say the 1926 Act lacks the id, but does not yet. Astra counts 1 such host reference in the corpus.")
add("")
add("### 3.2 Ten of Astra's parity differences")
add("")
add("Each check takes the two runs Astra pairs, starting at the elements Astra names. It recounts their elements and looks at the exact site of the difference (`docs/review/astra-9a9b678/parity_check.py`, `parity_targeted*.py`).")
add("")
add("Claude's report has no parity check: te reo parity is a stub (Māori spans are captured, structure is not compared). So none of the ten is caught.")
add("")
PARITY_NOTES = {
    "act_public_2016_33": "Confirmed. The Māori run numbers its subsections 1–9; the parallel English run numbers them 10–18, not 1–9.",
    "act_public_2024_15": "Confirmed. In subsection 7 the Māori text lists (a)–(d); the English lists (a), with (i)–(iii) under it, then (b).",
    "act_public_2025_1": "Confirmed. In the paragraph at #68 the Māori paragraphs are labelled (a), (b), (c); their English counterparts are unlabelled.",
    "act_public_2016_17:paragraph_breaks": "Confirmed. Schedule 7 Part 2 has 56 Māori paragraphs and 57 English. Over the whole run: 477 and 479.",
    "act_public_2016_17:empty_elements": "Confirmed. English Schedule 2 Part A (DLM6174627) has an empty paragraph; the Māori Wāhanga A has none.",
    "act_public_2022_14": "Confirmed. Section 3 has 24 Māori paragraphs and 27 English.",
    "act_public_2026_2": "Confirmed. The Māori run has one empty paragraph, the English run none (70 and 69 paragraphs).",
    "act_public_2015_75": "Confirmed. The Māori run starts with a `subprov.crosshead`; the English run has none.",
    "act_public_2006_61": "Confirmed. The Māori preamble marks its first heading as `heading`, then 14 `preamble.headlev2`; the English has 15 `preamble.headlev2`.",
    "act_public_2018_14": "Confirmed. The Māori run has a `subprov.crosshead`; the English run has none.",
}
add("| # | Act | Class | Astra's site | What the XML shows | Claude ingest | Caught |")
add("|---:|---|---|---|---|---|---|")
for i, (p, rec) in enumerate(zip(parity, parity_recs), 1):
    key = p["work"] if p["work"] in PARITY_NOTES else f"{p['work']}:{p['category']}"
    path = p["astra_path"] if p["astra_path"] not in ("", "/") else ""
    add(f"| {i} | {p['title']} | {p['category']} | {esc(rec['site'])}{' ' + esc(path) if path else ''} | {esc(PARITY_NOTES[key])} | {p['claude_ingest']} | no |")
add("")
add("### 3.3 Ten of Astra's duplicate-label groups")
add("")
add("The ten are:")
add("")
add("- Astra's three within-language groups;")
add("- its one alternatives group;")
add("- two possible untagged parallels;")
add("- one parallel-only group;")
add("- the first three groups (in work order) that include excluded members.")
add("")
add("In each group, the ids, labels, language and deletion status were checked in the XML (`docs/review/astra-9a9b678/hand_dups.py`). In a refused file, Claude's row comes from a gate-off diagnostic parse.")
add("")
add("| # | Act | Astra | Ids (label) | Claude ingest | Claude's rows | Agree? |")
add("|---:|---|---|---|---|---|---|")
AGREE = {
    "within_language": "yes: both report a duplicate",
    "possible_untagged_parallel": "yes: Claude reports `parallel-text`",
    "parallel_only": "yes: neither reports it (two languages)",
    "includes_excluded.within_language": "yes: neither reports it (non-host members excluded)",
    "alternatives": f"**no** at `{CLAUDE_SHA}`: two alternative clauses joined by an \"or\" line, so Claude's `live` row was a false positive. **Yes** after the fix (`{FIX_SHA}`)",
}
for i, g in enumerate(dups, 1):
    ids = ", ".join(f"`{x['id']}`" for x in g["xml"])
    rows = g["claude_rows"]
    rows_s = rows if isinstance(rows, str) else ("; ".join(f"{r['kind']} {r['path']}" for r in rows) or "none")
    if g["category"] == "alternatives":
        rows_s = f"at {CLAUDE_SHA}: {rows_s}; at {FIX_SHA}: alternatives 17"
    agree = AGREE[g["category"]]
    if g["claude_ingest"] == "refused":
        agree += ", with the gate off; the fail-closed run refuses the file"
    add(f"| {i} | {g['title']} | {g['category']} ({g['where']}) | {ids} ({esc(g['label'])}) | {g['claude_ingest']} | {esc(rows_s)} | {agree} |")
add("")

# ---------------------------------------------------------------- 4 what astra misses
add("## 4. What Astra's tools miss")
add("")
add("Every target id below was searched for in all 18 files in `results/astra/`. None appears.")
add("")
amend = [r for r in only if r["class"] == "amendment link"]
terms = [r for r in only if r["class"] == "defined-term link"]
add("| Defect class | Claude (pilot) | Astra |")
add("|---|---|---|")
add(f"| Amendment links whose history note names another instrument (M13) | {len(amend)} faults, plus 1 undetermined (section 6) | Astra's chain check reads each note's amending Act and its status, but never compares the note's identifier with the instrument holding the link's target |")
term_reasons = Counter(r["reason"] for r in terms)
add(f"| Defined-term links (M12) | {len(terms)} faults: " + "; ".join(f"{n} {k}" for k, n in term_reasons.most_common()) + " | `term` links are counted, never resolved |")
add("| Act citations (`leg-title`) resolved by id: a citation of a repealed loaded instrument, or one whose href is not an instrument root (type mismatch) | checked. In the pilot, 633 citations of loaded Acts are Lean claims, all live, and none is a mismatch. `tests/test_links.py` covers both faults | host Act citations are not resolved. A `leg-title` href is used only to name the owner of an absent extref (`cited_root`) |")
add("| Kernel-checked claims | 29,645 internal and 2,045 distinct external claims checked by `decide +kernel` | Python counts only (reproducible, not proved) |")
add("")
add("Examples, one per fault kind (the amendment faults are all listed):")
add("")


def sentence(text):
    return text[:1].upper() + text[1:]


amend_lines = Counter((r["act"], r["site"], r["target_id"], r["reason"]) for r in amend)
for (act_title, site, target, reason), n in amend_lines.items():
    links = f" ({n} links)" if n > 1 else ""
    add(f"- {act_title}, `{site}`{links}: amendment link to `{target}`. {esc(sentence(reason))}.")
seen = set()
for r in terms:
    if r["reason"] in seen:
        continue
    seen.add(r["reason"])
    add(f"- {r['act']}, `{r['site']}`: term link to `{r['target_id']}`. {esc(sentence(r['reason']))}.")
add("")
add("The other way round, Astra checks things Claude does not:")
add("")
add("- te reo parity (section 3.2);")
add("- owners named from citation words (section 3.1);")
add("- the corpus-wide history-note census;")
add("- the 7,609 files Claude's gate refuses.")
add("")

# ---------------------------------------------------------------- 5 bugs
add("## 5. Claude bugs found, and what was done")
add("")
add("1. **False positive: alternative clauses.**")
add("   - Public Bodies Leases Act 1969 Sch 1 cl 17 (`DLM4340917`, `DLM4340918`) is two clauses for alternative leases, with a paragraph reading only \"or\" between them. Claude reported a `live` duplicate.")
add(f"   - Fixed in a separate commit, `{FIX_SHA}`. Two same-numbered siblings with a line between them that reads only \"or\" are now kind `alternatives`, not `live`. The parser marks the later copy (`alternative`), and the duplicate check reads the mark.")
add("   - Over the whole corpus the rule marks 7 elements. One is this clause. Four sit inside an `amend` block (non-host text, which the duplicate check skips). Two are in PCO forms the gate refuses. So this is the only finding that changes.")
add("   - The 25 pilot Acts are unchanged: their normalized JSON is byte-identical, and the report only adds `\"alternatives\": 0`. A new test covers the rule; tests 63/63. Details are in `docs/PILOT-claude.md` (last section).")
add("2. **Gap: the structural owner of an absent extref.** The case is a sibling `leg-title` whose href is a corpus root (`cited_root`); there is one host case in the corpus. Not fixed in this run.")
add("3. **Gap: the gate.** Claude's fail-closed run refuses 7,609 files: all 5,898 PCO-drafted secondary instruments and 1,711 of the 2,992 Acts (item 7). Not fixed in this run: extending the vocabulary needs a decision on each element and attribute name.")
add("")
add("No bug was found in Claude's reference resolution. Every per-reference difference is definitional.")
add("")
add("## 6. Undetermined")
add("")
add("- **ITA s IQ 3.** Whether this amendment link is a fault.")
add("  - Its history note names Act 2009 No 34, but the only copy of the link's target (`DLM2226641`) is in act_public_2009_63.")
add("  - That copy sits under drafting-office attributes (`date.instructed`, `instructing.office`), which Claude's gate does not vet. So Claude now lists the link as undetermined.")
add("  - Before the gate (item 5) Claude counted it as a fault. Item 5's hand check found that the 72 other notes linking `DLM2226641` all say \"(2009 No 63)\".")
add("  - Astra does not compare note identifiers, so it has no finding here.")
add("- **Astra's 21 \"live\" duplicate groups.** Whether any of them is a numbering defect. Claude's hand check says no, and Astra's own review says undetermined.")
add("- **Parity differences.** Whether any of the ten has legal effect. These are statements about the markup.")
add("")

# ---------------------------------------------------------------- json
payload = {
    "notice": "Structural checks only, never legal advice.",
    "astra_commit": SHA,
    "claude_commit": CLAUDE_SHA,
    "claude_fixes": [{"commit": FIX_SHA, "bug": "Public Bodies Leases Act 1969 Sch 1 cl 17 reported as a live duplicate",
                      "fix": "same-numbered siblings with a line reading only \"or\" between them are duplicate kind \"alternatives\"",
                      "corpus_elements_marked": 7, "findings_changed": 1, "pilot_numbers_changed": 0}],
    "reproduction": {"scale_check": "All regenerated reports match", "scale_seconds": 249.8, "astra_unit_tests": 57,
                     "astra_unit_tests_ok": True},
    "pilot_totals": xr["totals"],
    "host_ref_disagreements": len(xr["host_ref_disagreements"]),
    "per_act": {s: {"title": a["title"], "host_refs": a["host_refs"], "counts": a["counts"],
                    "duplicates": {k: a["duplicates"][k] for k in ("astra_live_groups", "claude_rows", "claude_live_rows",
                                                                   "claude_rows_by_kind")}}
                for s, a in acts.items()},
    "disagreements": rows_json,
    "shared_ids": {k: v for k, v in sh.items() if k != "class_differences"} | {
        "class_differences": sh["class_differences"]},
    "hand_checks": {"absent_extrefs": absent, "parity": [dict(p, astra_site=r["site"]) for p, r in zip(parity, parity_recs)],
                    "duplicate_groups": dups},
    "astra_misses": only,
}
md_path = REPO / f"docs/review/ASTRA-{SHA[:7]}.md"
json_path = REPO / f"results/review/astra-{SHA[:7]}.json"
json_path.parent.mkdir(parents=True, exist_ok=True)
md_path.parent.mkdir(parents=True, exist_ok=True)
md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
json_path.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(md_path, md_path.stat().st_size, json_path, json_path.stat().st_size)
