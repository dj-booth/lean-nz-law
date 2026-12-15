# Claude 6a4e16a · Clashes and unverified site counts

Structural checks only, never legal advice.

Verified commit `6a4e16a35e8fc78a7f0611370cfa4116b755ce89` and extracted tree `58a7a482892844033be1045ece57e502021b64f5`. All 70 archived Python tests passed.

Three earlier misses are caught. M20 reports one cited unloaded clash in both the shared list and the count. M21 leaves the singular holder unset. M33 reports the expired unverified site. This brings detection to 33/34 plus 16/16. M13 still supplies no instrument identifier.

I compared membership by source instrument, reference position and target in eight indexed lists. Membership is unchanged from 1edf99b. The pilot has 7,471 unverified rows across both citation kinds, including 7,427 live and 44 repealed sites. The artificial clash cases exercise paths absent from the pilot.

[Review data](../../results/astra/review-claude-6a4e16a.json) · [Reproduction and archive method](SUMMARY.md#queue-archive-replay)
