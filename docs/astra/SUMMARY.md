# Astra Brief 3 · Independent checks of the in-force XML snapshot

Structural checks only, never legal advice.

**71 host intrefs and 34 host extrefs point to absent IDs in identifiable loaded works.** All 34 external citations have a label match under a different ID. A matching number is a lead for review. It cannot establish that the provision is the intended one or that its substance has stayed the same.

[Cross-review of Claude bb6f038](REVIEW-CLAUDE-bb6f038.md) · [Methods](FULL.md) · [Pipeline requests](REQUESTS.md) · [Results](../../results/astra/) · [30 external citations for hand checking](../../results/astra/extref-sample.json)

## Reproduce the checks

Run offline from the checkout. The first command after path setup rebuilds in a temporary directory, reruns source validation, checks the corpus report file set and compares the data reports byte for byte. It leaves the saved results untouched. The machine, elapsed time and peak RSS in scale.json are observations. The check compares the remaining fields and verifies the memory limit for both runs. Omit `--check` only to refresh the measurements and reports. Revision-specific `review-claude-<sha>.json` files have their own reproduction commands and are excluded from this corpus comparison.

```sh
C=~/lean-nz-law-context/corpus
P=~/lean-nz-law-context/pilot/xml
R=results/astra
python3 tools/verify/scale.py "$C" --pilot-xml "$P" --check
NZW_PILOT_DIR="${P%/xml}" python3 -m unittest discover -v -s tests -p 'test_astra_*.py'
```

For the tables below, “before” is the local Brief 2 snapshot at `408f3ec`. This helper reads both versions without changing the checkout. All counts are occurrences unless the table says groups, instruments or distinct IDs. A dash means the previous check did not separate the category.

```sh
astra_compare_reports() {
    git show "408f3ec:results/astra/$1.json" | jq "$2"
    jq "$2" "$R/$1.json"
}
```

The source manifest lists 35,913 works. All 8,890 downloaded versions matched their SHA-256 and parsed, comprising 2,992 public Acts and 5,898 PCO instruments. Electoral Amendment Regulations 2001 (`secondary-legislation_pco-drafted_2001_007`) had XML unavailable after HTTP 404. It contributes no defect. The lexical recount found zero mismatches.

```sh
jq '{manifest_works,files,groups,errors,missing_downloads,unexpected_or_changed,unavailable},.checks.recount.mismatches' "$R/scale.json"
```

## C1 and C2 · Missing IDs and source scope

The new `absent_from_corpus` dimension counts a nonempty extref href missing from **every** id in the snapshot. It overlaps the resolution outcomes. Using the earlier source scope gives **11,325** host occurrences. Excluding end matter moves 1,694 of those into nonhost, all with no established owner. The corrected host count is **9,631**. Across all scopes the count stays **50,213**.

| Absent extrefs by evidence | Earlier scope | Corrected scope |
|---|---:|---:|
| Cited root in a loaded work | 1 | 1 |
| Loaded work by title only | 33 | 33 |
| Suffix / title → outside.repealed | 1,683 / 23 | 1,683 / 23 |
| Suffix / title → outside.revoked | 229 / 4 | 229 / 4 |
| Suffix → outside.not_yet_in_force | 8 | 8 |
| Unmatched title → outside.absent | 39 | 39 |
| URL | 184 | 184 |
| No owner established | 9,121 | 7,427 |
| **All host** | **11,325** | **9,631** |
| Nonhost | 38,887 | 40,581 |
| Deleted source | 1 | 1 |

The earlier scope column reconstructs the new dimension before C2. Add the moved occurrences back to host and subtract them from nonhost. “No owner” includes ambiguous evidence. The check only uses the enclosing NZ citation. A title in adjacent prose or inside the extref itself may still identify a work to a reader.

```sh
jq '.absent_from_corpus,.moved_from_host,([.absent_from_corpus[].total]|add),(.absent_from_corpus["host.extref"].total + ([.moved_from_host.absent_from_corpus[]]|add))' "$R/dangling-baseline.json"
```

### Resolution changes

End matter moved 308 intrefs and 1,741 extrefs from host to nonhost. The one moved absent intref is ordinal 10 in Crown Entities (Capital Charge Rules) Regulations 2011, inside issue authority. Shared IDs with one non-embedded target resolved 129 former multiple-target cases. The host split was 101 structural and 26 repealed. The two nonhost cases split one each.

