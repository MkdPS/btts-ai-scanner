"""Build the daily historical cache from PitchAPI (scores + goal events only)."""
from __future__ import annotations

import asyncio
import json
import os
from urllib.parse import urlencode
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.historical_stats import build_team_history, event_list_matches_score
from app.recurrence_engine import _is_league_competition


BASE_URL = os.getenv("PITCHAPI_BASE_URL", "https://api.pitchapi.dev").rstrip("/")
API_KEY = os.getenv("PITCHAPI_API_KEY", "")
MAX_EVENT_REQUESTS = int(os.getenv("MAX_EVENT_REQUESTS", "11000"))
CONCURRENCY = int(os.getenv("PITCHAPI_CONCURRENCY", "8"))
OUTPUT = Path("data/history.json")
MATCH_ARCHIVE = Path("data/matches_archive.json")


class RequestPacer:
    """Keep the free-plan sustained request rate below 600/minute."""
    def __init__(self, interval: float = 0.12):
        self.interval = interval
        self.lock = asyncio.Lock()
        self.next_request = 0.0

    async def wait(self):
        loop = asyncio.get_running_loop()
        async with self.lock:
            now = loop.time()
            delay = max(0.0, self.next_request - now)
            self.next_request = max(now, self.next_request) + self.interval
        if delay:
            await asyncio.sleep(delay)


PACER = RequestPacer()


class APIError(RuntimeError):
    pass


def unwrap(payload: Any) -> Any:
    if isinstance(payload, dict) and isinstance(payload.get("data"), (dict, list)):
        return payload["data"]
    return payload


def collection(payload: Any, keys: tuple[str, ...]) -> list[dict]:
    data = unwrap(payload)
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        for key in keys:
            value = data.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
    return []


def season_value(league: dict) -> str | None:
    for key in ("current_season", "season", "season_name", "currentSeason"):
        value = league.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, dict):
            candidate = value.get("name") or value.get("label") or value.get("season")
            if candidate:
                return str(candidate)
    seasons = league.get("seasons")
    if isinstance(seasons, list):
        for season in seasons:
            if isinstance(season, dict) and (
                season.get("is_current") is True
                or season.get("current") is True
                or season.get("isCurrent") is True
            ):
                candidate = season.get("name") or season.get("label") or season.get("season")
                if candidate:
                    return str(candidate)
        for season in seasons:
            if isinstance(season, dict):
                candidate = season.get("name") or season.get("label") or season.get("season")
                if candidate:
                    return str(candidate)
            elif isinstance(season, str):
                return season
    return None


def merge_competition_metadata(catalogue: dict, details: dict) -> dict:
    """Merge provider catalogue/detail records without losing known catalogue fields.

    Detail endpoints can return sparse objects with explicit null/empty values.
    Those must not erase useful country/name/type metadata from the catalogue.
    A positive cup flag from either source is retained conservatively.
    """
    merged = dict(catalogue) if isinstance(catalogue, dict) else {}
    if isinstance(details, dict):
        for key, value in details.items():
            if value is not None and value != "":
                merged[key] = value
    for key in ("is_cup", "cup"):
        if (isinstance(catalogue, dict) and catalogue.get(key) is True) or (
            isinstance(details, dict) and details.get(key) is True
        ):
            merged[key] = True
    return merged


def retain_domestic_match_archive(match_archive: dict, domestic_league_ids: set[str]) -> dict:
    """Keep archived fixtures only for competitions classified as domestic leagues."""
    if not isinstance(match_archive, dict):
        return {}
    allowed = {str(value) for value in domestic_league_ids}
    return {
        str(match_id): match
        for match_id, match in match_archive.items()
        if isinstance(match, dict) and str(match.get("league_id") or "") in allowed
    }


