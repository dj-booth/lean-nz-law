# te reo Māori and parallel structure

Paths in angle brackets (`<pilot>`, `<corpus>`, `<local>`) are local folders outside the repository: the 25-document pilot, the downloaded corpus, and other local files.

Structural checks of published text, not legal advice.

## What the comparison found

* Te Ture mō Te Reo Māori 2016 has a run of Māori Parts followed by English Parts. Schedules follow the same pattern. Body counts agree. In section 7(7) the order of the paragraph labels differs because definitions occur in a different order. The first Māori definition has a nested list under (c), while the first English definition stops at (b). Schedule 2 Part A and Schedule 7 Part 2 differ in the number of plain para elements. These are mechanical layout differences. They establish nothing about omissions in meaning.
* Schedule 5 illustrates a tagging pitfall in PILOT_NOTES.md §5.4. The Māori schedule DLM6747301 contains 11 provisions explicitly marked mi-NZ and 22 **unmarked** provisions. Treating a missing local attribute as English gives the pilot split. The unmarked provisions inherit the schedule language. For example clause 11, DLM6807502, has the heading “Ngā tukanga”. All 33 clauses compare against the separate English Schedule 5. The counts, label order and heading presence agree.
* Treaty of Waitangi Act 1975 Schedule 1 has untagged text in an English run and a Māori run inside conv.body. The three labelled articles on each side match after mapping First/Second/Third and Tuatahi/Tuarua/Tuatoru to ordinal positions. Opening paragraphs have different splits. Signatures and closing material use different containers and are outside that comparison.
* Te Awa Tupua 2017 has four Māori paragraph crossheads in section 13 and a Māori paragraph in Schedule 8. The latter begins a sequence with distinct numbers. There is no second parallel schedule or body to compare. A dash below means no paired comparison.
* Te Ture Whenua Maori Act 1993 is a further positive. The untagged preamble DLM289885 starts “Nā te mea i riro nā” and the following block starts “Whereas the Treaty of Waitangi”. The paired paragraph counts agree. No other Act triggered the screen. This is a pilot observation, without a separate language annotation for every passage.

## Method and limits

The scanner walks ElementTree directly. It counts every direct mi-NZ attribute. Outside inherited mi-NZ it screens text and sig.para blocks of at least 45 characters and 18 Unicode words. NFC and case folding preserve macrons. At least 35% of words must belong to the Māori function-word set in tools/nzlaw/parity.py (including te, ngā/nga, ko, ki, me and kia), with at least five distinct hits and one of te, ngā, nga or ko. English stopwords must be at most 8%. No macron threshold is needed for historical spelling. A name list with many particles can pass. Short quotations, mixed paragraphs, spelling variants and prose outside screened elements can be missed. The test includes ordinary English with Māori nouns.

For tagged layouts the unit of pairing is the top-level body block or schedule. The scanner preserves order within each language, strips Te Āpitihanga/Schedule and Te Wāhanga/Part and compares child label sequences, heading presence and plain paragraph counts at the enclosing structural path. Counts include embedded material but omit contents, history, editorial notes and footnotes. Repeated paths pair by occurrence. A changed sequence yields one notice per parent. Localised passages do not establish a bilingual Act. Could additional parallel layouts be identified without pairing unrelated quotations? No semantic comparison was attempted.

## Pilot transcript

P is <pilot> and S is <local>/astra. Counts in the detail vectors are prov, subprov, label-para and para. Heading counts include crossheads. Pairs and differences use Māori then English.

