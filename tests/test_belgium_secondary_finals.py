import copy
import unittest

from experiments.academy.structural_dossiers_v3 import dossier, load, names


class BelgiumSecondaryFinalTests(unittest.TestCase):
    def setUp(self):
        self.data = load()

    def club(self, name, country="BE", division=1, cutoff="2026-12-27"):
        return dossier(country, division, name, "2026/2027", cutoff, self.data)

    def test_final_stages_not_regular_ranks(self):
        d = self.club("RSC Anderlecht")
        self.assertEqual([r["rank"] for r in d["secondary_final_observations"]], [3,11,3,4,4])
        self.assertEqual(d["secondary_final_recurrence"]["top_four"],4)
        self.assertEqual(d["official_final_observations"],[])
        self.assertEqual(d["user_approved_level"],"TOP3")
        self.assertTrue(d["final_rank_market_review_ready"])
        self.assertTrue(d["certified"])

    def test_cutoff_scope_and_ambiguous_source(self):
        self.assertEqual(self.club("Club Brugge",cutoff="2026-12-26")["secondary_final_observations"],[])
        self.assertEqual(self.club("Club Brugge",division=2)["secondary_final_observations"],[])
        archive = self.data[5]["secondary_archives"]["BE"]
        archive["seasons"].append(copy.deepcopy(archive["seasons"][0]))
        self.assertIsNone(self.club("Club Brugge")["secondary_final_recurrence"])

    def test_alias_decisions_symmetrical_and_scoped(self):
        self.assertEqual(names("CH",1,"FC Basel"),names("CH",1,"Basel"))
        self.assertEqual(names("CH",2,"FC Basel"),{"FC Basel"})
        self.assertEqual(self.club("FC Basel","CH")["user_approved_level"],"TOP2")
        self.assertEqual(self.club("BSC Young Boys Bern","CH")["user_approved_level"],"TOP1")

    def test_29_dossiers_documentary_not_certified(self):
        for country, expected in (("CH",8),("PT",9),("BE",12)):
            roster=next(t["rows"] for _,_,t in self.data[0][country,1] if t["season_start"]==2025)
            ds=[self.club(r["club"],country) for r in roster]
            self.assertEqual(sum(r["final_rank_market_review_ready"] for r in ds),expected)
            self.assertEqual(sum(r["certified"] for r in ds),2 if country=="CH" else 1 if country=="BE" else 0)
