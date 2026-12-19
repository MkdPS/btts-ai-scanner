# Independent prospective BTTS recency and low-score correction (v1)

After the matched historical pilot of 19 Dec 2026, freeze the six BTTS
comparators on a **new research cohort**, separate from the calibration-only
shadow. No production score, eligibility criterion, threshold, or provider
request is changed. The scanner exports its existing stable league/team IDs
and cache season under research_identity solely for traceability.

The workflow runs after successful Global football scanner runs, and on initial
deployment. It reads a pinned scanner-results revision and its existing
performance journal, and the archive/cache from the checked-out main revision.
No new provider or live odds calls. Results are published only to
recency-validation-results (recency_state.json and recency_report.json).

Admission:
- Reuse the calibration shadow's strict first, versioned pre-match observation
  rules (scan no older than 45 minutes, verified not_started, at least ten
  minutes until kickoff).
- Match league-season and both stable IDs, never team names; use the same
  domestic whitelist and historical sample minima as the retrospective model.
- Require the cache generation timestamp exactly matches the source scan,
  precedes the source scan, and is at most 72 hours old. Only archive days
  strictly earlier than the original scan UTC date enter calculations.
- Exclude repeated team/day groups, a future fixture already present in
  the archive, and any league whose count differs from the cache.
- Rebuild the score history and check exact current BTTS inputs, score, team
  and venue counts against the actual scan AND archive cache. A mismatch
  abstains, not an approximation; a same-day completed match in cache can
  therefore exclude the entire group until a later scan.
- Save source and archive commit, original observation and runner capture
  timestamps, history timestamp, cutoff, identity, sample counts, candidate
  intensities and scores. First eligible observation per match is frozen.
- Time decay is fixed at 90 days with prior five matches. Weight relative to
  the already-known kickoff calendar date; only prior scan-day history is
  available (an observation several days before kickoff has less history than
  a historical replay just before the match). DC low-score rho is frozen at
  -0.032 from the pre-November fit. No outcome-based retuning.

Compare current score, historical league frequency, regularized Poisson,
time-decayed Poisson, time-decayed Poisson with DC correction, and the frozen
calibrated current score on the same settled cohort. Pending/conflicting
outcomes remain unresolved. Both shadows use the same verified journal,
not independent data corroboration. Capture timestamps are runner times,
not independent proof of publication; ten-minute lead and a five-minute
job timeout limit capture risk. No odds, profit estimate or automatic
promotion. Existing calibration shadow untouched.

The first run may show zero observations if Render has not deployed the
identity metadata, cache versions differ, or the source scan is stale.
This is intentional, and the report exposes exclusion reasons.