| Bucket | Host before | Host after | Nonhost before | Nonhost after |
|---|---:|---:|---:|---:|
| intref total | 199,865 | 199,557 | 13,642 | 13,950 |
| intref structural | 197,637 | 197,330 | 12,915 | 13,222 |
| intref truly_absent | 72 | 71 | 40 | 41 |
| extref total | 157,517 | 155,776 | 137,313 | 139,054 |
| extref structural | 136,918 | 136,979 | 87,225 | 87,266 |
| extref repealed element | 5,074 | 5,098 | 3,969 | 3,972 |
| extref non-target ID | 2,814 | 2,809 | 6,453 | 6,458 |
| extref undetermined | 9,465 | 7,611 | 36,399 | 38,077 |
| ↳ multiple_targets | 127 | 0 | 2 | 0 |
| ↳ title-only owner undetermined | 33 | 0 | 14 | 0 |
| extref truly_absent with cited_root | 1 | 1 | 0 | 0 |
| extref truly_absent.loaded_owner | 0 | 33 | 0 | 14 |
| **All dangling extrefs with loaded owners** | **1** | **34** | **0** | **14** |

The 108 host intrefs whose IDs occur only in another work remain separate. The `loaded_title_only` evidence field survives the promotion to dangling. A compound citation can mention more than one work. Treat title-only ownership as provisional, particularly in nonhost passages.

```sh
astra_compare_reports dangling-baseline '.totals,.results,.evidence,.preferred_nonembedded,.direction_mismatches'
jq '.rows[]|select(.file|contains("_2011_135_"))' "$R/absent-001.json"
```

### Label evidence

The [complete absence rows](../../results/astra/absent-001.json) now include the cited text, label, candidate IDs, numbering scope and inherited deletion status. All 34 host extrefs had exactly one candidate, giving 11 distinct IDs. None carries a deletion marker. In the Maori Purposes Act 1981, section 10 cites section 14(2) of the 1926 Act. The missing href is `DLM202952`. The current section 14 is `DLM5389702`. Two references to Part 1 of Schedule 1 of the Summary Proceedings Act have a single matching Part, but the owner contains two schedules numbered 1, one repealed. Label reuse is possible.

| Loaded owner and cited label | Occurrences | Matched ID | Deleted |
|---|---:|---|---|
| Maori Land Amendment and Maori Land Claims Adjustment Act 1926 s 14 | 1 | DLM5389702 | No |
| Reserves and Other Lands Disposal Act 1979 s 3 | 1 | DLM2965958 | No |
| Mutual Assistance in Criminal Matters Act 1992 s 59 | 2 | LMS1524247 | No |
| Same Act s 60 | 1 | LMS1524249 | No |
| Same Act s 61 | 1 | LMS1524251 | No |
| Same Act s 62 | 1 | LMS1524253 | No |
| Building (Forms) Regulations 2004 form 13 | 1 | DLM1904117 | No |
| Summary Proceedings Act 1957 Sch 1 Part 1 | 2 | LMS136061 | No |
| Fisheries Act 1996 Sch 1 Part 1 | 20 | DLM3209636 | No |
| Fisheries Act 1996 Sch 1 Part 3 | 3 | DLM3209655 | No |
| Local Government Act 2002 Sch 3 cl 7 | 1 | DLM4926398 | No |

| Host intref hint | Before | After |
|---|---:|---:|
| One matching ID | — | 55 |
| Multiple candidates | — | 7 |
| Probable, different numbering scope | — | 2 |
| Matching label without ID | — | 3 |
| No matching structural label | — | 4 |

The two probable cases in the Reserves and other Lands Disposal Act 1932–33 cite agreement clauses 2 and 4. The matching body sections are `DLM213820` and `DLM213824`. No automatic substitution follows. All nonhost absences also carry a hint, including undetermined cases.

```sh
jq '[.rows[]|select(.scope=="host" and .kind=="intref")|.renumbering_hint.status]|group_by(.)|map([.[0],length])' "$R/absent-001.json"
jq '[.rows[]|select(.scope=="host" and .kind=="extref")]|length,all(.[];(.label_hint.matches|length)==1),(group_by(.label_hint.matches[0].id)|length,(.[]|[length,.[0].owner,.[0].label_hint]))' "$R/absent-001.json"
jq '.rows[]|select(.renumbering_hint.status=="probable")' "$R/absent-001.json"
```

