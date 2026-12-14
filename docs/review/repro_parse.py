"""Counter-examples for the parser, resolver and report (review evidence).

Run from the repo root:  python3 docs/review/repro_parse.py [CASE ...]

Each case prints what the pipeline does with a minimal synthetic XML
snippet. Nothing here is PCO data, and no output is a finding about New
Zealand law. Standard library only; no network.

Cases r03, r06 (out-of-corpus part), r09, r10 (title part), r11 and r12
were fixed on this branch, so they now print the fixed behaviour. The
committed regression tests for those fixes are in tests/. See
docs/REVIEW-claude.md for the before and after outputs.
"""

from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.faults import CorpusIndex, defect_lists, resolve_instrument  # noqa: E402
from nzlaw.generate import module_name  # noqa: E402
from nzlaw.ingest import ingest_files  # noqa: E402
from nzlaw.parse_xml import UnknownMarkup, parse_instrument  # noqa: E402
from nzlaw.report import build_report, classification_of  # noqa: E402

try:  # IngestError exists from commit 0456366; older checkouts lack it.
    from nzlaw.ingest import IngestError  # noqa: E402
except ImportError:
    class IngestError(Exception):
        """Placeholder so this script also runs against older checkouts."""


def parse(xml: str, classification: str | None = "synthetic") -> dict:
    return parse_instrument(xml, "inline.xml", classification)


def show_faults(documents: list[dict], keys=("dangling_refs", "repealed_provision_refs", "repealed_instrument_refs", "duplicate_labels")) -> None:
    faults = defect_lists(documents)
    for key in keys:
        rows = faults[key]
        print(f"  {key}: {len(rows)}")
        for row in rows:
            slim = {k: row[k] for k in row if k not in ("instrument_title",)}
            print("    ", json.dumps(slim, ensure_ascii=False, sort_keys=True))


def act(body: str, ident: str = "A", extra_attrs: str = "", end: str = "", title: str = "Tiny Act 2020") -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<act id="{ident}" stage="in-force" xml:lang="en-NZ"{extra_attrs}>'
        f"<cover><title>{title}</title></cover>"
        f"<body>{body}</body><end>{end}</end></act>"
    )


CASES = {}


def case(fn):
    CASES[fn.__name__] = fn
    return fn


@case
def r01_part_schedule_subpart_root_targets():
    """intref targets that are real elements but not labelled provisions."""
    xml = act(
        '<part id="PART1"><label>1</label><heading>Preliminary</heading>'
        '<subpart id="SUB1"><label>1</label><heading>General</heading>'
        '<prov id="S1"><label>1</label><prov.body><para><text>'
        'See <intref href="PART1">Part 1</intref>, <intref href="SUB1">subpart 1</intref>, '
        '<intref href="SCH1">Schedule 1</intref>, <intref href="A">this Act</intref>, and '
        '<intref href="XH1">the crosshead</intref>.'
        "</text></para></prov.body></prov>"
        '<crosshead id="XH1"><heading>Crosshead</heading></crosshead>'
        "</subpart></part>",
        end='<schedule id="SCH1"><label>1</label><heading>Things</heading>'
        '<schedule.provisions><prov id="C1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>'
        "</schedule.provisions></schedule>",
    )
    show_faults([parse(xml)], keys=("dangling_refs",))


@case
def r02_def_para_and_unlabelled_subprov_targets():
    xml = act(
        '<prov id="S2"><label>2</label><prov.body>'
        '<subprov id="S2-1"><para><text>In this Act,— </text>'
        '<def-para id="D-EMP"><para><text><def-term>employee</def-term> means a person</text></para></def-para>'
        "</para></subprov></prov.body></prov>"
        '<prov id="S3"><label>3</label><prov.body><para><text>'
        'See the definition of <intref href="D-EMP">employee</intref> in section 2, and '
        '<intref href="S2-1">section 2</intref> (its only, unlabelled, subsection).'
        "</text></para></prov.body></prov>"
    )
    show_faults([parse(xml)], keys=("dangling_refs",))


