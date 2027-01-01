import copy
import unittest
from datetime import datetime, timezone
from experiments.academy.recent_opponent_exceptions import approved,evidence
from experiments.academy.qualitative_context_v3 import recent_level,club_level,BASIS
from experiments.academy.structural_dossiers_v3 import dossier,load

LEAGUE="l_3FJFUl"; SEASON="2026/2027"; TID="t_2Vc7mg"; NOW=datetime(2026,12,28,12,tzinfo=timezone.utc)

def documented():
    d=dossier("FR",1,"Auxerre",SEASON,NOW.date().isoformat(),load())
    d.update(team_id=TID,league_id=LEAGUE,season=SEASON)
    return d

class RecentExceptionTests(unittest.TestCase):
    def test_exact_dossier_and_no_direct_fixture_profile(self):
        d=documented()
        e=evidence(d,LEAGUE,SEASON,TID,"Auxerre",NOW.date().isoformat())
        self.assertIsNotNone(e)
        self.assertEqual(e["scope"],"recent_opposition_only")
        self.assertIsNone(club_level(d,dict(league_id=LEAGUE,season=SEASON,home_team_id=TID),"home"))
        for key in ("comparable_season_market_years","verified_d1_membership_years"):
            bad=copy.deepcopy(d);bad[key]=[2022,2024]
            self.assertIsNone(evidence(bad,LEAGUE,SEASON,TID,"Auxerre","2026-12-28"))
        self.assertIsNone(evidence(d,LEAGUE,SEASON,TID,"Auxerre","2026-12-27"))

    def test_frozen_exception_identity_and_scope(self):
        e=approved(LEAGUE,SEASON,TID,"Auxerre","2026-12-28")
        g=dict(opponent_id=TID,opponent_name="Auxerre",opponent_structure=dict(
            status="expert_recent_only_ordinary",level=None,basis=BASIS,as_of="2026-12-28",expert_evidence=e))
        ident=dict(league_id=LEAGUE,season=SEASON)
        self.assertEqual(recent_level(g,NOW,{TID},ident),"ordinary")
        for edit in ("scope","decision_reference","d1_comparisons"):
            bad=copy.deepcopy(g);bad["opponent_structure"]["expert_evidence"][edit]=None
            self.assertIsNone(recent_level(bad,NOW,{TID},ident))
        self.assertIsNone(recent_level(g,NOW,{TID},dict(ident,season="2025/2026")))
        self.assertIsNone(recent_level(g,NOW,set(),ident))
        self.assertIsNone(recent_level(dict(g,opponent_name="Other"),NOW,{TID},ident))

    def test_enrichment_uses_exception_only_in_recent_games(self):
        from experiments.academy.structural_dossiers_v3 import enrich
        ident=dict(league_id=LEAGUE,season=SEASON,home_team_id="t_13gLEF",away_team_id="t_0QUJ2Y")
        g=dict(match_id="aux-nice",opponent_id=TID,opponent_name="Auxerre")
        r=dict(method="team_goal",side="home",division=1,match_id="monaco-nice",
               kickoff_datetime_utc="2027-01-02T20:00:00Z",home_team="Monaco",away_team="Nice",
               research_identity=ident,missing=["approved_structural_levels"],
               history_evidence={"away":{"venue_last_five":{"matches":[g]}}})
        cache={"leagues":{LEAGUE:{"teams":{"t_13gLEF":{"team_name":"Monaco"},
                    "t_0QUJ2Y":{"team_name":"Nice"},TID:{"team_name":"Auxerre"}}}}}
        scope={"rows":[dict(provider_id=LEAGUE,country="FR",division=1,status="provider_candidate_with_matches")]}
        report=dict(status="fresh",rows=[r])
        enrich(report,cache,scope,NOW,load(),{"schema":"academy-structural-evidence-v1","records":[]})
        self.assertEqual(g["opponent_structure"]["status"],"expert_recent_only_ordinary")
        self.assertEqual(recent_level(g,NOW,{TID},ident),"ordinary")
        self.assertEqual(report["recent_opposition_coverage"]["expert_recent_only_ordinary"],1)


