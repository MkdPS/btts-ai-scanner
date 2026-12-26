import copy
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.official_final_evidence import valid_table


class OfficialFinalEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.data=load()

    def dossier(self, name, cutoff="2026-12-26", division=1):
        return dossier("CH",division,name,"2026/2027",cutoff,self.data)

    def test_ten_year_exact_history_and_preserved_user_decisions(self):
        for name,level,ranks,titles in (
            ("Young Boys","TOP1",[2,1,1,1,1,3,1,1,3,6],6),
            ("Basel","TOP2",[1,2,2,3,2,2,5,8,1,5],2)):
            d=self.dossier(name)
            self.assertEqual([r["rank"] for r in d["official_final_observations"]],ranks)
            self.assertEqual(d["ten_year_official_final_recurrence"]["titles"],titles)
            self.assertEqual(d["user_approved_level"],level)
            self.assertFalse(d["certified"])
        self.assertEqual(self.dossier("Lugano")["official_final_recurrence"]["top_four"],5)
        self.assertIsNone(self.dossier("Thun")["official_final_recurrence"])

    def test_regular_stage_preserved_and_cutoff_scoped(self):
        d=self.dossier("Basel")
        self.assertEqual(len(d["seasons_with_single_rank_observation"]),5)
        self.assertEqual(next(r["rank"] for r in d["sporting_observations"] if r["season"]==2023),9)
        self.assertEqual(next(r["rank"] for r in d["official_final_observations"] if r["season"]==2023),8)
        self.assertEqual(self.dossier("Basel","2026-12-25")["official_final_observations"],[])
        self.assertEqual(self.dossier("Basel",division=2)["official_final_observations"],[])
        self.assertEqual(self.dossier("Basel II")["official_final_observations"],[])

    def test_duplicate_rank_bad_source_and_roster_mismatch(self):
        t=self.data[5]["seasons"][-1]
        self.assertTrue(valid_table(t,{}))
        for change in ("rank","source","roster"):
            bad=copy.deepcopy(t)
            if change=="rank":
                bad["rows"][0]["rank"]=2
            elif change=="source":
                bad["source_url"]="https://example.com/standings"
            else:
                bad["rows"][0]["club"]="Wrong Club"
            self.assertFalse(valid_table(bad,{2025:{r["club"] for r in t["rows"]}}))
        self.data[5]["seasons"].append(copy.deepcopy(t))
        self.assertIsNone(self.dossier("Basel")["official_final_recurrence"])