@case
def r03_duplicate_paragraphs_inside_definitions():
    """Two definitions in one interpretation section, each with paragraph (a)."""
    xml = act(
        '<prov id="S4"><label>4</label><heading>Interpretation</heading><prov.body>'
        '<subprov id="S4-1"><label>1</label><para><text>In this Act,—</text>'
        '<def-para id="D-EE"><para><text><def-term>employee</def-term> means—</text>'
        '<label-para id="D-EE-a"><label>a</label><para><text>a person employed; and</text></para></label-para>'
        '<label-para id="D-EE-b"><label>b</label><para><text>a homeworker</text></para></label-para>'
        "</para></def-para>"
        '<def-para id="D-ER"><para><text><def-term>employer</def-term> means—</text>'
        '<label-para id="D-ER-a"><label>a</label><para><text>a person employing; and</text>'
        '<label-para id="D-ER-a-i"><label>i</label><para><text>sub</text></para></label-para></para></label-para>'
        '<label-para id="D-ER-b"><label>b</label><para><text>a trustee</text></para></label-para>'
        "</para></def-para>"
        '<def-para id="D-WK"><para><text><def-term>worker</def-term> means—</text>'
        '<label-para id="D-WK-a"><label>a</label><para><text>x</text>'
        '<label-para id="D-WK-a-i"><label>i</label><para><text>y</text></para></label-para></para></label-para>'
        "</para></def-para>"
        "</para></subprov></prov.body></prov>"
    )
    document = parse(xml)
    print("  paths:", [("/".join(p["path"]), p["id"]) for p in document["provisions"]])
    show_faults([document], keys=("duplicate_labels",))


@case
def r04_schedule_parts_restart_numbering():
    xml = act(
        '<prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>',
        end='<schedule id="SCH1"><label>1</label><heading>Transitional</heading><schedule.provisions>'
        '<part id="SP1"><label>1</label><heading>Provisions relating to this Act as enacted</heading>'
        '<prov id="SC1-1"><label>1</label><prov.body><para><text>a</text></para></prov.body></prov></part>'
        '<part id="SP2"><label>2</label><heading>Provisions relating to Amendment Act 2023</heading>'
        '<prov id="SC2-1"><label>1</label><prov.body><para><text>b</text></para></prov.body></prov></part>'
        "</schedule.provisions></schedule>",
    )
    show_faults([parse(xml)], keys=("duplicate_labels",))


@case
def r05_two_unlabelled_schedules_share_context():
    xml = act(
        '<prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>',
        end='<schedule id="SCHA"><heading>Form</heading><schedule.provisions>'
        '<prov id="A1"><label>1</label><prov.body><para><text>a</text></para></prov.body></prov>'
        "</schedule.provisions></schedule>"
        '<schedule id="SCHB"><heading>Other form</heading><schedule.provisions>'
        '<prov id="B1"><label>1</label><prov.body><para><text>b</text></para></prov.body></prov>'
        "</schedule.provisions></schedule>",
    )
    document = parse(xml)
    print("  ctxs:", [(p["ctx"], p["id"]) for p in document["provisions"]])
    show_faults([document], keys=("duplicate_labels",))


@case
def r06_out_of_corpus_and_whole_act_and_no_document_extrefs():
    host = act(
        '<prov id="H1"><label>1</label><prov.body><para><text>'
        'See <extref href="DLM-RMA-5" document="DLM-RMA">section 5 of the Resource Management Act 1991</extref> (not in corpus), '
        '<extref href="B" document="B">the Other Act 2010</extref> (whole Act, in corpus), '
        '<extref href="B-1">section 1 of the Other Act 2010</extref> (no document attribute), and '
        '<extref href="B-1" document="B">section 1 of the Other Act 2010</extref> (resolves).'
        "</text></para></prov.body></prov>",
        ident="A",
    )
    other = act(
        '<prov id="B-1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>',
        ident="B",
        title="Other Act 2010",
    )
    show_faults([parse(host), parse(other)], keys=("dangling_refs",))
    faults = defect_lists([parse(host), parse(other)])
    if "external_unverified_refs" not in faults:
        print("  external_unverified_refs: (no such list in this version)")
        return
    unverified = faults["external_unverified_refs"]
    print(f"  external_unverified_refs: {len(unverified)}")
    for row in unverified:
        print("    ", row["target_id"], row["document"], row["reason"])


@case
def r07_refs_inside_repealed_and_not_in_force_sites():
    xml = act(
        '<prov id="S7" deletion-status="repealed"><label>7</label><prov.body><para><text>'
        'Repealed text that still cites <intref href="GONE-SECTION">section 99</intref>.'
        "</text></para></prov.body></prov>"
        '<prov id="S8" deletion-status="not-in-force"><label>8</label><prov.body><para><text>'
        'Future text that cites <intref href="S7">section 7</intref>.'
        "</text></para></prov.body></prov>"
    )
    show_faults([parse(xml)], keys=("dangling_refs", "repealed_provision_refs"))