```text
$ timeout 300 python3 tools/parity.py "$P/xml" --json "$S/parity.json"
Act | detected | mi tags | heuristic blocks | layout | paired groups | differences
act_public_1961_43 | no | 0 | 0 | - | 0 | -
act_public_1975_114 | yes words | 0 | 8 | convention en-mi | 1 | 1
  mechanical schedule 1 opening para 3/1
act_public_1982_156 | no | 0 | 0 | - | 0 | -
act_public_1986_114 | no | 0 | 0 | - | 0 | -
act_public_1989_44 | no | 0 | 0 | - | 0 | -
act_public_1990_109 | no | 0 | 0 | - | 0 | -
act_public_1991_69 | no | 0 | 0 | - | 0 | -
act_public_1993_105 | no | 0 | 0 | - | 0 | -
act_public_1993_4 | yes words | 0 | 1 | preamble mi-en | 1 | 0
act_public_1993_87 | no | 0 | 0 | - | 0 | -
act_public_2000_24 | no | 0 | 0 | - | 0 | -
act_public_2002_84 | no | 0 | 0 | - | 0 | -
act_public_2007_91 | no | 0 | 0 | - | 0 | -
act_public_2007_97 | no | 0 | 0 | - | 0 | -
act_public_2014_51 | no | 0 | 0 | - | 0 | -
act_public_2015_70 | no | 0 | 0 | - | 0 | -
act_public_2016_17 | yes tag | 823 | 0 | body mi-en, schedules mi-en | 9 | 3
  mechanical body numbering/order or count at part 2/prov 7/subprov 7 7/7
  mechanical schedule 2 head1 A para 11/12
  mechanical schedule 7 part 2 para 49/50
act_public_2017_30 | no | 0 | 0 | - | 0 | -
act_public_2017_5 | no | 0 | 0 | - | 0 | -
act_public_2017_7 | yes tag | 5 | 0 | local passages only | 0 | -
act_public_2019_58 | no | 0 | 0 | - | 0 | -
act_public_2020_31 | no | 0 | 0 | - | 0 | -
act_public_2020_38 | no | 0 | 0 | - | 0 | -
act_public_2026_70 | no | 0 | 0 | - | 0 | -
act_public_2026_71 | no | 0 | 0 | - | 0 | -
$ cat > "$S/frame" <<'PY'
import json,sys
from test_astra_parity import TE_REO, ET, scan, mutate
for act, result in json.load(open(sys.argv[1])).items():
    for key, counts in result["pairs"].items():
        print(act.split("_en_")[0], key, counts)
    if result["schedule_tags"]:
        print("Direct tags in Māori Schedule 5", result["schedule_tags"]["schedule 5"])
original = scan(TE_REO)["findings"]
for action in ("delete", "renumber", "heading"):
    changed = mutate(ET.parse(TE_REO).getroot(), action)
    print(action, sorted(set(changed) - set(original)))
PY
$ PYTHONPATH=tests python3 "$S/frame" "$S/parity.json"
act_public_1975_114 schedule 1 articles {'mi': [0, 0, 0, 3], 'en': [0, 0, 0, 3], 'headings': [0, 0]}
act_public_1993_4 preamble {'mi': [0, 0, 0, 1], 'en': [0, 0, 0, 1], 'headings': [0, 0]}
act_public_2016_17 body {'mi': [50, 131, 188, 343], 'en': [50, 131, 188, 343], 'headings': [77, 77]}
act_public_2016_17 schedule 1 {'mi': [6, 8, 3, 11], 'en': [6, 8, 3, 11], 'headings': [11, 11]}
act_public_2016_17 schedule 2 {'mi': [0, 0, 0, 16], 'en': [0, 0, 0, 17], 'headings': [3, 3]}
act_public_2016_17 schedule 3 {'mi': [0, 0, 0, 109], 'en': [0, 0, 0, 109], 'headings': [8, 8]}
act_public_2016_17 schedule 4 {'mi': [0, 0, 10, 11], 'en': [0, 0, 10, 11], 'headings': [6, 6]}
act_public_2016_17 schedule 5 {'mi': [33, 92, 96, 191], 'en': [33, 92, 96, 191], 'headings': [43, 43]}
act_public_2016_17 schedule 6 {'mi': [6, 17, 15, 32], 'en': [6, 17, 15, 32], 'headings': [7, 7]}
act_public_2016_17 schedule 7 {'mi': [1, 4, 3, 80], 'en': [1, 4, 3, 81], 'headings': [5, 5]}
act_public_2016_17 schedule 8 {'mi': [0, 0, 1, 27], 'en': [0, 0, 1, 27], 'headings': [1, 1]}
Direct tags in Māori Schedule 5 {'mi-NZ': 11, 'unmarked': 22}
delete ['body numbering/order or count at part 1/prov 2/subprov 1 1/2']
renumber ['body numbering/order or count at part 1/prov 2/subprov 1 2/2']
heading ['body part 1/prov 1 heading present on one side']
```

Each mutation reparses a separate real copy. Deletion and renumbering of the first Māori labelled paragraph changed the child sequence even when counts stayed equal. Removing the first Māori provision heading changed heading presence. The unit tests also remove an article paragraph in the Treaty. The small fixtures are excerpts from the respective section and convention.

## Test transcript

From the checkout with bytecode disabled and TMPDIR set to the Astra scratch directory.

```text
$ python3 -m unittest discover -s tests -p 'test_astra_parity.py'
.....
----------------------------------------------------------------------
Ran 5 tests in 0.069s

OK
$ timeout 600 python3 -m unittest discover -s tests 2>&1 | tee "$S/tests4" | tail -5

----------------------------------------------------------------------
Ran 47 tests in 2.211s

FAILED (failures=2)
```

Only the two existing test_pipeline fixture comparisons failed.