### Hand-check sample

The [30-row sample](../../results/astra/extref-sample.json) has ten loaded-owner occurrences, ten without an established owner and ten outside the corpus. Each row includes the relative file, one-based extref ordinal, href and three lines of source context. These are bounded windows around the exact start tag in often minified XML. The sample cycles through loaded owners, source files or outside statuses within its respective strata. The URL category is excluded. For example, the no-owner stratum includes a citation to section 116 with “of the Land Transfer Act 1952” outside the citation element. This illustrates the limit of the title rule. The earlier [50-row dangling sample](../../results/astra/absent-sample.json) remains available.

```sh
jq '.rows| (group_by(.stratum)|map([.[0].stratum,length])),all(.[];(.excerpt|length)==3)' "$R/extref-sample.json"
jq -r '.rows[]|.file,"extref #\(.ordinal)  \(.href)",.excerpt[],""' "$R/extref-sample.json"
jq '.rows|length' "$R/absent-sample.json"
```

<details>
<summary>All 30 source windows and hand checks</summary>

I checked the enclosing citations as well as the windows below. The first ten point to loaded works, the next ten have no owner under the citation rule, and the last ten are outside the downloaded set. “Absent” here means no matching manifest title. A legal conclusion or a replacement href remains undetermined.

**Loaded owner**

| Row | File | Ordinal | Href | Three source lines | Hand check |
|---:|---|---:|---|---|---|
| 1 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2005_349_en_2005-12-23.xml` | 3 | `DLM401197` | <code>management areas described by reference to the same number in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM401197" id="DLM705778"&gt;<br>Part 1&lt;/extref&gt; of Schedule 1 of the Fisheries Act 1996&lt;/citation&gt;.&lt;/text&gt;&lt;/para&gt;&lt;/subprov</code> | Fisheries Act 1996, Sch 1 Part 1. Candidate DLM3209636. |
| 2 | `xml/act-public/act_public_2004_59_en_2023-06-15.xml` | 7 | `DLM274481` | <code>ttorney-General to obtain the issue of a search warrant under &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM274481" id="DLM678596"&gt;<br>section 59(1)&lt;/extref&gt; of the Mutual Assistance in Criminal Matters Act 1992&lt;/citation&gt;, a</code> | Mutual Assistance in Criminal Matters Act 1992, s 59(1). Candidate LMS1524247. |
| 3 | `xml/act-public/act_public_1981_112_en_1996-06-24.xml` | 5 | `DLM202952` | <code>r="no" denominator="no"/&gt;&lt;para xml:lang="en-NZ"&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;Section <br>&lt;extref href="DLM202952"&gt;<br>14(2)&lt;/extref&gt; of the &lt;leg-title href="DLM202921"&gt;Maori Land Amendment and Maori Land Clai</code> | The cited root DLM202921 names the 1926 Act. Section 14 is DLM5389702. |
| 4 | `xml/act-public/act_public_2005_31_en_2007-09-03.xml` | 1 | `DLM297345` | <code> denominator="yes"&gt;2&lt;/label&gt;&lt;para xml:lang="en-NZ"&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;Form <br>&lt;extref href="DLM297345"&gt;<br>13&lt;/extref&gt; in the Schedule of the &lt;atidlm:link atidlm:key="293064" atidlm:branchLabel="_N</code> | The title follows the link in the citation. Form 13 is DLM1904117. |
| 5 | `xml/act-public/act_public_2010_121_en_2010-11-01.xml` | 7 | `DLM314307` | <code>241(c), or 247(c) (as the case may be) was not referred to in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM314307"&gt;<br>Part 1 of Schedule 1&lt;/extref&gt; of the Summary Proceedings Act 1957&lt;/citation&gt;.&lt;/text&gt;&lt;/para</code> | Summary Proceedings Act 1957, Part 1 is LMS136061. Two schedules carry label 1. |
| 6 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2003_275_en_2003-10-03.xml` | 4 | `DLM174281` | <code>the Tauranga District Council meets the criteria specified in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM174281"&gt;<br>clause 7&lt;/extref&gt; of Schedule 3 of the Local Government Act 2002&lt;/citation&gt;.&lt;/text&gt;&lt;/para</code> | Local Government Act 2002, Sch 3 cl 7. Candidate DLM4926398. |
| 7 | `xml/act-public/act_public_1982_133_en_1999-04-29.xml` | 3 | `DLM35015` | <code>ubprov&gt;&lt;subprov&gt;&lt;label denominator="yes"&gt;2&lt;/label&gt;&lt;para&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM35015"&gt;<br>Section 3&lt;/extref&gt; of the Reserves and Other Lands Disposal Act 1979&lt;/citation&gt; shall appl</code> | Reserves and Other Lands Disposal Act 1979, s 3. Candidate DLM2965958. |
| 8 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2005_15_en_2026-07-10.xml` | 4 | `DLM401197` | <code>management areas described by reference to the same number in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM401197" id="DLM635148"&gt;<br>Part 1&lt;/extref&gt; of Schedule 1 of the Fisheries Act 1996&lt;/citation&gt;, except as provided in </code> | Another reference to Fisheries Act Sch 1 Part 1. Candidate DLM3209636. |
| 9 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_1993_92_en_2025-10-01.xml` | 15 | `DLM274481` | <code>uest from [&lt;emphasis style="italic"&gt;country&lt;/emphasis&gt;] under &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM274481" id="DLM2342252"&gt;<br>section 59(1)&lt;/extref&gt; of the Mutual Assistance in Criminal Matters Act 1992&lt;/citation&gt;, t</code> | Same s 59(1) as row 2 in a different file. Candidate LMS1524247. |
| 10 | `xml/act-public/act_public_2010_121_en_2010-11-01.xml` | 14 | `DLM314307` | <code>ion&gt; on the ground that that provision was not referred to in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM314307"&gt;<br>Part 1 of Schedule 1&lt;/extref&gt; of the Summary Proceedings Act 1957&lt;/citation&gt; at the date o</code> | Another Part 1 in the same source as row 5. Same schedule ambiguity. |

