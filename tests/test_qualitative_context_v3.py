import copy
import unittest
from datetime import datetime,timezone
from experiments.academy.qualitative_context_v3 import evaluate,BASIS
from experiments.academy.admission_v3 import decide,FACTS,PROTOCOL
from experiments.academy.context_v3 import disparity,enrich

NOW=datetime(2026,12,27,12,tzinfo=timezone.utc)
LEAGUE="l_4WFCIZ"
YEARS=list(range(2021,2026))


def dossier(tid,level=None):
    rank=2 if level else 8
    return dict(team_id=tid,league_id=LEAGUE,season="2026/2027",certified=bool(level),certified_level=level,
                ordinary_opponent_profile=None if level else {"scope":"documented_opponent_only"},
                expected_seasons=YEARS,official_final_recurrence={"top_four":5 if level else 0},
                official_final_observations=[dict(season=y,rank=rank) for y in YEARS],
                season_market_comparisons=[dict(season_start=y,effective_date=None,historical_roster_matches_archive=True,
                    eur_m=100 if level else 20,rank_min=rank,rank_max=rank) for y in YEARS])


def games(side,levels):
    rows=[]
    for i,level in enumerate(levels):
        status="documented_ordinary" if level=="ordinary" else "certified_top" if level else "unknown"
        rows.append(dict(match_id=f"m{i}",date=f"2026-12-{10+i:02d}",venue=side,opponent_id=f"O{i}",
            goals_for=2,goals_against=1,opponent_structure={"status":status,"level":level if status=="certified_top" else None,
            "basis":BASIS,"as_of":"2026-12-27"}))
    return dict(matches=rows,sample_size=5,goals_for=10,goals_against=5,scored_matches=5,conceded_matches=5)


def row(method):
    side="home" if method=="team_goal" else "away";other="away" if side=="home" else "home"
    ident=dict(league_id=LEAGUE,season="2026/2027",home_team_id="H",away_team_id="A")
    win=games(other,["ordinary","ordinary","TOP2",None,None])
    return dict(match_id="candidate",method=method,side=side,division=1,research_identity=ident,
                kickoff_datetime_utc="2026-12-27T18:00:00Z",flags=dict.fromkeys(FACTS[method],True),
                structural_admission=True,structural_dossiers={side:dossier(ident[side+"_team_id"],"TOP2"),
                    other:dossier(ident[other+"_team_id"])},context_roster_ids=["H","A",*[f"O{i}" for i in range(5)],"X"],
                history_evidence={"source":"PitchAPI /leagues","cutoff_date":"2026-12-26",
                    other:{"venue_last_five":copy.deepcopy(win),"last_five":copy.deepcopy(win)}},
                recent_match_ids={other:[g["match_id"] for g in win["matches"]]},
                current_points={"official":True,"as_of":"2026-12-27T10:00:00Z","source":"https://www.premierleague.com/en/tables",
                    "opponent":{"team_id":ident[other+"_team_id"],"rank_min":6,"rank_max":6}},
                missing=["relative_strength","stake","appropriate_opponent","opponent_defensive_weakness"])


def review_for(r):
    ident=r["research_identity"]; target=ident[r["side"]+"_team_id"]
    ev=dict(source_url="https://example.org/review",published_date="2026-12-26",reviewer="reviewer",reason="documented context")
    review={k:r[k] for k in ("match_id","method","side","division","research_identity","kickoff_datetime_utc","flags")}
    review.update(protocol=PROTOCOL,reviewed_at=NOW.isoformat(),
        fixture_evidence=ev|dict(confirmed=True,competition_type="league",division=1,research_identity=ident,kickoff_datetime_utc=r["kickoff_datetime_utc"]),
        claims=[ev|dict(league=LEAGUE,day="2026-12-27",home="H",away="A",team=target,criterion="stake",outcome_blinded=True,
            decision=True,direction="defend",kind="title",concrete_consequence=True,urgent=True)])
    return review


