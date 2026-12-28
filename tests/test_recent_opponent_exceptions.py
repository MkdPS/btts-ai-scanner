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
