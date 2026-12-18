# Independent team-goal research v2

The existing home-team v1, the three production methods and timing experiment remain unchanged. V2 adds symmetric home/away team-specific goal scoring, an exploratory relative-strength screen, a documented human context review and immutable prospective tracking. No production selections, no execution of bets and no inferred odds.

## Two separate configurations
- General research: one specified team to score at least once. The statistical index uses observed scoring and opponent-conceding rates at the relevant venue and over five matches. The index is not a calibrated probability. Minimum 8 team matches, 5 relevant venue matches, 30 league fixtures; threshold 75 stays fixed.
- Separate home-after-away-setback research: the target plays at home following an away league draw/loss. This is a separate contextual flag, not imposed on the general case.

Single-season Elo uses an initial rating of 1500, K=20, home advantage +60 and a target-minus-opponent gap of 100 points as a fixed design hypothesis. No same-day data are used; league and season are isolated. It is an approximation of observed relative performance, not a long-term club hierarchy or an assessment of player strength. A score ≥75 alone is only a research watchlist signal.

## Context review, required for deeper analysis
The engine does not infer a real objective, urgency or suitable opponent from points, club reputation or Elo alone. A reviewer can document claims for each specific team and fixture: target's relative level (low/medium/high; medium/high must mean superior, not just different), specific sporting stake, immediate vs non-immediate urgency, defending vs gaining a position, opponent compatibility, and regular-league vs playoff format. Each needs a dated source link and written reason before observation and kickoff. A completed record has status `documented_review`, NOT automatically verified or validated. A known adverse criterion yields `rejected`; absent/invalid evidence yields `incomplete`. No source contents are fetched or asserted by this module. Actual dated standings, competition rules, objective, multi-season strength and source reliability need independent checks. No wager signal is emitted, including for documented reviews.

Optional review schema: list of objects with `match_id`, `team_id`, and `claims`: one record for each field declared in `CLAIMS`, with `value`, timezone-aware `observed_at`, HTTPS `source_url`, and factual `reason`. Do not fill missing values. Use only independently checked free sources; source strings are provenance, not proof.

## Pilot: 1 November–17 December 2026
Existing archive blob 5066dacefa34682987f1dd2ea1a9dd12bb129c84; same 13 domestic leagues as v1 (2,191 records, 785 target matches). No tuning or selection based on final results; retrospective experiment, not independent validation. Same dates and archive as v1, so it is not fresh holdout evidence.

| Comparison | Target observations | Scored at least once | Observed rate |
|---|---:|---:|---:|
| All eligible home targets | 670 | 528 | 78.81% |
| All eligible away targets | 670 | 468 | 69.85% |
| Both venues eligible | 1,340 | 996 | 74.33% |
| Statistical index ≥75, home | 454 | 367 | 80.84% |
| Statistical index ≥75, away | 265 | 198 | 74.72% |
| Statistical index ≥75, both | 719 | 565 | 78.58% |
| Elo gap proxy alone | 29 | 25 | 86.21% |
| Index ≥75 and Elo gap proxy | 28 | 25 | 89.29% |
| Home after away setback + index + Elo proxy | 7 | 7 | 100% |

Do not interpret 7/7 as sustainable or the 28-observation result as a proven improvement. The Elo-only comparator identifies the same 25 successes; the index additionally excludes one failed target in this sample. Nominal Wilson interval for 25/28 is 72.8–96.29%; correlated games/teams mean nominal intervals may understate uncertainty. Both teams in a fixture are dependent observations, not independent matches. Genuine context unavailable, ROI not measured.

## First prospective cohort
Stored separately in `research_observations/2026-12-18-team-goal-v2.json`. Read-only bridge from existing scanner snapshot blob 7c11bb3f33983b4c00c81cd17958d333316757d5; requires globally unique exact league/name pair within pilot archive, date/time and provider status. Only a subset of the existing scanner's covered fixtures is accessible via this bridge; it is not a worldwide scan. 106 fixtures mapped, 212 team targets recorded before kickoff; 107 ≥75, 105 <75, 6 ≥75 and Elo proxy. All 107 above-threshold targets lack independently checked contextual evidence. No production selection; all 212 results pending at creation. Archive dates must precede observation day. Prospective results are matched on exact identifiers, league, season, UTC date and target venue, with terminal match records available on a later UTC day. Missing/conflicting outcomes remain unresolved. Frozen observation file is never rewritten by settlement.

## Run locally
From this folder:
```bash
python contextual_team_goal.py ../../data/matches_archive.json
python contextual_team_goal.py ../../data/matches_archive.json --scanner-snapshot /path/to/latest_scan.json
python contextual_team_goal.py ../../data/matches_archive.json --fixtures /path/to/normalized_fixtures.json --reviews /path/to/context_reviews.json
python contextual_team_goal.py ../../data/matches_archive.json --settle research_observations/2026-12-18-team-goal-v2.json
python -m unittest -v
```

The optional bridge scans the supplied existing scanner result file, requires it to be at most two hours old at observation, and excludes uncertain identity matches. This experiment is not imported by the production app. No recurring automation is configured. Next: independently verify actual contextual inputs and then track strictly prospective cohorts, comparing with simple baselines, with no modification of the official methods or threshold.
