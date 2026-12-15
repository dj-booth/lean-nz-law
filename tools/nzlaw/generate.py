"""Emit Lean modules from normalized instrument JSON.

Two modules per instrument:

* ``Gen/Data/<M>.lean`` holds what the instrument is: its host reference
  targets (``provs``) in chunks of ``prov_chunk`` rows, its status and its
  defined terms. It imports nothing but ``NzLaw.Basic``.
* ``Gen/Check/<M>.lean`` holds what the instrument cites: its internal
  references and its external references into loaded instruments, both in
  chunks of ``ref_chunk``, and the theorems. It imports its own data module
  and the data module of every instrument its external references point
  into, so an external claim is checked against the target instrument's
  own rows. Check modules import data modules only, so citations in both
  directions never make an import cycle.

Each reference carries a two-level hint ``(chunk, offset)`` to the first
row with its target id; an absent target gets an out-of-range hint, so the
kernel's full search runs for exactly the absent references (AUDIT-2
item 2). Each reference chunk gets its own ``decide +kernel`` agreement
theorem; the whole-instrument fault lists then follow from
``intWith_eq_claimed`` and its external twins without a second lookup.

External references whose target id no loaded instrument carries are not
emitted: the report lists them as unverified, and the kernel claims
nothing about them.

``NzLaw/Checked.lean`` imports every check module, so ``lake build`` checks
the corpus. For a large corpus, check modules can be built one at a time
(``tools/check-shard.sh``).

A check module's peak memory grows with the number of reference chunks it
elaborates. An instrument with more than ``REF_CHUNKS_PER_MODULE`` chunks
is split (AUDIT-4 item 3): part modules ``Gen/Check/<M>/Part<k>.lean``
each hold a run of chunks and their per-chunk theorems, and are built one
process each; ``Gen/Check/<M>.lean`` imports them and derives the
whole-instrument theorems from the per-chunk ones by rewriting, exactly as
the single module does. The statements the kernel checks are the same.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from nzlaw import DISCLAIMER, MIXED_NOTE, SYNTHETIC_NOTE
from nzlaw.faults import CorpusIndex, host_targets, lean_ext_refs, lean_faults, resolve_instrument

PROV_LEAN = {
    "live": "ProvStatus.live",
    "repealed": "ProvStatus.repealed",
    "expired": "ProvStatus.expired",
    "not-in-force": "ProvStatus.notInForce",
}
INSTR_LEAN = {
    "in-force": "InstrStatus.inForce",
    "repealed": "InstrStatus.repealed",
    "not-in-force": "InstrStatus.notInForce",
}
TARGET_LEAN = {
    "live": "TargetStatus.live",
    "repealed": "TargetStatus.repealed",
    "expired": "TargetStatus.expired",
    "absent": "TargetStatus.absent",
    "not-in-force": "TargetStatus.notInForce",
}

# Rows per target chunk and references per reference chunk. A lookup walks
# at most (number of chunks + PROV_CHUNK) rows; one kernel check covers at
# most REF_CHUNK references.
PROV_CHUNK = 250
REF_CHUNK = 250
# Reference chunks per check module before the module is split into parts.
# Measured on macOS arm64 at 1177a5c: 45 chunks (Income Tax Act 2007) peak at
# 3,770 MB, 18 (RMA) at 2,166 MB, 9 at 1.3 to 1.5 GB. AUDIT-3 measured the
# 45-chunk module at 5.6 to 5.8 GB on a Linux x86 box, against a 6 GB guard.
REF_CHUNKS_PER_MODULE = 12
# List literals of a few hundred elements need more than Lean's default
# recursion depth to elaborate (review N27; pilot.patch).
OPTIONS = ["set_option maxRecDepth 1000000"]
CHECK_OPTIONS = OPTIONS + ["set_option maxHeartbeats 0"]

# (Lean name of the fault list, lean_faults key, statement template).
INT_LISTS = (
    ("int_dangling", "intWith {provs} .absent {chunks}"),
    ("int_repealed", "intWith {provs} .repealed {chunks}"),
    ("int_expired", "intWith {provs} .expired {chunks}"),
)
EXT_LISTS = (
    ("ext_dangling", "extProvWith .absent {chunks}", "extProvWith_eq_claimed"),
    ("ext_repealed", "extProvWith .repealed {chunks}", "extProvWith_eq_claimed"),
    ("ext_expired", "extProvWith .expired {chunks}", "extProvWith_eq_claimed"),
    ("ext_repealed_instr", "extInstrWith .repealed {chunks}", "extInstrWith_eq_claimed"),
)


def load_instruments(directory: Path) -> list[dict]:
    documents = []
    for path in sorted(directory.glob("*.json")):
        documents.append(json.loads(path.read_text(encoding="utf-8")))
    documents.sort(key=lambda item: item["id"])
    return documents


def module_name(instr_id: str) -> str:
    parts = re.findall(r"[A-Za-z0-9]+", instr_id)
    name = "".join(part[:1].upper() + part[1:].lower() for part in parts) or "Instr"
    if name[0].isdigit():
        name = "N" + name
    return name


def def_name(module: str) -> str:
    return module[:1].lower() + module[1:]


def lean_string(value: str) -> str:
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def _header(instruments: list[dict]) -> str:
    lines = [
        "-- Generated by tools/generate.py. Do not edit.",
        f"-- {DISCLAIMER}",
    ]
    kinds = {item["classification"] for item in instruments}
    if kinds == {"synthetic"}:
        lines.append(f"-- {SYNTHETIC_NOTE}")
    elif "synthetic" in kinds:
        lines.append(f"-- {MIXED_NOTE}")
    return "\n".join(lines) + "\n\n"


def _pairs(pairs: list[list[str]]) -> str:
    if not pairs:
        return "[]"
    body = ", ".join(
        f"({lean_string(site)}, {lean_string(target)})" for site, target in pairs
    )
    return f"[{body}]"


def _path(labels: list[str]) -> str:
    if not labels:
        return "[]"
    return "[" + ", ".join(lean_string(label) for label in labels) + "]"


def chunks(items: list, size: int) -> list[list]:
    return [items[start:start + size] for start in range(0, len(items), size)]


def hint(position: int, size: int) -> tuple[int, int]:
    """The two-level hint for a flat position. A position at or past the end
    of the rows maps to a row that does not exist, so the lookup searches."""

    return position // size, position % size


def _list_def(name: str, typ: str, lines: list[str]) -> str:
    if not lines:
        return f"def {name} : List {typ} := []\n"
    return f"def {name} : List {typ} := [\n  " + ",\n  ".join(lines) + "\n]\n"


def data_module(instr_id: str) -> str:
    return f"Gen.Data.{module_name(instr_id)}"


def check_module(instr_id: str) -> str:
    return f"Gen.Check.{module_name(instr_id)}"


def emit_data(instrument: dict, prov_chunk: int = PROV_CHUNK) -> str:
    name = def_name(module_name(instrument["id"]))
    parts: list[str] = []
    names: list[str] = []
    for number, rows in enumerate(chunks(host_targets(instrument), prov_chunk)):
        lines = [
            "Prov.mk {ctx} {path} {label} {pid} {status} {lang}".format(
                ctx=lean_string(prov["ctx"]),
                path=_path(prov["path"]),
                label=lean_string(prov["label"]),
                pid=lean_string(prov["id"]),
                status=PROV_LEAN[prov["status"]],
                lang=lean_string(prov["lang"]),
            )
            for prov in rows
        ]
        names.append(f"{name}_p{number}")
        parts.append(_list_def(names[-1], "Prov", lines))
    def_names: list[str] = []
    for number, terms in enumerate(chunks(instrument["defs"], prov_chunk)):
        def_names.append(f"{name}_d{number}")
        parts.append(_list_def(def_names[-1], "String", [lean_string(term) for term in terms]))
    return (
        "import NzLaw.Basic\n\n"
        "open NzLaw\n\n"
        + "\n".join(OPTIONS) + "\n\n"
        + "\n".join(parts) + ("\n" if parts else "")
        + f"def {name} : Instr where\n"
        f"  id := {lean_string(instrument['id'])}\n"
        f"  title := {lean_string(instrument['title'])}\n"
        f"  kind := {lean_string(instrument['kind'])}\n"
        f"  status := {INSTR_LEAN[instrument['status']]}\n"
        f"  provs := [{', '.join(names)}]\n"
        f"  defs := {' ++ '.join(def_names) if def_names else '[]'}\n"
    )


def _all_true(statement: str, whole: str, unfold: str, lemmas: list[str]) -> list[str]:
    """A whole-list ``all`` theorem from its per-chunk theorems, by rewriting
    only: the lookups are not evaluated again."""

    steps = [whole, unfold, "List.all_nil"]
    if lemmas:
        steps = [whole, unfold, "List.all_cons", "List.all_nil", "Bool.true_and"] + lemmas
    return [f"theorem {statement} := by", f"  simp only [{', '.join(steps)}]", ""]


def _ref_chunks(instrument: dict, resolved: dict, prov_chunk: int, ref_chunk: int) -> list[tuple]:
    """The reference chunks of a check module, internal first, then external:
    ``(kind, name, definition, instruments the chunk's references point into)``."""

    name = def_name(module_name(instrument["id"]))
    items: list[tuple] = []
    for number, refs in enumerate(chunks(resolved["int_refs"], ref_chunk)):
        lines = []
        for ref in refs:
            chunk, offset = hint(ref["position"], prov_chunk)
            lines.append(
                f"IntRef.mk {lean_string(ref['site'])} {lean_string(ref['target'])} {chunk} {offset} "
                f"{TARGET_LEAN[ref['status']]}"
            )
        items.append(("int", f"{name}_i{number}", _list_def(f"{name}_i{number}", "IntRef", lines), frozenset()))
    for number, refs in enumerate(chunks(lean_ext_refs(resolved), ref_chunk)):
        lines = []
        for ref in refs:
            chunk, offset = hint(ref["position"], prov_chunk)
            target = def_name(module_name(ref["instr_target"]))
            lines.append(
                f"ExtRef.mk {lean_string(ref['site'])} {target} {lean_string(ref['href'])} {chunk} {offset} "
                f"{TARGET_LEAN[ref['instr_status']]} {TARGET_LEAN[ref['prov_status']]}"
            )
        targets = frozenset(ref["instr_target"] for ref in refs) - {instrument["id"]}
        items.append(("ext", f"{name}_e{number}", _list_def(f"{name}_e{number}", "ExtRef", lines), targets))
    return items


def _chunk_theorem(provs: str, kind: str, chunk_name: str) -> list[str]:
    """One ``decide +kernel`` agreement theorem for one reference chunk."""

    if kind == "int":
        statement = f"intChunkAgrees {provs} {chunk_name} = true"
    else:
        statement = f"extChunkAgrees {chunk_name} = true"
    return [f"theorem {chunk_name}_agrees : {statement} := by", "  decide +kernel", ""]


def even_groups(items: list, limit: int) -> list[list]:
    """``items`` in order, in the fewest runs of at most ``limit`` items, with
    run lengths that differ by at most one."""

    if not items:
        return []
    count = -(-len(items) // max(limit, 1))
    base, extra = divmod(len(items), count)
    groups, start = [], 0
    for number in range(count):
        size = base + (1 if number < extra else 0)
        groups.append(items[start:start + size])
        start += size
    return groups


def check_part_module(instr_id: str, number: int) -> str:
    return f"{check_module(instr_id)}.Part{number}"


def _text(imports: list[str], body: list[str]) -> str:
    text = "\n".join(imports) + "\n\n" + "\n".join(body)
    return text if text.endswith("\n") else text + "\n"


def emit_check(
    instrument: dict,
    resolved: dict,
    prov_chunk: int = PROV_CHUNK,
    ref_chunk: int = REF_CHUNK,
) -> str:
    """The check module of an instrument in one file: references, per-chunk
    theorems, fault lists."""

    exts = lean_ext_refs(resolved)
    targets = sorted({ref["instr_target"] for ref in exts} - {instrument["id"]})
    imports = ["import NzLaw.Basic", f"import {data_module(instrument['id'])}"] + [
        f"import {data_module(target)}" for target in targets
    ]
    items = _ref_chunks(instrument, resolved, prov_chunk, ref_chunk)
    body = ["open NzLaw", "", *CHECK_OPTIONS, ""]
    body.extend(definition for _, _, definition, _ in items)
    body.extend(_whole_instrument(instrument, resolved, items, theorems=True))
    return _text(imports, body)


def emit_check_modules(
    instrument: dict,
    resolved: dict,
    prov_chunk: int = PROV_CHUNK,
    ref_chunk: int = REF_CHUNK,
    per_module: int = REF_CHUNKS_PER_MODULE,
) -> list[tuple[str, str]]:
    """``(module name, text)`` for every check module of the instrument, the
    parts first and the module that states the fault lists last.

    With at most ``per_module`` reference chunks this is ``emit_check``'s one
    module. With more, the chunks are cut into runs of at most ``per_module``
    (``even_groups``). Part ``k`` holds its run's chunk definitions and their
    ``decide +kernel`` theorems, and imports the data modules its external
    references point into. The last module imports every part; its
    whole-instrument theorems are proved by rewriting with the parts'
    chunk theorems, so the kernel evaluates no lookup there.
    """

    items = _ref_chunks(instrument, resolved, prov_chunk, ref_chunk)
    main = check_module(instrument["id"])
    if len(items) <= per_module:
        return [(main, emit_check(instrument, resolved, prov_chunk, ref_chunk))]
    name = def_name(module_name(instrument["id"]))
    provs = f"{name}.provs"
    own = f"import {data_module(instrument['id'])}"
    modules: list[tuple[str, str]] = []
    for number, group in enumerate(even_groups(items, per_module)):
        targets = sorted(frozenset().union(*(chunk_targets for _, _, _, chunk_targets in group)))
        imports = ["import NzLaw.Basic", own] + [f"import {data_module(target)}" for target in targets]
        body = ["open NzLaw", "", *CHECK_OPTIONS, ""]
        body.extend(definition for _, _, definition, _ in group)
        for kind, chunk_name, _, _ in group:
            body.extend(_chunk_theorem(provs, kind, chunk_name))
        modules.append((check_part_module(instrument["id"], number), _text(imports, body)))
    imports = ["import NzLaw.Basic", own] + [f"import {part}" for part, _ in modules]
    body = ["open NzLaw", "", *CHECK_OPTIONS, ""]
    body.extend(_whole_instrument(instrument, resolved, items, theorems=False))
    modules.append((main, _text(imports, body)))
    return modules


def _whole_instrument(instrument: dict, resolved: dict, items: list[tuple], theorems: bool) -> list[str]:
    """The lists of chunks, the per-chunk theorems (when ``theorems``; a
    split module's parts hold them), the whole-instrument agreement theorems
    and the fault lists."""

    name = def_name(module_name(instrument["id"]))
    int_names = [chunk_name for kind, chunk_name, _, _ in items if kind == "int"]
    ext_names = [chunk_name for kind, chunk_name, _, _ in items if kind == "ext"]
    body = [
        f"def {name}_ints : List (List IntRef) := [{', '.join(int_names)}]",
        f"def {name}_exts : List (List ExtRef) := [{', '.join(ext_names)}]",
        "",
    ]
    provs = f"{name}.provs"
    if theorems:
        for kind, chunk_name, _, _ in items:
            body.extend(_chunk_theorem(provs, kind, chunk_name))
    body.extend(_all_true(
        f"{name}_int_agrees : intAgrees {provs} {name}_ints = true",
        "intAgrees", f"{name}_ints", [f"{chunk_name}_agrees" for chunk_name in int_names],
    ))
    body.extend(_all_true(
        f"{name}_ext_agrees : extAgrees {name}_exts = true",
        "extAgrees", f"{name}_exts", [f"{chunk_name}_agrees" for chunk_name in ext_names],
    ))

    faults = lean_faults(resolved)
    for key, template in INT_LISTS:
        statement = template.format(provs=provs, chunks=f"{name}_ints")
        body.extend([
            f"theorem {name}_{key} :",
            f"    {statement} = {_pairs(faults[key])} := by",
            f"  rw [intWith_eq_claimed {name}_int_agrees]",
            "  decide +kernel",
            "",
        ])
    for key, template, lemma in EXT_LISTS:
        statement = template.format(chunks=f"{name}_exts")
        body.extend([
            f"theorem {name}_{key} :",
            f"    {statement} = {_pairs(faults[key])} := by",
            f"  rw [{lemma} {name}_ext_agrees]",
            "  decide +kernel",
            "",
        ])
    return body


class GenerateError(Exception):
    """The corpus cannot be emitted without losing an instrument."""


def check_unique_names(instruments: list[dict]) -> None:
    """Refuse a corpus where two instruments share an id or a Lean module.

    ``module_name`` keeps only letters and digits and folds case, so
    ``DLM-1``, ``DLM1`` and ``dlm_1`` are all ``Dlm1``. Two instruments
    with one module name would overwrite one file, and a check module would
    check one instrument's claims against the other's data.
    """

    seen_ids: set[str] = set()
    seen_modules: dict[str, str] = {}
    for instrument in instruments:
        ident = instrument["id"]
        if ident in seen_ids:
            raise GenerateError(f"two instruments have the id {ident!r}")
        seen_ids.add(ident)
        module = module_name(ident)
        if module in seen_modules:
            other = seen_modules[module]
            raise GenerateError(
                f"instrument ids {ident!r} and {other!r} both map to the Lean module {module}"
            )
        seen_modules[module] = ident


def prepare(instruments: list[dict], corpus=None) -> list[tuple[dict, dict]]:
    """Resolve every instrument against the same index the report uses, so
    the claims the kernel checks are the claims the report lists. Pass the
    report's full-corpus id index as ``corpus`` when it used one."""

    index = CorpusIndex.build(instruments, corpus)
    return [(instrument, resolve_instrument(instrument, index)) for instrument in instruments]


def generate(
    instruments: list[dict],
    out_root: Path,
    prov_chunk: int = PROV_CHUNK,
    ref_chunk: int = REF_CHUNK,
    corpus=None,
    per_module: int = REF_CHUNKS_PER_MODULE,
) -> list[Path]:
    """Write ``Gen/Data``, ``Gen/Check`` and ``NzLaw/Checked.lean``.

    ``out_root`` is the repository root (the directory that contains ``NzLaw``
    and ``Gen``). Existing generated Lean files under ``Gen`` are replaced,
    the part modules of split check modules included.
    """

    check_unique_names(instruments)
    out_root = Path(out_root)
    gen = out_root / "Gen"
    nz = out_root / "NzLaw"
    for directory in (gen / "Data", gen / "Check", nz):
        directory.mkdir(parents=True, exist_ok=True)
    for stale in gen.rglob("*.lean"):
        stale.unlink()
    for folder in sorted((path for path in gen.rglob("*") if path.is_dir()), key=lambda path: -len(path.parts)):
        if folder not in (gen / "Data", gen / "Check") and not any(folder.iterdir()):
            folder.rmdir()

    written = []
    check_modules = []
    for instrument, resolved in prepare(instruments, corpus):
        module = module_name(instrument["id"])
        data = gen / "Data" / f"{module}.lean"
        data.write_text(_header([instrument]) + emit_data(instrument, prov_chunk), encoding="utf-8")
        written.append(data)
        for lean_module, text in emit_check_modules(instrument, resolved, prov_chunk, ref_chunk, per_module):
            path = out_root.joinpath(*lean_module.split(".")).with_suffix(".lean")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_header([instrument]) + text, encoding="utf-8")
            written.append(path)
        check_modules.append(check_module(instrument["id"]))

    imports = "\n".join(f"import {module}" for module in sorted(check_modules))
    checked = nz / "Checked.lean"
    checked.write_text(_header(instruments) + (imports + "\n" if imports else ""), encoding="utf-8")
    written.append(checked)
    return written
