"""Check that split check modules state the same declarations as one module.

For every instrument in a normalized folder, the part modules plus the main
module that `generate.emit_check_modules` writes must declare exactly the
definitions and theorems of the single unsplit module (`emit_check`), text
for text. Backs the pilot claim in docs/PILOT-claude.md, AUDIT-4 item 3
("ITA 101 declarations and RMA 47, identical").

usage: split_equiv.py <normalized dir>
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw import generate as G  # noqa: E402


def declarations(text):
    blocks, current = {}, None
    for line in text.splitlines():
        match = re.match(r"^(def|theorem) (\S+)", line)
        if match:
            current = match.group(2)
            blocks[current] = [line]
        elif current and line.strip():
            if line.startswith(("import ", "open ", "set_option ")):
                current = None
                continue
            blocks[current].append(line)
        elif not line.strip():
            current = None
    return {name: "\n".join(lines) for name, lines in blocks.items()}


documents = G.load_instruments(Path(sys.argv[1]))
split_count = 0
for instrument, resolved in G.prepare(documents):
    single = declarations(G.emit_check(instrument, resolved))
    modules = G.emit_check_modules(instrument, resolved)
    merged = {}
    for _, text in modules:
        for name, block in declarations(text).items():
            assert name not in merged, (instrument["id"], name)
            merged[name] = block
    assert merged == single, instrument["id"]
    if len(modules) > 1:
        split_count += 1
        print(instrument["id"], instrument["title"], [name for name, _ in modules], len(single), "declarations")
print("ok:", len(documents), "instruments,", split_count, "split; split declarations == single declarations")
