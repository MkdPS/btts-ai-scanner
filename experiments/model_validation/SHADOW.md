# Independent prospective calibration shadow (v1)

A live research-only measurement of the two frozen calibration functions from
the historical report dated 19 Dec 2026 (main commit fd70466623e3e83c4a7dd829ae3cc23687598254).
The two logistic parameter pairs are hard-coded, not refit as outcomes arrive.
The score and threshold (75) of production are never changed.

After a successful Global football scanner run, an independent GitHub Actions
job reads the same revision of the existing snapshot and performance journal.
There are **no additional PitchAPI requests** and no writes to scanner-results,
Render, or the production result files. The job publishes only
`shadow_state.json` and `shadow_report.json` on `model-validation-results`.
It also runs on initial workflow deployment and can be dispatched manually.

The first eligible observation is frozen per stable match ID and market:
- explicit model version, current score/decision consistency, no ambiguous ID;
- explicit provider kickoff, not_started, observed_at within the source scan,
  snapshot not older than 45 minutes, and at least 10 minutes before kickoff;
- the experiment's actual runner capture timestamp and source revision are saved;
- raw and calibrated scores saved unchanged, on the same captured observation.
- Already settled or conflicting kickoff entries are excluded. Later rescans
  cannot change the frozen observation. If a match is rescheduled, the original
  observation is unresolved, not silently joined to the new kickoff.

Outcomes use the same validated facts as the prospective audit, only when the
journal has a consistent match identity, kickoff, final result and settlement
time after capture/kickoff. FH additionally requires reconciled goal times.
Reported coverage, pending counts, Brier/log loss (probabilities only),
calibration bins, hit rates, Wilson intervals and selection counts compare the
same resolved observations. No rate appears for an empty selection cohort.

Important limitations: the input journal and snapshot share a provider; the
capture timestamp is not an independent proof of publication time; the
snapshot lacks stable league IDs, so the domestic-only historical population
cannot be certified in this prospective cohort. No odds, xG, or player data;
no profitability claims. Late Goal must use its own live observation cohort.
The raw FH score is not a calibrated probability. The calibrator may produce
zero scores above 75; this does not establish a successful strategy.
No automatic promotion. The next experimental step is stable fixture identity
for direct venue-rate and Poisson variants; the state is deliberately separate
so adding a new candidate requires a new frozen protocol.