@case
def r08_quote_attribute_zero():
    xml = act(
        '<prov id="S1" quote="0"><label>1</label><prov.body><para><text>Ordinary section.</text></para></prov.body></prov>'
        '<prov id="S2"><label>2</label><prov.body><para><text>See <intref href="S1">section 1</intref>.</text></para></prov.body></prov>'
    )
    document = parse(xml)
    print("  host provisions:", [p["id"] for p in document["provisions"]])
    print("  non-host provisions:", [(p["id"], p["block"]) for p in document["non_host_provisions"]])
    show_faults([document], keys=("dangling_refs",))


@case
def r09_empty_href_resolves_to_idless_provision():
    xml = act(
        '<prov><label>1</label><prov.body><para><text>A provision without an id.</text></para></prov.body></prov>'
        '<prov id="S2"><label>2</label><prov.body><para><text>See <intref>section 9</intref>.</text></para></prov.body></prov>'
    )
    document = parse(xml)
    resolved = resolve_instrument(document, CorpusIndex.build([document]))
    print("  int_refs:", resolved["int_refs"])
    show_faults([document], keys=("dangling_refs",))


@case
def r10_classification_heuristic():
    real_title = act('<prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>',
                     title="Synthetic Drugs (Control) Act 2030")
    print("  real Act whose title says 'Synthetic', no override ->", parse(real_title, None)["classification"])
    fixture_without_marker = act('<prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>')
    print("  synthetic fixture without the marker, no override ->", parse(fixture_without_marker, None)["classification"])
    pushed_down = (
        '<?xml version="1.0"?>\n<!-- ' + ("padding " * 120) + "-->\n<!-- SYNTHETIC fixture -->\n"
        + fixture_without_marker.split("\n", 1)[1]
    )
    print("  fixture whose SYNTHETIC comment starts after char 800 ->", parse(pushed_down, None)["classification"])


@case
def r11_mixed_corpus_report_notice():
    fake_real = parse(act('<prov id="S1"><label>1</label><prov.body><para><text>See <intref href="NOPE">s 9</intref></text></para></prov.body></prov>', ident="R"), "pco")
    synthetic = parse(act('<prov id="S1"><label>1</label><prov.body><para><text>See <intref href="NOPE2">s 9</intref></text></para></prov.body></prov>', ident="S"), "synthetic")
    report = build_report([fake_real, synthetic])
    print("  classification:", classification_of([fake_real, synthetic]))
    print("  notice:", report["notice"])
    print("  dangling rows:", [(r["instrument_id"], r["target_id"]) for r in report["dangling_refs"]])


@case
def r12_id_collisions():
    with TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        src.mkdir()
        (src / "one.xml").write_text(act('<prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>', ident="act:1"), encoding="utf-8")
        (src / "two.xml").write_text(act('<prov id="S1"><label>1</label><prov.body><para><text>y</text></para></prov.body></prov>', ident="act/1"), encoding="utf-8")
        (src / "three.xml").write_text(act('<prov id="S1"><label>1</label><prov.body><para><text>z</text></para></prov.body></prov>', ident=""), encoding="utf-8")
        (src / "four.xml").write_text(act('<prov id="S1"><label>1</label><prov.body><para><text>w</text></para></prov.body></prov>', ident=""), encoding="utf-8")
        out = Path(tmp) / "out"
        try:
            written = ingest_files([src], out)
            print("  inputs: 4 XML files; JSON paths returned:", [p.name for p in written])
        except IngestError as error:
            print("  IngestError:", str(error).replace(str(src), "<src>"))
        print("  JSON files on disk:", sorted(p.name for p in out.glob("*.json")))
    print("  module_name('DLM-1') =", module_name("DLM-1"), "; module_name('DLM1') =", module_name("DLM1"),
          "; module_name('dlm_1') =", module_name("dlm_1"))


