"""Read-only trading journal, GO/NO-GO diagnostics and paper-trade math.

No order placement, no real-money execution and no synthetic market prices.
"""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
import math

def _num(value: Any) -> float | None:
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None

def build_journal(ledger: dict) -> list[dict]:
    rows = ledger.get("selections", []) if isinstance(ledger, dict) else []
    output = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        quotes = row.get("live_odds_quotes") or []
        quotes = [q for q in quotes if isinstance(q, dict)]
        entry_odds = _num(row.get("decimal_odds"))
        stake = _num(row.get("stake_units"))
        output.append({
            "match_id": row.get("match_id"), "match": " – ".join(
                x for x in (row.get("home_team"), row.get("away_team")) if x
            ),
            "league": row.get("league"), "strategy": row.get("scanner"),
            "score": row.get("score"), "score_unit": row.get("unit"),
            "selected_at": row.get("selected_at"), "status": row.get("status", "pending"),
            "entry_odds": entry_odds, "stake_units": stake,
            "latest_observed_odds": _num(quotes[-1].get("decimal_odds")) if quotes else None,
            "pre_validation_odds": next((_num(q.get("decimal_odds")) for q in reversed(quotes)
                if q.get("capture_type") == "pre_validation"), None),
            "quotes_count": len(quotes), "final_score": row.get("final_score"),
            "net_units": None, "roi_status": "missing_real_entry_odds_or_stake"
                if entry_odds is None or stake is None else "awaiting_verified_settlement",
        })
    return output

def go_no_go(match: dict, scanner_name: str, threshold: float = 75.0) -> dict:
    scanners = match.get("scanners") or {}
    signal = scanners.get(scanner_name) or {}
    score = _num(signal.get("score"))
    quality = match.get("data_quality") or {}
    quality_score = _num(quality.get("score"))
    conflicts = signal.get("signal_conflicts") or []
    flags = quality.get("flags") or []
    blockers, warnings, checks = [], [], []
    selected = signal.get("selected") is True
    checks.append({"criterion":"Seuil minimum", "passed":score is not None and score >= threshold,
                   "detail":f"{score:.2f} atteint le seuil {threshold:.0f}" if score is not None else "Score absent"})
    if score is None or score < threshold or not selected:
        blockers.append("Sélection non validée par le scanner ou seuil minimum non atteint.")
    checks.append({"criterion":"Qualité des données", "passed":quality_score is not None and quality_score >= 60,
                   "detail":f"Indice {quality_score:.0f}/100" if quality_score is not None else "Indice absent"})
    if quality_score is None:
        warnings.append("Qualité des données non renseignée.")
    elif quality_score < 60:
        blockers.append("Qualité des données insuffisante (moins de 60/100).")
    elif quality_score < 80:
        warnings.append("Qualité des données moyenne : vérification recommandée.")
    if flags:
        warnings.extend(str(x) for x in flags)
    if conflicts:
        warnings.extend(str(x) for x in conflicts)
    checks.append({"criterion":"Contradictions de signal", "passed":not bool(conflicts),
                   "detail":"Aucune contradiction déclarée" if not conflicts else f"{len(conflicts)} alerte(s)"})
    checks.append({"criterion":"Alertes qualité", "passed":not bool(flags),
                   "detail":"Aucune alerte déclarée" if not flags else f"{len(flags)} alerte(s)"})
    status = "NO_GO" if blockers else "GO_WITH_WARNINGS" if warnings else "GO"
    return {"match_id":match.get("match_id"),"match":" – ".join(x for x in
            (match.get("home_team"),match.get("away_team")) if x),"league":match.get("league"),
            "strategy":scanner_name,"score":score,"status":status,"checks":checks,
            "blockers":blockers,"warnings":list(dict.fromkeys(warnings)),
            "disclaimer":"Aide à la décision uniquement. GO ne signifie ni certitude ni garantie de résultat."}

def simulate_trade(side: str, entry_odds: float, stake: float, exit_odds: float,
                   commission_percent: float = 0.0) -> dict:
    side = side.upper()
    if side not in {"BACK", "LAY"}:
        raise ValueError("side doit être BACK ou LAY")
    values = [_num(v) for v in (entry_odds, stake, exit_odds, commission_percent)]
    if any(v is None for v in values):
        raise ValueError("Tous les paramètres doivent être numériques.")
    entry, amount, exit_price, commission = values
    if entry <= 1 or exit_price <= 1 or amount <= 0 or not 0 <= commission <= 100:
        raise ValueError("Cotes > 1, mise positive et commission entre 0 et 100 requises.")
    if side == "BACK":
        hedge_stake = amount * entry / exit_price
        green = hedge_stake - amount
    else:
        hedge_stake = amount * entry / exit_price
        green = amount - hedge_stake
    commission_amount = max(0.0, green) * commission / 100
    net = green - commission_amount
    return {"mode":"paper_only","side":side,"entry_odds":entry,"stake":amount,
            "exit_odds":exit_price,"hedge_stake":round(hedge_stake,2),
            "gross_greened_pnl":round(green,2),"commission_estimate":round(commission_amount,2),
            "net_greened_pnl":round(net,2),"return_percent":round(net/amount*100,2),
            "assumptions":["Les deux ordres sont entièrement exécutés aux prix indiqués.",
                           "Hors délais, glissement, liquidité et règles particulières du marché."],
            "warning":"Simulation théorique uniquement; aucun ordre réel n'est envoyé."}

def build_trading_report(ledger: dict, scan: dict | None) -> dict:
    scan = scan if isinstance(scan, dict) else {}
    decisions = []
    for match in scan.get("all_matches", []) if isinstance(scan.get("all_matches"), list) else []:
        if not isinstance(match, dict):
            continue
        for name in ("BTTS", "First Half Goal", "Late Goal"):
            if name in (match.get("scanners") or {}):
                decisions.append(go_no_go(match, name))
    decisions.sort(key=lambda x: ({"GO":0,"GO_WITH_WARNINGS":1,"NO_GO":2}.get(x["status"],3),
                                  -(x.get("score") or 0)))
    return {"generated_at":datetime.now(timezone.utc).isoformat(),
            "journal":build_journal(ledger),"go_no_go":decisions,
            "market_data":{"provider":"Betfair Exchange","status":"not_connected",
                "available_fields":["best_back","best_lay","available_depth","traded_volume","last_traded_price"],
                "message":"Flux Betfair non connecté : aucun prix ni volume ne sera inventé. Connexion API et autorisations nécessaires."},
            "real_money_execution":False}
