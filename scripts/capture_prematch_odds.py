"""Capture pre-match BTTS bookmaker quotes for selected fixtures.

The collector stores every available bookmaker quote with its own timestamp.
It deliberately does not choose a bookmaker or populate decimal_odds: ROI must
remain unavailable until the user selects an actual executable price.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

BASE = "https://v3.football.api-sports.io"
KEY = os.getenv("API_FOOTBALL_KEY", "")
LEDGER = Path(os.getenv("PERFORMANCE_FILE", "performance.json"))
MARKET_CACHE = Path(os.getenv("PREMATCH_MARKET_FILE", "api_football_prematch_market.json"))
MAX_REQUESTS = max(1, int(os.getenv("PREMATCH_MAX_REQUESTS", "25")))
MARKET_NAMES = {"bothteamstoscore", "bothteamsscore", "btts"}


def norm(value: Any) -> str:
    value = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def load(path: Path, default: Any) -> Any:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value
    except (OSError, json.JSONDecodeError):
        return default


def api_get(client: httpx.Client, endpoint: str, params: dict | None = None) -> dict:
    response = client.get(f"{BASE}/{endpoint}", params=params or {})
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict) or payload.get("errors"):
        raise RuntimeError(
            f"API-Football error on {endpoint}: "
            f"{payload.get('errors') if isinstance(payload, dict) else 'invalid response'}"
        )
    return payload


def parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def kickoff_of_fixture(fixture: dict) -> datetime | None:
    raw = (fixture.get("fixture") or {}).get("date")
    return parse_datetime(raw)


def fixture_pair(fixture: dict) -> tuple[str, str]:
    teams = fixture.get("teams") or {}
    return norm((teams.get("home") or {}).get("name")), norm((teams.get("away") or {}).get("name"))


def selection_pair(row: dict) -> tuple[str, str]:
    return norm(row.get("home_team")), norm(row.get("away_team"))


def get_prematch_market_id(client: httpx.Client, budget: dict) -> int:
    cached = load(MARKET_CACHE, {})
    if isinstance(cached, dict) and cached.get("bet_id"):
        return int(cached["bet_id"])
    if budget["used"] >= budget["limit"]:
        raise RuntimeError("Pre-match API request budget exhausted before market lookup.")
    payload = api_get(client, "odds/bets", {"search": "Both Teams to Score"})
    budget["used"] += 1
    matches = [
        item for item in payload.get("response", [])
        if isinstance(item, dict)
        and norm(item.get("name")) in MARKET_NAMES
        and item.get("id") is not None
    ]
    if len(matches) != 1:
        raise RuntimeError("Pre-match BTTS market ID is not unambiguous; no odds recorded.")
    MARKET_CACHE.write_text(json.dumps({
        "bet_id": int(matches[0]["id"]),
        "market_name": matches[0].get("name"),
        "discovered_at": datetime.now(timezone.utc).isoformat(),
        "market_type": "pre_match",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return int(matches[0]["id"])


def extract_yes(payload: dict) -> list[dict]:
    found = []
    for item in payload.get("response") or []:
        if not isinstance(item, dict):
            continue
        fixture = item.get("fixture") or {}
        fixture_id = fixture.get("id")
        for bookmaker in item.get("bookmakers") or []:
            if not isinstance(bookmaker, dict):
                continue
            for market in bookmaker.get("bets") or []:
                if not isinstance(market, dict) or norm(market.get("name")) not in MARKET_NAMES:
                    continue
                for value in market.get("values") or []:
                    if not isinstance(value, dict) or norm(value.get("value")) not in {"yes", "oui"}:
                        continue
                    try:
                        price = float(value.get("odd"))
                    except (TypeError, ValueError):
                        continue
                    if 1 < price <= 1000:
                        found.append({
                            "decimal_odds": round(price, 3),
                            "bookmaker": str(bookmaker.get("name") or "Bookmaker non précisé"),
                            "bookmaker_id": bookmaker.get("id"),
                            "provider_fixture_id": fixture_id,
                            "market_name": market.get("name"),
                            "provider_updated_at": item.get("update"),
                        })
    return found


def choose_fixture(fixtures: list[dict], row: dict, max_time_difference_hours: float = 3.0) -> tuple[dict | None, str]:
    pair = selection_pair(row)
    if not all(pair):
        return None, "missing_team_name"
    target_kickoff = parse_datetime(row.get("kickoff_datetime_utc") or row.get("kickoff") or row.get("date"))
    candidates = [fixture for fixture in fixtures if fixture_pair(fixture) == pair]
    if not candidates:
        return None, "no_exact_home_away_match"
    if target_kickoff is None:
        return (candidates[0], "exact_pair_without_kickoff_check") if len(candidates) == 1 else (None, "ambiguous_pair_without_kickoff")
    timed = []
    for fixture in candidates:
        kickoff = kickoff_of_fixture(fixture)
        if kickoff is not None:
            delta_hours = abs((kickoff - target_kickoff).total_seconds()) / 3600
            if delta_hours <= max_time_difference_hours:
                timed.append((delta_hours, fixture))
    timed.sort(key=lambda pair: pair[0])
    if len(timed) == 1:
        return timed[0][1], "exact_pair_and_kickoff"
    if len(timed) > 1 and timed[0][0] + 0.05 < timed[1][0]:
        return timed[0][1], "unique_closest_kickoff"
    return None, "ambiguous_or_kickoff_mismatch"


def main() -> None:
    if not KEY:
        raise SystemExit("Missing API_FOOTBALL_KEY GitHub Actions secret.")
    database = load(LEDGER, {"version": 1, "selections": [], "audit_log": []})
    rows = database.setdefault("selections", [])
    audit = database.setdefault("audit_log", [])
    if not isinstance(rows, list) or not isinstance(audit, list):
        raise SystemExit("Invalid performance ledger.")

    now = datetime.now(timezone.utc)
    eligible = []
    for row in rows:
        if not isinstance(row, dict) or row.get("scanner") != "BTTS":
            continue
        if row.get("status") not in {"pending", None}:
            continue
        kickoff = parse_datetime(row.get("kickoff_datetime_utc") or row.get("kickoff") or row.get("date"))
        if kickoff is None or kickoff <= now:
            continue
        if row.get("prematch_odds_quotes"):
            continue
        eligible.append((row, kickoff))

    budget = {"used": 0, "limit": MAX_REQUESTS}
    unmatched = []
    snapshots = 0
    matched = 0
    if eligible:
        headers = {"x-apisports-key": KEY, "Accept": "application/json"}
        with httpx.Client(timeout=25, headers=headers) as client:
            bet_id = get_prematch_market_id(client, budget)
            dates = sorted({kickoff.date().isoformat() for _row, kickoff in eligible})
            fixtures_by_date = {}
            for fixture_date in dates:
                if budget["used"] >= budget["limit"]:
                    break
                payload = api_get(client, "fixtures", {"date": fixture_date, "timezone": "UTC"})
                budget["used"] += 1
                fixtures_by_date[fixture_date] = [
                    fixture for fixture in payload.get("response", [])
                    if isinstance(fixture, dict)
                ]

            for row, kickoff in eligible:
                fixture_date = kickoff.date().isoformat()
                fixture, match_reason = choose_fixture(fixtures_by_date.get(fixture_date, []), row)
                if fixture is None:
                    unmatched.append({
                        "match_id": str(row.get("match_id") or ""),
                        "home_team": row.get("home_team"),
                        "away_team": row.get("away_team"),
                        "kickoff": kickoff.isoformat(),
                        "reason": match_reason,
                    })
                    continue
                fixture_id = (fixture.get("fixture") or {}).get("id")
                if fixture_id is None:
                    unmatched.append({
                        "match_id": str(row.get("match_id") or ""),
                        "home_team": row.get("home_team"),
                        "away_team": row.get("away_team"),
                        "kickoff": kickoff.isoformat(),
                        "reason": "provider_fixture_id_missing",
                    })
                    continue
                row["api_football_fixture_id"] = str(fixture_id)
                row["odds_match_method"] = match_reason
                matched += 1
                if budget["used"] >= budget["limit"]:
                    unmatched.append({
                        "match_id": str(row.get("match_id") or ""),
                        "home_team": row.get("home_team"),
                        "away_team": row.get("away_team"),
                        "kickoff": kickoff.isoformat(),
                        "reason": "daily_request_budget_reached",
                    })
                    continue
                odds_payload = api_get(client, "odds", {"fixture": fixture_id, "bet": bet_id})
                budget["used"] += 1
                quotes = extract_yes(odds_payload)
                if not quotes:
                    unmatched.append({
                        "match_id": str(row.get("match_id") or ""),
                        "home_team": row.get("home_team"),
                        "away_team": row.get("away_team"),
                        "kickoff": kickoff.isoformat(),
                        "reason": "no_prematch_btts_yes_quote_available",
                    })
                    continue
                captured_at = datetime.now(timezone.utc).isoformat()
                existing = row.setdefault("prematch_odds_quotes", [])
                known = {
                    (str(q.get("bookmaker_id")), q.get("decimal_odds"), q.get("capture_date"))
                    for q in existing if isinstance(q, dict)
                }
                for quote in quotes:
                    key = (str(quote.get("bookmaker_id")), quote.get("decimal_odds"), captured_at[:10])
                    if key in known:
                        continue
                    existing.append({
                        **quote,
                        "capture_type": "pre_match_snapshot_after_selection",
                        "captured_at": captured_at,
                        "capture_date": captured_at[:10],
                        "source": "api_football_prematch",
                        "selected_at": row.get("selected_at"),
                        "kickoff_datetime_utc": kickoff.isoformat(),
                        "snapshot_note": (
                            "Cote pré-match observée après la génération de la sélection. "
                            "Ce n'est pas une preuve du prix exact disponible à selected_at."
                        ),
                    })
                    snapshots += 1
                    audit.append({
                        "event": "prematch_odds_snapshot",
                        "at": captured_at,
                        "match_id": str(row.get("match_id") or ""),
                        "scanner": "BTTS",
                        "decimal_odds": quote["decimal_odds"],
                        "bookmaker": quote["bookmaker"],
                        "source": "api_football_prematch",
                    })

    database["updated_at"] = datetime.now(timezone.utc).isoformat()
    database["prematch_odds_provider"] = {
        "name": "API-Football",
        "market": "BTTS",
        "market_type": "pre_match",
        "last_poll_at": database["updated_at"],
        "eligible_selections": len(eligible),
        "selected_matches_matched": matched,
        "snapshots_added": snapshots,
        "unmatched_count": len(unmatched),
        "unmatched": unmatched,
        "requests_used": budget["used"],
        "request_budget": budget["limit"],
        "max_polls_per_selection": 1,
        "note": (
            "Les snapshots pré-match sont archivés séparément des cotes live. "
            "Aucune cote n'est choisie automatiquement pour le calcul du ROI."
        ),
    }
    LEDGER.write_text(json.dumps(database, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "provider": "API-Football",
        "market": "BTTS pre-match",
        "eligible": len(eligible),
        "matched": matched,
        "snapshots_added": snapshots,
        "unmatched": len(unmatched),
        "requests_used": budget["used"],
        "request_budget": budget["limit"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
