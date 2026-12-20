"""Run the year-letter test with titles compared as before queue 10 item 4.

Review evidence for `docs/PILOT-claude.md` (queue 10 item 4, Tests): with
`names_title` comparing `name_key` (no year-letter fold), as it did before
the item, `YearLetterTests.test_the_typos_bind_and_a_real_disagreement_stays_a_mismatch`
must fail, because T1 and T3 are mismatches too.

usage (repo root), offline:
  python3 docs/review/typo_without_fold.py

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import nzlaw.chains as chains  # noqa: E402
import test_chains  # noqa: E402


def names_title_before(note: dict, title: str | None) -> bool:
    return bool(title) and chains.name_key(title) in chains.name_key(note.get("raw"))


def main() -> int:
    chains.names_title = names_title_before
    suite = unittest.TestSuite(
        [test_chains.YearLetterTests("test_the_typos_bind_and_a_real_disagreement_stays_a_mismatch")])
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    failed = not result.wasSuccessful()
    print("fails without the fold:", failed)
    return 0 if failed else 1


if __name__ == "__main__":
    sys.exit(main())
