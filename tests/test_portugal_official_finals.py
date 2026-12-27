import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load


class PortugalOfficialFinalsTests(unittest.TestCase):
    def setUp(self):
        self.data = load()

    def dossier(self, name, country="PT", cutoff="2026-12-27", division=1):
        return dossier(country,division,name,"2026/2027",cutoff,self.data)

    def test_exact_five_year_ranks_and_no_activation(self):
        for name, ranks, titles, top2, top3 in [
            ("Porto",[1,2,3,3,1],2,3,5),
            ("Benfica",[3,1,2,2,3],1,3,5),
            ("Sporting CP",[2,4,1,1,2],2,4,4),
            ("Braga",[4,3,4,4,4],0,0,1),
        ]:
            with self.subTest(name=name):
                d=self.dossier(name)
                self.assertEqual([r["rank"] for r in d["official_final_observations"]],ranks)
                self.assertTrue(all(r["source_access"]=="indexed_official_page" for r in d["official_final_observations"]))
                r=d["official_final_recurrence"]
                self.assertEqual((r["titles"],r["top_two"],r["top_three"],r["top_four"]),(titles,top2,top3,5))
                self.assertFalse(d["certified"])
                self.assertIsNone(d["ten_year_official_final_recurrence"])

    def test_no_future_cross_division_or_fuzzy_evidence(self):
        self.assertEqual(self.dossier("Porto",cutoff="2026-12-26")["official_final_observations"],[])
        self.assertEqual(self.dossier("Porto",division=2)["official_final_observations"],[])
        self.assertEqual(self.dossier("Porto B")["official_final_observations"],[])

    def test_disagreeing_rank_fails_closed_even_when_roster_matches(self):
        r=self.data[5]["other_archives"]["PT"]["seasons"][0]["rows"]
        r[0]["rank"],r[1]["rank"]=r[1]["rank"],r[0]["rank"]
        d=self.dossier("Porto")
        self.assertEqual(len(d["official_final_observations"]),4)
        self.assertIsNone(d["official_final_recurrence"])

    def test_new_uefa_observations_and_cutoff(self):
        for country, club, count in [("PT","Porto",3),("BE","Club Brugge",5),("CH","Young Boys",3)]:
            d=self.dossier(club,country)
            self.assertEqual(sum(r["review_date"]=="2026-12-27" for r in d["sporting_context_observations"]),count)
            self.assertEqual(d["certified"],country=="CH")
            d=self.dossier(club,country,"2026-12-26")
            self.assertFalse(any(r["review_date"]=="2026-12-27" for r in d["sporting_context_observations"]))