@case
def r13_bom_and_named_entities():
    body = '<prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>'
    with TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        src.mkdir()
        (src / "bom.xml").write_bytes(b"\xef\xbb\xbf" + act(body).encode("utf-8"))
        try:
            ingest_files([src], Path(tmp) / "out")
            print("  BOM file: ingested")
        except Exception as error:  # noqa: BLE001
            print("  BOM file:", type(error).__name__, str(error)[:120])
    doctype = act(body).replace('<act id="A"', '<!DOCTYPE act SYSTEM "lenz.dtd">\n<act id="A"').replace("<text>x</text>", "<text>a&mdash;b&nbsp;c</text>")
    try:
        parse(doctype)
        print("  DOCTYPE + named entities: parsed")
    except Exception as error:  # noqa: BLE001
        print("  DOCTYPE + named entities:", type(error).__name__, str(error)[:120])
    numeric = act(body).replace("<text>x</text>", "<text>a&#8212;b&#160;c</text>")
    print("  numeric character references: parsed ->", bool(parse(numeric)))


@case
def r14_cross_document_intref_in_amending_provision():
    """An amending provision of the host that cites the amended Act's section by id.

    If PCO tags such a citation as intref (as Justice Canada sometimes did),
    it is resolved against the host and reported as a dangling host reference.
    """
    host = act(
        '<prov id="H20"><label>20</label><heading>Section 5 of Crimes Act amended</heading><prov.body>'
        '<subprov id="H20-1"><label>1</label><para><text>This section amends the Crimes Act 1961.</text></para></subprov>'
        '<subprov id="H20-2"><label>2</label><para><text>In <intref href="CRIMES-5-1">section 5(1)</intref>, replace "x" with "y".</text></para></subprov>'
        "</prov.body></prov>",
        ident="H",
    )
    crimes = act('<prov id="CRIMES-5"><label>5</label><prov.body><subprov id="CRIMES-5-1"><label>1</label><para><text>x</text></para></subprov></prov.body></prov>', ident="CRIMES", title="Crimes Act 1961")
    show_faults([parse(host), parse(crimes)], keys=("dangling_refs",))


@case
def r15_references_outside_labelled_provisions_are_dropped():
    xml = act(
        '<part id="P1"><label>1</label><heading>Part about <intref href="NOPE-PART-HEADING">section 99</intref></heading>'
        '<prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov></part>',
        end='<schedule id="SCH1"><label>1</label><heading>Table</heading><schedule.misc>'
        '<para><text>Row: <intref href="NOPE-TABLE">section 98</intref></text></para>'
        "</schedule.misc></schedule>",
    )
    document = parse(xml)
    print("  refs:", [(r["href"], r["site"], r["host"], r["block"]) for r in document["refs"]])
    show_faults([document], keys=("dangling_refs",))


@case
def r16_inline_maori_word_in_english_act():
    xml = act(
        '<prov id="S5"><label>5</label><heading>Purpose</heading><prov.body><para><text>'
        'The purpose is to protect <text xml:lang="mi-NZ">taonga</text> and <text xml:lang="mi-NZ">whānau</text>.'
        "</text></para></prov.body></prov>"
    )
    document = parse(xml)
    spans = [(p["id"], p["lang"], p["maori_spans"]) for p in document["provisions"]]
    print("  provisions (id, lang, maori_spans):", spans)
    print("  instrument would match the stub trigger 'carries mi-NZ spans':",
          any(p["maori_spans"] for p in document["provisions"]))


@case
def r17_macron_normalisation():
    nfd = unicodedata.normalize("NFD", "Te Ture Whenua Māori Act 1993")
    nfc = unicodedata.normalize("NFC", nfd)
    document = parse(act('<prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>', title=nfd))
    print("  title stored == NFC form?", document["title"] == nfc, "| stored length", len(document["title"]), "vs NFC length", len(nfc))
    defs = parse(act(
        '<prov id="S2"><label>2</label><prov.body><para><text>In this Act,—</text>'
        f'<def-para id="D1"><para><text><def-term>{nfc.split()[3]}</def-term> means x</text></para></def-para>'
        f'<def-para id="D2"><para><text><def-term>{unicodedata.normalize("NFD", nfc.split()[3])}</def-term> means y</text></para></def-para>'
        "</para></prov.body></prov>"
    ))["defs"]
    print("  defs (one term in NFC and NFD):", [ascii(term) for term in defs])


@case
def r18_deletion_status_edge_values():
    for value in ("", "expired", "spent", "inserted", "Repealed", "not-in-force", "not in force"):
        xml = act(f'<prov id="S1" deletion-status="{value}"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>')
        try:
            outcome = f"status {parse(xml)['provisions'][0]['status']}"
        except UnknownMarkup as error:  # the parser fails closed on values it has not seen
            outcome = f"refused: {error}"
        print(f"  deletion-status={value!r:16} -> {outcome}")


