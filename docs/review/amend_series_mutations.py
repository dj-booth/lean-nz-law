"""Queue 06 item 5: switch each new amendment-link rule off and show which tests fail.

Review evidence for `docs/PILOT-claude.md`, queue 06 item 5. Three
mutations, each patched in memory (no file is changed), then the link and
chain tests are run:

1. ``plain-numbers``: `note_identifiers` reads "(1996 No 1 (P))" and
   "(2001 No 2 (L))" as nothing, as before item 5;
2. ``strip-letter``: it reads them as the public "Act 1996 No 1", the
   mistake the brief rules out;
3. ``no-variant``: `act_form_variant` is always false, so "(2005 No 171)"
   in a regulation's note is a mismatch again.

usage (repo root), offline: python3 docs/review/amend_series_mutations.py

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import io
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import nzlaw.chains  # noqa: E402
import nzlaw.corpus  # noqa: E402
import nzlaw.faults  # noqa: E402
import nzlaw.parse_xml as parse_xml  # noqa: E402

TESTS = (
    "test_links.LinkTests.test_local_and_private_act_numbers_keep_their_series",
    "test_links.LinkTests.test_an_act_form_number_in_a_regulation_is_a_format_variant",
    "test_links.LinkTests.test_sl_links_resolve_mismatch_dangle_or_point_nowhere",
    "test_links.LinkTests.test_sl_identifiers_name_secondary_legislation",
    "test_chains.ChainTests.test_an_act_form_number_in_a_regulation_finds_the_regulation",
)
ORIGINAL = parse_xml.note_identifiers


def plain_numbers(text: str) -> list[str]:
    return [name for name in ORIGINAL(text) if not name.endswith(("(L)", "(P)"))]


def strip_letter(text: str) -> list[str]:
    return ORIGINAL(re.sub(r"\s*\([LP]\)\)", ")", text))


def run(name: str, patches: list[tuple[object, str, object]]) -> list[str]:
    saved = [(owner, attr, getattr(owner, attr)) for owner, attr, _ in patches]
    for owner, attr, value in patches:
        setattr(owner, attr, value)
    try:
        suite = unittest.defaultTestLoader.loadTestsFromNames(TESTS)
        result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    finally:
        for owner, attr, value in saved:
            setattr(owner, attr, value)
    failed = sorted({re.search(r"\.(test_\w+)", test.id()).group(1) for test, _ in result.failures + result.errors})
    print(f"{name}: ran {result.testsRun}, failed {len(failed)}")
    for test in failed:
        print(f"   {test}")
    return failed


def main() -> None:
    identifiers = lambda f: [(parse_xml, "note_identifiers", f), (nzlaw.corpus, "note_identifiers", f),  # noqa: E731
                             (nzlaw.chains, "note_identifiers", f)]
    never = lambda *args: False  # noqa: E731
    clean = run("unpatched", [])
    plain = run("plain-numbers", identifiers(plain_numbers))
    strip = run("strip-letter", identifiers(strip_letter))
    variant = run("no-variant", [(nzlaw.faults, "act_form_variant", never), (nzlaw.chains, "act_form_variant", never)])
    ok = not clean and plain and strip and variant
    print("every mutation is caught" if ok else "NOT every mutation is caught")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
