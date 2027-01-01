import copy
import unittest
from datetime import datetime, timezone

from experiments.academy.recent_opponent_exceptions import approved, evidence
from experiments.academy.qualitative_context_v3 import recent_level, club_level, BASIS, evaluate
from experiments.academy.structural_dossiers_v3 import dossier, load, enrich

LEAGUE="l_3kyHLd"
SEASON="2026/2027"
CADIZ="t_3Z6Ymw"
SABADELL="t_0zUYIo"
GIRONA="t_1pKstK"
BURGOS="t_3jBGGK"
NOW=datetime(2027,1,1,21,tzinfo=timezone.utc)
DAY=NOW.date().isoformat()
IDENT=dict(league_id=LEAGUE,season=SEASON,home_team_id=GIRONA,away_team_id=SABADELL)


def game():
    return dict(match_id="m_3chH6O",date="2026-12-12",venue="away",opponent_id=CADIZ,
                opponent_name="Cádiz",goals_for=2,goals_against=2)


class CadizRecentSabadellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.datasets=load()

    def documented(self):
        d=dossier("ES",2,"Cádiz",SEASON,DAY,self.datasets)
        d.update(team_id=CADIZ,league_id=LEAGUE,season=SEASON)
        return d

    def proof(self,d=None,**kw):
        args=dict(market_tables=self.datasets[3],game=game(),subject_team_id=SABADELL)
        args.update(kw)
        return evidence(d if d is not None else self.documented(),LEAGUE,SEASON,CADIZ,"Cádiz",DAY,**args)

    def test_exact_five_actual_divisions_and_no_direct_fixture_profile(self):
        d=self.documented()
        p=self.proof(d)
        self.assertIsNotNone(p)
        self.assertEqual(p["scope"],"recent_opposition_only")
        self.assertEqual([x["division"] for x in p["comparisons"]],[1,1,1,2,2])
        self.assertEqual([x["market_rank"] for x in p["comparisons"]],[18,20,20,9,15])
        self.assertIsNone(club_level(d,dict(league_id=LEAGUE,season=SEASON,home_team_id=CADIZ),"home"))
        self.assertIsNone(self.proof(d,subject_team_id=GIRONA))
        self.assertIsNone(self.proof(d,game=dict(game(),match_id="different")))
        self.assertIsNone(self.proof(d,game=dict(game(),goals_against=1)))
        self.assertIsNone(self.proof(d,market_tables=[]))
        for key in ("historical_division_path","comparable_season_market_years","documented_other_division_years"):
            bad=copy.deepcopy(d);bad[key]=[]
            self.assertIsNone(self.proof(bad),key)
        bad=copy.deepcopy(d)
        bad["season_market_comparisons"][0]["rank_min"]=1
        self.assertIsNone(self.proof(bad))
        self.assertIsNone(approved(LEAGUE,SEASON,CADIZ,"Cádiz","2026-12-31"))
        self.assertIsNone(approved(LEAGUE,"2025/2026",CADIZ,"Cádiz",DAY))

    def test_frozen_evidence_rechecks_subject_and_game(self):
        g=game()
        g["opponent_structure"]=dict(status="expert_recent_only_ordinary",level=None,basis=BASIS,
                                      as_of=DAY,expert_evidence=self.proof())
        roster={CADIZ,SABADELL,GIRONA}
        self.assertEqual(recent_level(g,NOW,roster,IDENT),"ordinary")
        for changed in (dict(g,date="2026-12-13"),dict(g,goals_against=0),
                        dict(g,match_id="different"),dict(g,venue="home")):
            self.assertIsNone(recent_level(changed,NOW,roster,IDENT))
        self.assertIsNone(recent_level(g,NOW,roster,dict(IDENT,away_team_id="other")))
        self.assertIsNone(recent_level(g,NOW,set(),IDENT))
        g["opponent_structure"]["expert_evidence"]["decision_reference"]="invalid"
        self.assertIsNone(recent_level(g,NOW,roster,IDENT))

    def test_enrichment_of_sabadell_history_does_not_certify_cadiz(self):
        g=game()
        row=dict(method="team_goal",side="home",division=2,match_id="m_2IwNWz",
                 kickoff_datetime_utc="2027-01-02T15:15:00Z",home_team="Girona",away_team="Sabadell",
                 research_identity=IDENT,missing=["opponent_defensive_weakness"],
                 history_evidence={"away":{"venue_last_five":{"matches":[g]}}})
        names={GIRONA:"Girona",SABADELL:"Sabadell",CADIZ:"Cádiz"}
        cache={"leagues":{LEAGUE:{"teams":{k:{"team_name":v} for k,v in names.items()}}}}
        scope={"rows":[dict(provider_id=LEAGUE,country="ES",division=2,status="provider_candidate_with_matches")]}
        report=dict(status="fresh",rows=[row],production_selections=0)
        enrich(report,cache,scope,NOW,self.datasets,{"schema":"academy-structural-evidence-v1","records":[]})
        self.assertEqual(g["opponent_structure"]["status"],"expert_recent_only_ordinary")
        self.assertEqual(recent_level(g,NOW,set(names),IDENT),"ordinary")
        self.assertIn("opponent_defensive_weakness",row["missing"])
        self.assertEqual(report["production_selections"],0)
        self.assertIsNone(club_level(self.documented(),dict(league_id=LEAGUE,season=SEASON,home_team_id=CADIZ),"home"))

    def test_qualitative_requires_four_conceding_games_and_two_ordinary(self):
        recent=[
            dict(match_id="m_1EQca2",date="2026-10-18",venue="away",opponent_id=BURGOS,
                 opponent_name="Burgos CF",goals_for=0,goals_against=1,
                 opponent_structure=dict(status="documented_ordinary",level=None,as_of=DAY,basis=BASIS)),
            dict(match_id="m_431VBQ",date="2026-10-31",venue="away",opponent_id="t_4FyD35",
                 opponent_name="Albacete",goals_for=1,goals_against=2),
            dict(match_id="m_4PAjc4",date="2026-11-15",venue="away",opponent_id="t_0gbI47",
                 opponent_name="Eldense",goals_for=0,goals_against=2),
            dict(match_id="m_3apPNq",date="2026-11-27",venue="away",opponent_id="t_15AmuZ",
                 opponent_name="Leganés",goals_for=0,goals_against=0),
            game()
        ]
        recent[-1]["opponent_structure"]=dict(status="expert_recent_only_ordinary",level=None,basis=BASIS,
                                              as_of=DAY,expert_evidence=self.proof())
        # A local mechanistic fixture for the qualitative gate, not a new
        # certificate for Sabadell or admission decision.
        row=dict(method="team_goal",side="home",division=2,research_identity=IDENT,
                 kickoff_datetime_utc="2027-01-02T15:15:00Z",match_id="m_2IwNWz",
                 structural_dossiers={"away":dict(team_id=SABADELL,league_id=LEAGUE,season=SEASON,
                                                 ordinary_opponent_profile={"test":True},certified=False)},
                 structural_admission=True,context_roster_ids=[GIRONA,SABADELL]+[g["opponent_id"] for g in recent],
                 flags=dict(opponent_conceded_four_of_five_at_venue=True),
                 history_evidence=dict(source="PitchAPI /leagues",cutoff_date="2026-12-31",
                      away=dict(venue_last_five=dict(matches=recent,sample_size=5,goals_for=3,goals_against=7,
                                                    scored_matches=2,conceded_matches=4))))
        out=evaluate(row,NOW,disparity_decision=True)
        self.assertTrue(out["opponent_defensive_weakness"]["decision"])
        self.assertEqual(out["opponent_defensive_weakness"]["qualifying_matches"],["m_1EQca2","m_3chH6O"])
        row["flags"]["opponent_conceded_four_of_five_at_venue"]=False
        self.assertIsNone(evaluate(row,NOW,disparity_decision=True)["opponent_defensive_weakness"]["decision"])