@case
def r19_terminated_and_stage_values():
    for attrs in (' terminated="spent"', ' terminated="expired"', ' terminated="repealed"', ' terminated=""', ""):
        xml = act('<prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>', extra_attrs=attrs)
        document = parse(xml.replace(' stage="in-force"', ' stage="reprint"'))
        print(f"  root attrs{attrs or ' (none)':22} stage=reprint -> instrument status {document['status']}")


@case
def r20_history_note_with_two_amending_acts():
    xml = act(
        '<prov id="S5"><label>5</label><prov.body><para><text>x</text></para></prov.body>'
        "<notes><history><history-note>"
        "Section 5(1): amended, on 1 July 2010, by section 4 of the First Amendment Act 2010 (2010 No 12). "
        "Section 5(2): replaced, on 1 July 2015, by section 7 of the Second Amendment Act 2015 (2015 No 33)."
        "</history-note></history></notes></prov>"
    )
    note = parse(xml)["provisions"][0]["history"][0]
    print("  parsed year/number:", note["year"], note["number"], "(the second amending Act is not recorded)")


@case
def r21_vacuous_green():
    """An Act whose references use markup the parser does not know."""
    xml = act(
        '<prov id="S1"><label>1</label><prov.body><para><text>See <link target="NOPE">section 99</link> and '
        '<intref xlink:href="NOPE2" xmlns:xlink="http://www.w3.org/1999/xlink">section 98</intref>.</text></para></prov.body></prov>'
    )
    document = parse(xml)
    print("  refs found:", [(r["kind"], r["href"]) for r in document["refs"]])
    show_faults([document], keys=("dangling_refs",))


@case
def r22_label_whitespace_variants():
    xml = act(
        '<prov id="S1"><label>12 A</label><prov.body><para><text>x</text></para></prov.body></prov>'
        '<prov id="S2"><label>12A</label><prov.body><para><text>y</text></para></prov.body></prov>'
        '<prov id="S3"><label>CB 1</label><prov.body><para><text>z</text></para></prov.body></prov>'
        '<prov id="S4"><label>CB1</label><prov.body><para><text>w</text></para></prov.body></prov>'
        '<prov id="S5"><label>12AA</label><prov.body><para><text>v</text></para></prov.body></prov>'
    )
    document = parse(xml)
    print("  labels:", [p["label"] for p in document["provisions"]])
    show_faults([document], keys=("duplicate_labels",))


@case
def r23_transitional_reference_to_repealed_section():
    xml = act(
        '<prov id="S9" deletion-status="repealed"><label>9</label><heading>Old rule</heading><prov.body><para><text>[Repealed]</text></para></prov.body></prov>',
        end='<schedule id="SCH1AA"><label>1AA</label><heading>Transitional, savings, and related provisions</heading>'
        '<schedule.provisions><prov id="T1"><label>1</label><prov.body><para><text>'
        'Section 9, as in force immediately before its repeal, continues to apply to <intref href="S9">section 9</intref> matters.'
        "</text></para></prov.body></prov></schedule.provisions></schedule>",
    )
    show_faults([parse(xml)], keys=("repealed_provision_refs",))


@case
def r24_forms_restart_paragraph_labels():
    xml = act(
        '<prov id="S1"><label>1</label><prov.body><para><text>x</text></para></prov.body></prov>',
        end='<schedule id="SCH2"><label>2</label><heading>Forms</heading><schedule.forms>'
        '<form id="F1"><heading>Form 1</heading><para><label-para id="F1-a"><label>a</label><para><text>name</text></para></label-para></para></form>'
        '<form id="F2"><heading>Form 2</heading><para><label-para id="F2-a"><label>a</label><para><text>name</text></para></label-para></para></form>'
        "</schedule.forms></schedule>",
    )
    show_faults([parse(xml)], keys=("duplicate_labels",))


def main(argv: list[str]) -> None:
    names = argv or list(CASES)
    for name in names:
        fn = CASES[name]
        print(f"== {name}: {(fn.__doc__ or '').strip().splitlines()[0] if fn.__doc__ else ''}")
        fn()


if __name__ == "__main__":
    main(sys.argv[1:])
