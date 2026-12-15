# AUDIT-7 · Twelve repeated-label checks

Structural comparisons only. No assessment of translation or legal effect.

I reopened the two XML members of every [fcf050a group](../../results/astra/alignment.json) with unequal counts. I checked their labels, status attributes, numbered children and paragraphs. Claude's `parallel-text` rule detects a repeated run of labels. It makes no assertion that the descendants have identical counts or order. The table compares the two XML members in source order.

| Instrument | Label | First and second XML IDs or positions | First member, subprovisions / list items / paragraphs | Difference | Which reading matches the XML |
|---|---|---|---|---|---|
| Fisheries Act 1996 | 186JA | LMS1691511 / LMS894282 | 4 / 8 / 12 | Count and order | Astra. Second repealed, no children below the heading except notes. |
| Fisheries Act 1996 | 186JB | LMS1691512 / LMS894283 | 4 / 9 / 13 | Count and order | Astra. Second repealed, no numbered body. |
| Fisheries Act 1996 | 186JC | LMS1691513 / LMS894284 | 2 / 0 / 2 | Count and order | Astra. Only the first has (1) and (2). Second repealed. |
| Fisheries Act 1996 | 186JD | LMS1691514 / LMS894285 | 1 / 0 / 1 | Count only | Astra. Unnumbered subprovision followed by a repealed copy without a body. |
| Fisheries Act 1996 | 186JE | LMS1691515 / LMS894286 | 1 / 7 / 8 | Count and order | Astra. Only the first has (a)–(g). Second repealed. |
| Fisheries Act 1996 | 186JF | LMS1691516 / LMS894287 | 5 / 17 / 22 | Count and order | Astra. First includes (i)–(iv). Second repealed and empty below heading and notes. |
| Fisheries Act 1996 | 186JG | LMS1691517 / LMS894288 | 2 / 2 / 4 | Count and order | Astra. Only the first has (a) and (b). Second repealed. |
| Fisheries Act 1996 | 186JH | LMS1691519 / LMS894290 | 2 / 6 / 8 | Count and order | Astra. First includes (i)–(iii). Second repealed, no list. |
| Fisheries Act 1996 | 186JI | LMS1691520 / LMS894291 | 1 / 0 / 1 | Count only | Astra. The first subprovision has an empty label. Second repealed, no body text. |
| Local Government (Auckland Council) Act 2009 | 79 | LMS933004 / DLM3338660 | 4 / 16 / 20 | Count and order | Astra. First has nested lists, second repealed with no subdivisions. |
| Local Government (Auckland Council) Act 2009 | 80 | LMS933005 / DLM3338661 | 5 / 7 / 12 | Count and order | Astra. First has (1)–(5), second repealed with no subdivisions. |
| Maniapoto Claims Settlement Act 2022 | 10(g) | 1433 / 1470 | 0 / 1 / 2 | Count only | Claude. Both are live. The Māori (g) has two paragraphs. The English (g) has three, including an English rendering after the quotation. |

In the first eleven pairs the second member has zero subprovisions, list items and paragraphs. Claude's repeated labels are present throughout, but interpreting those eleven groups as bilingual would misidentify repeal history. The last pair really is parallel text. Its two list items have no IDs, so positions count elements from one including the document root. The count includes the item itself. “Order” compares complete ordered label sequences, including omitted labels.

## Adjudication and expected change

AUDIT-7 confirmed the XML review at `54c0ca9`. Astra’s reading fits **11** groups, Fisheries ss 186JA–186JI and Auckland ss 79 and 80. Claude’s `parallel-text` classification fits **one**, Maniapoto s 10(g). Its English member adds a translation of the quoted words. A paragraph count alone cannot resolve the classification.

Queue 09 is expected to check repeal status before assigning `parallel-text`. On this pinned population the eleven mixed-status groups would move to `reused-after-repeal`, taking that class from 459 to 470 and `parallel-text` from 213 to 202. This is a projection. The [saved groups](../../results/astra/alignment.json) retain the original classifications.

## ASTRA9 · Schedule labels

The ordered comparison now strips bare `Āpitihanga` before schedule numbers, alongside `Te Āpitihanga`. Both schedule runs also contain numbered Parts with bare `Wāhanga`. Applying the existing Part convention there was necessary for the complete sequences to match. The two body pairs still differ. The [two regression tests](../../tests/test_astra_alignment.py) check the starting IDs, first label, counts and complete sequences.

| Work | Schedule 1 IDs, Māori / English | Other affected labels in this pair | Ordered result |
|---|---|---|---|
| Act 2022/14 | LMS557851 / LMS557893 | Schedules 2–4 and Parts 1–2 | Different labels → same |
| SR 2023/210 | LMS883612 / LMS883616 | Part 1 | Different labels → same |

Across 115 tagged pairs the result changes from 105 identical sequences, nine with different labels and one reordered to **107 identical, seven different and one reordered**. The detailed [parallel comparison](../../results/astra/parity.json) already handled both prefixes. Its six numbering differences are unchanged. The separate `tools/parity.py` screen counts every differing child path, including descendants of mismatched Parts. Its 25 pairs now give 47 findings instead of 390.

All 213 pinned repeated-label groups are unchanged, including the twelve above. They are a separate population from the tagged pairs. The date change affects neither population.

## Treaty headings

In Treaty of Waitangi Act 1975 Schedule 1, the sibling head1 titles read “(The Text in English)” and “(The Text in Maori)”. Neither the containers nor their heading elements carry a language attribute. The [fixture](../../fixtures/astra/treaty-headings.json) preserves the spelling, parentheses, IDs and source order. [parity.json](../../results/astra/parity.json) reports this title evidence separately from the explicit Māori tag count.
