"""Automatic in-play BTTS price snapshots from API-Football."""
from __future__ import annotations
import json, os, re, unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import httpx

BASE = "https://v3.football.api-sports.io"
KEY = os.getenv("API_FOOTBALL_KEY", "")
LEDGER = Path(os.getenv("PERFORMANCE_FILE", "performance.json"))
MARKET_CACHE = Path("api_football_market.json")

def norm(value: Any) -> str:
    value = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", value.lower())

def load(path: Path, default: Any) -> Any:
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError): return default

def api_get(client: httpx.Client, endpoint: str, params: dict | None = None) -> dict:
    response = client.get(f"{BASE}/{endpoint}", params=params or {})
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict) or payload.get("errors"):
        raise RuntimeError(f"API-Football error: {payload.get('errors') if isinstance(payload, dict) else 'invalid response'}")
    return payload

def get_market_id(client: httpx.Client) -> int:
    cached = load(MARKET_CACHE, {})
    if isinstance(cached, dict) and cached.get("bet_id"): return int(cached["bet_id"])
    payload = api_get(client, "odds/live/bets", {"search": "Both Teams to Score"})
    matches = [x for x in payload.get("response", []) if isinstance(x, dict) and norm(x.get("name")) in {"bothteamstoscore", "btts"} and x.get("id") is not None]
    if len(matches) != 1: raise RuntimeError("BTTS live market ID is not unambiguous; no odds recorded.")
    MARKET_CACHE.write_text(json.dumps({"bet_id": int(matches[0]["id"]), "market_name": matches[0].get("name"), "discovered_at": datetime.now(timezone.utc).isoformat()}, indent=2), encoding="utf-8")
    return int(matches[0]["id"])

def fixture_pair(fixture: dict) -> tuple[str, str]:
    teams = fixture.get("teams") or {}
    return norm((teams.get("home") or {}).get("name")), norm((teams.get("away") or {}).get("name"))

def match_selection(fixture: dict, selections: list[dict]) -> dict | None:
    teams = fixture_pair(fixture)
    if not all(teams):
        return None
    candidates = [
        row for row in selections
        if row.get("scanner") == "BTTS"
        and float(row.get("score") or 0) >= 75
        and (norm(row.get("home_team")), norm(row.get("away_team"))) == teams
    ]
    return candidates[0] if len(candidates) == 1 else None

def extract_yes(fixture: dict) -> list[tuple[str, float]]:
    found = []
    for market_or_bookmaker in fixture.get("odds") or []:
        # Some response variants wrap markets inside bookmaker objects; others
        # return the live market directly without exposing a bookmaker name.
        nested = market_or_bookmaker.get("bets")
        if isinstance(nested, list):
            bookmaker = str(market_or_bookmaker.get("name") or market_or_bookmaker.get("bookmaker") or "Bookmaker non précisé")
            markets = nested
        else:
            bookmaker = str(market_or_bookmaker.get("bookmaker") or "Bookmaker non précisé (flux agrégé)")
            markets = [market_or_bookmaker]
        for market in markets:
            if norm(market.get("name")) not in {"bothteamstoscore", "btts"}:
                continue
            for value in market.get("values") or []:
                if norm(value.get("value")) not in {"yes", "oui"}:
                    continue
                try:
                    price = float(value.get("odd"))
                except (TypeError, ValueError):
                    continue
                if 1 < price <= 1000:
                    found.append((bookmaker, price))
    return found

