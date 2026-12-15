"""Adversarial title and numbering controls for hash-verified Claude archives."""
import re
import shutil
import tempfile
from pathlib import Path

from mutation.review import instrument, numbering_probes, provision, scenario
from verify.review import python


def title_probes(tree, folder):
    def work(n, title):
        return f'<act id="DLM{n}"><cover><title>{title}</title></cover><body/></act>'

    def check(names, others):
        legs = "".join(f"<amending-leg>{name}</amending-leg>" for name in names)
        note = f'<history-note id="DLM12"><amending-provision href="DLM99"/>{legs}</history-note>'
        host = instrument(1, provision(11, body=f"<notes><history>{note}</history></notes>"))
        report = scenario(tree, folder, [host], others)
        return report["amendment_chains"]["named_by"]

    first = work(2, "First Act")
    results = dict(unique=check(["First Act"], [first]),
                   two_titles=check(["First Act", "Second Act"], [first, work(3, "Second Act")]),
                   shared_title=check(["First Act"], [first, work(3, "First Act")]))
    for key, counts in results.items():
        if sum(counts.values()) != 1 or counts["amending-leg title" if key == "unique" else "nothing"] != 1:
            raise ValueError(f"Unexpected title decision for {key}: {counts}")
    return results


def scope_control(tree):
    """Flatten the reported numbering scope only inside a disposable copy."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name in ("tests", "tools"):
            shutil.copytree(tree / name, folder / name)
        parser = folder / "tools/nzlaw/parse_xml.py"
        before = parser.read_text()
        field = '"scope": list(scope),'
        if before.count(field) != 1:
            raise ValueError("Unexpected scope definition")
        parser.write_text(before.replace(field, '"scope": list(path),'))
        test = "test_parse.ParseTests.test_astra_m35_to_m50_numbering_scope_controls"
        log = python(folder, "-m", "unittest", "discover", "-s", "tests", "-p", "test_parse.py",
                     "-k", test, success=False)
        failures = re.findall(r"^FAIL: .*probe='(M\d+)'", log, re.M)
        ours = [r[0] for r in numbering_probes(folder, folder) if r[4]]
        if (failures != ours or ours != [f"M{i}" for i in range(35, 46, 2)]
                or "FAILED (failures=6)" not in log):
            raise ValueError(f"Scope removal disagrees: {ours}, {failures}, {log[-240:]}")
        return dict(claude_failed=failures, astra_failed=ours, unaffected=16-len(ours))
