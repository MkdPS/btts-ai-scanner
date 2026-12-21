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

## Rolling evidence worklist (not selections)

The v2 collector also rebuilds a seven-day rolling LDEM worklist from the same
fresh verified source inputs, with the corrected factual checklist. Entries
are never imported into the prospective cohort merely because they appear in
this worklist. Same-day rechecking, fresh scan/history, stable fixture identity
and all independently reviewed context remain necessary for strict admission.
The UI hides the worklist if scanner input is older than 45 minutes or the
history is not from the current UTC day. No prior worklist is reused.

`structural_evidence.json` starts a negative documentary registry: official
Liga Portugal historical tables show Académico de Viseu in D2 for all five
preceding seasons, 2021/22–2025/26. It cannot be an established TOP1/2 in the
Portuguese top flight under the protocol. This does not assign TOP4 or infer
match outcome. A stable league/team/season mapping is required; the cited
league sources and target fixture were checked independently on 20 Dec 2026.
The JSON validation is not automated verification of source content. Additional
clubs and leagues remain unknown until their evidence is checked.

First financial documentary dossier: SC Braga's full SAD personnel expense
figures for 2021/22–2025/26 (2022/23 and 2024/25 official financial statements;
2025/26 copy of the financial statement hosted by Publicnow). This is actual
personnel expense, not the forecast budget or player payroll alone. The club's
2023/24 annual report documents its Champions League goal. Viseu's five annual
accounts were located on the official club site but amounts were not extracted
and remain null. No financial ratio or strict classification inferred from
these incomplete comparative data. The evidence is accessible under the
collapsed structural documentation on `/research/team-goal-a` and in the API.

## Documentary review of the next LDEM fixtures (20 December 2026)

The 12 factual worklist cases were triaged. Five away clubs have source-backed
contradictions: Viseu (five D2 seasons), Polokwane (two D2 seasons), El Gouna
(relegation and D2), Ayutthaya (two D2 seasons), Charleroi (two Conference-only
Europe playoff campaigns, out of the title/UCL domestic route). Two distinct
incompatible seasons are sufficient to refute a 4/5 *positive* requirement;
this never assigns TOP4 or evaluates current form. Published sources, exact
provider league/team/season mapping, and review date are preserved. The PSL
also lists Orlando Pirates–Polokwane as postponed: an exact-fixture hold avoids
creating a new observation before the original kickoff. This override does not
settle, backdate or otherwise modify the production provider or historical data;
a new kickoff needs fresh verification. The Polokwane hold overlaps the
structural exclusion and is counted only once in the displayed worklist.

The seven remaining cases are mapped English D2/D3/D4 fixtures. They are
retained in a distinct research worklist, not admitted by the D1 title/European
status protocol. Lower-tier strict classification is not inferred. Other
competitions still require full positive documentary proof.

## Lower-tier independent research

`lower_tier.py` audits complete regular D2 schedules for the five major nations,
validating expected league size and all fixture pairs, keeping same-day matches
out of inputs. 32 complete seasons, 13,160 matches; 11,499 complete factual
windows (5,932 BTTS: 51.59%). Corrected facts alone: 366/719 (50.90%).

The promotion proxy is tested separately for England and Germany only:
D1 membership or a D2 promotion/playoff-zone finish in at least 4/5 prior
complete seasons; weaker opponent outside D2 promotion zone 4/5. This is a
proxy, not an official structural classification or budget/ambitions evidence.
Historical England D2 top six and Germany D2 top three reflect the respective
promotion formats; **2026/27 English Championship playoff expansion is not
applied retroactively**. Current promotion boundaries need season-specific
rules. Ambiguous point ties, absent clubs/seasons and lower-tier membership
outside D1/D2 remain unknown. Descriptive stake proxy uses 3 points of the
promotion boundaries after the halfway point; no proof of actual match stakes.
On the known structural-proxy subset the corrected LDEM facts yield 15/20;
with proxy disparity 1/2, plus proxy stakes 1/1. No inference from these small,
selected cohorts. +0.5 opposite venue after loss/draw: 10,217/14,246 versus
5,529/7,753 after victory. Proxy disparity after setback: 21/31, including
3/4 with proxy stakes. These are exploratory descriptive rates, not predictions.
No strict selections and no modification of the original D1 or BTTS scanners.

Reproduce: `python -m experiments.academy.lower_tier --sources sources --output experiments/academy/lower_tier_report.json`.

## Approved D2 promotion protocol (20 December 2026)

User-approved categories, **distinct from the D1 categories**: TOP1 title,
TOP2 direct promotion, TOP3 promotion playoffs, TOP4 maintenance (OTHER for
clubs without the positively documented target status; unknown if evidence is
missing). Relegation from D1 is a TOP1/2 hypothesis if resources, facilities,
squad, staff, experience and ambition corroborate it; promotion from D3 starts
as TOP4 unless evidence supports a stronger level. Neither is an unconditional
strict classification. Retain four qualifying seasons out of the five completed
seasons, even across promotions/relegations. Cross-division history has to be
mapped to the *target D2* with explicit sporting, financial and ambition evidence;
D1 membership alone or a single promotion does not meet the four-season rule.
Current structural evidence corroborates the recurring level, not current rank.
Stake must concern title, direct promotion, promotion playoffs or survival;
season-specific promotion/playoff rules must be verified, not hardcoded from
an earlier season. Same venue/setback, disparity and context requirements as D1.
TOP4 at home only, with positive maintenance and actual disparity evidence.
The existing descriptive historical proxy figures are unchanged and do not
become strict results. Only the five mapped major-country second divisions are
currently enabled; D3/D4 are still excluded. No production selections.

`promotion.py` is the structural evidence gate. `d2_prospective.py` creates
independent LDEM/+0.5 D2 worklists and a new append-only prospective register on
`ldem-validation-results`: `academy-d2-state.json`, `academy-d2-report.json`,
`academy-d2-reviews.json`. Existing Academy v2, A-1, TOP4 and v1 files/history are
not reclassified. Both methods share the verified scanner history reconstruction
(no BTTS score threshold). The shared-history gate currently requires enough
prior matches for the LDEM evidence window, so +0.5 coverage is conservative.
Candidate facts are not selections. Same-UTC-day current history and review,
10-minute lead, exact fixture ID/time/teams and unchanged complete checklist are
required before freezing. Missing/conflicting evidence or results stay unknown.
Final-score journal settlement measures both teams scored for LDEM or only the
specified team scored for +0.5. No minute model or ROI claim.

### D2 review schema

