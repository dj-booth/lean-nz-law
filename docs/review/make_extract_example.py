"""Write tests/golden/extract/example.jsonl (format version 2) or
example-v3.jsonl (version 3): a hand-built extract of two invented files (one
read, one refused) with every record type, in canonical form and stream
order. The rows describe this invented XML:

<act id="EX1" xml:lang="en-NZ"><body id="EX2">
  <prov id="EX3"><label>1</label><prov.body><subprov><label>1</label><para><text>
    See <intref href="EX5" id="EX4">section 2</intref><struckoutwords> and
    <intref href="EX8">section 3</intref></struckoutwords>.</text></para></subprov></prov.body>
    <notes><history><history-note id="EX6">Section 1: amended, on <amendment-date>1 July
      2001</amendment-date>, by <amending-provision href="DLM9" id="EX7">section 3</amending-provision>
      of the <amending-leg>Example Amendment Act 2001</amending-leg> (2001 No 5).</history-note>
    </history></notes></prov>
  <prov id="EX5" deletion-status="repealed"><label>2</label></prov>
  <prov id="EX8" xml:lang="mi-NZ"><label>3</label><prov.body><subprov><label>1</label>
    <para xml:lang="mi-NZ"><text>...</text></para></subprov></prov.body></prov>
</body><end><signature-block><para><text>Signed:</text><label-para><label>a</label>
  <para><text>...</text></para></label-para></para></signature-block></end></act>

The struck-out reference and the signature block's paragraph are
non-operative matter (format version 2, queue 06 addendum A6 item 4).

Version 3 (queue 12) adds the target facts to the same rows: the Act is in
force (it has no date.terminated) and the refused file has no status; each
id's status and scope (the history note and its amending-provision link are
non-host text, section 2's id is repealed, the rest is live host text); and
every reference's citation_titles is [] (there is no extref). The rows are
written once, in version 3, and projected to the version asked for, so the
version 2 example is the version 3 one without the version 3 fields.

usage (repo root):
  python3 docs/review/make_extract_example.py . tests/golden/extract/example.jsonl
  python3 docs/review/make_extract_example.py . tests/golden/extract/example-v3.jsonl 3

Queue 07 item 1, queue 12. Structural checks only, not legal advice.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]) / "tools"))
from nzlaw.extract_format import VERSIONS, canonical_line, project, sort_key  # noqa: E402

VERSION = int(sys.argv[3]) if len(sys.argv) > 3 else 2
if VERSION not in VERSIONS:
    raise SystemExit(f"format version {VERSION} is not one of {list(VERSIONS)}")
A, R = "example-act.xml", "example-refused.xml"
rows = [
    {"type": "header", "format": "nzlaw-extract", "version": 3, "parser": "claude",
     "parser_revision": "sha256:example", "corpus_files": 2},
    {"type": "file", "file": A, "ordinal": 1, "work": None, "root": "act", "root_id": "EX1", "root_lang": "en-NZ",
     "lang": "en-NZ", "accepted": True, "reasons": [], "status": "in-force"},
    {"type": "file", "file": R, "ordinal": 1, "work": None, "root": "act", "root_id": "EX20", "root_lang": None,
     "lang": "en-NZ", "accepted": False, "reasons": ["unseen-markup"], "status": None},
]
for n, (ident, kind, cls, status, scope) in enumerate([
    ("EX1", "act", "target", "live", "host"), ("EX2", "body", "non-target", "live", "host"),
    ("EX3", "prov", "target", "live", "host"), ("EX4", "intref", "non-target", "live", "host"),
    ("EX6", "history-note", "non-target", "live", "non-host"),
    ("EX7", "amending-provision", "non-target", "live", "non-host"),
    ("EX5", "prov", "target", "repealed", "host"), ("EX8", "prov", "target", "live", "host"),
], 1):
    rows.append({"type": "id", "file": A, "ordinal": n, "id": ident, "kind": kind, "class": cls,
                 "status": status, "scope": scope})
for n, (ident, kind, label, path, host, status, deletion, lang) in enumerate([
    ("EX3", "prov", "1", ["1"], True, "live", None, "en-NZ"),
    (None, "subprov", "1", ["1", "1"], True, "live", None, "en-NZ"),
    ("EX5", "prov", "2", ["2"], True, "repealed", "repealed", "en-NZ"),
    ("EX8", "prov", "3", ["3"], True, "live", None, "mi-NZ"),
    (None, "subprov", "1", ["3", "1"], True, "live", None, "mi-NZ"),
    # In the signature block: non-operative.
    (None, "label-para", "a", ["a"], False, "live", None, "en-NZ"),
], 1):
    rows.append({"type": "provision", "file": A, "ordinal": n, "id": ident, "kind": kind, "label": label,
                 "path": path, "host": host, "non_operative": not host, "status": status,
                 "deletion-status": deletion, "lang": lang})
rows.append({"type": "ref", "file": A, "ordinal": 1, "kind": "intref", "ref_id": "EX4", "href": "EX5",
             "host": True, "non_operative": False, "site_id": "EX3", "site_status": "live", "citation_titles": []})
# In struck-out words: non-operative.
rows.append({"type": "ref", "file": A, "ordinal": 2, "kind": "intref", "ref_id": None, "href": "EX8",
             "host": False, "non_operative": True, "site_id": "EX3", "site_status": "live", "citation_titles": []})
# In a history note: not host, and not non-operative either.
rows.append({"type": "ref", "file": A, "ordinal": 3, "kind": "amending-provision", "ref_id": "EX7", "href": "DLM9",
             "host": False, "non_operative": False, "site_id": "EX3", "site_status": "live", "citation_titles": []})
rows.append({"type": "note", "file": A, "ordinal": 1, "id": "EX6", "provision_id": "EX3",
             "identifiers": ["Act 2001 No 5"], "titles": ["Example Amendment Act 2001"], "dates": ["1 July 2001"]})
rows.append({"type": "lang", "file": A, "ordinal": 1, "id": "EX8", "kind": "prov", "lang": "mi-NZ"})
rows.append({"type": "lang", "file": A, "ordinal": 2, "id": "EX8", "kind": "para", "lang": "mi-NZ"})
out = Path(sys.argv[2])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_bytes(b"".join(canonical_line(project(row, VERSION)) for row in sorted(rows, key=sort_key)))
print(out, len(rows), "rows, version", VERSION)
