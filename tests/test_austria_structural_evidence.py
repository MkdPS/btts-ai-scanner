"""Austria evidence is dated, roster-complete and does not auto-promote TOP clubs."""
import unittest
from experiments.academy import season_market_evidence

class AustriaStructuralEvidenceTest(unittest.TestCase):
    def test_market_tables_complete(self):
        tables = [t for t in season_market_evidence.load() if t["country"] == "AT"]
        self.assertEqual(len(tables), 5)
        for t in tables:
            self.assertTrue(t["historical_roster_matches_archive"])
            self.assertEqual(t["market_clubs"], 12)
            self.assertIsNone(t["effective_date"])

    def test_explicit_user_approved_four_exact_profiles(self):
        from experiments.academy.structural_dossiers_v3 import dossier, load, expert_documented_level
        from experiments.academy.opponent_profiles import bound
        data=load()
        for name,tid,level in (("LASK","t_1ta56l","TOP3"),("Rapid Wien","t_3A58ap","TOP3"),
                               ("Austria Wien","t_1AVPg7","TOP4"),("Wolfsberger AC","t_2rbgXI","HORS_TOP")):
            d=dossier("AT",1,name,"2026/2027","2026-12-30",data)
            self.assertEqual(d["user_expert_validation"]["expert_classification"],level)
            self.assertFalse(d["certified"])
            d.update(league_id="l_3zsMpo",team_id=tid,season="2026/2027")
            ident={"league_id":"l_3zsMpo","season":"2026/2027","home_team_id":tid}
            self.assertEqual(expert_documented_level(d,ident,"home"),level)
            self.assertIsNone(expert_documented_level(d,dict(ident,home_team_id="wrong"),"home"))
            self.assertIsNone(dossier("AT",1,name,"2026/2027","2026-12-29",data)["user_expert_validation"])
            if level=="HORS_TOP":
                self.assertTrue(bound(d,"l_3zsMpo",tid,"2026/2027"))
                self.assertFalse(d["ordinary_opponent_profile"]["weak_opponent_automatically"])
            else:
                self.assertIsNone(d["ordinary_opponent_profile"])

    def test_three_reviewed_uefa_histories_are_separate_from_admission(self):
        from experiments.academy.structural_dossiers_v3 import dossier, load
        data=load()
        for name,expected in (("Austria Wien",5),("Rapid Wien",5),("LASK",3)):
            with self.subTest(club=name):
                d=dossier("AT",1,name,"2026/2027","2026-12-31",data)
                evidence=d["sporting_context_observations"]
                campaigns=[v for v in evidence if v["competition"] in ("UCL","UEL","UECL")]
                self.assertEqual(len(campaigns),expected)
                self.assertEqual(len({v["season_start"] for v in campaigns}),expected)
                titles=[v for v in evidence if v["status"]=="historical_title_total"]
                self.assertEqual(len(titles),1)
                absences=[v["season_start"] for v in evidence if v["status"]=="documented_nonparticipation"]
                self.assertEqual(sorted(absences),[2022,2025] if name=="LASK" else [])
                self.assertFalse(d["certified"])
                prior=dossier("AT",1,name,"2026/2027","2026-12-30",data)
                self.assertFalse(any(v["archive"]=="austria-uefa-three-history-2026-12-31.json" for v in prior["sporting_context_observations"]))
