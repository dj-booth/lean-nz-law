"""Feed false claims through the Lean generator and check that the kernel rejects them.

Backlog B1(f), brief 2 item 1's last mutation: "a false 'absent' claim fed
to the Lean generator". The generator writes the statuses Python resolved
into a check module, and the kernel recomputes each one from the target
rows in the data module (`intChunkAgrees`, `extChunkAgrees`). This script
plays a resolver bug: it changes one resolved status (or one fault list, or
one position hint) before the check module is written, compiles that module
with `lean`, and records whether the kernel accepted it.

usage (repo root):
  python3 docs/review/forged_claims.py WORK OUT_JSON [--instrument ID ...]

WORK is a `docs/review/bench_pilot.py` work directory whose data modules are
already compiled (its `norm/` and `proj/`). The instrument (default
DLM58316, the Employment Relations Act 2000: the pilot's one absent
internal claim is there) must have one check module, not Parts. A case
whose kind of claim the instrument lacks is reported as not applicable. Each
forgery is its own `lean` process, one at a time, in WORK/forged/.
`tests/test_forged_claims.py` runs the same forgeries on the synthetic
fixtures.

What it cannot show: a claim the generator leaves out is not a claim, so
the kernel cannot reject its absence (that every host reference is listed is
tested in Python, `test_chunks_cover_every_item_once_and_hints_point_at_the_row`),
and an external reference wrongly called unverified (instrument "absent") is
not a Lean claim either (`statuses_agree` checks it in Python).

Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw import generate as G  # noqa: E402
from nzlaw.faults import lean_ext_refs  # noqa: E402

FAR = 10**6  # a position past the end of any instrument's rows


def _first(refs: list[dict], **want) -> int | None:
    for number, ref in enumerate(refs):
        if all(ref.get(key) == value for key, value in want.items()):
            return number
    return None


def forgeries(instrument: dict, resolved: dict) -> list[dict]:
    """The cases: ``{"case", "what", "expect", "resolved" or "edit", "ref"}``.

    ``expect`` is ``"rejected"`` for a forgery and ``"accepted"`` for a
    control. A case with ``edit`` changes the module text after generation.
    """

    cases = [{"case": "C1", "what": "honest module (control)", "expect": "accepted", "resolved": resolved,
              "ref": None}]
    ints = resolved["int_refs"]
    exts = lean_ext_refs(resolved)

    def int_case(case: str, what: str, expect: str, number: int | None, **change) -> None:
        if number is None:
            cases.append({"case": case, "what": what, "expect": "n/a", "resolved": None, "ref": None})
            return
        forged = copy.deepcopy(resolved)
        ref = forged["int_refs"][number]
        before = {key: ref[key] for key in change}
        ref.update(change)
        cases.append({"case": case, "what": what, "expect": expect, "resolved": forged,
                      "ref": {"kind": "int", "site": ref["site"], "target": ref["target"],
                              "before": before, "after": change}})

    def ext_case(case: str, what: str, number: int | None, **change) -> None:
        if number is None:
            cases.append({"case": case, "what": what, "expect": "n/a", "resolved": None, "ref": None})
            return
        forged = copy.deepcopy(resolved)
        # lean_ext_refs keeps the order of resolved["ext_refs"]; find the same
        # dict there by identity of position in the filtered list.
        claims = [ref for ref in forged["ext_refs"] if ref["instr_status"] != "absent"]
        ref = claims[number]
        before = {key: ref[key] for key in change}
        ref.update(change)
        cases.append({"case": case, "what": what, "expect": "rejected", "resolved": forged,
                      "ref": {"kind": "ext", "site": ref["site"], "target": ref["href"],
                              "instrument": ref["instr_target"], "before": before, "after": change}})

    live = _first(ints, status="live")
    int_case("C2", "wrong position hint, true status (control: hints are advisory)", "accepted",
             live, position=(ints[live]["position"] + 1) if live is not None else 0)
    int_case("F1", "live target claimed absent (false dangling)", "rejected", live, status="absent")
    int_case("F2", "absent target claimed live (dangling hidden)", "rejected",
             _first(ints, status="absent"), status="live")
    int_case("F3", "live target claimed repealed", "rejected", live, status="repealed")
    int_case("F4", "repealed target claimed live (repeal hidden)", "rejected",
             _first(ints, status="repealed"), status="live")
    int_case("F5", "expired target claimed live", "rejected", _first(ints, status="expired"), status="live")
    int_case("F6", "AUDIT-1 A7 probe: live target claimed absent at an out-of-range position", "rejected",
             live, status="absent", position=FAR)
    ext_case("F7", "external: live target claimed absent", _first(exts, prov_status="live"), prov_status="absent")
    ext_case("F8", "external: repealed target claimed live", _first(exts, prov_status="repealed"),
             prov_status="live")
    ext_case("F9", "external: live instrument claimed repealed", _first(exts, instr_status="live"),
             instr_status="repealed")
    # F10: honest claims, but the stated dangling list is changed: a row is
    # dropped when there is one, else a made-up row is added.
    cases.append({"case": "F10", "what": "honest claims, wrong internal dangling list in the theorem statement",
                  "expect": "rejected", "resolved": resolved, "edit": "int_dangling", "ref": None})
    return cases


def module_text(instrument: dict, resolved: dict, edit: str | None = None) -> str:
    modules = G.emit_check_modules(instrument, resolved)
    if len(modules) != 1:
        raise SystemExit(f"{instrument['id']} has a split check module; pick an instrument with one module")
    text = G._header([instrument]) + modules[0][1]
    if edit == "int_dangling":
        name = G.def_name(G.module_name(instrument["id"]))
        pattern = re.compile(rf"(theorem {re.escape(name)}_int_dangling :\n    .*? = )(\[.*?\])( := by)", re.DOTALL)
        match = pattern.search(text)
        if match is None:
            raise SystemExit("no int_dangling theorem")
        listed = match.group(2)
        if listed == "[]":
            changed = '[("forged", "FORGED")]'
        else:
            # Drop the first row.
            rows = re.findall(r'\("[^"]*", "[^"]*"\)', listed)
            changed = "[" + ", ".join(rows[1:]) + "]"
        text = text[:match.start(2)] + changed + text[match.end(2):]
    return text


def theorem_at(text: str, line: int) -> str | None:
    """The name of the theorem whose statement or proof holds ``line`` (1-based)."""

    name = None
    for number, row in enumerate(text.splitlines(), 1):
        if number > line:
            break
        found = re.match(r"theorem (\S+)", row)
        if found:
            name = found.group(1)
    return name


def compile_text(text: str, path: Path, proj: Path) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    start = time.time()
    done = subprocess.run(["lake", "env", "lean", str(path)], cwd=proj, capture_output=True, text=True)
    output = done.stdout + done.stderr
    errors = re.findall(rf"{re.escape(str(path))}:(\d+):\d+: error: (.*)", output)
    first = errors[0] if errors else None
    return {
        "rc": done.returncode,
        "wall_s": round(time.time() - start, 1),
        "errors": len(errors),
        "first_error_line": int(first[0]) if first else None,
        "first_error": first[1][:160] if first else None,
        "rejected_at": theorem_at(text, int(first[0])) if first else None,
    }


def run(instrument: dict, resolved: dict, proj: Path, out_dir: Path) -> list[dict]:
    rows = []
    for case in forgeries(instrument, resolved):
        row = {key: case[key] for key in ("case", "what", "expect", "ref")}
        if case["resolved"] is None:
            row.update({"result": "not applicable: no such claim in this instrument"})
            rows.append(row)
            continue
        text = module_text(instrument, case["resolved"], case.get("edit"))
        result = compile_text(text, out_dir / f"{case['case']}.lean", proj)
        row.update(result)
        row["result"] = "accepted" if result["rc"] == 0 else "rejected"
        row["as_expected"] = row["result"] == case["expect"]
        rows.append(row)
    return rows


def table(rows: list[dict]) -> str:
    lines = ["| Case | What | Expect | Result | Rejected at |", "|---|---|---|---|---|"]
    for row in rows:
        lines.append(f"| {row['case']} | {row['what']} | {row['expect']} | {row['result']} | "
                     f"{row.get('rejected_at') or '—'} |")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("work", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--instrument", action="append",
                        help="instrument id; repeat for several (default DLM58316)")
    args = parser.parse_args()
    wanted = args.instrument or ["DLM58316"]
    work = args.work.resolve()
    documents = G.load_instruments(work / "norm")
    prepared = {instrument["id"]: (instrument, resolved) for instrument, resolved in G.prepare(documents)}
    runs, ok = [], True
    for ident in wanted:
        instrument, resolved = prepared[ident]
        rows = run(instrument, resolved, work / "proj", work / "forged" / ident)
        runs.append({
            "instrument": {"id": instrument["id"], "title": instrument["title"],
                           "int_claims": len(resolved["int_refs"]), "ext_claims": len(lean_ext_refs(resolved))},
            "cases": rows,
            "forgeries_rejected": sum(1 for r in rows if r["expect"] == "rejected" and r.get("result") == "rejected"),
            "forgeries_run": sum(1 for r in rows if r["expect"] == "rejected"),
            "controls_accepted": sum(1 for r in rows if r["expect"] == "accepted" and r.get("result") == "accepted"),
            "controls_run": sum(1 for r in rows if r["expect"] == "accepted"),
        })
        print(f"{instrument['title']} ({ident})")
        print(table(rows))
        print(f"forgeries rejected {runs[-1]['forgeries_rejected']}/{runs[-1]['forgeries_run']}, "
              f"controls accepted {runs[-1]['controls_accepted']}/{runs[-1]['controls_run']}\n")
        ok = ok and all(row.get("as_expected", True) for row in rows)
    cases = sorted({row["case"] for one in runs for row in one["cases"]}, key=lambda c: (c[0], int(c[1:])))
    summary = {
        "notice": "Structural checks only, not legal advice.",
        "command": "python3 docs/review/forged_claims.py WORK OUT " + " ".join(f"--instrument {i}" for i in wanted),
        "runs": runs,
        "by_case": {case: sorted({row["result"] for one in runs for row in one["cases"] if row["case"] == case})
                    for case in cases},
    }
    args.out.write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