def extract_goal_events(payload: Any) -> list[dict] | None:
    data = unwrap(payload)
    if not isinstance(data, dict):
        return None
    events = data.get("events")
    if not isinstance(events, list):
        return None
    # An empty list is valid; a missing list is unavailable, not zero goals.
    # Keep only the small, xG-free event fields needed for goal timing.
    return [
        {
            # PitchAPI payloads may use either "event_type" or "type".
            # Store one canonical field so downstream reconciliation sees it.
            "provider_event_id": event.get("id"),
            "event_type": str(event.get("event_type") or event.get("type") or "").strip().lower(),
            "minute": event.get("minute"),
            "minute_added": event.get("minute_added", 0),
            "team_id": event.get("team_id"),
            "score_home": event.get("score_home"),
            "score_away": event.get("score_away"),
            "is_own_goal": event.get("is_own_goal", False),
            "is_penalty": event.get("is_penalty", False),
            # Preserve optional provider adjudication fields when supplied.
            "detail": event.get("detail"),
            "description": event.get("description"),
            "comment": event.get("comment"),
            "status": event.get("status"),
            "is_disallowed": event.get("is_disallowed"),
            "is_cancelled": event.get("is_cancelled"),
            "cancelled": event.get("cancelled"),
            "is_valid": event.get("is_valid"),
            "var_decision": event.get("var_decision"),
            "sequence": event.get("sequence") or event.get("sort_order"),
        }
        for event in events
        if isinstance(event, dict)
        and str(event.get("event_type") or event.get("type") or "").strip().lower() == "goal"
    ]


async def get_json(client: httpx.AsyncClient, endpoint: str, semaphore: asyncio.Semaphore):
    url = f"{BASE_URL}/v1/{endpoint.lstrip('/')}"
    async with semaphore:
        for attempt in range(4):
            try:
                await PACER.wait()
                response = await client.get(url, headers={"X-API-KEY": API_KEY, "Accept": "application/json"})
                if response.status_code == 429 or response.status_code >= 500:
                    delay = int(response.headers.get("Retry-After", "3"))
                    if attempt < 3:
                        await asyncio.sleep(min(max(delay, 1), 30))
                        continue
                if response.status_code >= 400:
                    raise APIError(f"HTTP {response.status_code} {endpoint}: {response.text[:400]}")
                return response.json()
            except (httpx.TimeoutException, httpx.TransportError):
                if attempt == 3:
                    raise
                await asyncio.sleep(2 ** attempt)
    raise APIError(f"Could not fetch {endpoint}")