**No owner established**

| Row | File | Ordinal | Href | Three source lines | Hand check |
|---:|---|---:|---|---|---|
| 11 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2010_456_en_2010-12-13.xml` | 3 | `DLM269031` | <code>es"&gt;a&lt;/label&gt;&lt;para&gt;&lt;text&gt;to register the agreements under the &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM269031"&gt;<br>Land Transfer Act 1952&lt;/extref&gt;&lt;/citation&gt;:&lt;/text&gt;&lt;/para&gt;&lt;/label-para&gt;&lt;label-para skeleton</code> | Land Transfer Act 1952 appears inside the extref. |
| 12 | `xml/act-public/act_public_2009_63_en_2009-12-07.xml` | 249 | `DLM250845` | <code>on="no"&gt;&lt;label auto.number="no" denominator="no"/&gt;&lt;para&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM250845"&gt;<br>Section DB 32(3)&lt;/extref&gt;&lt;/citation&gt;, other than the heading, is replaced by the followin</code> | Only a section number appears in the citation. |
| 13 | `xml/act-public/act_public_1997_2_en_2007-09-03.xml` | 1 | `DLM92133` | <code>&gt;&lt;/label&gt;&lt;para xml:lang="en-NZ"&gt;&lt;text&gt;This section inserted &lt;citation jurisdiction="nz"&gt;s <br>&lt;extref href="DLM92133"&gt;<br>51A(8)&lt;/extref&gt; of the principal Act&lt;/citation&gt;.&lt;/text&gt;&lt;/para&gt;&lt;/subprov&gt;&lt;/prov.body&gt;&lt;/prov</code> | “The principal Act” leaves the title undetermined. |
| 14 | `xml/act-public/act_public_2023_7_en_2023-04-04.xml` | 4 | `LMS440344` | <code>&gt;&lt;prov.body&gt;&lt;subprov&gt;&lt;label denominator="yes"/&gt;&lt;para&gt;&lt;text&gt;In &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="LMS440344" id="LMS828354"&gt;<br>section 22H(a)﻿(iii)&lt;/extref&gt;&lt;/citation&gt;, replace &lt;amend.in&gt;or 306&lt;/amend.in&gt; with &lt;amen</code> | Only the paragraph address appears inside the citation. |
| 15 | `xml/act-public/act_public_1949_35_en_2003-07-01.xml` | 8 | `DLM51481` | <code>emphasis style="bold"&gt;Board&lt;/emphasis&gt;) constituted under the &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM51481"&gt;<br>Hawke's Bay Crematorium Act 1944&lt;/extref&gt;&lt;/citation&gt;:&lt;/text&gt;&lt;/para&gt;&lt;para&gt;&lt;text&gt;And whereas</code> | The title of the 1944 Act appears inside the extref. |
| 16 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2016_272_en_2016-11-21.xml` | 28 | `DLM24206` | <code>&lt;prov.body&gt;&lt;subprov&gt;&lt;label denominator="yes"/&gt;&lt;para&gt;&lt;text&gt;The &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM24206"&gt;<br>Health (Infectious and Notifiable Diseases) Regulations 1966&lt;/extref&gt;&lt;/citation&gt; (SR 1966/</code> | The title of the 1966 regulations appears inside the extref. |
| 17 | `xml/act-public/act_public_1971_152_en_2014-07-28.xml` | 3 | `DLM271030` | <code>lied in the lease shall be effected in the manner provided by &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM271030"&gt;<br>section 116&lt;/extref&gt;&lt;/citation&gt; of the Land Transfer Act 1952 and in any such case all the</code> | Land Transfer Act 1952 follows the closing citation tag. |
| 18 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2014_398_en_2014-12-12.xml` | 2 | `DLM197793` | <code>o"&gt;&lt;label auto.number="no" denominator="yes"/&gt;&lt;para&gt;&lt;text&gt;The &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM197793"&gt;<br>Penal Institutions (Fenton Street (Rotorua) Police Jail) Notice 2003&lt;/extref&gt;&lt;/citation&gt; (</code> | The 2003 notice title appears inside the extref. |
| 19 | `xml/act-public/act_public_1988_4_en_2026-04-01.xml` | 25 | `DLM11588` | <code>abel denominator="yes"&gt;ii&lt;/label&gt;&lt;para xml:lang="en-NZ"&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM11588" id="DLM1085308"&gt;<br>sections 9&lt;/extref&gt; and &lt;extref href="DLM11589" id="DLM1085309"&gt;10&lt;/extref&gt; of the Wills A</code> | The Wills Act 1837 follows two links. No unique owner under this rule. |
| 20 | `xml/act-public/act_public_1958_37_en_2007-11-01.xml` | 5 | `DLM267369` | <code>&lt;text&gt;&lt;emphasis style="italic"&gt;Amendments incorporated in the &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM267369"&gt;<br>Act(s)&lt;/extref&gt;&lt;/citation&gt;&lt;/emphasis&gt;.&lt;/text&gt;&lt;/para&gt;&lt;/subprov&gt;&lt;/prov.body&gt;&lt;/prov&gt;&lt;/body&gt;&lt;e</code> | “Act(s)” supplies no title. |

**Outside the corpus**

| Row | File | Ordinal | Href | Three source lines | Hand check |
|---:|---|---:|---|---|---|
| 21 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2001_282_en_2005-08-25.xml` | 92 | `DLM64892` | <code> powers in &lt;citation jurisdiction="nz"&gt;&lt;extref href="DLM64891"&gt;regulations 8&lt;/extref&gt; and <br>&lt;extref href="DLM64892"&gt;<br>9&lt;/extref&gt; of the Fisheries (Transitional Provisions) Regulations (No 2) 2001&lt;/citation&gt;.</code> | Revoked. Fisheries (Transitional Provisions) Regulations (No 2) 2001, r 9. |
| 22 | `xml/act-public/act_public_1992_42_en_2010-11-01.xml` | 85 | `DLM62412` | <code>2"&gt;36&lt;/extref&gt;, &lt;extref href="DLM62404"&gt;37&lt;/extref&gt;, &lt;extref href="DLM62409"&gt;38&lt;/extref&gt;, <br>&lt;extref href="DLM62412"&gt;<br>39&lt;/extref&gt;, &lt;extref href="DLM62434"&gt;44&lt;/extref&gt;, &lt;extref href="DLM62453"&gt;46 to 48&lt;/extref</code> | Absent. The enclosing citation identifies a local Act, Auckland Regional Authority Act 1963. |
| 23 | `xml/act-public/act_public_2009_51_en_2026-11-27.xml` | 286 | `DLM297914` | <code>ra&gt;&lt;text&gt;an information matching agreement entered into under &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM297914" id="LMS431725"&gt;<br>Part 10&lt;/extref&gt; of the Privacy Act 1993&lt;/citation&gt; and continued by &lt;citation jurisdictio</code> | Repealed. Privacy Act 1993, Part 10. |
| 24 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2025_196_en_2026-10-08.xml` | 5 | `LMS1510335` | <code>58657"&gt;acceptable input&lt;/def-term&gt; has the same meaning as in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="LMS1510335" id="LMS1510794"&gt;<br>regulation 3&lt;/extref&gt; of the Organic Standards Regulations 2025&lt;/citation&gt;&lt;/text&gt;&lt;/para&gt;&lt;/</code> | Not yet in force in this snapshot. Organic Standards Regulations 2025, r 3. |
| 25 | `xml/act-public/act_public_2013_69_en_2026-11-02B.xml` | 856 | `DLM2285689` | <code>33"&gt;regulations 41&lt;/extref&gt; and &lt;extref href="DLM2291121" id="DLM5630834"&gt;42&lt;/extref&gt; and <br>&lt;extref href="DLM2285689" id="DLM5630835"&gt;<br>Schedules 16&lt;/extref&gt; and &lt;extref href="DLM2285692" id="DLM5630836"&gt;17&lt;/extref&gt; of the Sec</code> | Revoked. Securities Regulations 2009, Sch 16. |
| 26 | `xml/act-public/act_public_1920_75_en_2026-06-06.xml` | 3 | `DLM38783` | <code>bel denominator="no"/&gt;&lt;para xml:lang="en-NZ"&gt;&lt;text&gt;&lt;citation jurisdiction="nz"&gt;Subsection <br>&lt;extref href="DLM38783" id="DLM675189"&gt;<br>two&lt;/extref&gt; of section three of the &lt;leg-title href="DLM38776" id="DLM675190"&gt;Hamilton Hi</code> | Absent. No manifest match for Hamilton High School Reserve Act 1913. |
| 27 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2020_264_en_2026-01-01.xml` | 15 | `DLM31803` | <code>nominator="yes"&gt;a&lt;/label&gt;&lt;para&gt;&lt;text&gt;has the meaning given in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="DLM31803" id="LMS409179"&gt;<br>section 29&lt;/extref&gt; of the Interpretation Act 1999&lt;/citation&gt;; but&lt;/text&gt;&lt;/para&gt;&lt;/label-pa</code> | Repealed. Interpretation Act 1999, s 29. |
| 28 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2025_196_en_2026-10-08.xml` | 15 | `LMS1510343` | <code>58711"&gt;split production&lt;/def-term&gt; has the same meaning as in &lt;citation jurisdiction="nz"&gt;<br>&lt;extref href="LMS1510343" id="LMS1510801"&gt;<br>regulation 5&lt;/extref&gt; of the Organic Standards Regulations 2025&lt;/citation&gt;&lt;/text&gt;&lt;/para&gt;&lt;/</code> | Not yet in force in this snapshot. Organic Standards Regulations 2025, r 5. |
| 29 | `xml/secondary-legislation-pco-drafted/secondary-legislation_pco-drafted_2006_177_en_2010-12-16.xml` | 74 | `DLM61866` | <code>d="DLM743120"&gt;15(1) and (2)&lt;/extref&gt;, &lt;extref href="DLM61862" id="DLM743122"&gt;16&lt;/extref&gt;, <br>&lt;extref href="DLM61866" id="DLM743123"&gt;<br>18(2)﻿(b)&lt;/extref&gt;, &lt;extref href="DLM61867" id="DLM743124"&gt;19(1) and (2)&lt;/extref&gt;, &lt;extr</code> | Revoked. Fisheries (Reporting) Regulations 2001, r 18(2)(b). |
| 30 | `xml/act-public/act_public_1992_42_en_2010-11-01.xml` | 81 | `DLM62141` | <code>67"&gt;3&lt;/extref&gt;, &lt;extref href="DLM62077"&gt;4&lt;/extref&gt;, &lt;extref href="DLM62120"&gt;17B&lt;/extref&gt;, <br>&lt;extref href="DLM62141"&gt;<br>25 to 27&lt;/extref&gt;, &lt;extref href="DLM62402"&gt;36&lt;/extref&gt;, &lt;extref href="DLM62404"&gt;37&lt;/extref</code> | Absent. Same local Act as row 22, ss 25 to 27. |

</details>

## C3 · Te reo Māori parity

The 3,425 direct mi-NZ tags occur in 38 instruments. Both runs paired 115 groups. The earlier report mixed numbered structure, headings and prose layout. It recorded differences in 25 instruments and matches in 11. The revised screen records differences of any kind in 24 and matches in 12. Two remain undetermined, the Public Audit Act and Te Awa Tupua. There are 54 difference records across all classes, down from 319 mixed records. One instrument can appear in several classes.

| Class | Instruments before | Instruments after | Records after |
|---|---:|---:|---:|
| Numbered structure, including offsets | — | 3 | 6 |
| Paragraph breaks | — | 5 | 5 |
| Headings and heading-only subprovisions | — | 17 | 35 |
| Empty elements | — | 5 | 8 |

| Instrument | Mixed records before | Records after | What remains |
|---|---:|---:|---|
| Te Ture mō Te Reo Māori 2016 | 28 | 2 | One paragraph break and one empty element in schedules |
| Whakahau Mātauranga 2023/210 | 32 | 0 | Definition order accounted for |
| Ngāti Maru (Taranaki) 2022/9 | 4 | 2 | Heading-only subprovisions |
| Te Korowai o Wainuiārua 2025/5 | 2 | 1 | Heading-only subprovision |
| Hineuru 2016/33 | 108 | 2 | One numbering offset per sequence, starting at 1 versus 10 and 1 versus 16 |
| Whakatōhea 2024/15 | 9 | 3 | Two nested list differences at (7) and one at (11) |

The numbered candidates are Hineuru, Whakatōhea and Te Ture Whakatupua mō Te Kāhui Tupua 2025. Whakatōhea's XML places the cited (11) under provision 9, ID `LMS379259`. It has (a)(b)(c) in Māori and (a)(b) in English. The 2025 Act has alternating numbered and unnumbered list entries at `para#68`. These are review candidates. Layout alone cannot establish an omitted translation.

