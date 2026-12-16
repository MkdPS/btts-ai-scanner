"""Evidence-led quality intelligence for the football scanner.

All summaries are descriptive. They never rewrite a model score or promote a pick.
Pending and missing observations are excluded rather than treated as losses/zeros.
"""
from __future__ import annotations
from collections import defaultdict
from datetime import datetime, timezone
import math
from typing import Any

DECIDED = {"won", "lost"}
SCANNERS = ("BTTS", "First Half Goal", "Late Goal")

def _number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None

def _rate(won: int, decided: int) -> float | None:
    return round(won * 100.0 / decided, 2) if decided else None

def league_reliability(rows: list[dict], prior_strength: int = 20) -> dict:
    """Shrink small league win rates toward 50%; require 20 decided picks for a stable label."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        if isinstance(row, dict) and row.get("status") in DECIDED and row.get("league"):
            groups[str(row["league"])].append(row)
    result = {}
    for league, values in sorted(groups.items()):
        won = sum(row.get("status") == "won" for row in values)
        n = len(values)
        raw = won * 100.0 / n
        reliability = 50.0 + (raw - 50.0) * n / (n + max(1, prior_strength))
        result[league] = {"decided": n, "won": won, "lost": n-won,
            "observed_success_rate": round(raw, 2), "reliability_index": round(reliability, 2),
            "evidence": "sufficient" if n >= 20 else "limited",
            "note": "Descriptive only; no league is excluded automatically."}
    return result

def signal_diagnostics(scanner_result: dict, data_quality: dict | None = None) -> dict:
    """Collect explainable warnings without changing the published selection score."""
    conflicts = scanner_result.get("signal_conflicts") or []
    flags = (data_quality or {}).get("flags") or []
    warnings = [str(x) for x in conflicts + flags if x]
    score = _number((data_quality or {}).get("score"))
    if score is not None and score < 60:
        warnings.append("Indice de qualité des données inférieur à 60/100.")
    return {"conflict_count": len(conflicts), "data_warning_count": len(warnings)-len(conflicts),
        "warnings": list(dict.fromkeys(warnings)), "suggested_score_penalty": None,
        "score_changed": False,
        "note": "Les alertes sont explicatives; aucune pénalité automatique avant validation hors échantillon."}

def statistical_confidence(home_matches: Any, away_matches: Any, home_venue_matches: Any, away_venue_matches: Any) -> dict:
    """A sample-size index distinct from the model's selection score."""
    counts = [_number(x) for x in (home_matches, away_matches, home_venue_matches, away_venue_matches)]
    if any(x is None for x in counts):
        return {"index": None, "level": "unknown", "observations": None}
    minimum = min(counts)
    index = round(min(100.0, minimum / 20.0 * 100.0), 1)
    return {"index": index, "level": "high" if minimum >= 20 else "medium" if minimum >= 10 else "low",
        "observations": {"home_team": int(counts[0]), "away_team": int(counts[1]),
        "home_venue": int(counts[2]), "away_venue": int(counts[3])},
        "minimum_observation_count": int(minimum)}

def freshness_status(timestamp: Any, now: datetime | None = None) -> dict:
    """Classify cache age; an absent or invalid timestamp is never considered fresh."""
    if not timestamp:
        return {"age_days": None, "status": "unknown", "usable": False}
    try:
        parsed = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        reference = now or datetime.now(timezone.utc)
        age = max(0.0, (reference-parsed.astimezone(timezone.utc)).total_seconds()/86400)
    except (TypeError, ValueError):
        return {"age_days": None, "status": "unknown", "usable": False}
    status = "fresh" if age <= 3 else "warning" if age <= 7 else "stale"
    return {"age_days": round(age, 2), "status": status, "usable": age <= 7}

def _calibration(rows: list[dict]) -> dict:
    observations = []
    for row in rows:
        if row.get("scanner") != "BTTS" or row.get("status") not in DECIDED:
            continue
        score = _number(row.get("score"))
        if score is None or row.get("unit") not in (None, "percent") or not 0 <= score <= 100:
            continue
        observations.append((score/100.0, 1.0 if row["status"] == "won" else 0.0))
    if not observations:
        return {"observations": 0, "brier_score": None, "log_loss": None,
            "status": "awaiting_decided_btts_with_probability"}
    eps = 1e-15
    brier = sum((p-y)**2 for p,y in observations)/len(observations)
    logloss = -sum(y*math.log(max(eps,p))+(1-y)*math.log(max(eps,1-p))
        for p,y in observations)/len(observations)
    return {"observations": len(observations), "brier_score": round(brier,5),
        "log_loss": round(logloss,5),
        "status": "experimental_unvalidated" if len(observations)<100 else "monitoring",
        "note": "BTTS scores are not yet proven calibrated probabilities; metrics are diagnostic only."}

