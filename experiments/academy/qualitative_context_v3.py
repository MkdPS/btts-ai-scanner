"""User-approved positive qualitative support, using existing data only.

Current structural labels are descriptive of the present season, never
reconstructed historic rankings. Incomplete evidence returns None, not a pass.
Manual validated evidence remains available for cases outside these rules.
"""
from datetime import date, timedelta
from app.prospective_audit import timestamp

LEVELS={f"TOP{i}":i for i in range(1,5)}
APPROVAL_DATE="2026-12-27"
BASIS="current_structural_registry_not_historical_rank"


def club_level(d,ident,side):
    if (d.get("team_id"),d.get("league_id"),d.get("season"))!=(
            ident[side+"_team_id"],ident["league_id"],ident["season"]):
        return None
    if d.get("certified") is True and d.get("certified_level") in LEVELS:
        return LEVELS[d["certified_level"]]
    if d.get("ordinary_opponent_profile") and d.get("certified") is not True:
        return "ordinary"
    from .structural_dossiers_v3 import expert_documented_level
    level=expert_documented_level(d,ident,side)
    if level=="HORS_TOP":
        return "ordinary"
    return LEVELS.get(level)


def recent_level(g,now,roster,ident=None):
    st=g.get("opponent_structure") or {}
    if (g.get("opponent_id") not in roster or st.get("as_of")!=now.date().isoformat()
            or st.get("basis")!=BASIS):
        return None
    if st.get("status")=="certified_top":
        return LEVELS.get(st.get("level"))
    if st.get("status")=="documented_ordinary" and st.get("level") is None:
        return "ordinary"
    if st.get("status")=="expert_recent_only_ordinary" and st.get("level") is None:
        from .recent_opponent_exceptions import approved, recent_game_matches
        if not isinstance(ident,dict):
            return None
        expected=approved(ident.get("league_id"),ident.get("season"),g.get("opponent_id"),
                          g.get("opponent_name"),now.date().isoformat())
        if (expected is not None and st.get("expert_evidence")==expected
                and recent_game_matches(expected,g,ident=ident)):
            return "ordinary"
        return None
    if st.get("status") in ("expert_documented_top","expert_documented_ordinary"):
        e=st.get("expert_evidence") or {}
        try:
            year=int(ident["season"].split("/")[0])
            if ((e.get("team_id"),e.get("league_id"),e.get("season"))!=
                (g["opponent_id"],ident["league_id"],ident["season"])
                or e.get("comparative_seasons")!=list(range(year-5,year))
                or not isinstance(e.get("decision_reference"),str) or not e["decision_reference"]
                or not date.fromisoformat(e["decision_date"])<=now.date()):
                return None
            if st["status"]=="expert_documented_top" and e.get("classification")==st.get("level"):
                return LEVELS.get(st["level"])
            if st["status"]=="expert_documented_ordinary" and e.get("classification")=="HORS_TOP" and st.get("level") is None:
                return "ordinary"
        except (KeyError,TypeError,AttributeError,ValueError):
            return None
    return None


def history_window(row,side,window,now):
    e=row.get("history_evidence") or {}
    if e.get("source")!="PitchAPI /leagues" or e.get("cutoff_date")!=(now.date()-timedelta(days=1)).isoformat():
        return None
    w=(e.get(side) or {}).get(window) or {}
    games=w.get("matches")
    if w.get("sample_size")!=5 or not isinstance(games,list) or len(games)!=5:
        return None
    try:
        ident=row["research_identity"]
        dates=[date.fromisoformat(g["date"]) for g in games]
        ids=[g["match_id"] for g in games]
        if (dates!=sorted(set(dates)) or dates[-1]>=now.date()
                or len(set(ids))!=5 or any(not isinstance(i,str) or not i for i in ids)
                or any(not isinstance(g.get("opponent_id"),str) or not g["opponent_id"]
                       or g["opponent_id"]==ident[side+"_team_id"]
                       or g["venue"] not in ("home","away")
                       or (window=="venue_last_five" and g["venue"]!=side)
                       or any(type(g[k]) is not int or g[k]<0 for k in ("goals_for","goals_against")) for g in games)):
            return None
        if window=="last_five" and row.get("recent_match_ids",{}).get(side)!=ids:
            return None
        # Both history windows are independently calculated from league archive.
        if (w.get("goals_for")!=sum(g["goals_for"] for g in games)
                or w.get("goals_against")!=sum(g["goals_against"] for g in games)
                or w.get("scored_matches")!=sum(g["goals_for"]>0 for g in games)
                or w.get("conceded_matches")!=sum(g["goals_against"]>0 for g in games)):
            return None
        return games
    except (KeyError,TypeError,AttributeError,ValueError):
        return None


