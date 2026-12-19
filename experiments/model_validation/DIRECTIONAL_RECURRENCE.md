# Directional pre-match goal-period recurrence

User instruction (19 December 2026): focus on the pre-match confrontation of
a team that regularly scores in the first half or from minute 75, with an
opponent that regularly concedes in the same interval. Both directions are
checked independently. The older live Late Goal model is not used in this
watchlist. No outcome is shared with the historical live ledger.

## Protocol
- Complete 10 or 20 most recent domestic league fixtures per team, in its
  current league-season; a missing or unattributed goal history invalidates
  the window. No substitution of older games. Same-day records are excluded
  from features and ambiguous duplicate team-days are rejected.
- First half = scored regular-time minutes 1–45, including 45+; Late Goal =
  minute 75 through 90+, including the 75th minute, matching existing event
  bucketing. Goals in extra time and penalty shoot-outs excluded.
- Directional match = team scored in >=75% of prior window **AND** opponent
  conceded in >=75% of its window (not an average). Check reverse direction.
  On 10 matches this requires 8/10 per side; on 20, 15/20.
- Relevant home/away figures within the same window, separately displayed
  with count; confirmation requires >=5 observations on each side and >=75%
  in both venue rates. An insufficient venue count is not considered zero.
- Radar is experimental and separate from the existing 70/100 descriptive
  concordance and production scores. Calendar has a verified future UTC
  kickoff and upcoming status; cache must be <=72 hours old. Same-day prior
  matches are conservatively excluded. It reuses the seven-day fixture data
  from the existing scan, no new data subscription.

## Frozen chronological replay
Nov 1–Dec 18, 2026. Archive blob d54afc559ba74554e8763f9c121e859a20435030;
goal events blob 7683d5fed736cd59fefd7c7b62a287ff6410f2eb. 11,790 archive rows,
10,669 domestic rows retained by the existing research whitelist and
duplicate checks, 10,644 verified event rows. The conservative historical
whitelist excludes some competitions whose classification was unclear.
No future games or target match events enter input calculations. Verified
target match goals define two distinct outcomes; match outcomes deduplicated.

| Period, window | Eligible matches | Both sides >=75% | Targeted team goal | Any goal in period |
| --- | ---: | ---: | ---: | ---: |
| First half, 10 | 2,066 | 19 | 12/19 (63.16%) | 16/19 (84.21%) |
| First half, 20 | 408 | 0 | — | — |
| Late goal, 10 | 2,066 | 0 | — | — |
| Late goal, 20 | 408 | 0 | — | — |

Baseline any goal: first half 72.07%; late goal 52.13% in the 10-match
eligible cohort. Team recurrence alone produces 27 late signals, 11 team
goals (40.74%) and 14 match goals (51.85%). Not a reliable main strategy.
Adding both venue confirmations leaves first-half 4 signals, 1 targeted
team success and 4 match successes: too few for a conclusion. No threshold
adjustment performed. The sample is retrospective, not proof of
predictive reliability or live profitability. No odds are available.

Reproduce with:
`python -m experiments.model_validation.directional_recurrence data/matches_archive.json data/goal_events.json --out report.json`

The report is directional_recurrence_2026-12-19.json. The production dashboard
shows the exact team, score/concede counts, and matching venue support, not
calibrated percentages. New results appear in Concordances pré-match. The
automatic scan publishes both windows and markets under directional_watchlists;
this is a watchlist rather than the settled production performance ledger.
A separate prospectively frozen journal remains to be constructed before
claiming measured real-world prediction performance.
