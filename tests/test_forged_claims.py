"""Backlog B1(f): a false claim fed through the Lean generator is rejected by the kernel.

The forgeries are docs/review/forged_claims.py's, on the synthetic host
fixture: each changes one resolved status (or the stated dangling list)
before the check module is written, and `lean` must reject the module. The
honest module and a wrong position hint with the true status must be
accepted. Needs `lake` and the built data modules (`lake build`); skipped
otherwise.

Structural checks only, not legal advice.
"""

from __future__ import annotations

import shutil
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "docs" / "review"))

import forged_claims as F  # noqa: E402
from nzlaw import generate as G  # noqa: E402

BUILT = ROOT / ".lake" / "build" / "lib" / "lean" / "Gen" / "Data"
READY = shutil.which("lake") is not None and all(
    (BUILT / f"{name}.olean").exists() for name in ("DlmSynHost", "DlmSynOther", "DlmSynRepealed"))


@unittest.skipUnless(READY, "needs lake and the built synthetic data modules (run lake build)")
class ForgedClaimTests(unittest.TestCase):
    def test_kernel_rejects_every_forged_claim_and_accepts_the_controls(self):
        documents = G.load_instruments(ROOT / "fixtures" / "synthetic" / "normalized")
        prepared = {instrument["id"]: (instrument, resolved) for instrument, resolved in G.prepare(documents)}
        instrument, resolved = prepared["DLM-SYN-HOST"]
        with TemporaryDirectory() as tmp:
            rows = F.run(instrument, resolved, ROOT, Path(tmp))
        results = {row["case"]: row["result"] for row in rows}
        self.assertEqual(results, {
            "C1": "accepted", "C2": "accepted",
            "F1": "rejected", "F2": "rejected", "F3": "rejected", "F4": "rejected",
            "F5": "not applicable: no such claim in this instrument",
            "F6": "rejected", "F7": "rejected", "F8": "rejected", "F9": "rejected", "F10": "rejected",
        })
        # Each forgery is rejected where it was made: at the agreement theorem
        # of the chunk that holds the forged claim, or at the forged list.
        where = {row["case"]: row.get("rejected_at") for row in rows}
        self.assertEqual(where["F1"], "dlmSynHost_i0_agrees")
        self.assertEqual(where["F7"], "dlmSynHost_e0_agrees")
        self.assertEqual(where["F10"], "dlmSynHost_int_dangling")
        self.assertTrue(all(row.get("as_expected", True) for row in rows))

    def test_the_honest_text_is_the_committed_check_module(self):
        # The forgeries start from exactly what the generator commits, so a
        # rejection is the forged claim's doing, not a difference in setup.
        documents = G.load_instruments(ROOT / "fixtures" / "synthetic" / "normalized")
        prepared = {instrument["id"]: (instrument, resolved) for instrument, resolved in G.prepare(documents)}
        instrument, resolved = prepared["DLM-SYN-HOST"]
        committed = (ROOT / "Gen" / "Check" / "DlmSynHost.lean").read_text(encoding="utf-8")
        self.assertEqual(F.module_text(instrument, resolved), committed)


if __name__ == "__main__":
    unittest.main()
