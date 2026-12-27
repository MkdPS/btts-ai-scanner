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
        self.assertEqual(report["counts"],{"unclassified_review":19,"candidate_awaiting_category_approval":7,"certified":3})
        self.assertTrue(all(c["qualification_years"]==5 for c in report["clubs"]))
        self.assertFalse(report["production_activation"])
        sporting=self.club("PT","Sporting CP")
        self.assertEqual(sum(r["listed_qualified"] for r in sporting["european_qualification_coverage"]),5)
        self.assertFalse(sporting["certified"])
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
