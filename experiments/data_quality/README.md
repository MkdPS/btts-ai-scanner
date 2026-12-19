# Cross-source data audit – initial batch (2026-12-19)

Frozen protocol: 100 finished domestic league matches, exactly 10 per 10
preselected competitions (France L1/L2, England PL, Germany Bundesliga, Italy
Serie A, Spain LaLiga, Netherlands Eerste Divisie, Scottish Premiership,
Brazil Serie A, Australia A-League), 1 Nov–18 Dec, stable SHA256 ordering of
match IDs. No selection based on external source availability or goal events.
Not a representatively weighted sample of world football. Includes the date
and directed home/away identity; no kickoff time verification in first batch.

Source archive: main commit 552914a7be2d439bd7359a6f4a495a12e2ff92c2,
`data/matches_archive.json` blob d54afc559ba74554e8763f9c121e859a20435030 and
`data/goal_events.json` blob 7683d5fed736cd59fefd7c7b62a287ff6410f2eb.
The local input was a reduced list of those archive records with names,
identity, dates and score fields; the script also accepts the original dict.

Initial work: 100 internal event reconciliations, 95 raw-consistent, 5 raw
duplicates/inconsistent; all 100 reconcile structurally using the current
production helper. This is not external verification. External checks initially
cover 10 distinct fixtures (18 source/fixture records, not independent
providers). All displayed final scores agree. Only observed fields are
compared. For the Malaga–Barcelona match, the normalized PitchAPI timeline
keeps minute 79 for one goal, versus minute 80 in the reviewed Sofascore
match page. Both outcomes for first half and >=75 agree; precise minute does
not. Do not silently override source data or claim timing accuracy.

The review registry documents sources and observed facts from indexed public
pages. No scraping, no paid subscription, no production data changes. Source
records do not prove independent upstream provider lineage. Source project
names are canonical after reviewer matched exact teams/date/competition.
Missing fields are explicitly unresolved, not false and not agreements.
The sample is frozen; continue recording match-specific evidence on the same
IDs. The target of 100 external match checks is **not achieved**; 90 remain.
The report and data are research artifacts, not validation of a betting model.