def main() -> None:
    if not KEY: raise SystemExit("Missing API_FOOTBALL_KEY GitHub Actions secret.")
    db = load(LEDGER, {"version": 1, "selections": [], "audit_log": []})
    rows, audit = db.setdefault("selections", []), db.setdefault("audit_log", [])
    if not isinstance(rows, list) or not isinstance(audit, list): raise SystemExit("Invalid performance ledger.")
    now = datetime.now(timezone.utc).isoformat()
    headers = {"x-apisports-key": KEY, "Accept": "application/json"}
    try:
        with httpx.Client(timeout=25, headers=headers) as client:
            bet_id = get_market_id(client)
            payload = api_get(client, "odds/live", {"bet": bet_id})
    except (RuntimeError, httpx.HTTPError) as exc:
        # A provider/account outage is an operational state, not a reason to
        # crash the scheduled workflow or pretend that odds were collected.
        message = str(exc)
        suspended = "account is suspended" in message.lower() or "account suspended" in message.lower()
        db["updated_at"] = now
        previous = db.get("live_odds_provider") if isinstance(db.get("live_odds_provider"), dict) else {}
        db["live_odds_provider"] = {
            "name": "API-Football",
            "status": "suspended" if suspended else "unavailable",
            "last_poll_at": now,
            "last_successful_poll_at": previous.get("last_successful_poll_at"),
            "fixtures_returned": 0,
            "selected_matches_matched": 0,
            "snapshots_added": 0,
            "validations_detected": 0,
            "poll_interval_minutes": None,
            "last_error": "Compte API-Football suspendu. Réactivation du compte requise." if suspended else "Flux API-Football momentanément indisponible.",
        }
        LEDGER.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"provider": "API-Football", "status": db["live_odds_provider"]["status"], "polled_at": now, "snapshots_added": 0, "error": db["live_odds_provider"]["last_error"]}, ensure_ascii=False))
        return
    changed = False
    matched = snapshots = validations = 0
    for fixture in payload.get("response") or []:
        if not isinstance(fixture, dict): continue
        teams = fixture_pair(fixture)
        candidates = [r for r in rows if r.get("scanner") == "BTTS" and float(r.get("score") or 0) >= 75 and (norm(r.get("home_team")), norm(r.get("away_team"))) == teams]
        if len(candidates) != 1: continue
        row = candidates[0]; matched += 1
        status = ((fixture.get("fixture") or {}).get("status") or {}).get("short")
        if status in {"FT", "AET", "PEN"}: continue
        goals = fixture.get("goals") or {}
        try: validated = int(goals.get("home") or 0) > 0 and int(goals.get("away") or 0) > 0
        except (TypeError, ValueError): validated = False
        quotes = row.setdefault("live_odds_quotes", [])
        if validated:
            if not any(q.get("source") == "api_football_live" and q.get("capture_type") == "pre_validation_goal" for q in quotes):
                entries = [q for q in quotes if q.get("source") == "api_football_live" and q.get("capture_type") == "live_entry"]
                if entries:
                    last = max(entries, key=lambda q: q.get("captured_at") or "")
                    retro = dict(last)
                    retro.update({"capture_type":"pre_validation_goal","source":"api_football_last_snapshot_before_validation","validation_detected_at":now,"snapshot_note":"Dernier snapshot API disponible avant détection du BTTS; pas une cotation garantie à la seconde précédant le but."})
                    quotes.append(retro); validations += 1; changed = True
                    audit.append({"event":"live_odds_pre_validation_snapshot","at":now,"match_id":str(row.get("match_id")),"scanner":"BTTS","decimal_odds":retro["decimal_odds"],"source":retro["source"]})
            continue
        elapsed = ((fixture.get("fixture") or {}).get("status") or {}).get("elapsed")
        score = f"{goals.get('home', 0)}-{goals.get('away', 0)}"
        for bookmaker, price in extract_yes(fixture):
            if any(q.get("source") == "api_football_live" and q.get("bookmaker") == bookmaker and q.get("captured_at") == now for q in quotes): continue
            quote = {"decimal_odds":round(price,3),"minute":elapsed,"score":score,"bookmaker":bookmaker,"capture_type":"live_entry","captured_at":now,"source":"api_football_live","provider_fixture_id":((fixture.get("fixture") or {}).get("id")),"snapshot_note":"Snapshot automatique; fréquence limitée par le quota du forfait."}
            quotes.append(quote); snapshots += 1; changed = True
            # Live quotes are movement/market-history observations. They are
            # not the pre-match entry price for this BTTS selection and must
            # never be used to calculate its pre-match ROI.
            audit.append({"event":"live_odds_auto_snapshot","at":now,"match_id":str(row.get("match_id")),"scanner":"BTTS","decimal_odds":quote["decimal_odds"],"bookmaker":bookmaker,"source":"api_football_live"})
    db["updated_at"] = now
    db["live_odds_provider"] = {"name":"API-Football","last_poll_at":now,"fixtures_returned":len(payload.get("response") or []),"selected_matches_matched":matched,"snapshots_added":snapshots,"validations_detected":validations,"poll_interval_minutes":20,"status":"active","last_successful_poll_at":now,"last_error":None}
    LEDGER.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"provider":"API-Football","polled_at":now,"fixtures":len(payload.get("response") or []),"selected_matches_matched":matched,"snapshots_added":snapshots,"validations_detected":validations,"ledger_changed":changed}))

if __name__ == "__main__": main()