async def main():
    if not API_KEY:
        raise SystemExit("PITCHAPI_API_KEY is missing from the environment.")

    goal_cache_path = Path("data/goal_events.json")
    if goal_cache_path.exists():
        try:
            event_cache = json.loads(goal_cache_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            event_cache = {}
    else:
        event_cache = {}
    if not isinstance(event_cache, dict):
        event_cache = {}

    # Schema 1 and older stored malformed payloads as empty lists. Schema 2
    # correctly treats an empty list as a valid no-goal match. Schema 3 adds
    # running scores for own-goal attribution. Schema 4 revalidates event counts
    # against final scores. Schema 5 normalizes provider event_type/type values.
    # Schema 6 preserves provider goal metadata on invalid lists so we can
    # diagnose duplicate, disallowed or corrected events without guessing.
    schema_version = event_cache.get("__schema_version__")
    if schema_version in (None, 1):
        for cached_id, cached_events in list(event_cache.items()):
            if cached_id != "__schema_version__" and cached_events == []:
                event_cache.pop(cached_id, None)

    refresh_event_ids = set()
    for cached_id, cached_events in list(event_cache.items()):
        if cached_id == "__schema_version__" or not isinstance(cached_events, list):
            continue
        if any(
            isinstance(event, dict)
            and event.get("is_own_goal") is True
            and (event.get("score_home") is None or event.get("score_away") is None)
            for event in cached_events
        ):
            refresh_event_ids.add(str(cached_id))
            event_cache.pop(cached_id, None)
    event_cache["__schema_version__"] = 6

    if MATCH_ARCHIVE.exists():
        try:
            match_archive = json.loads(MATCH_ARCHIVE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            match_archive = {}
    else:
        match_archive = {}
    if not isinstance(match_archive, dict):
        match_archive = {}

    semaphore = asyncio.Semaphore(CONCURRENCY)
    limits = httpx.Limits(max_connections=CONCURRENCY * 2, max_keepalive_connections=CONCURRENCY)
    timeout = httpx.Timeout(45.0)
    async with httpx.AsyncClient(timeout=timeout, limits=limits) as client:
        leagues_payload = await get_json(client, "/leagues", semaphore)
        leagues = collection(leagues_payload, ("leagues", "items", "results"))
        print(f"Leagues returned: {len(leagues)}")

        league_cache = {}
        domestic_league_ids = set()
        errors = []
        event_requests_used = 0
        # Spread the daily event budget across all covered leagues instead of
        # exhausting it on the first leagues in the catalogue.
        per_league_event_budget = max(1, MAX_EVENT_REQUESTS // max(1, len(leagues)))

        for index, league in enumerate(leagues, start=1):
            league_id = league.get("id")
            if not league_id:
                continue
            try:
                details_payload = await get_json(client, f"/leagues/{league_id}", semaphore)
                details = unwrap(details_payload)
                if isinstance(details, dict) and isinstance(details.get("league"), dict):
                    details = details["league"]
                merged = merge_competition_metadata(league, details)
                if not _is_league_competition(merged):
                    print(f"[{index}/{len(leagues)}] Skipping non-league competition: {merged.get('name', league_id)}")
                    continue
                domestic_league_ids.add(str(league_id))
                season = season_value(merged)
                if not season:
                    errors.append({"league_id": league_id, "error": "current season could not be resolved"})
                    continue

                matches_payload = await get_json(
                    client,
                    f"/leagues/{league_id}/matches?{urlencode({'season': season, 'status': 'played'})}",
                    semaphore,
                )
                matches = collection(matches_payload, ("matches", "items", "results"))
                matches = [
                    match for match in matches
                    if match.get("id") and match.get("score_home") is not None and match.get("score_away") is not None
                ]
                matches.sort(key=lambda item: str(item.get("date") or ""), reverse=True)

                # Keep match-level records so backtests can use only information
                # available before each historical kickoff (no future-data leakage).
                for match in matches:
                    match_id = str(match["id"])
                    home = match.get("home_team") or match.get("home") or {}
                    away = match.get("away_team") or match.get("away") or {}
                    match_archive[match_id] = {
                        "id": match_id,
                        "match_id": match_id,
                        "date": match.get("date"),
                        "status": match.get("status"),
                        "league_id": str(league_id),
                        "league_name": merged.get("name"),
                    "source_catalogue": "PitchAPI /leagues",
                        "country": merged.get("country") or merged.get("country_name") or merged.get("country_code"),
                        "country_code": merged.get("country_code"),
                        "season": season,
                        "home_team_id": (home.get("id") or match.get("home_team_id")) if isinstance(home, dict) else match.get("home_team_id"),
                        "home_team": {
                            "id": home.get("id") if isinstance(home, dict) else match.get("home_team_id"),
                            "name": (home.get("name") or match.get("home_team_name")) if isinstance(home, dict) else match.get("home_team_name"),
                        },
                        "away_team_id": (away.get("id") or match.get("away_team_id")) if isinstance(away, dict) else match.get("away_team_id"),
                        "away_team": {
                            "id": away.get("id") if isinstance(away, dict) else match.get("away_team_id"),
                            "name": (away.get("name") or match.get("away_team_name")) if isinstance(away, dict) else match.get("away_team_name"),
                        },
                        "score_home": int(match["score_home"]),
                        "score_away": int(match["score_away"]),
                    }

                # Cached lists can exist yet contradict the match result. Refresh
                # them before calculating coverage; never call such histories complete.
                for match in matches:
                    match_id = str(match["id"])
                    cached_events = event_cache.get(match_id)
                    home = match.get("home_team") or match.get("home") or {}
                    away = match.get("away_team") or match.get("away") or {}
                    home_id = home.get("id") if isinstance(home, dict) else match.get("home_team_id")
                    away_id = away.get("id") if isinstance(away, dict) else match.get("away_team_id")
                    if isinstance(cached_events, list) and not event_list_matches_score(
                        cached_events, match.get("score_home"), match.get("score_away"),
                        home_id, away_id,
                    ):
                        refresh_event_ids.add(match_id)
                        event_cache.pop(match_id, None)

                missing_events = [
                    match for match in matches
                    if not isinstance(event_cache.get(str(match["id"])), list)
                ]
                # Refresh event lists that still fail score-sequence reconciliation.
                # Valid duplicate rows are filtered by the history builder; unresolved
                # sequences remain blocked rather than being interpreted as no goals.
                priority_refresh = [
                    match for match in missing_events
                    if str(match["id"]) in refresh_event_ids
                ]
                remaining_missing = [
                    match for match in missing_events
                    if str(match["id"]) not in refresh_event_ids
                ]
                selected = (priority_refresh + remaining_missing)[:per_league_event_budget]
                event_requests_used += len(selected)

                async def fetch_events(match):
                    match_id = str(match["id"])
                    try:
                        result = await get_json(client, f"/matches/{match_id}/events", semaphore)
                        events = extract_goal_events(result)
                        if events is None:
                            return match_id, None, "event response did not contain a valid events list"
                        return match_id, events, None
                    except Exception as exc:
                        return match_id, None, str(exc)

                event_results = await asyncio.gather(*(fetch_events(match) for match in selected))
                for match_id, events, error in event_results:
                    if error is None and isinstance(events, list):
                        event_cache[match_id] = events
                    else:
                        errors.append({"match_id": match_id, "error": error or "event list unavailable"})

                events_by_match = {
                    str(match["id"]): event_cache[str(match["id"])]
                    for match in matches
                    if isinstance(event_cache.get(str(match["id"])), list)
                }
                stats = build_team_history(matches, events_by_match)
                score_reconciled_event_matches = stats["data_quality"]["matches_with_event_data"]
                verified_event_matches = stats["data_quality"]["matches_with_timing_data"]
                unusable_timing_event_matches = stats["data_quality"]["matches_with_unusable_timing_data"]
                invalid_event_matches = stats["data_quality"]["matches_with_invalid_event_data"]
                coverage = verified_event_matches / len(matches) if matches else 0.0
                league_cache[str(league_id)] = {
                    "league_id": str(league_id),
                    "league_name": merged.get("name"),
                    "country": merged.get("country") or merged.get("country_name") or merged.get("country_code"),
                    "country_code": merged.get("country_code"),
                    "competition_type": merged.get("competition_type") or merged.get("type"),
                    "format": merged.get("format"),
                    "category": merged.get("category"),
                    "is_cup": merged.get("is_cup") if isinstance(merged.get("is_cup"), bool) else None,
                    "is_league": merged.get("is_league") if isinstance(merged.get("is_league"), bool) else None,
                    "season": season,
                    "event_matches_expected": len(matches),
                    "event_matches_cached": len(events_by_match),
                    "event_matches_score_reconciled": score_reconciled_event_matches,
                    "event_matches_verified": verified_event_matches,
                    "event_matches_unusable_timing": unusable_timing_event_matches,
                    "event_matches_invalid": invalid_event_matches,
                    "event_coverage_percent": round(coverage * 100, 2),
                    "events_complete": bool(matches) and verified_event_matches == len(matches),
                    **stats,
                }
                print(
                    f"[{index}/{len(leagues)}] {merged.get('name', league_id)} "
                    f"{season}: {len(matches)} matches, {len(stats['teams'])} teams, "
                    f"{len(events_by_match)} cached / {verified_event_matches} verified event histories"
                )
            except Exception as exc:
                # If details are temporarily unavailable, retain prior records
                # only when the catalogue itself identifies a domestic league.
                if _is_league_competition(league):
                    domestic_league_ids.add(str(league_id))
                errors.append({"league_id": league_id, "error": str(exc)})
                print(f"ERROR {league_id}: {exc}")

        # Keep older domestic archive entries when a league fetch failed, but
        # remove every cup/international competition from the historical source.
        match_archive = retain_domestic_match_archive(match_archive, domestic_league_ids)
        valid_match_ids = set(match_archive)
        event_cache = {
            key: value for key, value in event_cache.items()
            if key == "__schema_version__" or str(key) in valid_match_ids
        }

        # Keep older cache entries for eligible domestic leagues after transient
        # API errors; cup and international event histories are not retained.
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        goal_cache_path.write_text(
            json.dumps(event_cache, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        MATCH_ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
        MATCH_ARCHIVE.write_text(
            json.dumps(match_archive, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

        output = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source": "PitchAPI",
            "xg_used": False,
            "event_requests_used": event_requests_used,
            "event_request_cap": MAX_EVENT_REQUESTS,
            "leagues_count": len(league_cache),
            "errors_count": len(errors),
            "errors": errors[:500],
            "leagues": league_cache,
        }
        OUTPUT.write_text(json.dumps(output, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"Goal-event cache written to {goal_cache_path} ({goal_cache_path.stat().st_size} bytes)")
        print(f"History cache written to {OUTPUT} ({OUTPUT.stat().st_size} bytes)")
        print(f"Match archive written to {MATCH_ARCHIVE} ({MATCH_ARCHIVE.stat().st_size} bytes)")
        print(f"Event requests: {event_requests_used}; leagues cached: {len(league_cache)}; errors: {len(errors)}")


if __name__ == "__main__":
    asyncio.run(main())
