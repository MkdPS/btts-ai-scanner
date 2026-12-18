# Experimental home team goal model v1
Independent of the BTTS, First Half Goal, Late Goal and live timing engines. Nothing is imported by the production scanner. This module does not place bets.

Target: home team scores at least once in regulation time. The score is a heuristic screening index, **not** a calibrated probability. Its four components are home scoring frequency in up to 10 home matches (40%), away conceding frequency in up to 10 away matches (35%), home scoring in its last five overall (15%), and away conceding in its last five overall (10%). Venue components are smoothed toward the preceding league home-scoring frequency with three prior-equivalent observations. Parameters were chosen as experimental design assumptions, not estimated weights. At least eight prior matches per team, five per relevant venue, and 30 prior league matches are required. No same-day data is used. Threshold = 75. A separate experimental proxy requires the last home team's league result to be a draw/loss away and its observed same-season points-per-match advantage to be at least 0.5. This is not a long-term ability rating, and genuine sports stakes/urgency are explicitly unavailable. No complete-context selections are emitted.

The pilot is restricted to 13 explicit domestic league identifiers already in the project's archive. It is not a worldwide validation. The archive is current-season and date-only; it does not certify complete schedules, contemporary corrections, or phase information. The code quarantines leagues with same-day team conflicts, excludes non-final/invalid rows, excludes non-pilot leagues and does not infer a missing score. The pilot start is fixed at November 1, 2026; matches earlier than the prediction day provide rolling history. Pilot results are retrospective and not an independent prospective validation. Nominal Wilson intervals assume independent observations; repeated teams and leagues make this assumption imperfect.

Run:
```bash
python experiments/but_equipe/team_goal.py data/matches_archive.json
cd experiments/but_equipe
python -m unittest -v
```

Pilot on archive blob 5066dacefa34682987f1dd2ea1a9dd12bb129c84 (retrieved December 18, 2026):
- 2,191 pilot league records, 785 evaluation matches Nov 1–Dec 17, 2026.
- 115 without sufficient sample; 670 eligible.
- All home teams: 620/785, 78.98%.
- Eligible home teams: 528/670, 78.81%.
- Statistical score ≥75: 367/454, 80.84%, nominal Wilson 95% 76.96–84.19%.
- Score + proxy: 57/70, 81.43%, nominal Wilson 95% 70.77–88.81%.
- No ROI: verified entry odds are absent. Improvement is modest and uncertain; do not activate in production based on these results.

Next: validate data completeness and real pre-match contexts, define a prospective simulation with fixed parameters and independent baselines, and only then consider a separately displayed experimental scanner. Existing strategy thresholds are unchanged.
