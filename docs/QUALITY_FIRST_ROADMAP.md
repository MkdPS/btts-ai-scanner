# Quality-first roadmap

This roadmap governs the three scanners: BTTS, First Half Goal and Late Goal.

## Non-negotiable selection policy

- Keep the existing minimum selection threshold at **75/100**.
- Prefer no selection to a weak or poorly supported selection.
- Never describe the First Half Goal or Late Goal score as a probability.
- BTTS is a simplified Poisson probability estimate; its calibration must be measured empirically.
- Do not silently fill missing statistics, fabricate odds, or infer unavailable match outcomes.
- Preserve the original model version and its predictions before testing changes.

## Priority 1 — Data reliability

### Existing safeguards confirmed in the code
- The automated pipeline currently uses PitchAPI. FootyStats, SoccerStats and Flashscore are not connected to the automatic pipeline.
- BTTS requires at least 8 season matches per team and 5 matches in the relevant home/away split.
- First Half Goal and Late Goal are withheld when a league's event history is not marked complete.
- xG and xAG are excluded by design.

### Work to complete
- Expose a per-selection data-quality report: event coverage, sample sizes, venue sample sizes, cache timestamp and source.
- Distinguish unavailable data from a genuine zero-event match.
- Add freshness and schema validation for historical caches and provider responses.
- Add minimum event-sample rules for both goal-period engines, based on evidence rather than arbitrary thresholds.
- Block a selection if required fields, sample sizes, event coverage or timestamps fail validation.
- Keep a visible reason code for every blocked candidate.

### Acceptance criteria
- Every displayed selection can be traced to its source, sample sizes and cache generation time.
- Incomplete or stale required data cannot produce a selected pick.
- A successfully fetched match with no goals remains distinguishable from a match whose events were not fetched.

## Priority 2 — Automatic failure analysis

### Work to complete
- Persist the prediction snapshot before kickoff (or at the live selection minute), including model version, score/probability, feature breakdown, sample sizes and data-quality metadata.
- Settle each prediction only from a verified final result or event feed; keep pending/unknown outcomes separate from losses.
- For each miss, record a factual diagnostic: which input dimensions were unusually weak/strong, whether the match data was complete, and whether the miss reflects ordinary outcome variance or a data/logic defect.
- Aggregate miss patterns by scanner, competition, home/away split, sample-size band and model version.
- Never change model weights automatically from a single miss or from the same data used to report performance.

### Acceptance criteria
- Every settled selection has an auditable prediction snapshot and a traceable settlement source.
- Unsettled or unverifiable outcomes are excluded from hit-rate and ROI denominators.
- Failure reports describe evidence and do not claim that a single match proves a causal explanation.

## Priority 3 — Scientific model/version comparison

### Work to complete
- Assign an immutable version identifier to each scanner configuration and scoring formula.
- Preserve a frozen baseline for BTTS, First Half Goal and Late Goal.
- Evaluate proposed versions on chronological out-of-sample data; do not tune and evaluate on the same matches.
- Compare each scanner separately. Do not combine their hit rates.
- For BTTS, report Brier score and calibration bins with sample counts; distinguish calibration from discrimination and raw hit rate.
- For First Half Goal and Late Goal, report hit rate, sample size and uncertainty intervals. Their 0–100 scores are ranking scores, not calibrated probabilities.
- Record odds only when actually captured for that selection. Report hit rate separately from yield/ROI; do not calculate ROI when required odds or stake information is missing.
- Promote a new version only when the comparison is sufficiently powered and shows a repeatable improvement without material data-quality regressions.

### Acceptance criteria
- Each historical prediction can be tied to the exact model version and feature snapshot that generated it.
- Baseline and candidate versions are evaluated on the same untouched chronological holdout.
- Reports show sample counts and uncertainty, not just percentages.
- A model change cannot overwrite or relabel historical predictions.

## Six-week observation protocol

1. **Weeks 1–2 — Instrumentation and data checks:** verify that predictions are captured before outcomes, that duplicate prevention works, and that data-quality blocks are visible.
2. **Weeks 3–4 — Monitoring:** monitor the three scanners separately; review missing data, settlement delays and failure patterns without tuning the frozen baseline.
3. **Weeks 5–6 — First evaluation:** report sample counts, hit rates, confidence intervals, BTTS Brier/calibration where sample sizes permit, and ROI only where real odds and stakes are available.
4. **Decision after week 6:** classify evidence as promising, inconclusive or negative. Extend observation when the sample is too small; six weeks alone do not prove long-term profitability.

## Current implementation notes

- The current pipeline has event-history completeness gates and BTTS sample-size gates.
- The current First Half Goal and Late Goal engines use the agreed 30/25/20/15/10 weighted score. Their component overlap and statistical validity still require audit.
- The performance ledger has a fix for distinguishing pre-match and live Late Goal selections.
- A separate data-quality indicator, immutable model-version snapshots and structured failure diagnostics are roadmap work; do not imply they are already implemented.