Registry `{"protocol":"academy-d2-promotion-v1","reviews":{}}`. Keys are the
literal `review_key` displayed in the worklist (JSON array of fixture ID,
method and team side). Each review must contain `protocol`, `method` (`ldem`
 or `team_goal`), `side`, `match_id`, `research_identity`, `kickoff_datetime_utc`,
actual `reviewed_at`, the exact complete `checklist` from the current D2 queue,
`fixture_evidence` (dated evidence fields, `confirmed:true`, exact kickoff and
research identity), `seasonal` (five records per team as in `protocol.classify`,
plus `protocol`, `source_division` integer, `division_evidence`,
`equivalence_evidence` and `rules_evidence` if source division is 2), `profiles`
(keyed by stable team IDs, each with usual dated evidence fields, `protocol`,
`team`, target `league`, current `season`, `previous_division`, `corroborated_level`,
`budget_evidence`, `ambition_evidence`, `rules_evidence`, `transition_evidence`,
and `transition_level_evidence` when last division was not D2. TOP1/2/3 also require `promotion_eligible:true` and dated `eligibility_evidence` documenting actual eligibility under the season rules; reserve/dependent sides may be barred, e.g. Spanish federation regulations (https://rfef.es/sites/default/files/2025-11/20251112_Reglamento_de_Competiciones_2025.pdf). This is not a blanket TOP4 assignment.). All evidence
objects carry actual `source_url`, `published_date`, `reviewer`, `reason`, as
in the existing protocol. All claims bind to exact fixture, team, date, league;
LDEM and +0.5 mandatory claims remain identical to D1; stake kinds restricted
to title/promotion/survival, with `promotion_route` direct/playoff for promotion.
Never infer a positive claim from the format or from automated rank proxies.
The registry is empty at launch until all independently dated sources exist.

## Documentary inventory and validation milestones (21 December 2026)

`d2_documentary_registry.json` is a dated, **non-classifying** intake from the
05:57 UTC D2 report: 38 clubs, 190 completed season memberships, 189 sourced
ranks (one tied Serie C rank unresolved). Historical tables are predominantly
secondary archives; they cannot certify a TOP label. 19 distinct fixtures / 33
method-side dossiers: 18 exact calendars corroborated by official sources
(7 dated, 11 dynamic); Lincoln–West Brom date official, kickoff from a secondary
source only. The new six Serie B fixtures use explicit local-time team calendar
pages (some home-page attributes expose UTC). RFEF's dated referee appointment
confirms Celta Fortuna–Eldense: 20:30 CET on 21 December; Celta's own July statement
describes its developmental objective, not promotion. RFEF Circular 84, dated 30 June 2026, article 16, confirms Spanish reserve teams
may win the D2 title but cannot earn D1 promotion or contest promotion playoffs.
Celta Fortuna is explicitly identified as the reserve by its club; no promotion
stake, no inferred TOP class. Other countries require their own regulations. Cross-checks resolve an erroneous 99-point tally for
Cesena in 2023/24 to 96 from its own club; Carrarese and Vicenza tie-break source
discrepancies are explicitly noted.

Seven clubs have partial accounting data, seven have partial ambition statements.
Ascoli's president describes consolidation of the division; Sampdoria reports
2025 company production value, not a current football budget. These measures
retain their accounting definitions, scope and period. They are **not** five-year
comparable budgets or contemporaneous match stakes. All cases still require
context and same-day factual recheck. Neither this inventory nor its API summary
is a strict review. `d2_documentary.py` validates identity, chronology, checklist
and scope; it cannot verify the truth of an external statement. No outcomes
are included.

The D1 documentary worklist for +0.5 has thirteen pre-match contextual sources out
of 73 cases. Four more concern Manchester City–Liverpool, Liverpool–Manchester City,
Tottenham–Liverpool and Manchester City–Brighton.
They document title or European stakes to varying degrees; exact consequences
and other criteria may remain missing. This extra context is retrospective and
not independently blinded; legacy rates and historical results are not changed.

`team_goal_prospective.py` creates the distinct corrected D1 +0.5 prospective
cohort (`academy-top-v2-state.json`, `academy-top-v2-report.json`, and
`academy-top-v2-reviews.json`) in `ldem-validation-results`. It reuses the
Academy v2 historical-classification and claim gates, never migrates A-1/TOP4
observations. The factual queue is a worklist; every row requires fixture and
D1 competition evidence, even for an unmapped league, and explicit seasonal
sporting, financial and ambition evidence for **both** clubs. The published
review schema is `{"protocol":"academy-team-goal-prospective-v2","reviews":{}}`;
keys are exact `review_key` arrays `[match_id,"team_goal",side]` serialized as
JSON. A review has `protocol`, `method`, `side`, `match_id`, `research_identity`,
`kickoff_datetime_utc`, actual `reviewed_at`, exact current `checklist`,
`fixture_evidence` (usual dated evidence fields, `confirmed:true`, `division:1`,
`competition_type:"league"`, exact kickoff and research identity), `seasonal`
(five `protocol.classify` season records for each club), and `claims` (four
positive, outcome-blind, dated `TOP_CONTEXT` criteria in `protocol.claim`, with
stake gain/defend, concrete consequence and D1-compatible kind). Review and
freeze on kickoff UTC day with at least 10 minutes' lead; registry is empty at
launch. No scope or documentary assumptions replace evidence. Official fixture
holds are excluded. Because the shared reconstruction requires sufficient LDEM
history, +0.5 coverage remains conservative. Historical A-1 is not erased.

`readiness.py` reports strict D1/D2 +0.5/LDEM separately, distinguishing zero
resolved observations from unavailable or stale sources. 100 resolved cases
per cohort is an indicative first review, 300 a more substantial review, not
an automatic pass or profitability proof. Wilson 95% intervals are descriptive
under independence; repeated teams need clustering / temporal validation.
No external odds, return estimates or selection thresholds are introduced.

Scope correction: the Saudi Yelo First Division is the second tier (official SPL, 1 August 2024: https://www.spl.com.sa/en/news/rsl-101-get-to-know-the-saudi-top-flight); provider ID `l_3CB6qX` is excluded from prospective D1 and is not added to the five approved D2 leagues. Unmapped candidate leagues have an explicit `requires_official_d1_verification` status; identity and real division must be reviewed.

`prospective_documentary_notes_2026-12-21.json` contains partial official D1
fixture and context research for the five distinct TOP fixtures due on 21 December
and the Hearts–Hibernian LDEM case on 27 December. Undated sources, explicit gaps
and non-equivalent accounting metrics are recorded separately. It is not consumed
by the eligibility engines, not a strict review and contains no settled outcomes.


### Coverage-first documentary approach

Prioritize leagues where free, verifiable sources cover every required criterion;
the current research focus is England (Premier League and Championship), not
a declaration that either league is fully documented. Incomplete cases in any
league remain unvalidated and outside strict cohorts; do not lower the evidence
requirements or erase earlier work. Transfermarkt's club placement histories
can corroborate division, regular-season finishing rank and points for each of
the five completed seasons. Six Championship clubs (Bolton, Burnley, Cardiff,
Millwall, Swansea and Wolves) now have that secondary cross-check for all 30
records. Public indexed extracts were used where direct access was uneven;
these dynamic histories are not dated first-party proof. Market valuation is
not an actual budget; rank and relegation/promotion alone are not TOP labels.
The remaining seasonal financial/ambition proof, actual disparity and current
sporting consequence must be independently sourced. Millwall and Swansea
accounting additions and the Burnley, Wolves and Swansea ambition notes are
partial evidence only; Swansea's competitiveness statement is not a promotion
target, and the Burnley meeting date is not a verified publication day.
The [EFL statement of 5 March 2026](https://www.efl.com/news/2026/march/05/efl-statement--sky-bet-championship-play-off-format/)
introduces a six-club Championship playoff (positions 3–8) from 2026/27,
rather than four (3–6); historical seasons retain their own format. Do not
derive structural standing or a match-specific stake from these positions.
No eligibility rule, strict review, settled result or production selection is changed.

### German sporting history (21 December 2026)

The documentary-only register `germany_sporting_history.json` contains ten
official DFB/DFL final tables for German D1/D2 from 2021/22 through 2025/26
(180 club-season rows, 44 distinct clubs, 29 with all five seasons in the
top two tiers). Unknown seasons outside those divisions are not classified.
The 35 league-based European qualifying rights and two non-league rights
are separated using UEFA and DFL publications. In particular Frankfurt's
2022 Champions League entry as Europa League winner and Stuttgart's 2025
Europa League entry via the domestic cup are not league-rank evidence.
The 2023/24 German European performance berth is accounted for. The D2
third-place right is a promotion playoff, not guaranteed promotion.

Two clubs now have retrospective five-year accounting series: Bayern's
reported consolidated turnover, and Dortmund's IFRS revenue and personnel
expenses. These have distinct scopes and are not directly equated to current
budgets or to each other. Dortmund's 2025/26 past objective of direct UCL
qualification is separately documented; no current target or five-year
ambition recurrence is inferred. Original publication dates and financial
definitions remain necessary for any time-specific review. Dynamic league
tables are factual sporting evidence, not dated pre-match source material.
`germany_documentary.py` checks internal consistency and source scope; it is
not an eligibility engine and does not authenticate external facts.

The separate supplement `germany_lower_tier_history.json` documents the
40 previously missing club-seasons (34 in D3, six in D4) for those same 44
clubs. Five-year division/rank histories are now complete for all 44, but
only 29 spent all five seasons in D1/D2. Three D4 records (Münster 2021/22
and 2022/23, Sandhausen 2025/26) have official division/rank only, with no
invented points or goal counts. The remaining 217 club-seasons have full
regular-season table rows. The DFB's 24 March 2022 withdrawal decision
explains the 36 counted matches in D3 2021/22. The DFB's 27 May 2023
promotion report confirms that Freiburg II was ineligible for promotion,
so third-placed Osnabrück gained direct promotion and fourth-placed
Wiesbaden the playoff opportunity. A league rank alone is not a promotion
right, a structural TOP category, or an ambition. This supplement is
independent from all eligibility paths; the figures refer to the 44 clubs
already in the D1/D2 register, not every German club.

### Spain, Italy and France: separate documentary registers (21 December 2026)

Three isolated registers cover the ten regular-season D1/D2 tables per
country, 2021/22–2025/26. The validator
`country_sporting_documentary.py` distinguishes first-party tables from
secondary statistical archives and independently corroborated official final
rank/points. It checks the correct league sizes, membership, match counts,
point adjustments and balance of goals and results. It does not authenticate
external sources, infer TOP, or feed eligibility/production. Absence from the
top two tiers is not assumed to be a particular lower tier.

- Spain: 210 top-two-tier rows across 53 identities (including two distinct
  reserve teams); all ten final tables use official federation/club records.
  The RFEF 2022/23 D2 archive omits two final fixtures; the full Racing club
  standings and LaLiga matchday 42 resolve this. Ten separate D3 records cover
  some of the missing history; 34 identities have five documented seasons, 45
  club-seasons still lack tier evidence. Real Madrid's five retrospective
  operating-revenue observations and Leganés' historical maintenance objective
  are partial financial and ambition evidence only. The official squad-cost
  limit archive is a regulatory ceiling, not actual budget or expenditure.
- Italy: 200 rows across 56 identities, 26 with all five seasons in the
  top two tiers. Match totals use secondary sources; 7/10 tables have
  separately verified official rank and points, including all five Serie B
  seasons. Apply official tiebreak order, and use the 11 June 2025 revised
  Serie B standings (Brescia 18th, 39 points after a four-point deduction),
  superseding the May release. The other three tables remain secondary.
  Club identities after insolvency/reorganization and post-season licensing
  are separate checks. FIGC aggregate financial reports are not club budgets.
- France: 190 rows across 47 identities, 29 with all five seasons in the top
  two tiers. These are secondary final tables, not yet official corroborated
  rank/points tables. LFP disciplinary decisions corroborate four of the six
  observed points discrepancies; the Lyon and Bastia cases still need their
  final decision. Bordeaux–Rodez 2022/23 was awarded administratively, not an
  observed goal-event sequence. The DNCG archives supply a path to individual
  accounts but are not yet a complete five-season financial register.

A supplementary local OpenFootball regular-season totals check (no playoffs)
found 15 of 18 available season/division files agree at the **multiset of club
W/D/L/GF/GA totals** level; it does not prove club identity, rank or source
authenticity. Three files have missing final scores: Spain 2024/25 D2
453/462, Italy 2024/25 D1 370/380, France 2025/26 D1 305/306. Twelve of the
30 tables had no local file for this comparison. No historical input file or
past result was edited. This is coverage research, not a backtest or a
profitability measurement. No strict classification or production selection
has been issued; complete all required seasonal financial, ambition, access
rights and match-context evidence independently before any admission.

```bash
PYTHONPATH=. python -m experiments.academy.country_sporting_documentary
PYTHONPATH=. python -m unittest discover -s tests -p 'test_academy_country_sporting_documentary.py' -v
```

### Portugal, Belgium and Netherlands documentary expansion (2026-12-21)

The same read-only register now contains 30 additional regular-season/stage
tables for 2021/22–2025/26 (522 club-season rows, 123 separate club identities).
The previous country registries and production/rule/history files are unchanged.

- Portugal: 180 rows, 46 identities, 28 five-season top-two-tier histories.
  Three complete primary tables; seven secondary tables with official rank
  and points corroboration in undated dynamic league archives. Those archives
  display AFS retrospectively for UD Vilafranquense: keep the historical names
  separate pending legal-identity evidence. BSAD is not CF Os Belenenses.
  The recorded Benfica–BSAD 7–0 is included in league totals, not treated
  as a complete event history. Official tiebreak order corrects 2024/25 D1
  equal-point teams. Leixões' one-point deduction is documented.
- Belgium: 152 rows, 39 identities, 22 five-season top-two-tier histories.
  Two primary club-published regular-stage tables, eight secondary. D1 has
  18 clubs in the first two seasons and 16 thereafter. D2 has 8, 12, 16, 15
  and 17 ranked clubs respectively (28, 22, 30, 28 and 32 matches). The
  2022/23 D2 group stage and all D1 playoffs require separate evidence.
  Deinze's 2024 bankruptcy is documented independently of the 15-club
  post-withdrawal table. Lierse's documented rename is normalized only
  within the five-season window; no merger with the old insolvent club.
  Possible Lokeren rename and three point-deduction causes remain open.
- Netherlands: 190 rows, 38 identities, all with five seasons in D1 or D2.
  All ten tables remain secondary; no primary rank/points corroboration
  claimed. Four reserve teams are explicitly separated; 2025/26 KNVB
  promotion rules exclude them from Eredivisie promotion. Three of five
  point discrepancies are supported by official decisions; the aggregate
  2024/25 Vitesse and 2021/22 Helmond deductions remain unconfirmed in cause.

Financial evidence is deliberately distinct: five Ajax NV net-turnover
observations and two Benfica SAD operating-revenue observations (excluding
player rights) are not playing budgets, comparative financial disparities,
or objectives. Belgium financial archives remain leads, not verified club
budgets. The checks establish completeness and arithmetic consistency of
these particular standings, not the authenticity of every secondary row,
not a verified 4-of-5 structural category, and not betting profitability.
No strict classifications or production selections are generated.

### Austria, Switzerland and Scotland documentary expansion (2026-12-21)

Thirty more regular-stage/season tables, 355 club-season rows across 87
identities; 55 identities have five sporting seasons in the two tiers.
These are documentary inputs only, not admissions to the Academy methods.

- Austria: 139 rows, 36 identities, 20 five-season histories. D1 comprises
  22 regular-stage matches before the title/maintenance groups; all five
  D1 tables are secondary. Four D2 tables use the league's annual reports.
  The 2021/22 D2 table uses secondary playing statistics with separately
  corroborated official rank and points, because the official report's
  Wacker Innsbruck row has inconsistent W/D/L and goals. Administrative
  relegations are recorded as the specific official tail order: Juniors OÖ
  and Wacker (2021/22), Leoben and Dornbirn (2023/24), Klagenfurt (2025/26).
  The 2024/25 official report corrects the secondary Sturm II and FAC rows;
  the 2025/26 report corroborates Bregenz's and Klagenfurt's deductions.
  Stripfing's matches were voided after its November 2025 withdrawal:
  15 clubs have 28 counted matches (not 16 clubs with 30). The three
  explicit reserve teams are distinct from their senior sides; cooperation
  partners and promotion rights need separate verification.
- Switzerland: 106 rows, 25 identities, 18 five-season histories.
  All ten tables remain secondary. D1 moved from 10 clubs/36 matches to
  12 clubs/33 regular-stage matches before the split in 2023/24.
  D2 has 10 clubs/36 matches throughout. The Schaffhausen three-point
  deduction is confirmed; Bellinzona's three-point deduction was annulled
  by the Court of Arbitration for Sport on 24 April 2025, so it is not
  applied to the final table. Official rank/points corroboration remains open.
- Scotland: 110 rows, 26 identities, 17 five-season histories. D1 uses
  pre-split 33-match tables, D2 36-match tables excluding promotion playoffs.
  The 2025/26 Championship full table is from the SPFL archive; the other
  nine tables are secondary. Hamilton's 2024/25 deduction of 15 points
  is documented. D1 pre-split ranks must never be treated as final ranks.

All six observed deductions are corroborated. Austria has four annual
observations of revenue and personnel costs each for Salzburg and Sturm Graz
(2022/23–2025/26); they describe audited reported accounts, not planned
first-team budgets. Celtic's five annual consolidated revenue observations
retain GBP rather than assuming a euro exchange rate. Swiss licensing
accounts remain research leads. Individual club ambitions, comparative
budgets, competition-specific end-stage ranks, and prospective match-context
evidence still require documentation. No production, selection, historical
outcome or protocol rules changed. No profitability claim or strict
classification follows from these tables.


### Denmark, Turkey and Greece documentary expansion (2026-12-21)

The remaining three countries from the initial expansion list contribute 35
regular-season/stage tables across five complete seasons (2021/22–2025/26),
510 club-season rows across 148 documented identities. Of those identities,
67 appear in D1 or D2 in all five seasons; 230 club-seasons still lack
classified D1/D2 or supplemental lower-tier evidence. These are historical
inputs only, not validated TOP levels or selection probabilities.

- Denmark: 120 rows, 31 identities, 18 five-season top-two-tier histories.
  All ten tables are first-party DBU standings; the numeric rank, P/W/D/L,
  goals for/against and points agree with the corresponding RSSSF rows.
  Both D1/D2 use 22-match pre-split tables. The definitive title and
  promotion/relegation standings are separate. FC Midtjylland's annual
  report archive is a financial source lead; the dated October 2025 club
  statement is partial ambition evidence, not proof for five seasons.
  Parken's consolidated business cannot be used as a comparable football
  budget without isolating the football segment.
- Turkey: 192 rows, 50 identities, 27 five-season top-two-tier histories.
  All ten tables are official TFF homologated PDF tables; use their ranks
  and points over secondary archives. Kayserispor's 2022/23 47 points
  include the three-point deduction. The 2022/23 D2 Göztepe–Altay double
  administrative 0–3 loss (TFF decision of 9 December 2022) explains its
  sole nonbalanced table: two excess losses and six excess goals against.
  The validator allows only that documented exception, not arbitrary
  imbalances. Four clubs withdrew in 2022/23 after the earthquake;
  administrative matches/points are not observed events. Yeni Malatyaspor
  had frozen rights in 2023/24 (no invented rank), and finished with -21
  points in 2024/25 D2; Adana Demirspor's official 2025/26 D2 total is -57.
  All 13 deduction amounts are official, but individual causes and appeal
  decisions have not been independently extracted. Sponsor naming is
  normalized; licensing and legal identity need independent evidence.
- Greece: 198 rows, 67 documentary identities, 22 five-season top-two-tier
  histories, and five separate reserve teams. All 15 tables are secondary
  RSSSF archives, not primary corroborated: five D1 regular-stage tables
  and ten independent D2 North/South group tables (17, 15, 12, 10, 10
  ranked clubs per group over the five seasons). Exclude promotion playoffs
  and halved bonus points; never construct one synthetic national D2
  rank. Almopos and OF Ierapetra did not appear in the 2023/24 tables;
  their missing records are not zeros. The club-confirmed 2022 Kallithea
  rename is normalized; the Veria names remain separate pending
  corroboration. Twelve deductions are recorded as secondary with causes
  unresolved; e.g., Irodotos -11 in 2022/23 in its group. Official
  cross-checks, financial and objective evidence remain outstanding.

The existing nine registers were revalidated with the same tests. This
expansion changes no production code, market thresholds, historical
outcomes or eligibility rules. The numeric checks test completeness and
internal consistency, not external authenticity or betting performance.
No strict classifications or production selections are generated.

### Calendar-year first divisions only: China, Japan, Brazil, Argentina (2026-12-21)

The requested D1-only expansion adds 20 tables, 422 club-season rows and
117 documentary club identities, of which 54 appear in the first division
in all five sampled seasons. No D2 data are collected for these four
countries. This independent registry does not modify the existing European
D1/D2 schema or the production scanner.

| Country | Completed seasons | Club-season rows | All-five D1 identities | Full-table source |
| --- | --- | ---: | ---: | --- |
| China | 2022–2026 | 82 | 9 | RSSSF 2022–2025; All Football 2026 |
| Japan | 2021–2025 | 96 | 13 | J.League official |
| Brazil | 2022–2026 | 100 | 9 | CBF official |
| Argentina | 2022–2026 | 144 | 23 | RSSSF |

- Japan: the official four-month 2026 transition tournament is not an
  ordinary J1 season and is excluded, as is the still-current 2026/27 season.
- Brazil: ambiguous CBF short names Atlético (2022 rank 18) and America
  SAF are normalized using independent 2022 reporting; other SAF
  suffixes and Japanese repeated abbreviations are normalized while
  preserving the source label.
- China: the 2026 secondary table was cross-checked numerically against
  ScoreMondo and the final round/champion announcement by the league.
  The nine 2026 deductions match the CFA's official 29 January decision;
  the three 2022 deductions are secondary-reported. COVID-era awarded
  results in 2022 are standings, not evidence of observed goal events.
  Distinct same-city clubs remain separate.
- Argentina: use only the single LPF league tournament in 2022–2024
  (27 games), never the mixed league-and-league-cup annual table.
  The 2025 and 2026 annual tables combine regular group phases of LPF
  Apertura/Clausura (32 games), as specified in article 24, excluding
  playoffs and cups. The exact 2026 order of Independiente and Defensa
  y Justicia is unconfirmed (identical numerical totals; source order
  retained). There is no strict eligibility inferred from these ranks.

Every table balances wins/losses, goals for/against and draws, with
documented point adjustments; automated checks reject D2, cups, wrong
season scope, missing rows, invented labels and arbitrary adjustments.
Ten full tables are official, ten secondary (not upgraded simply because
a rule, champion or sanction was corroborated). Financial structure,
club objectives, player/roster evidence, provider-ID mapping, historical
match events and strict TOP validation remain outstanding.

Run `PYTHONPATH=. python -m experiments.academy.calendar_d1_documentary`.
No production selections or strategy threshold changes.

### England: Premier League and Championship (2026-12-21)

Five completed regular seasons (2021/22–2025/26), 20 D1 and 24 D2
clubs per season, 38/46 matches respectively. 220 club-season rows,
54 documentary identities, 35 complete D1/D2 five-season histories.
Four full official tables (EFL 2023/24 and 2025/26; PL 2024/25 and
2025/26) cross-checked against the corresponding RSSSF rows. Six
other full tables are secondary, not upgraded on the basis of partial
official corroboration. All ten point deductions are supported by
official league, panel or club-published decisions. Wigan 2022/23
finished on 39 points, not the 42 shown by RSSSF, after an additional
retrospective three-point penalty. No other numeric correction made.
Include Welsh clubs in the English football system; exclude cups and
promotion playoffs. No financial or ambition evidence inferred from
standings. No strict TOP categories or production selections.

### Regional D1 expansion (2026-12-21)

Ten additional countries, exclusively first divisions: Cyprus, Norway,
Saudi Arabia, Romania, Israel, Wales, South Africa, Morocco, UAE and Algeria.
Five completed seasons per country: 2021/22–2025/26, except Norway
(calendar-year 2022–2026). Use the balanced regular stage before the league
split in Cyprus, Romania, Israel and Wales; retain the full regular-season
standings elsewhere. No cup or playoff table is included.

50 tables, 755 club-season rows. Norway's five NFF tables are official;
the other 45 RSSSF tables are secondary, even when individual facts were
corroborated with Transfermarkt, federation or league sources. All 13 point
deductions are recorded; two have directly verified official decisions and
11 retain secondary provenance. Cyprus 2022/23 and Israel 2024/25 each
have one void match explicitly identified, and South Africa 2024/25 has
15 ranked clubs after Royal AM's expulsion and annulled results. Norway
2025 contains a documented awarded match; standings are not observed
goal-event data. Source-name spellings are preserved when aliases are
normalized; the Dinamo and Maritzburg/Durban City alignments are documentary
only. Potential licence/ownership continuities are not assumed.

Validate with `PYTHONPATH=. python -m experiments.academy.regional_d1_documentary`.
These are sporting histories only, not dated financial or ambitions evidence,
provider-ID mappings, event completeness or strict TOP classifications.
No production selections are generated, and no scanner thresholds are changed.

### Cross-league source and activation audit (2026-12-21, second pass)

The new read-only `coverage_audit.py` invokes the four documentary validators
and enumerates the revised 41 requested D1/D2 leagues in 28 countries (210 historical tables
including Greek D2 group tables, 3,468 club-season rows). The user removed
Turkey D2 from scope on 21 December; its five tables (96 rows) remain in the
archive, but no further research or activation is planned for that competition. It reports the existing
provenance without overstating source authentication: 64 full first-party
tables, 15 secondary tables with official rank/points corroboration, and 131
secondary tables without that full rank/points corroboration. Source-by-source
official authentication is still open for the secondary tables. Partial
two-club checks do not upgrade a whole table.

The fixed, dated `provider_catalogue_audit_2026-12-21.json` is extracted from the
02:57:44 UTC PitchAPI history cache in commit 59d5ece77dd0c041c7099cf2ed2db718ea3d11c9:
33 of 41 have candidate country/name matches, 31 of those have nonzero
processed matches (Japan and Brazil next seasons have zero in that snapshot),
and 28 carry the cache's complete-events flag. Eight requested leagues are
not identified in that cache. Turkey D2 is excluded from scope; the ambiguous
provider `1. Lig` (country `INT`) is also held out of the D1 worklist.
No competition name alone is admitted as a
provider mapping. Event completeness is only the provider cache's own flag,
not independent verification or a required condition for every FT method.
The existing technical scope remains five mapped D1 and five mapped D2;
23 D1 require explicit official fixture/league verification and eight D2
are not in the promotion-protocol mapping. The snapshot is not live,
does not activate any league, and does not change the existing production
or prospective admissions.

Scotland priority: all ten Hearts and Hibernian pre-split 33-match rows
match the secondary Transfermarkt historical club placements independently
in rank, points, W/D/L and goals. SPFL schedules independently document
Hibernian in the bottom six in 2021/22 and 2023/24. This supplies two
specific incompatible TOP1/2 seasons for the current prospective LDEM
review, not a positive TOP classification. SPFL confirms the 27 December
derby calendar. Add the exact-team negative documentary witness, dated
21 December; it cannot change earlier or unrelated observations.

Official Heart of Midlothian annual accounts provide five fiscal years
2022–2026 of turnover and total company staff costs. For Hibernian, four
turnover observations (FY2022–2025) and two staff-cost observations
(FY2024–2025) are sourced to club accounts and AGM summaries; FY2026
remains unknown. Rounded numbers retain their precision. Three partial
retrospective ambition/management statements were recorded. These 16
new accounting observations are not first-team budgets and the notes
do not establish a recurring TOP level or current fixture stake.
No positive TOP1–4 dossier is inferred from financial or rank data.

The next gate is to corroborate candidate provider IDs, membership and
season-specific competition/promotion rules, then complete independently
dated sporting, budget and ambition evidence for both teams and the exact
pre-match facts. Continue the 4-of-5 rule without replacing missing data by
rank or market-value proxies. Existing prospective strict cohorts remain
separate and must never be backfilled.

Reproduce: `PYTHONPATH=. python -m experiments.academy.coverage_audit`.

### Official current D2 roster and rules review (2026-12-21, third pass)

`d2_scope.py` records 37 exact team-ID/official-name correspondences from the
dated PitchAPI snapshot and official 2026/27 DBU (12), SFL (10) and Pro League
(15) rosters. The snapshot reports 102, 90 and 105 processed matches
respectively (297 total, all cache-flagged complete events); this is not an
independent revalidation of each fixture or event. Rules are season-specific:
Denmark has a second league phase then two direct promotion slots (not a
separate promotion barrage), Switzerland has one direct slot and a D1/D2
barrage, Belgium has one direct slot and a 2–5 playoff for the second.
The updated June 2026 Belgian announcement changes the U23 quota; do not
assume the older 2025 rules still determine individual reserve eligibility.
The Dutch D2 candidate remains on hold pending full roster/rule corroboration.

The three new leagues enter **documentary-only** seven-day prospective
worklists for LDEM and +0.5 when the shared reconstruction is fresh, the
provider identity matches both reviewed team IDs, and the season is 2026/27.
They cannot enter D1 contextual admission or a strict D2 cohort, even with
a submitted review, until the remaining structural dossiers and exact
eligibility rules have been reviewed. The original five D2 strict protocol
mappings, legacy scanners, thresholds and frozen observations are unchanged.
No automatic classification, prediction, production activation or backfill.

AaB's annual report 2025, financial summary p. 7, provides ten observations
of company net turnover and staff costs across calendar years 2021–2025
in DKK (reported in thousands). The period is explicitly calendar fiscal
year, not sporting season. The official 26 June and 27 November 2026 club
statements document the 2026/27 objective of fighting for promotion after
qualifying for the upper six, including its acknowledgement of poor results.
No comparable first-team budget or five-season ambition series was inferred.
The audit now records 74 financial observations and eight ambition notes,
not 74 budgets. The current review scopes are five existing D1 mappings,
five existing D2 mappings, three documentary-only D2 mappings, 23 D1 still
requiring explicit official verification and five unmapped D2.

### Netherlands review (2026-12-21, fourth pass)

All 20 Keuken Kampioen Divisie team IDs in the dated cache are now
reconciled against the official league roster; the snapshot reports 200
matches, not independently verified event coverage. KNVB's 2026/27
promotion and relegation rules identify four ineligible reserve teams
(they may win the title but cannot enter promotion playoffs or promote).
The other 16, senior first teams, are not subject to ordinary sporting
relegation in this season; administrative/licensing risks are distinct.
The D2 worklist now exposes these negative, exact-season fixture-side
constraints. No reserve is assigned a promotion-based TOP1–3, and no
senior is assigned TOP4 or a survival stake simply from a low ranking.
No positive TOP classification follows from this evidence. The Dutch
league is documentary-only; strict admission and production remain blocked.

Heracles Almelo's official consolidated accounts provide five seasons of
net turnover and staff-cost observations (2021/22–2025/26), ten actuals.
Three separately stored official forecasts/budgets cover 2025/26 turnover
(17.5m EUR) and 2026/27 turnover (13.7m) and reported costs (17.1m).
These are company measures, not first-team spending budgets; the NOW
subsidy affects historic comparability. Four documented ambition notes,
including direct promotion in 2026/27, do not establish cross-tier
structural equivalence. Precise historical publication dates where not
established are not substituted by dates of document signature.

The audit now counts 84 realized accounting observations, 3 separate
financial projections, 12 ambition notes, and four new D2 documentary-only
mappings (57 reviewed team IDs across them, 497 cache matches). Five
existing D1 and five existing D2 protocol mappings are unchanged; 23 D1
and four D2 still need explicit technical mapping/verification. All 41
leagues remain in the research register, not automatically enabled for
strict selections. Turkey D2 remains excluded.

### Denmark D1 review (2026-12-21, fifth pass)

The 12 current Superliga team IDs in the dated provider cache have been
reconciled against the official DBU table (pool 506118, 17 matches per club).
The rounded scored/conceded rates reconstruct the same aggregate goal totals
for all 12 clubs. This is a useful independent aggregate check, not an
independent per-match event/timing verification. Rule 5.3 of the official
2026/27 Herre-DM regulations specifies the 22-round first stage, two groups
of six with all points/goals carried into ten further rounds, the two
relegations and the conditional final UEFA berth playoff. Rank 7 is not
automatically a European qualifier.

The Danish registry already distinguished the 22-match regular stage. Ten
official final 32-match D1 group tables for 2021/22–2025/26 plus the
2025/26 D2 promotion group are stored separately: 66 cumulative rows,
not 66 additional club-season histories. The validator checks exact
membership from the initial stage, 32 matches, point arithmetic and
balanced ten-match increments. AC Horsens rose from sixth after 22
matches to second in the promotion group, and Lyngby finished first.
The 2022/23 Midtjylland final rank is seventh; 2024/25 it is second.
Seven exact current clubs have two official incompatible lower-division
or survival-group seasons, so their recurrent TOP1/2 status cannot be
certified under the 4-of-5 rule. No positive TOP3/4 is inferred.

The FC Midtjylland A/S official accounts furnish five seasons each of
gross profit (not net turnover) and personnel expense in DKK; 2023/24
was a 13-month period, and the 2024/25 accounts restate its comparative
figures. The club's official 2026/27 pre-tax result forecast is about
100m DKK, not a spending budget; the 5 September 2026 sporting director
statement confirms the ambition of competing at the top domestically and
playing in Europe, without establishing a precise league rank or UEFA
competition. Five seasons of comparable first-team budgets and dated
ambitions remain unverified.

New D1 documentary worklist metadata applies to exact 2026/27 team/league
identities; unknown or future-season identities are not accepted as
verified. Both LDEM and +0.5 distinguish documentary-only D1 review
from strict admission, leaving existing frozen observations and production
unchanged. D1 Denmark is not added to the legacy production mapping.
The audit now counts 64 main historical tables fully sourced for their
stated stage, 11 supplemental official final split tables, 94 realized
financial observations, four separately recorded projections and 13
ambition notes. Scope: five original D1, five original D2, four
documentary-only D2, one documentary-only D1; 22 D1 and four D2 still
need explicit verification/mapping. Turkey D2 remains excluded.

### Portugal D1 documentary review (2026-12-21, sixth pass)

The official 2026/27 draw identifies all 18 clubs (34 rounds), reconciled
to exact PitchAPI league and team IDs in the 2026-12-21 02:57 UTC
snapshot. Regulations dated 1 July 2026 confirm two direct relegations
and the 16th-place playoff against the highest eligible D2 club after
the first two. No unverified UEFA slot is assumed. The dated cache had
122 matches and was flagged complete for events, but Benfica's official
14 December match report gives 14 league matches, 41 goals for and 12
against, while the cache contains 13 matches and rounded rates implying
39 and 10 goals. The league-hosted match preview agrees with the club
report. This discrepancy is recorded, not silently corrected; fixture
reconciliation and independent event checks are still required.

Ten individual five-season Benfica/Sporting rows match the registry
against league-hosted media kits edited by zerozero.pt. Since these
are disclaimed third-party editorial data, they are counted separately
and do not promote secondary tables to full official tables. CD Nacional,
Estrela Amadora and Marítimo have two verified D2 seasons each within
the five-year horizon; these are negative TOP1/2 witnesses, not positive
TOP3/4 assignments. Académico's existing five-season dossier is preserved.

Benfica SAD accounts provide actual operating revenues (five years),
personnel expenses and operating expenses excluding player rights (four
years each). Charges include personnel, so do not sum overlapping
series. 2025/26 revenue is rounded to EUR 0.1m. Two dated club statements
document the objective of reaching the Europa League league phase and
finishing first domestically in 2026/27, not five years of ambition or
a first-team spending budget. No positive TOP level is assigned.

Portugal D1 enters both new documentary review queues; strict admission
remains blocked, historical and production results are unchanged. The
audit contains 64 fully sourced main tables, 11 supplemental official
split tables, 10 separately corroborated media-kit rows, 105 financial
observations, 4 projections, 15 ambition notes. Sixteen leagues are
technically mapped for research/review, not all strictly activated;
21 D1 and four D2 remain unmapped. Turkish D2 stays excluded.

### Netherlands D1 review and strict-integration decision (2026-12-21)

The Eredivisie 2026/27 official standings after the December round
independently match all 18 clubs, 151 matches and 550 total goals in the
fixed PitchAPI cache. Each club's match count and implied integer goals
for/against agree with the rounded provider rates. This is **aggregate**
verification, not match/event-minute verification. KNVB rules confirm
the last two are directly relegated and the 16th enters promotion/
relegation playoffs, with licensing exceptions. The new D1 research
routing remains documentary-only for both LDEM and +0.5.

The Ajax official 15 May 2022 final ranks/points table corroborates
all 18 2021/22 D1 teams; Groningen (12) and Go Ahead Eagles (13) had been
in the reverse order in the secondary table. Both tie on 36 points and
-14 goal difference, but Groningen had 41 goals and Go Ahead 37.
Separate official PSV and Feyenoord club reports corroborate eight
additional club-season rank facts for 2022/23–2025/26, not complete tables.
ADO Den Haag, Cambuur, Telstar and Willem II have two independently
documented D2 membership witnesses each; none is positively classed.

PSV audited 2022/23 and 2024/25 accounts supply four revenue, four
staff-cost and four operating-cost observations; 2025/26 operating
costs are reported rounded at EUR 157m. Feyenoord supplies four revenue
and three staff-cost observations; 2024/25 revenue is excluded because
the 2025 release and 2026 comparative statement disagree. The precise
2025/26 PSV revenue and personnel costs were not verified. The Feyenoord
2022/23 revenue forecast (~EUR 87m, matching prior-year turnover) is
recorded separately; it is not a spending budget. Four PSV sporting
ambitions are documented, without retroactive availability assumptions.

User decision: a league is not counted as integrated unless strict
validation of both methods (+0.5 TOP and LDEM) is established independently.
The current documentary registry certifies **zero** complete leagues;
17 are technically mapped for research/review only. No automatic
eligibility based on mappings, aggregate comparison, ranks, or budgets.
Use verified free alternative sources if PitchAPI coverage is missing.
For calendar-year leagues, audit the last complete season first; no
approval of future-season fixtures from the historical roster alone.
Notify the user of important blockers or all 41 strict certifications;
Turkish D2 remains excluded. Do not invent a certification, a cutoff
sample size, or an activation. The coverage audit reports strict and
research totals separately. Latest totals: 64 full main tables, 11 final
split tables, 16 rank/points corroborated tables, 10 media-kit rows, 8
official club-season facts, 125 finance observations, five separately
recorded projections and 19 ambition notes.

### User research scope update: three priority leagues (2026-12-21)

Only Portugal D2, Switzerland D1 and Belgium D1 remain active research
priorities. Switzerland D2 is now excluded from new research at the
user's request, as Turkey D2 already was. The other 37 leagues in the
remaining 40-league scope are paused. Retain all previously recorded
tables, mappings, evidence and tests (including the archived Swiss D2
dossier); the historical inventory still has 41 rows. Do not change
legacy scanner production scope or delete historical work. Resume
paused leagues only upon explicit user instructions and revalidate
source availability and freshness. The machine-readable worklist is in
`research_priorities.py` and `coverage_audit.py`.

* Belgium D1: the official league club list matches all 18 cache IDs.
  The 2026/27 format is 34 rounds, with the bottom two directly relegated.
  PitchAPI reports 135/135 verified events in the dated cache. This is
  not independent match, event or goal-aggregate reconciliation. Five
  historical tables, two fully official; no complete finance or TOP dossier.
* Switzerland D1: all 12 clubs observed on the league's official
  competition-labelled 2026/27 fixtures. The 33+5 format is confirmed;
  rank 12 relegated directly and rank 11 faces a promotion/relegation
  playoff. PitchAPI reports 106/107 verified events (one invalid).
  Five historical tables are secondary; independent final ranks, goals,
  budget/ambition, and match evidence remain to be verified.
* Portugal D2: all 18 names from the league's round-one official
  calendar. The official July 2026 competition and reserve regulations
  confirm promotion/relegation and reserve restrictions. Three reserve
  teams (Benfica B, Sporting B, Porto B) cannot promote to D1. No D2
  PitchAPI league ID in the dated catalogue. A public official source
  documents the GD Chaves–FC Porto B result and goal time after the
  interrupted fixture completed December 15; it is only one sample
  of a candidate alternative source, not a complete or authorized
  automated event feed. Five historical tables (one full official,
  four rank/points corroborated); budgets, ambitions, match coverage
  and strict method validation not completed.

The two D1 leagues now enter documentary-only research queues, bringing
the archived technical mapping inventory to 19. Neither becomes eligible
for either new method. Portugal D2 is deliberately unmapped. No league
is strictly certified by the register, including the three priorities.
No thresholds or production configurations changed.

### Belgian and Swiss D1: five-season priority structural dossiers (21 Dec 2026)

`priority_d1_sporting_facts.json` binds the 30 current club IDs to 150 dated
club-season worklist slots, retaining missing ranks, regular vs final stage,
source provenance and separate official title challenge, UEFA access and
maintenance witnesses. European tickets refer to access for the *following*
European season, not main-phase participation; no rank-to-UCL proxy.
`priority_d1.py` validates exact identity, chronological coverage and archived
rank, derives **sporting candidates** only (never strict categories), and
exposes the two methods independently. Belgian candidates: Club Brugge
and Union SG (TOP1), Gent and Anderlecht (TOP3). Swiss: Lugano and Young Boys
(TOP3), Grasshopper (TOP4). These are research priorities, not strict levels;
the complete dated and comparable financial/ambition dossiers are still missing.
Eighteen club dossiers refute four of five TOP1/2 seasons in the domestic
competition, including the previous Charleroi dossier. Seventeen new entries
were added to the existing negative gate; LDEM away favourites are excluded
from contextual admission, and the +0.5 TOP away worklist displays the
contradiction independently, never assigning an automatic TOP4. Other
methods, home eligibility and frozen cohorts are unchanged.

Union SG consolidated accounts add eleven exact accounting observations
(2021/22–2024/25, code 70 turnover and code 62 personnel, code 60/66A
cost of sales and services). 2022/23 cost comparison differs between reports,
so the contested figure is omitted. No budget or constant perimeter inference.
Lugano coach's 2025/26 European qualification objective is documented.
Swiss financial reports remain fiscal rather than automatically mapped to
sporting seasons. Neither league is strictly admitted; both fixture gates
retain the prior documentary-only hold. No relaxation of `protocol.classify`,
no prospective selections, no production changes and no historical outcomes
reclassified. The 2026/27 season's independent match and review validation,
including the unresolved Swiss event record, remains necessary.

### Belgian and Swiss D1: attributed statements and financial gaps (21 Dec 2026)

Eight additional accounting observations from published club releases:
Union SG's 2024/25 and 2025/26 net profit and 2025/26 pre-tax profit;
Anderlecht's 2023/24–2025/26 operating revenue including transfer proceeds,
and two positive net results. Amounts rounded by the clubs remain rounded.
Union's 2025/26 announcement does not verify its detailed accounting
perimeter, wage bill or turnover; Anderlecht's 2025/26 loss is noted without
turning it into a positive accounting value. No claim of five comparable
Union accounts or full Anderlecht financial history.

Eleven additional attributed ambition notes for Union, Club Brugge,
Anderlecht and FC Lugano distinguish season-specific league goals, mixed
continental/league objectives, broad aspirations and recurring policies.
Club Lugano's 2025/26 CHF 30m club budget excluding UEFA premiums is an
announced projection (RSI coverage of its opening press conference), not
an actual expense or first-team wage bill. The 2021/22 long-term title
aspiration and 2022/23 unspecified league aim are not annual TOP evidence;
the two TOP3 aims in 2023/24 and 2024/25 are explicit. The April 2026 coach
statement adds a league European-ticket objective to the 2025/26 record,
distinct from the earlier top-six and UEFA league-phase aim. The official
2026/27 objectives are separate from the five completed seasons. Media
statements are explicitly attributed and not admitted as official accounts
or official league tables; relayed recurring statements are not counted
as individual season goals.

The documentary checklist reports each actual accounting series' own
coverage (including missing years), fiscal versus sporting period scope,
dated explicit historical goals, and separately recorded budget seasons.
These fields remain non-selecting; five years of fiscal reports do not
establish five sporting-season budgets or independently validated
comparability. No TOP candidate is converted into a strict classification.
Club Brugge's BNB individual filings for 2021/22–2025/26 were indexed by
secondary registries but the underlying official documents were not read;
their figures therefore remain outside the actual finance register.
Remaining work includes complete club budgets/ambitions, event cross-checks
and independent reviewed fixtures for each method. Both leagues still
have zero strict certifications; unchanged production and other league
worklists.
