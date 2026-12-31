import copy
import unittest

from experiments.academy.division_transition_evidence import inventory, for_club, membership_path
from experiments.academy.structural_dossiers_v3 import load, dossier

CUTOFF = "2026-12-26"
YEARS = range(2021, 2026)


class DivisionTransitionEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()
        cls.history = cls.data[0]

    def test_inventory_exact_positive_changes(self):
        for country, count, clubs in (("CH",10,6),("PT",21,16),("BE",14,10)):
            with self.subTest(country=country):
                years, rows = inventory(self.history, country, YEARS, CUTOFF)
                self.assertEqual(years,[2022,2023,2024,2025])
                self.assertEqual(len(rows),count)
                self.assertEqual(len({r["club"] for r in rows}),clubs)
                self.assertTrue(all(not r["administrative_cause_verified"] for r in rows))

    def test_dossier_and_user_decisions(self):
        d = dossier("CH",1,"Sion","2026/2027",CUTOFF,self.data)
        self.assertEqual([(r["to_season_start"],r["to_division"]) for r in d["division_transition_observations"]],
                         [(2023,2),(2024,1)])
        d = dossier("CH",1,"Young Boys","2026/2027",CUTOFF,self.data)
        self.assertEqual(d["user_approved_level"],"TOP1")
        self.assertEqual(d["division_transition_observations"],[])
        self.assertFalse(d["certified"])
        self.assertEqual(for_club(self.history,"CH",2,{"FC Sion"},YEARS,CUTOFF),([],[]))

    def test_missing_rank_duplicate_overlap_and_ambiguous_stage_fail_closed(self):
        for fault in ("short","rank","duplicate","overlap","second_table"):
            h = copy.deepcopy(self.history)
            rows = h["CH",2][2][2]["rows"]
            if fault == "short":
                rows.pop()
            elif fault == "rank":
                rows[1]["rank"] = rows[0]["rank"]
            elif fault == "duplicate":
                rows[1]["club"] = rows[0]["club"]
            elif fault == "overlap":
                rows[0]["club"] = h["CH",1][2][2]["rows"][0]["club"]
            else:
                h["CH",2].append(copy.deepcopy(h["CH",2][2]))
            with self.subTest(fault=fault):
                covered, observations = inventory(h,"CH",YEARS,CUTOFF)
                self.assertEqual(covered,[2022,2025])
                self.assertNotIn(2023,[r["to_season_start"] for r in observations])

    def test_cutoff_and_no_absence_inference(self):
        self.assertEqual(inventory(self.history,"CH",YEARS,"2026-12-20"),([],[]))
        _, observations = for_club(self.history,"PT",1,{"Boavista FC"},YEARS,CUTOFF)
        self.assertEqual(observations,[])
        _, observations = for_club(self.history,"CH",1,{"FC Sion","FC Thun"},YEARS,CUTOFF)
        self.assertEqual(observations,[])

    def test_belgian_ranked_table_caveat(self):
        covered, rows = inventory(self.history,"BE",YEARS,CUTOFF)
        zulte = next(r for r in rows if r["club"]=="Zulte Waregem" and r["to_season_start"]==2025)
        self.assertEqual(zulte["from_evidence"]["ranked_clubs"],15)
        self.assertIn("Deinze",zulte["from_evidence"]["roster_caveat"])
        self.assertEqual(inventory(self.history,"BE",YEARS,"2026-12-25")[0],[2022,2023])

    def test_new_country_inventory_and_reserve_identity(self):
        for country,club in (("GR","PAOK Thessaloniki"),("IL","Maccabi Haifa"),("RO","FCSB"),("ZA","Orlando Pirates")):
            with self.subTest(country=country):
                cutoff="2026-12-27"
                years,observations=for_club(self.history,country,1,{club},YEARS,cutoff)
                self.assertEqual(years,[2022,2023,2024,2025])
                self.assertEqual(observations,[])
                self.assertEqual(inventory(self.history,country,YEARS,CUTOFF)[0],[])
                h=copy.deepcopy(self.history)
                next(t for _,_,t in h[country,2] if t["season_start"]==2023)["rows"].pop()
                self.assertEqual(inventory(h,country,YEARS,cutoff)[0],[2022,2025])
        h=copy.deepcopy(self.history)
        group=next(t for _,_,t in h["GR",2] if t["season_start"]==2023 and t["group"]=="North")
        group["group"]="South"
        self.assertEqual(inventory(h,"GR",YEARS,"2026-12-27")[0],[2022,2025])
        self.assertEqual(for_club(self.history,"GR",1,{"PAOK B Thessaloniki"},YEARS,"2026-12-27")[1],[])


    def test_scottish_membership_explains_market_gaps_not_certification(self):
        for name, lower_year in (("Dundee United",2023),("Kilmarnock",2021)):
            with self.subTest(club=name):
                d=dossier("SC",1,name,"2026/2027","2026-12-27",self.data)
                self.assertEqual(len(d["historical_division_path"]),5)
                self.assertEqual(d["documented_other_division_years"],[lower_year])
                self.assertEqual(d["missing_market_years_explained_by_other_division"],[lower_year])
                self.assertEqual(d["missing_market_years_unexplained"],[])
                lower=next(v for v in d["historical_division_path"] if v["division"]==2)
                self.assertEqual(lower["rank_in_archived_stage"],1)
                self.assertFalse(d["final_rank_market_review_ready"])
                self.assertFalse(d["certified"])
                self.assertIsNone(d["ordinary_opponent_profile"])

    def test_membership_path_rejects_ambiguous_and_incomplete_rosters(self):
        path=membership_path(self.history,"SC",{"Dundee United"},YEARS,"2026-12-27")
        self.assertEqual([r["division"] for r in path],[1,1,2,1,1])
        h=copy.deepcopy(self.history)
        next(t for _,_,t in h["SC",2] if t["season_start"]==2023)["rows"].pop()
        self.assertNotIn(2023,[r["season_start"] for r in membership_path(h,"SC",{"Dundee United"},YEARS,"2026-12-27")])
        self.assertEqual(membership_path(self.history,"SC",{"Dundee United","Kilmarnock"},YEARS,"2026-12-27"),[])
        self.assertEqual(membership_path(self.history,"SC",{"Dundee United"},YEARS,"2026-12-20"),[])

    def test_archived_round_robin_fr_de_es_and_aliases(self):
        for country, club, division, expected in (
            ("FR","Auxerre",1,[2,1,2,1,1]),
            ("FR","Saint-Étienne",2,[1,2,2,1,2]),
            ("DE","Bayern München",1,[1,1,1,1,1]),
            ("ES","Atlético Madrid",1,[1,1,1,1,1]),
        ):
            with self.subTest(country=country,club=club):
                self.assertEqual(inventory(self.history,country,YEARS,CUTOFF)[0],[2022,2023,2024,2025])
                d=dossier(country,division,club,"2026/2027",CUTOFF,self.data)
                self.assertEqual([r["division"] for r in d["historical_division_path"]],expected)
        for country in ("FR","DE","ES"):
            h=copy.deepcopy(self.history)
            next(t for _,_,t in h[country,2] if t["season_start"]==2023)["rows"][0]["played"] -= 1
            self.assertEqual(inventory(h,country,YEARS,CUTOFF)[0],[2022,2025])

    def test_spanish_reserve_is_not_first_team(self):
        first=dossier("ES",1,"Real Sociedad","2026/2027",CUTOFF,self.data)
        reserve=dossier("ES",2,"Real Sociedad B","2026/2027",CUTOFF,self.data)
        self.assertEqual([r["division"] for r in first["historical_division_path"]],[1]*5)
        self.assertTrue(reserve["historical_division_path"])
        self.assertTrue(all(r["division"]==2 for r in reserve["historical_division_path"]))

    def test_israeli_exact_names_recover_existing_division_paths(self):
        from experiments.academy.structural_dossiers_v3 import names
        cases=(
            ("Hapoel Petah Tikva","Hapoel Petah-Tikva",[2,2,1,2,1]),
            ("Hapoel Tel Aviv","Hapoel Tel-Aviv",[1,1,1,2,1]),
            ("Hapoel Ramat Gan","Hapoel Ramat-Gan",[2,2,2,2,2]),
            ("Ironi Kiryat Shmona","Ironi Kiriat-Shmona",[1,1,2,1,1]),
        )
        for club,archived,divisions in cases:
            with self.subTest(club=club):
                self.assertEqual(names("IL",1,club),{club,archived})
                self.assertEqual(names("FR",1,club),{club})
                d=dossier("IL",1,club,"2026/2027","2026-12-31",self.data)
                path=d["historical_division_path"]
                self.assertEqual([r["season_start"] for r in path],list(YEARS))
                self.assertEqual([r["division"] for r in path],divisions)
                self.assertEqual([r["club"] for r in path],[archived]*5)
                other=[y for y,division in zip(YEARS,divisions) if division==2]
                self.assertEqual(d["documented_other_division_years"],other)
                self.assertEqual(d["missing_market_years_unexplained"],[])
                self.assertFalse(d["certified"])
                self.assertIsNone(d["ordinary_opponent_profile"])
        maccabi=dossier("IL",1,"Maccabi Petah Tikva","2026/2027","2026-12-31",self.data)
        self.assertEqual([r["division"] for r in maccabi["historical_division_path"]],[1,2,1,1,2])
        self.assertNotIn("Maccabi Petah-Tikva",names("IL",1,"Hapoel Petah Tikva"))
