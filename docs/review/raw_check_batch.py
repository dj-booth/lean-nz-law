#!/usr/bin/env python3
"""Scratch: run raw_check.py on a fixed sample of the 35 newly repealed rows (AUDIT-3 item 1).

Committed from work2/run4/raw_check_batch.py in queue 05 item 0, as it was run for AUDIT-3 item 1.
Hardcoded paths are now relative to this file or to the home directory.
It measured the code of that time and was not re-run at a later commit.
"""
import subprocess
import sys
from pathlib import Path

P = Path.home() / "lean-nz-law-context" / "pilot" / "xml"
HERE = Path(__file__).resolve().parent
ITA = P / "act_public_2007_97_en_2026-09-04.xml"
CASES = [
    ("#0 ITA sch1 head1 'CS 1'", ITA, 53471, "DLM1512902"),
    ("#8 ITA sch1 head1 'OE 7'", ITA, 53500, "DLM1519200"),
    ("#15 ITA sch15 empowering-prov 's DH 5'", ITA, 53759, "LMS675456"),
    ("#21 ITA sch28 empowering-prov 'RD 66'", ITA, 53932, "DLM1520164"),
    ("#22 ITA sch51 entry 'LC 9(2)'", ITA, 55429, "DLM1517991"),
    ("#23 ITA sch52 entry 'RD 66(3)-(7), (13)'", ITA, 55463, "DLM1520164"),
    ("#25 LGA sch10 empowering-prov '85(2)'", P / "act_public_2002_84_en_2026-11-01.xml", 3547, "DLM172332"),
    ("#27 Electoral sch1 empowering-prov 's 14'", P / "act_public_1993_87_en_2026-01-01.xml", 3185, "DLM308151"),
    ("#30 Crimes sch1 empowering-prov 's 14(4)'", P / "act_public_1961_43_en_2026-09-23.xml", 1430, "DLM328059"),
    ("#33 Privacy sch7 empowering-prov 's 190'", P / "act_public_2020_31_en_2026-10-08.xml", 1231, "LMS23664"),
]
only = set(sys.argv[1:])
for name, path, index, target in CASES:
    if only and name.split()[0] not in only:
        continue
    print("=" * 30, name)
    out = subprocess.run([sys.executable, str(HERE / "raw_check.py"), str(path), str(index), target],
                         capture_output=True, text=True, check=True).stdout
    lines = out.splitlines()
    # the ref line, the chain, and at most 2 href hits plus the id line
    hrefs = [line for line in lines if line.startswith('href=')]
    ids = [line for line in lines if line.startswith('id=')]
    print("\n".join(lines[:2] + hrefs[:2] + ([f"... {len(hrefs)} href hits in all"] if len(hrefs) > 2 else []) + ids))