class LevanteRecentExceptionTests(unittest.TestCase):
    league = "l_0ErfuF"
    tid = "t_0NnBSa"
    now = datetime(2027,1,1,20,tzinfo=timezone.utc)

    def test_exact_archive_and_binding(self):
        stamp = self.now.date().isoformat()
        d = dossier("ES",1,"Levante",SEASON,stamp,load())
        d.update(team_id=self.tid,league_id=self.league,season=SEASON)
        proof = evidence(d,self.league,SEASON,self.tid,"Levante",stamp)
        self.assertIsNotNone(proof)
        self.assertEqual(proof["scope"],"recent_opposition_only")
        self.assertEqual([x["market_rank"] for x in proof["d1_comparisons"]],[15,14])
        self.assertIsNone(club_level(d,dict(league_id=self.league,season=SEASON,home_team_id=self.tid),"home"))
        for key in ("historical_division_path","comparable_season_market_years",
                    "verified_d1_membership_years","user_expert_validation","documented_other_division_years"):
            bad = copy.deepcopy(d)
            bad[key] = None
            self.assertIsNone(evidence(bad,self.league,SEASON,self.tid,"Levante",stamp),key)
        bad = copy.deepcopy(d)
        bad["historical_division_path"][1]["rank_in_archived_stage"] = 20
        self.assertIsNone(evidence(bad,self.league,SEASON,self.tid,"Levante",stamp))
        self.assertIsNone(evidence(d,self.league,SEASON,self.tid,"Levante","2026-12-31"))
        self.assertIsNone(approved(self.league,"2025/2026",self.tid,"Levante",stamp))
        self.assertIsNone(approved(self.league,SEASON,"other","Levante",stamp))
        self.assertIsNone(approved("different-div",SEASON,self.tid,"Levante",stamp))

    def test_betis_alaves_recent_defensive_evidence_only(self):
        from experiments.academy.structural_dossiers_v3 import enrich
        from experiments.academy.qualitative_context_v3 import evaluate
        ident = dict(league_id=self.league,season=SEASON,
                     home_team_id="t_0HSzvM",away_team_id="t_1cpTpB")
        games = [
            {
                "match_id": "m_2gB2TY",
                "date": "2026-10-18",
                "venue": "away",
                "opponent_id": "t_4aQcO7",
                "opponent_name": "Celta Vigo",
                "goals_for": 1,
                "goals_against": 2
            },
            {
                "match_id": "m_4b9xEU",
                "date": "2026-10-31",
                "venue": "away",
                "opponent_id": "t_32jSEF",
                "opponent_name": "Barcelona",
                "goals_for": 1,
                "goals_against": 6
            },
            {
                "match_id": "m_3apOTP",
                "date": "2026-11-06",
                "venue": "away",
                "opponent_id": "t_4XayA9",
                "opponent_name": "Sevilla",
                "goals_for": 0,
                "goals_against": 0
            },
            {
                "match_id": "m_3rnAZg",
                "date": "2026-11-28",
                "venue": "away",
                "opponent_id": "t_4NZcri",
                "opponent_name": "Real Madrid",
                "goals_for": 2,
                "goals_against": 1
            },
            {
                "match_id": "m_4DCoM4",
                "date": "2026-12-12",
                "venue": "away",
                "opponent_id": "t_0NnBSa",
                "opponent_name": "Levante",
                "goals_for": 3,
                "goals_against": 3
            }
        ]
        names = {ident["home_team_id"]:"Real Betis",ident["away_team_id"]:"Deportivo Alavés"}
        names.update({g["opponent_id"]:g["opponent_name"] for g in games})
        row = dict(method="team_goal",side="home",division=1,match_id="m_2SeNTj",
                   kickoff_datetime_utc="2027-01-04T20:00:00Z",home_team="Real Betis",
                   away_team="Deportivo Alavés",research_identity=ident,
                   missing=["stake","appropriate_opponent","opponent_defensive_weakness"],
                   flags={"opponent_conceded_four_of_five_at_venue":True},
                   context_roster_ids=list(names),
                   history_evidence=dict(source="PitchAPI /leagues",cutoff_date="2026-12-31",
                       away=dict(venue_last_five=dict(matches=games,sample_size=5,goals_for=7,
                           goals_against=12,scored_matches=4,conceded_matches=4))))
        cache = {"leagues":{self.league:{"teams":{k:{"team_name":v} for k,v in names.items()}}}}
        scope = {"rows":[dict(provider_id=self.league,country="ES",division=1,
                              status="provider_candidate_with_matches")]}
        report = dict(status="fresh",rows=[row],production_selections=0)
        enrich(report,cache,scope,self.now,load(),{"schema":"academy-structural-evidence-v1","records":[]})
        self.assertEqual(games[-1]["opponent_structure"]["status"],"expert_recent_only_ordinary")
        self.assertEqual(recent_level(games[-1],self.now,set(names),ident),"ordinary")
        self.assertTrue(row["structural_admission"])
        out = evaluate(row,self.now,disparity_decision=True)
        self.assertTrue(out["opponent_defensive_weakness"]["decision"])
        self.assertEqual(out["opponent_defensive_weakness"]["qualifying_matches"],["m_2gB2TY","m_4DCoM4"])
        self.assertIsNone(out["appropriate_opponent"]["decision"])
        self.assertIn("stake",row["missing"])
        self.assertEqual(report["production_selections"],0)
        games[-1]["opponent_structure"]["expert_evidence"]["decision_reference"] = "invalid"
        self.assertIsNone(evaluate(row,self.now,disparity_decision=True)["opponent_defensive_weakness"]["decision"])