```sh
astra_compare_reports parity '{explicit,instruments,pairs,outcomes,classes,records:([.per_instrument[].pairs[].differences|length]|add)},(.per_instrument|to_entries[]|[.key,([.value.pairs[].differences|length]|add//0),.value.classes])'
jq '.per_instrument[]|.title as $t|.pairs[]|.site as $s|.differences[]|select(.category=="numbered_structure")|[$t,$s,.]' "$R/parity.json"
```

## C4 · Duplicate numbering

**Three within-language groups remain.** The host screen previously reported 26, with 10 in bodies and 16 elsewhere. It now has two in bodies and one elsewhere. The XML contains zero duplicate ID groups within works. The earlier recount still finds 146 ID strings shared across works.

| All remaining within-language groups | Label | Both XML IDs |
|---|---|---|
| Medicines Act 1981 | s 5A | DLM55005, DLM55007 |
| Local Electoral Amendment Act 2006 | s 1 | DLM373902, DLM373903 |
| Electricity (Safety) Regulations 2010, Sch 8 Part 4 Subpart 2 | 30 | DLM5879562, DLM5879563 |

| Other group or former collision | Before | After |
|---|---:|---:|
| Explicit English and mi-NZ pairs | 169 | 169 |
| Possible untagged pairs counted separately | 0 | 8 |
| Bracketed alternatives counted separately | 0 | 1 |
| Civil Aviation Act 2023 Sch 8 Art XI, Alternative A/B collisions | 5 | 0 |
| Czech Republic double tax agreement 2008/227, article collisions | 8 | 0 |
| Building Code, generic Clause key | 1 | 0 |

