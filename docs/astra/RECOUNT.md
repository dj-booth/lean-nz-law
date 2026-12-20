# Independent raw recount

Paths in angle brackets (`<pilot>`, `<corpus>`, `<local>`) are local folders outside the repository: the 25-document pilot, the downloaded corpus, and other local files.

Structural checks of published text, not legal advice.

## Findings at the base pipeline

The two raw methods agree on the intersecting counts in each Act. The compared census fields also agree. The full pipeline comparison exits 1 intentionally. Differences are printed below, including per-Act differences.

* XML contains 29,645 host intrefs. Normalization retains 28,622 as host. The difference of 1,023 equals the count outside labelled provisions. For extrefs the corresponding counts are 6,640 and 5,761, a gap of 879. The elements survive in normalized JSON, but lose host status. See tools/nzlaw/parse_xml.py:484–505. The same host-status gap affects 267 leg-title and 101 pageref elements.
* The additional internal targets comprise 35 repealed, 1 expired and 987 live. The additional external targets include 18 live and 861 unresolved. These reconcile the report gaps in references to repealed and expired provisions and unverified external links. The raw policy includes deleted citing sites, so these figures cannot be interpreted as the number of operative citations needing correction.
* The type mismatch difference is the Employment Relations Act Schedule 1AA internal link. The report also uses the words of the citation, whereas this comparison uses only loaded ID ownership. It finds eight external links back to their own Act. No attempt was made to infer ownership from prose or reproduce attribution diagnostics.
* The duplicate label comparison groups normalized scope paths independently. Agreement here checks reporting arithmetic only. Both calculations still rely on the parser's definition of scope.

## Coverage and open questions

ElementTree counts all six kinds, with and without href, history notes, nonempty IDs, ID attribute occurrences by tag, explicit language tags, status and quote values. It propagates block, quote and amending ancestry, counts the nearest exclusion and preserves overlapping quote/amend flags. Quote zero is inactive. A present, nonempty ID is resolved even on a non-structural element for comparability with the base. Should non-target IDs and deleted sites be reported separately? See the mutation measurements.

The independent byte regex skips comments, processing instructions and CDATA. It counts start tags and literal unqualified href attributes. It cannot establish ancestry, effective status, valid XML, target identity or legal meaning. Quoted attribute text containing a fake attribute, DTD declarations and unusual encodings could fool it. The JSON output preserves all per-file counters and the regex counts.

The census comparison covers file and unique ID totals, href counts, reference attributes, target locations and kinds, host links without labelled ancestors, exclusions, quote, deletion and in.amend distributions, Māori tag splits and amendment links per note. The census has no complete per-tag ID or all-language breakdown. Unrelated typography, examples, form counts and skeleton comparisons are outside this comparison. The base report has fault lists but no raw denominators. Supply --norm for direct host comparisons and duplicate grouping. The reader also accepts totals and per_act counts by element in counts.json. Unknown report structures cannot be verified.

## Transcript

P, S and A are respectively the pilot, astra and audit directories under <local>. The report was regenerated in scratch.