def official_opponent_rank(row,opposing_side,now,official_fixture_verified):
    # Prefer the exact full official snapshot where available, then the
    # already reconciled official table carried by the worklist.
    from .context_v3 import official_url
    ident=row["research_identity"]
    tid=ident[opposing_side+"_team_id"]
    roster=row.get("context_roster_ids",[])
    if not isinstance(roster,list) or len(roster)<6 or len(set(roster))!=len(roster) or tid not in roster:
        return None
    snapshot=row.get("official_context_snapshot") or {}
    if official_fixture_verified is True:
        rows=[t for t in snapshot.get("standings",[]) if t.get("team_id")==tid]
        asof=timestamp(snapshot.get("as_of"))
        if len(rows)==1 and asof and asof.date()==now.date():
            t=rows[0]
            if type(t.get("rank")) is int and 1<=t["rank"]<=len(roster):
                return {"rank_min":t["rank"],"rank_max":t["rank"],"league_size":len(roster),
                        "source":snapshot["table_source"],"as_of":snapshot["as_of"]}
    p=row.get("current_points") or {}
    asof=timestamp(p.get("as_of"))
    t=p.get("opponent") or {}
    if (p.get("official") is not True or not asof or not asof<=now
            or now-asof>timedelta(hours=24) or asof.date()!=now.date()
            or not official_url(p.get("source"),ident["league_id"])
            or t.get("team_id")!=tid):
        from .france_rank_evidence_v3 import verify as france_rank
        return france_rank(row,opposing_side,now)
    lo,hi=t.get("rank_min"),t.get("rank_max")
    if type(lo) is int and type(hi) is int and 1<=lo<=hi<=len(roster):
        return {"rank_min":lo,"rank_max":hi,"league_size":len(roster),"source":p["source"],"as_of":p["as_of"]}
    return None


# Explicit user decision on 1 January 2027: this one mid-table opponent
# may be appropriate, but only with the same independent pre-match evidence.
_ALAVES_PROFILE_APPROVAL = {
    "match_id":"m_2SeNTj", "league_id":"l_0ErfuF", "season":"2026/2027",
    "home_team_id":"t_0HSzvM", "away_team_id":"t_1cpTpB",
    "decision_date":"2027-01-01", "reference":"user_alaves_middle_table_betis_only_2027-01-01",
}


def approved_midtable_case(row,rank,level,now,disparity_decision,defense):
    """No other club, match, rank, method or unverified table is admitted."""
    a=_ALAVES_PROFILE_APPROVAL
    ident=row.get("research_identity") or {}
    kick=timestamp(row.get("kickoff_datetime_utc"))
    return bool(now.date().isoformat()>=a["decision_date"] and kick and now<kick
        and row.get("match_id")==a["match_id"] and row.get("method")=="team_goal"
        and row.get("division")==1 and row.get("side")=="home"
        and all(ident.get(k)==a[k] for k in ("league_id","season","home_team_id","away_team_id"))
        and row.get("structural_admission") is True and disparity_decision is True
        and level=="ordinary" and rank is not None
        and (rank["rank_min"],rank["rank_max"],rank["league_size"])==(9,9,20)
        and defense is True)


