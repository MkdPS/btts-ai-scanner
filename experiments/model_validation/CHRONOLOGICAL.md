# Extended chronological validation — 19 December 2026

**Research only. No modification of production algorithms, thresholds or selections.**

Input pinned to main commit bb53a71718d770801f1f946871d63e45d25fc91d:
- data/matches_archive.json blob d54afc559ba74554e8763f9c121e859a20435030 (11,790 records).
- data/goal_events.json blob 7683d5fed736cd59fefd7c7b62a287ff6410f2eb.
- Domestic whitelist, strict finished integer scores, unique IDs, no ambiguous team/date league-seasons; 609 records outside whitelist, 512 records quarantined because a team appears more than once on the same calendar date. 10,669 remaining, 10,644 with reconciled goal events. The country/league metadata are provider-reported; calendar and playoff/regular-season distinction are not externally certified.
- Strictly earlier days within the same league-season only. 30 prior league matches and current engine sample requirements; candidate venue statistics require at least five observations per venue. Matched cohorts per market.
- Train fixed logistic recalibration only on outcomes through 31 October; score all models on 1 November–18 December. No threshold tuning, 75 unchanged. The historical test overlaps the earlier pilot, so it is not truly unseen prospective evidence. Report also separates December and leagues outside the original pilot.
- No odds, xG, lineups, or motivation data fabricated; no profitability claim. Live Late Goal cannot be evaluated using final events without the actual observed state and time.
- Full metrics (Brier and log-loss for probabilities, reliability bins, counts, Wilson intervals) in chronological_2026-12-19.json. Intervals are descriptive, not independence-adjusted; a lower Brier does not prove calibration on its own.

| Market / model | Test n | Retained | Won | Hit rate | Brier |
|---|---:|---:|---:|---:|---:|
| BTTS current | 2053 | 99 | 58 | 58.59% | .271896 |
| BTTS smoothed Poisson | 2053 | 53 | 33 | 62.26% | .251232 |
| BTTS direct venue recurrence | 2053 | 45 | 29 | 64.44% | .252296 |
| BTTS calibrated current | 2053 | 0 | 0 | — | .247897 |
| BTTS league | 2053 | 0 | 0 | — | .248406 |
| FH current (score) | 2026 | 2 | 1 | 50% | — |
| FH direct venue recurrence | 2026 | 828 | 632 | 76.33% | .203819 |
| FH calibrated current | 2026 | 609 | 449 | 73.73% | .200739 |
| FH league | 2026 | 766 | 574 | 74.93% | .201339 |

BTTS training: 3,083. FH training: 3,050. Each test spans 59 leagues.
Current BTTS predictions 75–80 averaged 77.28% but realized 57.81% (64 matches). Calibration improves the aggregate loss but removes all >=75 selections. Do not equate the current percentage with a calibrated probability. The direct recurrence selects fewer BTTS matches but does not beat the league benchmark on Brier and confidence intervals overlap. FH recurrence has 76.33% observed vs 74.93% league baseline; its overall Brier is worse and it retains 41% of the evaluated cohort, so no winner is established. The calibrated FH score also fails to establish a material advantage. No promotion without a frozen prospective holdout and sufficient evidence.

Reproduction from the pinned input files (original JSON or reduced archive retaining the same fields):
```bash
PYTHONPATH=. python experiments/model_validation/chronological.py data/matches_archive.json data/goal_events.json --out /tmp/chronological.json
PYTHONPATH=. python -m unittest discover -s tests -p 'test_chronological_model_validation.py' -v
```

## Learning and evidence catalogue

Prioritize public reproducible methods over claimed tipster hit rates. Do not treat any publication's results as proof of performance on our markets.
- Dixon & Coles (1997): [football score model](https://doi.org/10.1111/1467-9876.00065). Candidate: score dependence, dynamic team effects, learned only on past data.
- [Soccermatics](https://soccermatics.readthedocs.io/en/latest/) / [Friends of Tracking xG lecture](https://www.youtube.com/watch?v=bpjLyFyLlXs): xG and football context; test only if coverage and rights allow, no synthetic xG.
- [Hyndman & Athanasopoulos, Forecasting: Principles and Practice](https://otexts.com/fpp3/): free book, time-aware validation.
- [Probability calibration](https://scikit-learn.org/stable/modules/calibration.html): reliability plots and proper scoring rules. Applied in this experiment without a new production dependency.
- Maia et al. [Stochastic modelling of football matches using dynamic regressors](https://doi.org/10.1016/j.ijforecast.2025.10.006): investigate live score state, remaining time and red cards only when captured before the result.
- StatsBomb [open data](https://github.com/hudl/open-data): selected competitions, research attribution conditions; candidate for independent event validation, not a worldwide live replacement.
- [StatsBomb football analytics podcast archive](https://open.spotify.com/show/2EgxEas2CUsGpuH5AGWnAO): xG episode (June 2022), concept exploration, not proof of predictive success.
- Forrest & Simmons (2000), [football tipster performance](https://doi.org/10.1016/S0169-2070(00)00050-9): demonstrates why to compare professional judgment against objective baselines; not direct evidence in our markets.
- [Football-Data.co.uk](https://football-data.co.uk/data) offers free archives but explicitly restricts AI/bot/data-training products; don't ingest automatically without permission.

Next: define a frozen prospective cohort with versioned observations and independently settled outcomes; evaluate direct recurrence and calibrated baseline in shadow only; compare Dixon–Coles and further features only with verified data. Keep production unchanged and live Late Goal separately evaluated. No paid course or provider purchased.
