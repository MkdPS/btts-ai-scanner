import copy
import unittest

from experiments.academy.structural_dossiers_v3 import load,dossier
from experiments.academy.priority_batch_review import build


class QualificationBatchTests(unittest.TestCase):
    def setUp(self):
        self.data=load()

    def club(self,c,n,cutoff="2026-12-27"):
        return dossier(c,1,n,"2026/2027",cutoff,self.data)

    def test_batch_and_separate_qualification(self):
        report=build()
        self.assertEqual(report["total"],29)
        self.assertEqual(report["counts"],{"unclassified_review":19,"certified":10})
        self.assertTrue(all(c["qualification_years"]==5 for c in report["clubs"]))
        self.assertFalse(report["production_activation"])
        sporting=self.club("PT","Sporting CP")
        self.assertEqual(sum(r["listed_qualified"] for r in sporting["european_qualification_coverage"]),5)
        self.assertTrue(sporting["certified"])
        self.assertEqual(report["ordinary_screen_counts"],{"category_reviewed":10,"not_retained_by_five_year_recurrence":18,"historical_exception_review_only":1})
        self.assertEqual(self.club("CH","Lugano","2026-12-26")["european_qualification_coverage"],[])

    def test_anderlecht_corroboration_required(self):
        d=self.club("BE","Anderlecht")
        self.assertEqual(d["certified_level"],"TOP3")
        self.assertEqual(d["official_final_observations"],[])
        self.assertEqual(len(d["secondary_final_observations"]),5)
        self.data[6]["clubs"][2]["rank_corroboration"][1][1]=10
        self.assertFalse(self.club("BE","Anderlecht")["certified"])

    def test_partial_or_duplicate_qualification_list_fails_closed(self):
        rows=self.data[7]["tables"]
        t=next(r for r in rows if r["country"]=="BE" and r["season_start"]==2023)
        rows.append(copy.deepcopy(t))
        self.assertEqual(len(self.club("BE","Anderlecht")["european_qualification_coverage"]),4)
        self.assertFalse(self.club("BE","Anderlecht")["certified"])

    def test_batch_approval_scope(self):
        for c,n,l in [("PT","Porto","TOP1"),("PT","Benfica","TOP1"),("PT","Sporting CP","TOP1"),("PT","Braga","TOP3"),("CH","Lugano","TOP3"),("BE","Club Brugge","TOP1"),("BE","Union Saint-Gilloise","TOP1")]:
            with self.subTest(club=n):
                self.assertEqual(self.club(c,n)["certified_level"],l)
                self.assertIsNone(self.club(c,n,"2026-12-26")["user_approved_level"])
        for c,n in [("PT","Porto"),("PT","Benfica")]:
            self.assertTrue(self.club(c,n)["individual_certification"]["additional_historical_review_waived_by_user"])
        self.assertFalse(self.club("BE","Genk")["certified"])
        self.data[6]["clubs"][3]["five_year_ranks"][0][1]=99
        self.assertFalse(self.club("PT","Sporting CP")["certified"])
