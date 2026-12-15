"""M13 on real data: point one Crimes Act history note's amending-provision
link at a fresh id, with the full corpus index, and compare amendment faults.
Scratch, run 5. usage: m13_real.py <repo> <crimes xml> <corpus index> <work>

Committed unchanged from work2/run5/m13_real.py (queue 05 item 0).
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

repo, src, index, work = map(Path, sys.argv[1:5])


def run(tree, name):
    folder = work / name
    shutil.rmtree(folder, ignore_errors=True)
    (folder / "xml").mkdir(parents=True)
    tree.write(folder / "xml" / src.name, encoding="utf-8", xml_declaration=True)
    subprocess.run([sys.executable, "tools/ingest.py", str(folder / "xml"), "-o", str(folder / "norm"),
                    "--classification", "pco"], cwd=repo, check=True, capture_output=True)
    subprocess.run([sys.executable, "tools/report.py", str(folder / "norm"), "-o", str(folder / "rep"),
                    "--corpus-index", str(index)], cwd=repo, check=True, capture_output=True)
    return json.loads((folder / "rep" / "report.json").read_text())


tree = ET.parse(src)
base = run(tree, "base")
changed = []
for note in tree.getroot().iter("history-note"):
    text = " ".join("".join(note.itertext()).split())
    if "(2019 No 4)" in text:
        for link in note.iter("amending-provision"):
            changed.append((link.get("href"), text[:140]))
            link.set("href", "LMS999999991")
            break
        break
mutant = run(tree, "m13")
print("changed:", changed)
print("base amendment_faults", len(base["amendment_faults"]), base["amendment_chains"]["outcomes"])
print("m13  amendment_faults", len(mutant["amendment_faults"]), mutant["amendment_chains"]["outcomes"])
new = [row for row in mutant["amendment_faults"] if row["target_id"] == "LMS999999991"]
print(new)
