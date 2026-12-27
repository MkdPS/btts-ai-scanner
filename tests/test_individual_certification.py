import copy
import unittest
from datetime import datetime, timezone

from experiments.academy.structural_dossiers_v3 import dossier, load, enrich
from experiments.academy.structural_coverage_v3 import build

NOW=datetime(2026,12,27,6,tzinfo=timezone.utc)
L="l_4d6Bwl"
Y="t_4BMKXx"
B="t_0nmcie"

class IndividualCertificationTests(unittest.TestCase):
    def setUp(self):
        self.data=load()
        self.scope={"rows":[dict(country="CH",division=1,provider_id=L,status="provider_candidate_with_matches")]}
        self.cache={"generated_at":NOW.isoformat(),"leagues":{L:{"league_id":L,"season":"2026/2027",
            "teams":{Y:{"team_name":"Young Boys"},B:{"team_name":"Basel"},"x":{"team_name":"Lugano"}}}}}

    def d(self,name,cutoff="2026-12-27",season="2026/2027"):
        return dossier("CH",1,name,season,cutoff,self.data)

    def test_only_reviewed_clubs_and_date(self):
        self.assertEqual(self.d("Young Boys")["certified_level"],"TOP1")
        self.assertEqual(self.d("FC Basel")["certified_level"],"TOP2")
        self.assertEqual(self.d("Lugano")["certified_level"],"TOP3")
        self.assertFalse(self.d("FC Zürich")["certified"])
        self.assertFalse(self.d("Basel",cutoff="2026-12-26")["certified"])
        self.assertFalse(self.d("Basel",season="2027/2028")["certified"])

    def test_absence_or_evidence_change_revokes_certificate(self):
        self.data[6]["clubs"][1]["documented_nonparticipation"]=[]
        self.assertFalse(self.d("Basel")["certified"])
        self.data[6]["clubs"][0]["market_comparisons"][0][3]=123
        self.assertFalse(self.d("Young Boys")["certified"])

    def test_individual_coverage_and_no_production(self):
        r=build(self.scope,self.cache,NOW,self.data)
        self.assertEqual(r["certified_clubs"],2)
        self.assertEqual(r["certified_leagues"],0)
        self.assertFalse(r["production_activation"])
        self.cache["leagues"][L]["teams"]["duplicate"]={"team_name":"FC Basel"}
        self.assertEqual(build(self.scope,self.cache,NOW,self.data)["certified_clubs"],1)

    def test_match_gate_never_skips_opponent_and_no_production(self):
        def row(away, name):
            return dict(method="team_goal",side="home",match_id="m",kickoff_datetime_utc="2026-12-27T12:00:00+00:00",
                home_team="Young Boys",away_team=name,
                research_identity=dict(league_id=L,season="2026/2027",home_team_id=Y,away_team_id=away),
                missing=["approved_structural_levels","stake"])
        for away,name,expected in [(B,"Basel",True),("x","Lugano",False)]:
            r=dict(status="fresh",rows=[row(away,name)],production_selections=0)
            enrich(r,self.cache,self.scope,NOW,self.data,{"schema":"academy-structural-evidence-v1","records":[]})
            self.assertEqual(r["rows"][0]["structural_admission"],expected)
            self.assertIn("stake",r["rows"][0]["missing"])
            self.assertEqual(r["production_selections"],0)
