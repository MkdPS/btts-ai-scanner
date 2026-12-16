# Football AI Scanner

Automated football screening API using PitchAPI match results and goal events. The current automatic pipeline uses PitchAPI's documented 77-competition catalogue; FootyStats, SoccerStats and Flashscore are not yet connected to this pipeline.

## Scanners

- **BTTS** — simplified Poisson estimate in percent, based on season home/away goals scored and conceded.
- **First Half Goal** — score out of 100 using the agreed 30/25/20/15/10 weighting.
- **Late Goal** — score out of 100, evaluated for live matches from minute 75 onward, using the same agreed weighting.
- Selection threshold: **75**.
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

## Suivi des cotes BTTS en direct

Le tableau de bord propose une saisie horodatée des cotes BTTS observées en direct et leur conservation dans le registre de performance. Deux types sont séparés : la cote d'entrée réellement disponible (`live_entry`) et la cote observée juste avant le but validant (`pre_validation_goal`, rétrospective). Seule la cote d'entrée peut alimenter un rendement simulé.

Pour activer l'enregistrement durable, ajouter dans les variables d'environnement Render `SCANNER_RESULTS_GITHUB_TOKEN`, un jeton GitHub limité au dépôt avec la permission **Contents: Read and write**. Ne jamais placer ce jeton dans le dépôt. L'endpoint est `POST /api/scan/performance/live-odds`.

À ce stade, la collecte des cotes est manuelle : aucun flux bookmaker live autorisé n'est connecté. La feuille de route détaillée, les indicateurs prévus et les règles de calcul figurent dans [docs/LIVE_ODDS_TRACKING.md](docs/LIVE_ODDS_TRACKING.md).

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
