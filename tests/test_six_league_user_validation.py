"""Regression for the exact 25 classifications approved on 28 December."""
import unittest
from datetime import datetime, timezone
from experiments.academy.structural_dossiers_v3 import dossier, load, expert_documented_level
from experiments.academy.structural_coverage_v3 import build

REFERENCE = "user_approved_six_leagues_twenty_five_2026-12-28"
DECISIONS = [
    ("GR", "Olympiacos", "TOP1", "l_3xwVF2", "t_3rpdJh"),
    ("NL", "NEC Nijmegen", "HORS_TOP", "l_4H43wr", "t_20mGQ4"),
    ("DK", "AGF", "TOP4", "l_49Zmno", "t_0rrO78"),
    ("DK", "Silkeborg", "HORS_TOP", "l_49Zmno", "t_3rFzZU"),
    ("DK", "Randers FC", "HORS_TOP", "l_49Zmno", "t_4EBz7e"),
    ("DK", "Nordsjælland", "TOP4", "l_49Zmno", "t_4L4qT5"),
    ("DK", "Brøndby IF", "TOP3", "l_49Zmno", "t_4Mrl3A"),
    ("DK", "FC København", "TOP1", "l_49Zmno", "t_4eCFHQ"),
    ("DK", "Viborg", "HORS_TOP", "l_49Zmno", "t_4eVDVk"),
    ("TR", "Beşiktaş", "TOP3", "l_0S1uaf", "t_0QAIlC"),
    ("TR", "Başakşehir", "TOP4", "l_0S1uaf", "t_0vXWmF"),
    ("TR", "Konyaspor", "HORS_TOP", "l_0S1uaf", "t_1O0f4S"),
    ("TR", "Trabzonspor", "TOP3", "l_0S1uaf", "t_3DwdkH"),
    ("GR", "AEK Athens", "TOP2", "l_3xwVF2", "t_2jeqmO"),
    ("GR", "Panathinaikos", "TOP3", "l_3xwVF2", "t_3ImeRW"),
    ("GR", "Aris Thessaloniki", "TOP4", "l_3xwVF2", "t_48GNlO"),
    ("RO", "CFR Cluj", "TOP2", "l_0kSJLz", "t_11HeMJ"),
    ("RO", "Farul Constanţa", "HORS_TOP", "l_0kSJLz", "t_1Kvoa4"),
    ("RO", "Universitatea Craiova", "TOP3", "l_0kSJLz", "t_2SZyGH"),
    ("IL", "Hapoel Jerusalem", "HORS_TOP", "l_16Sq13", "t_10kA2Z"),
    ("IL", "Beitar Jerusalem", "TOP4", "l_16Sq13", "t_2W4Cwa"),
    ("IL", "Maccabi Netanya", "HORS_TOP", "l_16Sq13", "t_2gLor7"),
    ("IL", "Maccabi Tel Aviv", "TOP1", "l_16Sq13", "t_2saIo8"),
    ("IL", "Hapoel Haifa", "HORS_TOP", "l_16Sq13", "t_2w3kop"),
    ("IL", "Hapoel Beer Sheva", "TOP2", "l_16Sq13", "t_3A3W9Z"),
]

class SixLeagueValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()
    def test_explicit_decisions_and_bound_documented_levels(self):
        for country,club,level,league,team in DECISIONS:
            with self.subTest(club=club):
                d=dossier(country,1,club,"2026/2027","2026-12-28",self.data)
                self.assertEqual(d["user_expert_validation"]["decision_reference"],REFERENCE)
                self.assertEqual(d["user_expert_validation"]["expert_classification"],level)
                self.assertTrue(d["final_rank_market_review_ready"])
                self.assertTrue(d["continuous_d1_five_seasons"])
                self.assertFalse(d["certified"])
                d.update(league_id=league,team_id=team,season="2026/2027")
                identity={"league_id":league,"home_team_id":team,"season":"2026/2027"}
                self.assertEqual(expert_documented_level(d,identity,"home"),level)
                self.assertIsNone(expert_documented_level(d,dict(identity,home_team_id="wrong"),"home"))
                self.assertIsNone(dossier(country,1,club,"2026/2027","2026-12-27",self.data)["user_expert_validation"])
                if level=="HORS_TOP":
                    p=d["ordinary_opponent_profile"]
                    self.assertEqual(p["classification"],"HORS_TOP")
                    self.assertEqual(p["profile_basis"],REFERENCE)
                    self.assertFalse(p["weak_opponent_automatically"])
                else:
                    self.assertIsNone(d["ordinary_opponent_profile"])
    def test_report_counts_and_no_activation(self):
        now=datetime(2026,12,28,21,tzinfo=timezone.utc)
        leagues={}
        scope={}
        for country,club,level,league,team in DECISIONS:
            scope[league]=dict(country=country,division=1,provider_id=league,status="provider_candidate_with_matches")
            leagues.setdefault(league,dict(league_id=league,season="2026/2027",teams={}))["teams"][team]={"team_name":club}
        r=build({"rows":list(scope.values())},{"generated_at":now.isoformat(),"leagues":leagues},now,self.data)
        self.assertEqual(r["expert_validated_clubs"],25)
        self.assertEqual(r["documented_opponents"],9)
        self.assertEqual(r["certified_clubs"],0)
        self.assertFalse(r["production_activation"])