def evaluate(row,now,disparity_decision=None,official_fixture_verified=None):
    """Return each criterion's positive proof independently, never a new score."""
    out={}
    method=row.get("method")
    if method not in ("team_goal","ldem"):return out
    keys=("appropriate_opponent","opponent_defensive_weakness") if method=="team_goal" else ("outsider_offensive_behaviour",)
    out={k:{"decision":None} for k in keys}
    if now.date().isoformat()<APPROVAL_DATE or row.get("history_refresh_required") is True:
        return out
    try:
        side=row["side"]; other="away" if side=="home" else "home"
        if side not in ("home","away") or (method=="ldem" and side!="away"):return out
        ident=row["research_identity"]
        d=row["structural_dossiers"][other]
        level=club_level(d,ident,other)
        if (level is None and method=="team_goal" and disparity_decision is True
                and row.get("structural_admission") is True):
            from .structural_dossiers_v3 import expert_d2_opponent_year
            if expert_d2_opponent_year(d,ident,other) is not None:
                level="ordinary"
        if (level is None and row.get("division")==2 and disparity_decision is True
                and row.get("structural_admission") is True
                and row.get("structural_admission_basis")=="expert_with_five_season_evidence"):
            from .structural_dossiers_v3 import expert_match_levels
            proof=expert_match_levels(row)
            if proof and proof.get("d2_relegation_evidence") and proof["opponent_level"]=="HORS_TOP":
                level="ordinary"
        if level is None:return out
        roster=row.get("context_roster_ids",[])
        if not isinstance(roster,list) or len(roster)<6 or len(set(roster))!=len(roster):return out
        roster=set(roster)
        flags=row.get("flags") or {}
        if method=="team_goal":
            rank=official_opponent_rank(row,other,now,official_fixture_verified)
            # User-approved TOP4 exception (27 Dec): do not reclassify the
            # club. A verified lower-half rank, structural disparity and the
            # existing defensive weakness proof are all required.
            common=(row.get("structural_admission") is True and disparity_decision is True
                    and rank is not None and rank["rank_min"]>rank["league_size"]//2)
            passed=common and level=="ordinary"
            out["appropriate_opponent"]={"decision":True if passed else None,"official_rank":rank,
                                         "ordinary_profile":level=="ordinary"}
            games=history_window(row,other,"venue_last_five",now)
            if games is None:return out
            matched=[]
            for g in games:
                v=recent_level(g,now,roster,ident)
                if g["goals_against"]>0 and (v=="ordinary" or (type(v) is int and type(level) is int and v>=level)):
                    matched.append(g["match_id"])
            base=flags.get("opponent_conceded_four_of_five_at_venue") is True and sum(g["goals_against"]>0 for g in games)>=4
            out["opponent_defensive_weakness"]={"decision":True if base and len(matched)>=2 else None,
                    "qualifying_matches":matched,"minimum":2,"window":"venue_last_five",
                    "known_levels":sum(recent_level(g,now,roster,ident) is not None for g in games)}
            if level==4 and common and out["opponent_defensive_weakness"]["decision"] is True:
                out["appropriate_opponent"].update(decision=True,profile_basis="approved_top4_lower_half_defensive_weakness")
            if approved_midtable_case(row,rank,level,now,disparity_decision,
                                      out["opponent_defensive_weakness"]["decision"]):
                out["appropriate_opponent"].update(decision=True,profile_basis="approved_alaves_midtable_case",
                    decision_reference=_ALAVES_PROFILE_APPROVAL["reference"])
        else:
            games=history_window(row,other,"last_five",now)
            if games is None:return out
            matched=[]
            for g in games:
                v=recent_level(g,now,roster,ident)
                # Ordinary is not a ranked TOP category; two ordinary clubs
                # have no proven equal level. A certified TOP is above it.
                if g["goals_for"]>0 and type(v) is int and (level=="ordinary" or (type(level) is int and v<=level)):
                    matched.append(g["match_id"])
            base=(all(flags.get(k) is True for k in ("outsider_seven_goals","outsider_scored_four_of_five","outsider_scored_two_home"))
                  and sum(g["goals_for"] for g in games)>=7 and sum(g["goals_for"]>0 for g in games)>=4)
            out["outsider_offensive_behaviour"]={"decision":True if base and matched else None,
                    "qualifying_matches":matched,"minimum":1,"window":"last_five",
                    "known_levels":sum(recent_level(g,now,roster,ident) is not None for g in games)}
    except (KeyError,AttributeError,TypeError,ValueError):
        return out
    return out
