# Academy v2 — protocol, tests and reproducible research

## Source distinction

The private training PDFs supplied by the user ("Classement des équipes PS", 2023,
and "la checklist du parieur gagnant", 2023), the training materials and public video
review in `experiments/team_goal_a/VIDEO_REVIEW_2026-12-20.md` establish the rules.
Only original summarized criteria are stored here; no copies of private training
materials or personal data. The old 2023 club list is not current structural evidence.

### +0.5 team
- Prior five completed seasons; at least four attest the structural category.
  TOP1 title contender; TOP2 regular UCL; TOP3 regular UEL/UECL; TOP4 recurrent
  maintenance fight; OTHER separate. Cumulative hierarchy for TOP1–3 is a
  research convention, not a quotation from the trainer. A single atypical
  season does not erase structural status.
- Corroborate seasons with dated budget and ambitions evidence, not current
  rank or club reputation alone. Internet source and reviewer are required.
- Home TOP1–4, away TOP1–2. Immediately previous league match at opposite venue
  was a draw or loss. Stakes and structural disparity must be documented, including
  survival or a place to gain/defend; peer TOP4 disparity requires real evidence.
- Document opponent suitability and defensive weakness. No additional arbitrary
  probability threshold. Current rank alone is not an exclusion.
- Match outcome = target scores >=1 goal in regulation; first half descriptive.

### LDEM
- Favourite structurally TOP1/2 away, immediately previously at home with draw
  or loss. This corrects the older v1 factual test, which accepted any venue and
  reviewed only three seasons for TOP. Preserve v1 history and never merge cohorts.
- Favourite conceded in each of two most recent away league fixtures.
- Home outsider, more wins than losses in last five league matches, at least
  seven goals total, scored in each of its two most recent home league fixtures.
- Document disparity, concrete sporting stakes (defend or gain, by prior user
  decision), favourite's scoring capacity, outsider attacking behaviour and
  goal distribution. A numeric cutoff for shots, possession, xG or concentration
  was not given; no invented threshold. Supporting comparison and reaction after
  conceding, together with the outsider defence, are optional science extensions.
- Require all mandatory fields; false excludes; missing remains unknown.
- The corrected prospective queue is a filtered subset of frozen v1 observations,
  not a current full v2 scanner, not validated predictions. Recheck intermediate
  matches and contextual evidence before any prospective v2 admission.
- No odds, ROI or probability claim.

## Implementation and test protocol

`protocol.py`: strict tri-state chronological gates. Inputs are exact league
histories and independently reviewed dated contextual claims; the functions
check format, completeness and chronology, not the truth of a URL.
`historical.py`: replay complete OpenFootball seasons, same-day batch withholding,
no use of current or future score in features. Uses original rank and
stake proxies from team-goal A only for the explicitly labelled descriptive
cohorts. LDEM factual v1 and corrected v2 are matched on complete input windows.
TOP4 not identified via generic non-European ranks. Second division results
corroborate past lower-division status for top-flight teams; standalone second
division TOP targets need a separately specified promotion tier protocol.
No strict review evidence is included; strict report therefore stays empty.
No source result is retrospectively added to prospective selections.

```bash
PYTHONPATH=. python -m experiments.academy.historical --sources sources --output experiments/academy/report.json
python -m unittest discover -s tests -p 'test_academy*.py' -v
```

15 complete windows / 5,404 matches: historical descriptive audit, not a
prospective holdout. 4,666 matches have the full factual LDEM windows.
The old factual rules give 255/464; corrected give 201/373 (53.89%, Wilson
48.81–58.88%). Baseline on same complete windows 2,546/4,666 (54.56%).
The correction removes 91 cases. Only two have corrected factual plus
proxy structural eligibility, neither has proxy stakes. No strict LDEM
conclusion. Original TOP proxy cohort 17/18, 14/18 scored first half;
controls 24/36. Too small for claims; not independent of earlier work.
Intervals nominal, not adjusted for repeated clubs and model selection.

## Public views

`/research/ldem`: corrected LDEM, independent historical comparison, partial
archive queue, links to original version and TOP. The old prospective collection is frozen as an archive; the corrected v2 collector starts independently.
`/research/team-goal-a`: prior TOP selection/research preserved; new protocol card.
`/api/experimental/academy`: frozen v2 report with read-only queue (stale/missing
source => unknown); no API to place wagers or modify production selections.
The previous BTTS and paused scanners are unchanged.

## Next evidence work

1. Build verified season-level sporting evidence for both teams (budget/ambitions,
   title challenge, UEFA access rules, maintenance) over the five prior seasons.
2. Collect pre-match facts on stakes, opponent suitability and behaviour. Ensure
   results hidden from reviewers; record review time and source before kickoff.
3. Populate the separately versioned prospective v2 review registry with verified contextual evidence; no auto-promotion from proxy.
4. Only after enough independent prospective observations compare variants,
   calibration where appropriate, and observed outcomes including failures.

## Prospective v2 collector

`prospective.py` starts with a new empty registry, never imports v1 observations.
Uses fresh exact-input archive and scan admission from the old collector in memory,
only same-UTC-day fixtures and history synchronization, ten-minute minimum lead.
The LDEM v2 factual criteria and five-season review gate are independently applied.
Settlement uses existing verified final-score ledger. Strict reviews are still empty;
review format requires match ID, research identity, kickoff, actual reviewed_at,
five completed season rows (team = stable provider ID) with cited budget and
ambition evidence, and exact fixture/criterion claims, including stake type and
consequence. No invented positive evidence.
The previously scheduled LDEM workflow now exclusively publishes v2 state and
report in separate files on ldem-validation-results, retaining v1 files unchanged.
