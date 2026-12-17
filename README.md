# Football AI Scanner

Automated football screening API using PitchAPI match results and goal events. The current automatic pipeline uses PitchAPI's documented 77-competition catalogue; FootyStats, SoccerStats and Flashscore are not yet connected to this pipeline.

## Scanners

- **BTTS** — simplified Poisson estimate in percent, based on season home/away goals scored and conceded.
- **First Half Goal** — score out of 100 using the agreed 30/25/20/15/10 weighting.
- **Late Goal** — live-only score out of 100 from minute 75 onward, using the agreed 30/25/20/15/10 weighting. Upcoming fixtures are never labelled as Late Goal opportunities.
- **Late Goal Timing** — separate experimental live-only timing score; not a calibrated probability and not included in the historical pre-match backtest.
- Selection threshold: **75**.

The historical walk-forward backtest evaluates BTTS and First Half Goal only. It explicitly marks Late Goal as not evaluable until timestamped live prediction snapshots have been archived; it does not substitute a pre-match proxy for a live strategy.
- xG and xAG are deliberately excluded.

The score engines do not invent missing values. A scanner is omitted when the historical sample needed for it is unavailable.

## Required secrets and environment variables

### GitHub repository secrets

In **Settings → Secrets and variables → Actions**, create:

1. `PITCHAPI_API_KEY` — your PitchAPI key, used by the daily history synchronization.
2. `SCAN_TRIGGER_TOKEN` — a long random secret used to authorize the scheduled call to Render.

Do not put either secret in source files or commit them.

### Render environment variables

In the Render service **Environment**, set:

- `PITCHAPI_API_KEY` — the same PitchAPI key.
- `SCAN_TRIGGER_TOKEN` — exactly the same random value as the GitHub Actions secret.

The `render.yaml` declares both as secret environment variables; the values must still be entered in Render.

## Automation

### 1. Initial and daily historical synchronization

Open **GitHub → Actions → Daily historical data sync → Run workflow**.

The workflow:
- reads the current season for each league available to the API;
- retrieves played match results and goal events;
- calculates team season rates, home/away splits and recent form;
- writes `data/history.json` and the compact `data/goal_events.json` cache to the main branch;
- resumes event collection on the next daily run instead of downloading already cached match events again.

It also runs daily at 02:17 UTC. Each run can use up to 11,000 event requests, distributed across the leagues. If a league has more played matches than fit in that day's allowance, later daily runs fill the remaining event history. First Half Goal and Late Goal are deliberately withheld for that league until its season event history is complete; BTTS can use the full season score results earlier. The free PitchAPI plan currently allows 15,000 requests per day, so avoid repeated manual full syncs on the same day.

### 2. Global scanner

The **Global football scanner** workflow calls Render every 30 minutes. It can also be started manually from GitHub Actions.

The latest result is saved on the separate `scanner-results` branch, so it does not trigger a Render deployment every 30 minutes.

### 3. Results

- API status: `/health`
- Latest scan JSON: `/api/scan/results`
- Historical cache readiness and event coverage: `/api/scan/history/status`
- Trigger endpoint (protected): `POST /api/scan/run`
- Durable result file: `https://raw.githubusercontent.com/MkdPS/btts-ai-scanner/scanner-results/latest_scan.json`

The latest scan endpoint may briefly be empty before the first successful scheduled run. Render's free service can sleep between requests, so the first call after inactivity may take longer.

## Suivi des cotes BTTS

Deux flux séparés sont archivés sur `scanner-results` :

- **Pré-match** — `scripts/capture_prematch_odds.py`, workflow `.github/workflows/prematch-odds.yml`, une collecte quotidienne. Il associe les sélections aux fixtures API-Football par équipes et horaire, puis conserve les prix « Oui » de chaque bookmaker dans `prematch_odds_quotes`.
- **Live** — `scripts/capture_live_odds.py`, workflow `.github/workflows/live-odds.yml`, toutes les 20 minutes. Les snapshots sont conservés dans `live_odds_quotes` pour mesurer le mouvement des prix pendant le match.

Les deux types de cotes ne sont jamais mélangés. Un snapshot live ne devient pas artificiellement la cote d'entrée d'une sélection pré-match. De même, les prix pré-match sont archivés avec leur bookmaker et leur horodatage, mais **aucun bookmaker n'est choisi automatiquement** : `decimal_odds` reste vide tant qu'un prix réellement utilisable n'a pas été sélectionné. Le ROI n'est donc pas calculé à partir du meilleur prix théorique ou d'un bookmaker supposé accessible.

**Activation requise :** ajouter le secret GitHub Actions `API_FOOTBALL_KEY` dans **Settings → Secrets and variables → Actions**. La clé n'est pas à ajouter au code ni à Render. Le plan gratuit API-Football annonce 100 requêtes/jour et inclut les cotes pré-match et live. Le collecteur pré-match est plafonné à 25 requêtes par jour ; le polling live toutes les 20 minutes représente environ 72 requêtes/jour. Les deux identifiants de marché sont mis en cache. Le plafond combiné prévu est de 98 requêtes/jour au maximum, sans compter d'éventuels appels manuels hors de ces workflows. La disponibilité des cotes dépend des compétitions et des bookmakers ; les historiques pré-match API-Football ne remontent pas indéfiniment.

Documentation officielle : [API-Football v3](https://www.api-football.com/documentation-v3) et [forfaits API-Football](https://www.api-football.com/pricing).

L'endpoint manuel `POST /api/scan/performance/live-odds` et son secret Render `SCANNER_RESULTS_GITHUB_TOKEN` restent disponibles pour les saisies de secours. La feuille de route détaillée figure dans [docs/LIVE_ODDS_TRACKING.md](docs/LIVE_ODDS_TRACKING.md).

## Local tests

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

## Data-source policy

See [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) for the free-source audit and integration decisions. PitchAPI remains the only active provider in the automated pipeline; other websites are not silently scraped or presented as connected sources.

## Important limitations

- PitchAPI Free covers the current season and the previous season, all listed leagues, with a 15,000-request daily allowance. The history sync caps event retrieval at 11,000 requests to leave room for other calls.
- If the provider quota is reached or some event requests fail, the cache records those gaps. First-half and late-goal rates use only matches for which event data was retrieved.
- GitHub Actions scheduled starts are not guaranteed to execute at the exact minute.
- The scanner is a statistical screening aid, not a guarantee of an outcome.
