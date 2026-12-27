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

    def test_explicit_manchester_united_exception_mixed_finals(self):
        from experiments.academy.individual_certification import bound
        def get(cutoff="2026-12-27"):
            return dossier("EN",1,"Manchester United","2026/2027",cutoff,self.data)
        d=get()
        self.assertEqual(d["certified_level"],"TOP2")
        self.assertTrue(bound(d,"l_4WFCIZ","t_2I313i"))
        self.assertFalse(bound(d,"l_4WFCIZ","wrong"))
        self.assertEqual(d["official_final_years"],[2024,2025])
        self.assertEqual(d["secondary_final_years"],[2021,2022,2023])
        self.assertEqual(d["division_transition_coverage_years"],[2022,2023,2024,2025])
        self.assertEqual([x["listed_qualified"] for x in d["european_qualification_coverage"]],[True,True,True,True,False])
        self.assertFalse(get("2026-12-26")["certified"])
        self.assertEqual(dossier("EN",1,"Arsenal","2026/2027","2026-12-27",self.data)["certified_level"],"TOP2")
        r=next(r for r in self.data[6]["clubs"] if r["club"]=="Manchester United")
        r["ten_year_ranks"][0][1]=1
        self.assertFalse(get()["certified"])

    def test_english_ordinary_profiles_and_mixed_disparity(self):
        from experiments.academy.opponent_profiles import bound
        from experiments.academy.context_v3 import disparity
        home=dossier("EN",1,"Manchester United","2026/2027","2026-12-27",self.data)
        away=dossier("EN",1,"Everton","2026/2027","2026-12-27",self.data)
        self.assertTrue(bound(away,"l_4WFCIZ","t_21IR9d","2026/2027"))
        self.assertFalse(away["certified"])
        self.assertIsNone(dossier("EN",1,"Chelsea","2026/2027","2026-12-27",self.data)["ordinary_opponent_profile"])
        c=disparity(dict(side="home",structural_admission=True,structural_dossiers={"home":home,"away":away}))
        self.assertTrue(c["decision"])
        self.assertEqual(len(c["comparison"]),5)

    def test_user_approved_hearts_and_chelsea_top3(self):
        from experiments.academy.individual_certification import bound
        for country,club,league,team,exception in (
            ("SC","Heart of Midlothian","l_1LMdEO","t_2UPrdj",False),
            ("EN","Chelsea","l_4WFCIZ","t_4R934X",True)):
            with self.subTest(club=club):
                d=dossier(country,1,club,"2026/2027","2026-12-27",self.data)
                self.assertEqual(d["certified_level"],"TOP3")
                self.assertIs(d["individual_certification"]["historical_exception"],exception)
                self.assertTrue(bound(d,league,team))
                self.assertFalse(bound(d,league,"wrong"))
                self.assertFalse(dossier(country,1,club,"2026/2027","2026-12-26",self.data)["certified"])
                row=dict(method="team_goal",side="away",match_id="m",kickoff_datetime_utc="2026-12-30T12:00:00+00:00",
                         home_team="Other",away_team=club,division=1,
                         research_identity=dict(league_id=league,season="2026/2027",home_team_id="other",away_team_id=team))
                cache={"leagues":{league:{"teams":{team:{"team_name":club},"other":{"team_name":"Other"}}}}}
                scope={"rows":[dict(provider_id=league,country=country,division=1,status="provider_candidate_with_matches")]}
                enrich(dict(status="fresh",rows=[row]),cache,scope,NOW,self.data,{"schema":"academy-structural-evidence-v1","records":[]})
                self.assertEqual(row["structural_status"],"user_approved_level_ineligible")
                self.assertFalse(row["structural_admission"])
        c=next(r for r in self.data[6]["clubs"] if r["club"]=="Chelsea")
        c["ten_year_ranks"][0][1]=2
        self.assertFalse(dossier("EN",1,"Chelsea","2026/2027","2026-12-27",self.data)["certified"])


    def test_user_approved_english_four(self):
        from experiments.academy.individual_certification import bound
        from experiments.academy.opponent_profiles import bound as opponent_bound
        def get(name, cutoff="2026-12-27"):
            return dossier("EN",1,name,"2026/2027",cutoff,self.data)
        liverpool=get("Liverpool")
        self.assertEqual(liverpool["certified_level"],"TOP2")
        self.assertTrue(bound(liverpool,"l_4WFCIZ","t_0BrMnM"))
        self.assertFalse(bound(liverpool,"l_4WFCIZ","wrong"))
        self.assertIsNone(liverpool["ordinary_opponent_profile"])
        self.assertFalse(get("Liverpool","2026-12-26")["certified"])
        for name,tid in (("Aston Villa","t_4RqKpo"),("Newcastle United","t_2eQl9k"),("Tottenham Hotspur","t_4A7FfD")):
            d=get(name)
            self.assertFalse(d["certified"])
            self.assertIsNone(d["user_approved_level"])
            self.assertTrue(opponent_bound(d,"l_4WFCIZ",tid,"2026/2027"))
            self.assertFalse(d["ordinary_opponent_profile"]["weak_opponent_automatically"])
        r=next(r for r in self.data[6]["clubs"] if r["club"]=="Liverpool")
        r["ten_year_ranks"][0][1]=1
        self.assertFalse(get("Liverpool")["certified"])


    def test_france_documented_ordinary_opponents(self):
        from experiments.academy.opponent_profiles import bound
        for name,tid,years in (("Brest","t_0EMLtg",[2024]),("Strasbourg","t_1p1AQf",[2025])):
            d=dossier("FR",1,name,"2026/2027","2026-12-27",self.data)
            self.assertFalse(d["certified"])
            self.assertIsNone(d["user_approved_level"])
            self.assertTrue(bound(d,"l_3FJFUl",tid,"2026/2027"))
            self.assertEqual(d["ordinary_opponent_profile"]["listed_qualified_years"],years)
            self.assertFalse(d["ordinary_opponent_profile"]["weak_opponent_automatically"])
            self.assertIsNone(dossier("FR",1,name,"2026/2027","2026-12-26",self.data)["ordinary_opponent_profile"])
        self.assertIsNone(dossier("FR",1,"Nice","2026/2027","2026-12-27",self.data)["ordinary_opponent_profile"])
