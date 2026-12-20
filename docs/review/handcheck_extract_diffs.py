#!/usr/bin/env python3
"""Print the raw-XML context of the 26 hand-checked differences between
Astra's and Claude's extracts (queue 07 item 3; docs/review/EXTRACT-COMPARE.md).

  python3 docs/review/handcheck_extract_diffs.py CORPUS_XML_DIR

Each case runs docs/review/xml_context.py, a plain scan of the file's tags
(no XML library, neither parser's code), at the element the difference row
names. The case list gives the class, the file, how the element is found and
what the two extracts say; the table in EXTRACT-COMPARE.md gives what the XML
shows and which reading the spec gives.

Structural checks only, not legal advice.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import xml_context  # noqa: E402

ACT = "act-public/"
SL = "secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_"
MI = r'<[A-Za-z][^>]*\sxml:lang="mi-NZ"'
REF = r"<(intref|extref|leg-title|amending-provision|term|pageref|atidlm:link)[\s>/]"
# (number, class, file, pattern, --after, --nth, astra, claude)
CASES = [
    (1, "lang id differs", ACT + "act_public_2015_76_en_2022-04-12.xml", MI, None, 60, "null", "DLM6055892"),
    (2, "lang id differs", ACT + "act_public_2026_58_en_2026-09-11B.xml", MI, None, 39, "null", "LMS1598827"),
    (3, "provision host differs", SL + "2000_210_en_2025-03-30.xml", 'id="DLM6358942"', None, 1, "false", "true"),
    (4, "provision host differs", ACT + "act_public_1996_37_en_2022-12-15.xml", r"<label[^>]*>6\.</label>",
     "DLM2210495", 1, "false", "true"),
    (5, "provision host differs", SL + "2009_282_en_2026-01-01.xml", r"<label[^>]*>2</label>", "DLM2375745", 1,
     "false", "true"),
    (6, "provision host differs", ACT + "act_public_2004_90_en_2026-02-17.xml", 'skeleton="yes"', "DLM317970", 1,
     "false", "true"),
    (7, "provision path differs", ACT + "act_public_2022_16_en_2022-04-20.xml", r"<label[^>]*>5</label>",
     "LMS654914", 1, '["4","19","5"]', '["19","5"]'),
    (8, "provision path differs", ACT + "act_public_2021_42_en_2021-11-02.xml", r"<label[^>]*>6</label>",
     "LMS558223", 1, '["4","7","6"]', '["7","6"]'),
    (9, "ref host differs", ACT + "act_public_1996_37_en_2022-12-15.xml", 'id="DLM3060774"', None, 1, "false",
     "true"),
    (10, "ref host differs", SL + "2026_237_en_2026-08-24.xml", 'id="LMS1654651"', None, 1, "false", "true"),
    (11, "ref host differs", SL + "2003_153_en_2026-10-23.xml", 'id="DLM7476831"', None, 1, "false", "true"),
    (12, "ref host differs", ACT + "act_public_2000_48_en_2023-06-15.xml", 'id="DLM2086080"', None, 1, "false",
     "true"),
    (13, "ref extra", SL + "2016_225_en_2026-09-04.xml", r"<quote\.in ", None, 1, "(no row)",
     "quote.in, host false, site DLM6953109"),
    (14, "ref site_id differs", SL + "1995_183_en_2024-12-15.xml", 'id="DLM1811800"', None, 1, "DLM204032",
     "DLM204029"),
    (15, "ref site_id differs", SL + "2002_377_en_2002-11-22.xml", 'href="DLM195466"', None, 1, "DLM170189",
     "DLM170188"),
    (16, "ref site_id differs", ACT + "act_public_1935_34_en_2021-10-28.xml", 'id="DLM5208784"', None, 1,
     "DLM1127905", "DLM219026"),
    (17, "ref site_id differs", ACT + "act_public_1996_88_en_2026-10-01.xml", 'id="LMS563182"', None, 1,
     "LMS697149", "DLM394191"),
    (18, "ref site_id differs", SL + "2017_62_en_2017-04-10.xml", 'href="DLM6732996"', "DLM7187315", 1,
     "DLM7187315", "DLM7187300"),
    (19, "ref site_id differs", ACT + "act_public_1989_103_en_2007-09-03.xml", 'targetXmlId="DLM327381"', None, 1,
     "DLM192800", "DLM192397"),
    (20, "ref site_id differs", ACT + "act_public_2019_50_en_2021-10-28.xml", '<extref href="LMS23706"', None, 1,
     "null", "LMS169171"),
    (21, "ref site_id differs", SL + "2008_310_en_2021-01-30.xml", 'id="DLM7189228"', None, 1, "null",
     "DLM1597952"),
    (22, "ref site_id differs", SL + "2000_17_en_2007-09-03.xml", 'targetXmlId="DLM264201"', "DLM3161", 1, "null",
     "DLM3161"),
    (23, "ref site_id differs", ACT + "act_public_2016_33_en_2022-04-12.xml", 'id="DLM6896214"', None, 1, "null",
     "DLM6491624"),
    (24, "ref site_id differs", ACT + "act_public_1908_15_en_2017-03-01.xml", REF, None, 49, "null", "DLM137810"),
    (25, "ref site_id differs", SL + "2025_294_en_2025-12-01.xml", 'id="LMS1553634"', None, 1, "null",
     "LMS1553624"),
    (26, "ref site_id differs", ACT + "act_public_1989_24_en_2026-10-24B.xml", 'id="LMS225836"', None, 1, "null",
     "LMS222717"),
]


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    corpus = Path(argv[0])
    failed = 0
    for number, cls, name, pattern, after, nth, astra, claude in CASES:
        print(f"== {number}. {cls}: {name.split('/')[-1]} (astra {astra}; claude {claude})")
        args = [str(corpus / name), pattern, "--nth", str(nth), "--chars", "90"]
        if after:
            args += ["--after", after]
        failed += xml_context.main(args) != 0
        print()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