Seven possible untagged pairs are in Mokomoko and one in Rua Kēnana. Public Bodies Leases Act 1969 Sch 1 cl 17 has bracketed conditions separated by “or”. The Building Code writes the distinct codes in headings following a generic Clause label. End-matter exclusions also changed the host, deleted and nonhost counts of labelled provisions from 200,893 / 17,818 / 34,415 to 200,753 / 17,816 / 34,557.

```sh
astra_compare_reports duplicates '.totals,.possible_untagged_parallel,(.per_instrument|to_entries[]|.key as $k|.value[]|select(.[1]=="within_language" or .[1]=="alternatives")|[$k,.[2],.[3],.[4]])'
jq '.checks.recount.totals.shared_ids' "$R/scale.json"
```

## Other effects of source scope

Host citations to repealed works by extref stay at 1,706. Of those, 540 have explicit transitional or savings context and 1,166 remain undetermined. The corresponding leg-title total falls from 3,291 to 2,000. The two kinds can describe the same citation. Neither establishes staleness.

| Host bucket | Before | After |
|---|---:|---:|
| leg-title, all | 31,479 | 28,419 |
| leg-title, repealed with transitional or savings heading | 357 | 355 |
| leg-title, repealed and undetermined context | 2,934 | 1,645 |
| amending-provision | 113 | 104 |
| Legacy extref | 27,051 | 26,890 |
| Legacy intref | 6,732 | 6,719 |
| Legacy leg-title | 5,104 | 4,300 |

