# First-half goal: matched recurrence, form and multi-signal test

19 December 2026 — research only. Target is whether **either team** scores
during the first half, including recorded 45+ stoppage time; not the probability
that an individual team scores. Same pinned score archive and goal-event
blobs as the previous study (d54afc559ba74554e8763f9c121e859a20435030 and
7683d5fed736cd59fefd7c7b62a287ff6410f2eb). 11,790 archive rows; 10,669 domestic
eligible records, 10,644 whose event lists reconcile to final scores and have
valid team attribution and goal phase. 609 records outside the domestic
whitelist, one ambiguous league-season with 512 records quarantined.
No missing event list treated as a no-goal match.

3,050 training predictions through 31 Oct, 2,026 matched test predictions
1 Nov–18 Dec, 59 test leagues. Prior league-season matches strictly before
the target calendar day. Same eligibility and threshold 75 as prior comparison;
no test-set tuning. Venue regularization uses five equivalent league matches;
recency weighting fixed at a 90-day half-life. The last-five form rate averages
the two teams' complete recent match-incidence rates, heuristic shrinkage
toward league rate using ten observations (not proof of independence).
Conservative minima are scores, not calibrated probabilities.
Poisson uses first-half goal counts and home/away attack/defence rates with
league shrinkage. Logistic model fixed scales and ridge .01, fitted to six
features using only pre-November targets: league incidence, venue incidence,
time-decayed venue incidence, last-five shrinkage, raw current score and
first-half Poisson. No odds, xG, lineups, or motivation data invented.

| Model | Retained | Won | Hit rate | Brier | Log loss |
|---|---:|---:|---:|---:|---:|
| Current score | 2 | 1 | 50.00% | — | — |
| League rate | 766 | 574 | 74.93% | .201339 | .592437 |
| Venue direct | 828 | 632 | 76.33% | .203819 | .600554 |
| Calibrated current | 609 | 449 | 73.73% | .200739 | .591093 |
| Recent venue direct | 804 | 613 | 76.24% | .202751 | .597355 |
| Smoothed last-five | 922 | 667 | 72.34% | .209242 | .616677 |
| Venue minimum (score) | 481 | 363 | 75.47% | — | — |
| Concordance recent (score) | 364 | 268 | 73.63% | — | — |
| First-half Poisson | 736 | 550 | 74.73% | .206883 | .606362 |
| Logistic combination | 618 | 464 | 75.08% | .200497 | .590418 |

Direct venue recurrence has the highest observed hit rate, but 828/2026
matches retained and poorer Brier than the simple league incidence. High
historical market base rate makes this a difficult benchmark. The logistic
combination has the lowest Brier, but only a marginal gain over calibrated
current (.000242) and league incidence (.000842). Hit rate intervals overlap
(venue 73.32–79.10%, league 71.75–77.87%, logistic 71.52–78.33%).
Stricter concordance reduces volume without improving hit rate. December
venue direct 266/336 (79.17%), logistic 192/242 (79.34%), and league
230/295 (77.97%). These subsets overlap older experiments; no independent
confirmation or significance claim. The current score selected only two
matches, too few for a reliable hit-rate estimate. No variant proven superior;
do not promote on these results.

Full report: first_half_2026-12-19.json, includes calibration bins, intervals,
all-population rates and subset comparisons.

Reproduction:
```bash
PYTHONPATH=. python experiments/model_validation/first_half_research.py data/matches_archive.json data/goal_events.json --out /tmp/first-half.json
PYTHONPATH=. python -m unittest discover -s tests -p test_first_half_research.py -v
```

The next step freezes matched prospective first-half observations using
stable fixture identity and strictly verified archive/event history.

## Frozen prospective cohort, v1

The independent first-half workflow runs after each successful global scan,
reads the existing snapshot and performance journal plus the checked-out
archive/cache/events, and writes only the first-half-validation-results branch.
It does not call PitchAPI or modify any production selections.

It reuses the established prematch timestamp, version, stable match/league/team
identity and archive cutoff checks. Requires exact history generation time,
matching league-season count and full event coverage in the production cache;
all prior event lists must pass the stricter team attribution/phase verification.
Reconstructs the production first-half inputs and score exactly from the
archive and compares against cached inputs and scan metadata. If any mismatch,
ambiguous identity, event gap, or insufficient venue sample, abstain.
First eligible observation frozen per market/match; screenshot/scan dates are
not backdated. Logistic coefficients fitted through 31 Oct are frozen in code.
Compare the identical settled population for all ten model scores. Only
verified first-half goal times can settle outcomes. The provider has not
been independently corroborated; no odds or profit claims. No auto-promotion.

Dry run on a real recent scan: 86 admissible observations, 15 rejected due to
unmatched/incomplete league event archive and seven due to inadequate candidate
inputs. No resolved observations; the dry-run state is deliberately not seeded.