class QualitativeTests(unittest.TestCase):
    def test_top_and_ldem_automatic_positive_and_frozen_review(self):
        for method in ("team_goal","ldem"):
            r=row(method);v=evaluate(r,NOW,disparity(r)["decision"])
            self.assertTrue(all(x["decision"] is True for x in v.values()))
            rev=review_for(r)
            self.assertTrue(decide(r,rev,NOW))
            # Explicit disagreement wins even when automatic proof is positive.
            rev["claims"].append(dict(rev["claims"][0],criterion=next(iter(v)),
                team="H",decision=False))
            self.assertFalse(decide(r,rev,NOW))

    def test_top_missing_levels_wrong_venue_and_unofficial_rank(self):
        r=row("team_goal")
        r["current_points"]["official"]=False
        self.assertIsNone(evaluate(r,NOW,True)["appropriate_opponent"]["decision"])
        r["current_points"]["official"]=True
        self.assertIsNone(evaluate(r,NOW,None)["appropriate_opponent"]["decision"])
        r["current_points"]["opponent"]["rank_min"]=4
        self.assertIsNone(evaluate(r,NOW,True)["appropriate_opponent"]["decision"])
        r["current_points"]["opponent"]["rank_min"]=6
        g=r["history_evidence"]["away"]["venue_last_five"]["matches"]
        g[0]["opponent_structure"]["as_of"]="2026-12-26"
        self.assertIsNone(evaluate(r,NOW,True)["opponent_defensive_weakness"]["decision"])
        g[0]["opponent_structure"]["as_of"]="2026-12-27"
        g[1]["venue"]="home"
        self.assertIsNone(evaluate(r,NOW,True)["opponent_defensive_weakness"]["decision"])

    def test_top4_exception_requires_all_three_proofs_and_keeps_category(self):
        r=row("team_goal")
        d=r["structural_dossiers"]["away"]
        d.update(certified=True,certified_level="TOP4",ordinary_opponent_profile=None)
        for obs in d["official_final_observations"]:obs["rank"]=4
        for obs in d["season_market_comparisons"]:obs.update(eur_m=40,rank_min=4,rank_max=4)
        self.assertTrue(disparity(r)["decision"])
        result=evaluate(r,NOW,True)
        self.assertTrue(result["appropriate_opponent"]["decision"])
        self.assertFalse(result["appropriate_opponent"]["ordinary_profile"])
        self.assertEqual(result["appropriate_opponent"]["profile_basis"],"approved_top4_lower_half_defensive_weakness")
        self.assertTrue(result["opponent_defensive_weakness"]["decision"])
        self.assertEqual(d["certified_level"],"TOP4")
        self.assertTrue(decide(r,review_for(r),NOW))
        for case in ("upper_half","ambiguous_rank","unofficial","stale","weakness","no_history","no_disparity","no_admission","top3","unknown"):
            bad=copy.deepcopy(r);rank=bad["current_points"]["opponent"]
            if case=="upper_half":rank.update(rank_min=4,rank_max=4)
            if case=="ambiguous_rank":rank.update(rank_min=4,rank_max=5)
            if case=="unofficial":bad["current_points"]["official"]=False
            if case=="stale":bad["current_points"]["as_of"]="2026-12-26T10:00:00Z"
            if case=="weakness":bad["flags"]["opponent_conceded_four_of_five_at_venue"]=False
            if case=="no_history":bad["history_evidence"]={}
            if case=="no_admission":bad["structural_admission"]=False
            if case=="top3":bad["structural_dossiers"]["away"]["certified_level"]="TOP3"
            if case=="unknown":bad["structural_dossiers"]["away"]["certified"]=False
            self.assertIsNone(evaluate(bad,NOW,None if case=="no_disparity" else True)["appropriate_opponent"]["decision"],case)
        # A manual positive cannot bypass the conditional TOP4 gate.
        bad=copy.deepcopy(r)
        bad["current_points"]["official"]=False
        rev=review_for(bad)
        rev["claims"].append(dict(rev["claims"][0],criterion="appropriate_opponent",decision=True))
        self.assertFalse(decide(bad,rev,NOW))
        # No new condition or output key on LDEM.
        ldem=row("ldem")
        ldem["structural_dossiers"]["home"].update(certified=True,certified_level="TOP4",ordinary_opponent_profile=None)
        ldem["current_points"]["official"]=False
        self.assertEqual(set(evaluate(ldem,NOW,True)),{"outsider_offensive_behaviour"})
        self.assertTrue(evaluate(ldem,NOW,True)["outsider_offensive_behaviour"]["decision"])


    def test_explicit_alaves_midtable_case_only(self):
        now=datetime(2027,1,1,20,tzinfo=timezone.utc)
        r=row("team_goal")
        league="l_0ErfuF"; home="t_0HSzvM"; away="t_1cpTpB"
        r.update(match_id="m_2SeNTj",kickoff_datetime_utc="2027-01-04T20:00:00Z",
                 research_identity=dict(league_id=league,season="2026/2027",home_team_id=home,away_team_id=away),
                 context_roster_ids=[home,away,*[f"O{i}" for i in range(5)],*[f"X{i}" for i in range(13)]])
        for side,tid in (("home",home),("away",away)):
            r["structural_dossiers"][side].update(team_id=tid,league_id=league)
        r["history_evidence"]["cutoff_date"]="2026-12-31"
        for g in r["history_evidence"]["away"]["venue_last_five"]["matches"]:
            g["opponent_structure"]["as_of"]="2027-01-01"
        r["current_points"].update(official=True,as_of="2027-01-01T10:00:00Z",
            source="https://www.laliga.com/clasificacion",
            opponent=dict(team_id=away,rank_min=9,rank_max=9))
        result=evaluate(r,now,True)
        self.assertTrue(result["appropriate_opponent"]["decision"])
        self.assertEqual(result["appropriate_opponent"]["profile_basis"],"approved_alaves_midtable_case")
        self.assertTrue(result["opponent_defensive_weakness"]["decision"])
        self.assertIn("stake",r["missing"])
        for case in ("another_fixture","another_season","other_team","other_league","rank8","tie",
                     "unofficial","stale","weakness","no_history","no_disparity","no_admission","after_kickoff"):
            bad=copy.deepcopy(r)
            rank=bad["current_points"]["opponent"]
            if case=="another_fixture":bad["match_id"]="different"
            if case=="another_season":bad["research_identity"]["season"]="2027/2028"
            if case=="other_team":bad["research_identity"]["away_team_id"]="different"
            if case=="other_league":bad["research_identity"]["league_id"]="different"
            if case=="rank8":rank.update(rank_min=8,rank_max=8)
            if case=="tie":rank.update(rank_min=9,rank_max=10)
            if case=="unofficial":bad["current_points"]["official"]=False
            if case=="stale":bad["current_points"]["as_of"]="2026-12-31T10:00:00Z"
            if case=="weakness":bad["flags"]["opponent_conceded_four_of_five_at_venue"]=False
            if case=="no_history":bad["history_evidence"]={}
            if case=="no_admission":bad["structural_admission"]=False
            if case=="after_kickoff":bad["kickoff_datetime_utc"]="2027-01-01T18:00:00Z"
            self.assertIsNone(evaluate(bad,now,None if case=="no_disparity" else True)["appropriate_opponent"]["decision"],case)

    def test_ldem_two_ordinary_not_equal_and_ambiguous_window(self):
        r=row("ldem")
        g=r["history_evidence"]["home"]["last_five"]["matches"]
        g[2]["opponent_structure"].update(status="documented_ordinary",level=None)
        self.assertIsNone(evaluate(r,NOW,True)["outsider_offensive_behaviour"]["decision"])
        g[2]["opponent_structure"].update(status="certified_top",level="TOP2")
        self.assertTrue(evaluate(r,NOW,True)["outsider_offensive_behaviour"]["decision"])
        r["recent_match_ids"]["home"][0]="another"
        self.assertIsNone(evaluate(r,NOW,True)["outsider_offensive_behaviour"]["decision"])

    def test_expert_opponent_level_requires_bound_evidence(self):
        r=row("ldem")
        g=r["history_evidence"]["home"]["last_five"]["matches"][2]
        st=g["opponent_structure"]
        st.update(status="expert_documented_top",level="TOP2")
        self.assertIsNone(evaluate(r,NOW,True)["outsider_offensive_behaviour"]["decision"])
        st["expert_evidence"]=dict(team_id=g["opponent_id"],league_id=LEAGUE,season="2026/2027",
            classification="TOP2",decision_reference="user_expert_batch",decision_date="2026-12-27",
            comparative_seasons=YEARS)
        self.assertTrue(evaluate(r,NOW,True)["outsider_offensive_behaviour"]["decision"])
        for key,bad in (("comparative_seasons",YEARS[:-1]),("team_id","other"),("decision_date","2026-12-28"),("classification","TOP1")):
            good=st["expert_evidence"][key];st["expert_evidence"][key]=bad
            self.assertIsNone(evaluate(r,NOW,True)["outsider_offensive_behaviour"]["decision"])
            st["expert_evidence"][key]=good

    def test_admission_recalculates_not_trust_report_and_history_hold(self):
        r=row("ldem")
        r["automatic_context"]={"qualitative":{"outsider_offensive_behaviour":{"decision":True}}}
        rev=review_for(r)
        self.assertTrue(decide(r,rev,NOW))
        r["history_evidence"]["home"]["last_five"]["matches"][2]["opponent_structure"]["basis"]="unverified"
        self.assertFalse(decide(r,rev,NOW))
        r["history_refresh_required"]=True
        self.assertFalse(decide(r,rev,NOW))

    def test_worklist_missing_and_coverage(self):
        r=row("team_goal")
        report={"status":"fresh","rows":[r]}
        cache={"leagues":{LEAGUE:{"teams":dict.fromkeys(r["context_roster_ids"],{})}}}
        enrich(report,cache,{"snapshots":[],"fixture_checks":[]},NOW)
        self.assertEqual(r["missing"],["stake"])
        self.assertEqual(report["qualitative_coverage"],{"appropriate_opponent":1,"opponent_defensive_weakness":1})


if __name__=="__main__":
    unittest.main()
