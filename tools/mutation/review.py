"""Offline CLI probes for the pilot cross-review. Structural checks only, never legal advice."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mutation import run
from verify.corpus import NOTICE


def instrument(ident, body):
    return f'<act id="DLM{ident}"><body>{body}</body></act>'


def provision(ident, label="1", attrs="", body=""):
    return f'<prov id="DLM{ident}" {attrs}><label>{label}</label>{body}</prov>'


def scenario(pipeline, folder, loaded, unloaded):
    """Exercise ingestion, indexing and report writing in independent directories."""
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        root = Path(tmp)
        for name in ("loaded", "all"):
            (root / name).mkdir()
        for i, doc in enumerate(loaded + unloaded):
            (root / "all" / f"{i}.xml").write_text(doc)
            if i < len(loaded):
                (root / "loaded" / f"{i}.xml").write_text(doc)
        for script, args in [
            ("ingest", ["loaded", "--classification", "pco", "-o", "norm"]),
            ("corpus_index", ["all", "-o", "index.gz"]),
            ("report", ["norm", "--corpus-index", "index.gz", "-o", "report"]),
        ]:
            subprocess.run([sys.executable, "-B", str(pipeline / "tools" / (script + ".py")), *args],
                           cwd=root, check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return json.loads((root / "report/report.json").read_bytes())


def probes(pipeline, folder):
    rows = []

    def score(description, observed, expected):
        ok = int(observed == expected)
        detail = f"observed {observed}" + ("" if ok else f", expected {expected}")
        rows.append([f"M{15 + len(rows)}", description, 1, ok, 1 - ok, detail])

    def cite(loaded=(), unloaded=(), tag="extref", href="DLM91", attr=""):
        node = f'<{tag} href="{href}" {attr}>section 1</{tag}>'
        ref = instrument(1, provision(11, body=f"<para><text>{node}</text></para>"))
        return scenario(pipeline, folder, [ref, *loaded], list(unloaded))

    def external(report):
        row, = report["external_unverified_refs"]
        return row

    principal = instrument(9, provision(91, attrs='deletion-status="repealed"'))
    copy = instrument(2, "<amend>" + provision(91) + "</amend>")
    twin = instrument(3, provision(91))
    control = cite([principal])
    assert len(control["repealed_provision_refs"]) == 1
    r = cite([principal, copy])
    score("Loaded host beats earlier amending copy",
          [len(r["repealed_provision_refs"]), len(r["dangling_refs"])], [1, 0])
    r = external(cite([copy], [principal]))
    score("Unloaded host beats loaded amending copy",
          [r.get("holder"), r.get("holder_element", {}).get("status")], ["DLM9", "repealed"])
    for name, loaded, unloaded in [("Two loaded hosts", [principal, twin], []),
                                   ("One loaded and one unloaded host", [principal], [twin]),
                                   ("Two unloaded hosts", [], [principal, twin])]:
        report = cite(loaded, unloaded)
        row = external(report)
        score(name + " produce a clash without a winner",
              [row.get("basis"), sorted(row.get("holders", [])), len(report["repealed_provision_refs"])],
              ["clash", ["DLM3", "DLM9"], 0])
    score("Referenced unloaded clash appears in shared IDs and summary",
          [len(report["shared_ids"]), report["summary"]["host_id_clashes"]], [1, 1])
    r, = cite([principal, twin], tag="intref")["dangling_refs"]
    score("Internal clash avoids naming a sole holder", r.get("holder"), None)

    def history(year):
        return (f'<history-note><amending-provision href="DLM91"/> '
                f'({year} No 12)</history-note>')

    r = external(cite(unloaded=[instrument(4, history(2012))]))
    score("Absent ID with one history vote", (r.get("named_instrument") or {}).get("identifier"),
          "Act 2012 No 12")
    for name, extra in [("Conflicting", history(2013)), ("Unnumbered", history(2013).replace("(2013 No 12)", ""))]:
        r = external(cite(unloaded=[instrument(4, history(2012) + extra)]))
        score(name + " second vote prevents attribution", r.get("unresolved"), True)
    refused = instrument(5, provision(91, attrs='deletion-status="unknown"'))
    r = external(cite(unloaded=[refused]))
    score("Refused file still holds ID", r.get("holder_element", {}).get("class"), "unparsed")
    score("Mixed-case HTTP URL", external(cite(href="Https://example.invalid/x")).get("basis"), "web-address")

    def labels(languages, child=""):
        body = "".join(provision(i, attrs=f'xml:lang="{lang}"', body=child)
                       for i, lang in enumerate(languages, 41))
        r = scenario(pipeline, folder, [instrument(4, body)], [])
        return [row["ids"] for row in r["duplicate_labels"]]

    en, mi = "en-NZ", "mi-NZ"
    score("Parallel labels in two languages stay separate", labels([en, mi]), [])
    score("Same-language collision survives", labels([mi, mi]), [["DLM41", "DLM42"]])
    score("Three copies isolate the two English IDs", labels([en, mi, en]), [["DLM41", "DLM43"]])
    score("One parent collision with matching children counts once",
          len(labels([en, en], "<subprov><label>1</label></subprov>")), 1)
    site = '<schedule deletion-status="expired"><empowering-prov><intref href="DLM91"/></empowering-prov></schedule>'
    r = scenario(pipeline, folder, [f'<act id="DLM1"><body/>{site}</act>'], [principal])
    row, = r["dangling_refs"]
    score("Expired schedule status reaches the finding", row.get("site_status"), "expired")
    score("Intref into unloaded host gets direction mismatch",
          [row["reason"].startswith("direction mismatch"), row.get("holder")], [True, "DLM9"])
    site = site.replace("intref", "extref")
    r = scenario(pipeline, folder, [f'<act id="DLM1"><body/>{site}</act>'], [principal])
    score("Unverified list also has site-status subtotal",
          r["summary"]["by_site_status"].get("external_unverified_refs"), {"expired": 1})
    r = external(cite(attr='document="DLM99"'))
    score("Explicit unloaded document names nowhere target",
          (r.get("named_instrument") or {}).get("identifier"), "DLM99")
    return rows


def measure(pipeline, pilot, folder):
    crimes, = pilot.glob("act_public_1961_43_*.xml")
    rows = run.run(crimes, folder / "mutations", pipeline) + probes(pipeline, folder)
    return [dict(id=ident, mutation=name, injected=n, caught=yes, missed=no, observation=note)
            for ident, name, n, yes, no, note in rows]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pipeline", type=Path)
    parser.add_argument("pilot_xml", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        rows = measure(args.pipeline.resolve(), args.pilot_xml, Path(folder))
        print(json.dumps(dict(notice=NOTICE, mutations=rows), ensure_ascii=False, indent=2))
