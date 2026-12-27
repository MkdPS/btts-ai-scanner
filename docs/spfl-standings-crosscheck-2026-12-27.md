# Scottish Premiership standings verification — 27 December 2026

Official source: https://spfl.co.uk/league/premiership/table
Independent comparison (completed matches, **not** live):
https://www.flashscore.fr/classement/O03ldAOr/KEufRGVb/#/KEufRGVb/classements/global/

Both displayed the 12-team 2026/27 points table with Celtic 44, Rangers 48,
Dundee United 29, Hearts 35. The SPFL table reported 26 December 19:39 UK.
The live Flashscore view separately showed Hearts 36 and Hibernian 19 during
their ongoing match, whereas the global completed-match view showed 35 and 18.
Do not import projected live points as completed results.

The archived PitchAPI worklist indicated Celtic 41, a three-point discrepancy
with both independent tables. No score was inferred from this difference.
The new SPFL collector checks the complete table, exact roster, season,
timestamp, arithmetic and source identity, then publishes comparative official
points independently of the reconstructed points. It does not certify the
calendar, the historical match statistics or the urgent sporting stake.
A source error or a stale/ambiguous table leaves the reconstructed table in place.
One request only when an eligible Scottish candidate exists; no paid API or
Flashscore private interface. Flashscore's HTML live view was manually checked;
its automatic collection is not integrated.

Production run at 12:06 UTC returned a SPFL table updated at 12:00 UTC with
Hearts 36 and Hibernian 19, matching the projected live points. The official
source is therefore not sufficient by itself. The entire table must reconcile
with the separately reconstructed completed-match standings before its ranks
or points replace the pre-match display. If not, retain the completed-match
table and expose the source discrepancy separately. The Celtic–Dundee 1–0
result on 3 August 2026 was independently confirmed and added only to the
standings repair (116 instead of 115 matches, all 12 clubs reconciled to the
completed SPFL/Flashscore table observed earlier). No provider ID was invented.
