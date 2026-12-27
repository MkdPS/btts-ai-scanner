# Ligue 1: automatic table verification

The existing scanner generates a completed-match table from PitchAPI. Every fresh Academy V3 worklist now verifies the 18 rows, W/D/L consistency, goals, points (including reviewed administrative changes) and aggregate totals. It compares with the dated 27 December 2026 Flashscore browser observation, without scraping or misrepresenting that observation as current. A later round makes the reference historical; a disagreement is reported, not overwritten.

Optional second source: football-data.org FL1 standings, free tier (delayed). Add a free account token in GitHub repository Settings > Secrets and variables > Actions > New repository secret, name `FOOTBALL_DATA_ORG_TOKEN`. Do not put the token in source code or logs. Until configured, report `not_configured`; no new network calls are made. The workflow makes at most one call per fresh run, only when the French archive is valid. The adapter verifies league, season, exact roster, identities, fields, rank intervals and totals. Unknown identities, invalid responses, mismatches and rate/connection failures stay explicit. A source with a higher completed match count blocks the affected candidates until the history is refreshed. This is not an official LFP timestamp or an official current calendar and does not unlock stake or selection. Direct automated Flashscore harvesting is not configured.

The result lives in `france_table_crosscheck` in the published worklist and the fresh prospective report; the app's read-only data view exposes the same report. The API adapter is covered by simulated responses: a real authenticated test is needed after token setup.

References:
- https://www.football-data.org/pricing
- https://www.football-data.org/coverage
- https://docs.football-data.org/general/v4/competition.html
- https://docs.livesport.services/terms/terms-of-use/tou_25_web_en_v4.pdf