History-note matching is unchanged. The screen saw 186,767 notes and 185,598 amending-leg elements. In 3,375 notes, 3,386 nonempty names had no normalized manifest title match. Of these, 1,577 matched by annual number and 19 by loaded href. Another 1,243 missed title and number, and 303 cited local or private series. The remaining 241 title-only cases and three conflicts are undetermined.

```sh
astra_compare_reports chains '.totals,.status,.inactive_context,.history,.unmatched_title'
```

## C5 · Coverage, size and measurements

The 25-Act pilot comparison still finds 54 new element names, 51 new attribute names and 280 new element/attribute combinations. The corpus has 1,471,668 id attributes, 214,244 intrefs, 294,893 extrefs and 59,211 leg-title elements. The 20 large value pages previously took 17,136,586 bytes. [markup.json](../../results/astra/markup.json) retains complete small sets and counts, top ten examples and digests for 27 large sets. [Full export instructions](FULL.md#census-and-vocabulary) are available for exhaustive local UnknownMarkup checks. The saved reports shrank from 22,902,485 to 5,847,856 bytes for the corpus reports.

```sh
jq '.totals' "$R/census.json" "$R/target-ids.json"
jq '[.pilot_files,(.new_elements|length),(.new_attributes|length),(.new_element_attributes|length),(.large_values|length)]' "$R/markup.json"
git ls-tree -rl 408f3ec -- results/astra | awk '{all+=$4} /values-/{n++; pages+=$4} END{print all,n,pages}'
find "$R" -name '*.json' ! -name 'review-claude-*.json' -exec wc -c {} + | tail -1
```

The suite grew from 38 to 50 tests through C6. The cross-review adds seven more. All 57 pass with the pilot installed. Six depend on the downloaded pilot and now identify `NZW_PILOT_DIR` when skipped. A separate test checks the directory override using a temporary directory. The scale report now records ten measurements, up from three. Each covers 8,890 inputs.

| Check | Seconds | Peak RSS in bytes |
|---|---:|---:|
| Preflight | 8.678 | 275,005,440 |
| Original recount | 33.686 | 369,393,664 |
| Original parity screen | 15.587 | 162,480,128 |
| Original amendment screen | 38.549 | 538,902,528 |
| Census | 17.095 | 436,125,696 |
| Reference baseline | 35.257 | 741,097,472 |
| Duplicate labels and IDs | 15.723 | 252,248,064 |
| Full parity screen | 9.201 | 219,299,840 |
| Manifest chains | 34.388 | 754,204,672 |
| Source validation | 15.986 | 620,625,920 |

```sh
astra_compare_reports scale '.checks|to_entries[]|[.key,.value.totals.files,.value.elapsed_seconds,.value.peak_rss_bytes]'
git grep -h ' *def test_' 408f3ec -- 'tests/test_astra_*.py' | wc -l
python3 -m unittest discover -s tests -p 'test_astra_hygiene.py' -v
```

Earlier pilot documentation covers [fetching](FETCH.md), [wording](WORDING.md), [mutations](MUTATION.md), [parity](PARITY.md), [recounting](RECOUNT.md) and [amendment history](AMEND.md).
