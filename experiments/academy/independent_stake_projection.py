"""Read-only simulations for independently reconciled points and calendars.

No official rank is inferred from ties; no admission or stake field is changed.
"""
from datetime import timedelta
from app.prospective_audit import timestamp
from .stake_gap_precheck import table_evidence, gap_evidence
from .stake_rank_scenarios import calculate


def project(report,priority,calendar,now):
    if (calendar.get("status")!="direct_competitor_calendars_agree"
            or calendar.get("admission_use") is not False
            or calendar.get("official") is not False
            or calendar.get("stake_verified") is not False):
        return []
    try:
        league,season=priority["league_id"],priority["season"]
        table=table_evidence(report,league,season,now)
        if not table or table[2].get("basis")!="independent_api_reconciled":
            return []
        points={r["team_id"]:r["points"] for r in table[0]}
        cards=calendar["matched_fixtures"]
        if (not cards or any(c["status"]!="TIMED" or c["matchday"]!=calendar["matchday"]
                or not timestamp(c["kickoff_datetime_utc"])
                or not now<timestamp(c["kickoff_datetime_utc"])<=now+timedelta(days=7) for c in cards)
                or len({c["match_id"] for c in cards})!=len(cards)):
            return []
        target_card=[c for c in cards if c["match_id"]==priority["match_id"]]
        if (len(target_card)!=1 or any(target_card[0][k]!=priority[k] for k in ("home_team_id","away_team_id"))
                or timestamp(target_card[0]["kickoff_datetime_utc"])!=timestamp(priority["kickoff_datetime_utc"])):
            return []
        fixtures=[{**c,"status":"not_started"} for c in cards]
        result=[]
        for candidate in priority["candidates"]:
            side,method=candidate["side"],candidate["method"]
            rows=[r for r in report.get("rows",[]) if r.get("match_id")==priority["match_id"]
                  and r.get("side")==side and r.get("method")==method]
            if len(rows)!=1 or rows[0].get("structural_admission") is not True:
                continue
            row=rows[0]
            ident=row["research_identity"]
            if any(ident.get(k)!=priority[k] for k in ("league_id","season","home_team_id","away_team_id")):
                continue
            gap=gap_evidence(row,table,now)
            if not gap or gap["status"]!="potential_gap_calendar_required":
                continue
            target=gap["target_team_id"]
            if target!=candidate["target_team_id"]:
                continue
            scenarios=calculate(points,target,fixtures)
            if scenarios is None:
                continue
            reviewed=[]
            for b in gap["reviewed_boundaries"]:
                if b["gap_eligible"] is not True:
                    continue
                cutoff=b["boundary_rank"]
                direction=b["direction"]
                confirmed=(gap["target_rank_max"]<=cutoff if direction=="defend" else gap["target_rank_min"]>cutoff)
                possible=scenarios["3"]["possible_best_rank_even_with_adverse_ties"]<=cutoff
                if direction=="defend":
                    possible=possible and scenarios["0"]["possible_worst_rank_without_tiebreak"]>cutoff
                reviewed.append({**b,"current_direction_confirmed":confirmed,
                                 "conditional_crossing_possible":possible})
            if any(b["current_direction_confirmed"] and b["conditional_crossing_possible"] for b in reviewed):
                status="supports_targeted_official_review"
            elif any(b["conditional_crossing_possible"] for b in reviewed):
                status="current_rank_tiebreak_required"
            else:
                status="crossing_not_proven_from_independent_sources"
            result.append(dict(method=method,side=side,target_team_id=target,status=status,
                    admission_use=False,official=False,stake_verified=False,
                    target_rank_min=gap["target_rank_min"],target_rank_max=gap["target_rank_max"],
                    rank_scenarios=scenarios,reviewed_boundaries=reviewed,
                    table_source=gap["table_source"],table_observed_at=gap["observed_at"]))
        return result
    except (KeyError,TypeError,AttributeError,ValueError):
        return []