```text
$ timeout 600 python3 tools/ingest.py "$P/xml" --classification pco -o "$S/recount/norm" > "$S/recount/ingest" && timeout 600 python3 tools/report.py "$S/recount/norm" -o "$S/recount/report"
<local>/astra/recount/report/report.json
<local>/astra/recount/report/report.md
$ timeout 600 python3 tools/verify/recount.py "$P/xml" --census "$A/census.json" --norm "$S/recount/norm" --report "$S/recount/report" --out "$S/counts.json" > "$S/counts-out"; echo $?
1
$ cat "$S/counts-out"
Act | intref | extref | leg-title@href | term@href | amending-provision@href | pageref@href | history-note | host.intref | host.extref | ids
act_public_1961_43 | 388 | 190 | 91 | 0 | 893 | 0 | 964 | 339 | 86 | 3661
act_public_1975_114 | 139 | 242 | 23 | 0 | 204 | 0 | 237 | 139 | 150 | 941
act_public_1982_156 | 163 | 197 | 32 | 0 | 419 | 0 | 451 | 162 | 50 | 1397
act_public_1986_114 | 4 | 32 | 11 | 0 | 18 | 0 | 19 | 4 | 10 | 168
act_public_1989_44 | 384 | 234 | 73 | 0 | 894 | 0 | 907 | 377 | 138 | 3170
act_public_1990_109 | 2 | 8 | 2 | 0 | 5 | 0 | 5 | 2 | 2 | 68
act_public_1991_69 | 4138 | 948 | 319 | 0 | 4393 | 0 | 4408 | 4099 | 559 | 17082
act_public_1993_105 | 1652 | 368 | 163 | 0 | 1370 | 0 | 1435 | 1649 | 228 | 6537
act_public_1993_4 | 569 | 424 | 157 | 0 | 783 | 0 | 796 | 569 | 178 | 3602
act_public_1993_87 | 1114 | 330 | 81 | 0 | 1825 | 0 | 1832 | 1107 | 154 | 6429
act_public_2000_24 | 1023 | 418 | 142 | 0 | 1031 | 0 | 1029 | 1022 | 242 | 4972
act_public_2002_84 | 1378 | 931 | 260 | 0 | 1489 | 0 | 1504 | 1360 | 355 | 8320
act_public_2007_91 | 724 | 741 | 230 | 0 | 214 | 0 | 213 | 722 | 201 | 3073
act_public_2007_97 | 11031 | 6897 | 573 | 22915 | 14294 | 0 | 14317 | 10786 | 1342 | 85279
act_public_2014_51 | 274 | 168 | 73 | 0 | 11 | 0 | 11 | 274 | 96 | 1050
act_public_2015_70 | 302 | 590 | 107 | 0 | 119 | 0 | 119 | 302 | 146 | 2145
act_public_2016_17 | 192 | 269 | 64 | 0 | 11 | 0 | 11 | 192 | 195 | 1040
act_public_2017_30 | 281 | 1923 | 228 | 0 | 79 | 0 | 92 | 280 | 84 | 3503
act_public_2017_5 | 848 | 986 | 151 | 0 | 37 | 101 | 38 | 845 | 446 | 3188
act_public_2017_7 | 199 | 152 | 138 | 0 | 22 | 0 | 21 | 199 | 131 | 1012
act_public_2019_58 | 326 | 326 | 25 | 0 | 277 | 0 | 276 | 262 | 175 | 1764
act_public_2020_31 | 382 | 511 | 255 | 0 | 126 | 0 | 122 | 382 | 217 | 2002
act_public_2020_38 | 2076 | 2861 | 472 | 0 | 1917 | 0 | 1917 | 2073 | 554 | 12400
act_public_2026_70 | 1608 | 2835 | 547 | 0 | 6 | 0 | 3 | 1601 | 486 | 7712
act_public_2026_71 | 899 | 856 | 179 | 0 | 4 | 0 | 2 | 898 | 415 | 3154
TOTAL | 30096 | 23437 | 4396 | 22915 | 30441 | 101 | 30729 | 29645 | 6640 | 183669
regex mismatches 0
census mismatches 0
normalized {'amending-provision': 30441, 'duplicate_labels': 431, 'extref': 23437, 'host.extref': 5761, 'host.intref': 28622, 'host.leg-title': 2647, 'host.term': 22915, 'intref': 30096, 'leg-title': 4396, 'pageref': 101, 'term': 22915}
host gaps {'intref': 1023, 'extref': 879, 'leg-title': 267, 'term': 0, 'amending-provision': 0, 'pageref': 101}
unlabelled targets {'unlabelled_target.extref.live': 18, 'unlabelled_target.extref.unresolved': 861, 'unlabelled_target.intref.expired': 1, 'unlabelled_target.intref.live': 987, 'unlabelled_target.intref.repealed': 35}
report.json dangling_refs=1, duplicate_ids=0, duplicate_labels=431, expired_provision_refs=6, external_unverified_refs=4329, repealed_instrument_refs=0, repealed_provision_refs=241, shared_ids=0, type_mismatch_refs=9
not compared amendment_chains, attribution_mismatch_refs, synthetic_instruments, te_reo_parity
MISMATCH normalized act_public_2007_97_en_2026-09-04 host.intref raw=10786 normalized=10552
MISMATCH normalized act_public_2007_97_en_2026-09-04 host.extref raw=1342 normalized=1319
MISMATCH normalized act_public_2007_97_en_2026-09-04 host.leg-title raw=421 normalized=417
MISMATCH normalized act_public_1989_44_en_2026-09-04 host.intref raw=377 normalized=365
MISMATCH normalized act_public_1989_44_en_2026-09-04 host.extref raw=138 normalized=137
MISMATCH normalized act_public_1989_44_en_2026-09-04 host.leg-title raw=34 normalized=31
MISMATCH normalized act_public_2002_84_en_2026-11-01 host.intref raw=1360 normalized=1312
MISMATCH normalized act_public_2002_84_en_2026-11-01 host.extref raw=355 normalized=354
MISMATCH normalized act_public_2002_84_en_2026-11-01 host.leg-title raw=220 normalized=219
MISMATCH normalized act_public_1991_69_en_2026-11-02 host.intref raw=4099 normalized=4071
MISMATCH normalized act_public_1991_69_en_2026-11-02 host.leg-title raw=279 normalized=209
MISMATCH normalized act_public_1993_4_en_2026-10-01 host.intref raw=569 normalized=566
MISMATCH normalized act_public_1993_87_en_2026-01-01 host.intref raw=1107 normalized=1080
MISMATCH normalized act_public_1993_105_en_2026-11-18 host.intref raw=1649 normalized=1627
MISMATCH normalized act_public_1961_43_en_2026-09-23 host.intref raw=339 normalized=334
MISMATCH normalized act_public_1975_114_en_2026-09-12 host.intref raw=139 normalized=136
MISMATCH normalized act_public_1975_114_en_2026-09-12 host.extref raw=150 normalized=70
MISMATCH normalized act_public_2000_24_en_2026-07-10 host.intref raw=1022 normalized=1006
MISMATCH normalized act_public_2000_24_en_2026-07-10 host.extref raw=242 normalized=241
MISMATCH normalized act_public_2015_70_en_2025-04-05B host.intref raw=302 normalized=297
MISMATCH normalized act_public_2016_17_en_2023-04-05 host.intref raw=192 normalized=164
MISMATCH normalized act_public_2016_17_en_2023-04-05 host.extref raw=195 normalized=46
MISMATCH normalized act_public_2016_17_en_2023-04-05 host.leg-title raw=50 normalized=48
MISMATCH normalized act_public_2014_51_en_2025-04-05 host.intref raw=274 normalized=254
MISMATCH normalized act_public_1982_156_en_2025-04-05 host.intref raw=162 normalized=158
MISMATCH normalized act_public_1982_156_en_2025-04-05 host.extref raw=50 normalized=44
MISMATCH normalized act_public_1982_156_en_2025-04-05 host.leg-title raw=23 normalized=22
MISMATCH normalized act_public_2017_30_en_2025-11-27 host.intref raw=280 normalized=278
MISMATCH normalized act_public_2017_7_en_2026-10-01 host.intref raw=199 normalized=183
MISMATCH normalized act_public_2017_5_en_2026-11-02 host.intref raw=845 normalized=432
MISMATCH normalized act_public_2017_5_en_2026-11-02 host.extref raw=446 normalized=43
MISMATCH normalized act_public_2017_5_en_2026-11-02 host.leg-title raw=63 normalized=53
MISMATCH normalized act_public_2017_5_en_2026-11-02 host.pageref raw=101 normalized=0
MISMATCH normalized act_public_2019_58_en_2026-11-18 host.intref raw=262 normalized=254
MISMATCH normalized act_public_2019_58_en_2026-11-18 host.extref raw=175 normalized=54
MISMATCH normalized act_public_2019_58_en_2026-11-18 host.leg-title raw=17 normalized=15
MISMATCH normalized act_public_1986_114_en_2026-09-04 host.intref raw=4 normalized=2
MISMATCH normalized act_public_2007_91_en_2026-04-05 host.intref raw=722 normalized=707
MISMATCH normalized act_public_2007_91_en_2026-04-05 host.extref raw=201 normalized=196
MISMATCH normalized act_public_2026_70_en_2026-09-30B host.intref raw=1601 normalized=1586
MISMATCH normalized act_public_2026_70_en_2026-09-30B host.leg-title raw=358 normalized=289
MISMATCH normalized act_public_2026_71_en_2026-09-30B host.intref raw=898 normalized=891
MISMATCH normalized act_public_2026_71_en_2026-09-30B host.leg-title raw=174 normalized=106
MISMATCH normalized act_public_2020_38_en_2026-10-01 host.intref raw=2073 normalized=1999
MISMATCH normalized act_public_2020_38_en_2026-10-01 host.extref raw=554 normalized=529
MISMATCH normalized act_public_2020_31_en_2026-10-08 host.intref raw=382 normalized=366
MISMATCH normalized act_public_2020_31_en_2026-10-08 host.extref raw=217 normalized=153
MISMATCH normalized act_public_2020_31_en_2026-10-08 host.leg-title raw=90 normalized=53
MISMATCH report expired_provision_refs computed=7 supplied=6
MISMATCH report expired_provision_refs act_public_1982_156_en_2025-04-05 computed=6 supplied=5
MISMATCH report external_unverified_refs computed=5190 supplied=4329
MISMATCH report external_unverified_refs act_public_1975_114_en_2026-09-12 computed=130 supplied=51
MISMATCH report external_unverified_refs act_public_1982_156_en_2025-04-05 computed=43 supplied=41
MISMATCH report external_unverified_refs act_public_1989_44_en_2026-09-04 computed=126 supplied=125
MISMATCH report external_unverified_refs act_public_2000_24_en_2026-07-10 computed=208 supplied=207
MISMATCH report external_unverified_refs act_public_2002_84_en_2026-11-01 computed=289 supplied=288
MISMATCH report external_unverified_refs act_public_2007_91_en_2026-04-05 computed=122 supplied=117
MISMATCH report external_unverified_refs act_public_2007_97_en_2026-09-04 computed=1217 supplied=1194
MISMATCH report external_unverified_refs act_public_2016_17_en_2023-04-05 computed=187 supplied=38
MISMATCH report external_unverified_refs act_public_2017_5_en_2026-11-02 computed=436 supplied=33
MISMATCH report external_unverified_refs act_public_2019_58_en_2026-11-18 computed=159 supplied=45
MISMATCH report external_unverified_refs act_public_2020_31_en_2026-10-08 computed=181 supplied=123
MISMATCH report external_unverified_refs act_public_2020_38_en_2026-10-01 computed=347 supplied=322
MISMATCH report repealed_provision_refs computed=276 supplied=241
MISMATCH report repealed_provision_refs act_public_1961_43_en_2026-09-23 computed=7 supplied=6
MISMATCH report repealed_provision_refs act_public_1989_44_en_2026-09-04 computed=3 supplied=2
MISMATCH report repealed_provision_refs act_public_1991_69_en_2026-11-02 computed=51 supplied=50
MISMATCH report repealed_provision_refs act_public_1993_105_en_2026-11-18 computed=3 supplied=1
MISMATCH report repealed_provision_refs act_public_1993_87_en_2026-01-01 computed=3 supplied=2
MISMATCH report repealed_provision_refs act_public_2000_24_en_2026-07-10 computed=34 supplied=33
MISMATCH report repealed_provision_refs act_public_2002_84_en_2026-11-01 computed=40 supplied=39
MISMATCH report repealed_provision_refs act_public_2007_97_en_2026-09-04 computed=90 supplied=66
MISMATCH report repealed_provision_refs act_public_2015_70_en_2025-04-05B computed=1 supplied=0
MISMATCH report repealed_provision_refs act_public_2020_31_en_2026-10-08 computed=6 supplied=4
MISMATCH report type_mismatch_refs computed=8 supplied=9
MISMATCH report type_mismatch_refs act_public_2000_24_en_2026-07-10 computed=0 supplied=1
```

## Test transcript

From the checkout with bytecode disabled and TMPDIR set to the Astra scratch directory.

```text
$ python3 -m unittest discover -s tests -p 'test_astra_recount.py'
...
----------------------------------------------------------------------
Ran 3 tests in 0.044s

OK
$ timeout 600 python3 -m unittest discover -s tests 2>&1 | tee "$S/tests5" | tail -5

----------------------------------------------------------------------
Ran 50 tests in 2.241s

FAILED (failures=2)
```

Only the two existing test_pipeline fixture comparisons failed.
