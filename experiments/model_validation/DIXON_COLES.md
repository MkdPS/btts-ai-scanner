# BTTS: Dixon–Coles low-score correction and recent-form experiment

19 December 2026 — isolated research, no production changes.

## Protocol

Same match archive (blob d54afc559ba74554e8763f9c121e859a20435030) and
matched BTTS population as the extended chronological report. 11,790 archive
records, 10,669 domestic eligible records (609 outside whitelist, 512 quarantined
because a team appears more than once on the same calendar date).
3,083 pre-November training predictions and 2,053 test predictions from November
1 through December 18, 59 test leagues. The date-only archive is not an
independently audited complete schedule. Earlier days of the same league-season
only; no same-day matches. Minimum production historical sample sizes preserved.
All models compared on the identical test matches, fixed threshold 75.

Four candidates in addition to the prior comparators:
- regularized Poisson, with and without Dixon–Coles low-score adjustment;
- time-decayed Poisson, with and without the same low-score adjustment.
  Fixed exponential weighting half-life 90 days, five equivalent league
  observations as shrinkage prior. The league home/away mean stays unweighted.
  Both hyperparameters fixed before running this evaluation, not optimized
  on the test outcome.
- The correction follows Dixon & Coles, [1997 paper](https://doi.org/10.1111/1467-9876.00065)
  and its documented low-score factor in [footBayes](https://cran.r-project.org/package=footBayes).
  It is an adaptation: venue rates rather than a jointly fitted team-strength
  model. With fixed rates, only the four low-score cells change and only the
  1–1 cell enters the BTTS adjustment. Fit rho on training only via fixed
  grid maximum log-likelihood; apply positivity bounds using the predicted
  rates only. Rho = -0.029 (regularized) and -0.032 (decayed), no test clipping.
- No odds, xG or lineups. No new data requests, dependencies, thresholds or
  production picks.

## Results

| Model | Retained | Won | Success | Brier | Log loss |
|---|---:|---:|---:|---:|---:|
| Current BTTS | 99 | 58 | 58.59% | .271896 | .757894 |
| League frequency | 0 | 0 | — | .248406 | .690131 |
| Direct venue recurrence | 45 | 29 | 64.44% | .252296 | .698651 |
| Smoothed Poisson | 53 | 33 | 62.26% | .251232 | .696601 |
| Calibrated current | 0 | 0 | — | .247897 | .689096 |
| Time-decayed Poisson | 38 | 28 | 73.68% | .248772 | .691195 |
| DC correction, smoothed | 54 | 34 | 62.96% | .251130 | .696421 |
| DC correction, time-decayed | 41 | 29 | 70.73% | .248766 | .691220 |

The time-decayed Poisson gives the best historical hit rate among the tested
models that selected matches, but only 38 picks; its 95% Wilson interval
57.99–85.03% overlaps the current model's 48.74–67.79%. Its Brier is slightly
worse than simple league frequency and the calibrated current reference. Its
December subset is 8/11 (72.73%) and outside the original 13-league pilot
27/37 (72.97%). These subsets are not independently validated.
The low-score DC correction adds very little (Brier change .000102 for
smoothed, .000006 for time-decayed); the decayed DC selection hit rate is
lower than decayed independent Poisson. No claim of significant improvement
or profitability. Ordered tests and related fixtures create dependencies;
intervals are descriptive and not adjusted for multiple comparisons.
The historical holdout overlaps prior experiments; neither model is
approved for production. The decayed Poisson is the next prospective
candidate, not a validated strategy.

Full results and bins: dixon_coles_2026-12-19.json.
Reproduce on the pinned original archive (or reduced copy retaining the same fields):
```bash
PYTHONPATH=. python experiments/model_validation/dixon_coles.py data/matches_archive.json --out /tmp/dc-report.json
PYTHONPATH=. python -m unittest discover -s tests -p test_dixon_coles_research.py -v
```

Next: expose stable league/team IDs and season from the scanner as research
metadata only, then freeze pre-match time-decayed predictions, on a separate
prospective cohort with matching historical coverage and timestamped capture.
Existing production thresholds and independent calibration shadow stay intact.