def _strategy_summary(rows: list[dict]) -> dict:
    result = {}
    for scanner in SCANNERS:
        selected = [r for r in rows if r.get("scanner")==scanner]
        decided = [r for r in selected if r.get("status") in DECIDED]
        won = sum(r.get("status")=="won" for r in decided)
        staked = returned = 0.0
        priced = 0
        for row in decided:
            odds = _number(row.get("decimal_odds"))
            stake = _number(row.get("stake_units")) or 1.0
            if odds is None or odds <= 1 or stake <= 0:
                continue
            priced += 1
            staked += stake
            returned += stake*odds if row.get("status")=="won" else 0.0
        result[scanner] = {"total_selections":len(selected),
            "pending":sum(r.get("status") not in DECIDED for r in selected),
            "decided":len(decided),"won":won,"lost":len(decided)-won,
            "success_rate_percent":_rate(won,len(decided)),"priced_decided":priced,
            "net_units":round(returned-staked,3) if priced else None,
            "roi_percent":round((returned-staked)/staked*100,2) if staked else None,
            "roi_status":"measured" if priced else "missing_entry_odds"}
    return result

def _loss_patterns(rows: list[dict]) -> list[dict]:
    groups: dict[tuple[str,str],int] = defaultdict(int)
    for row in rows:
        if row.get("status")=="lost":
            groups[(str(row.get("scanner") or "unknown"),str(row.get("league") or "unknown"))]+=1
    return [{"scanner":s,"league":l,"losses":n,
        "interpretation":"Descriptive pattern only; not evidence of causation."}
        for (s,l),n in sorted(groups.items(),key=lambda x:(-x[1],x[0]))]

def odds_value_diagnostics(rows: list[dict]) -> dict:
    """Compare model score with recorded entry odds, without claiming margin-free value."""
    output=[]
    for row in rows:
        if row.get("scanner")!="BTTS":
            continue
        odds=_number(row.get("decimal_odds")); probability=_number(row.get("score"))
        if odds is None or odds<=1 or probability is None or not 0<=probability<=100:
            continue
        implied=1.0/odds*100.0
        output.append({"match_id":row.get("match_id"),"league":row.get("league"),
            "model_score_percent":round(probability,2),"entry_odds":odds,
            "raw_implied_probability_percent":round(implied,2),
            "raw_edge_percentage_points":round(probability-implied,2),
            "status":"diagnostic_only",
            "note":"Marge bookmaker non retirée; score BTTS non calibré; signal exploratoire."})
    return {"observations":output,"count":len(output)}

def build_intelligence_report(ledger: dict, latest_scan: dict | None = None) -> dict:
    rows=ledger.get("selections",[]) if isinstance(ledger,dict) else []
    rows=[r for r in rows if isinstance(r,dict)]
    settled=[r for r in rows if r.get("status") in DECIDED]
    scan=latest_scan if isinstance(latest_scan,dict) else {}
    match_diagnostics = []
    for match in scan.get("all_matches", []):
        if not isinstance(match, dict):
            continue
        sample = match.get("history_sample") or {}
        confidence = statistical_confidence(
            sample.get("home_team_matches"), sample.get("away_team_matches"),
            sample.get("home_venue_matches"), sample.get("away_venue_matches"))
        for scanner_name, scanner_result in (match.get("scanners") or {}).items():
            match_diagnostics.append({
                "match_id": match.get("match_id"), "league": match.get("league"),
                "home_team": match.get("home_team"), "away_team": match.get("away_team"),
                "scanner": scanner_name, "score": scanner_result.get("score"),
                "signal_diagnostics": signal_diagnostics(scanner_result, match.get("data_quality")),
                "statistical_confidence": confidence,
            })
    return {"status":"ok" if rows else "awaiting_data",
        "generated_at":datetime.now(timezone.utc).isoformat(),
        "principles":{"selection_threshold":75,"selection_score_is_probability":False,
            "xg_used":False,"quality_over_quantity":True},
        "championship_reliability":league_reliability(rows),
        "league_reliability_note":"Indices exploratoires tant que chaque championnat n'a pas 20 sélections décidées.",
        "strategy_comparison":_strategy_summary(rows),
        "loss_analysis":{"decided_losses":sum(r.get("status")=="lost" for r in settled),
            "patterns":_loss_patterns(rows),"causal_claims":False},
        "statistical_calibration":_calibration(rows),
        "data_freshness":freshness_status(scan.get("history_generated_at")),
        "data_quality_summary":scan.get("data_quality_summary",{}),
        "match_diagnostics":match_diagnostics,
        "odds_value":odds_value_diagnostics(rows),
        "sample_status":{"total":len(rows),"decided":len(settled),"pending":len(rows)-len(settled),
            "note":"Aucune conclusion de rentabilité avant un échantillon suffisant."}}
