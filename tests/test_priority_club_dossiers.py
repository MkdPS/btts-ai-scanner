import copy
import json
from pathlib import Path
import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.season_market_evidence import load as market_load
from experiments.academy.individual_certification import PRIORITY_SEVEN, CONTINENTAL_SEVEN, CONTINENTAL_CERTIFIABLE, HEARTS_CHELSEA, bound

class PriorityDossiersTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()
    def get(self,c,n,cutoff="2026-12-27",data=None,division=1):
        return dossier(c,division,n,"2026/2027",cutoff,data or self.data)
    def test_priority_20_complete_final_seasons(self):
        expected={
            "IT":{"Juventus":[4,7,3,4,6]},
            "EN":{"Arsenal":[5,2,2,2,1],"Aston Villa":[14,7,4,6,4],"Chelsea":[3,12,6,4,10],
                  "Liverpool":[2,5,3,1,5],"Manchester City":[1,1,1,3,2],
                  "Newcastle United":[11,4,7,5,12],"Tottenham Hotspur":[4,8,5,17,17]},
            "DK":{"FC Midtjylland":[2,7,1,2,2]},"GR":{"PAOK Thessaloniki":[2,4,1,3,3]},
            "IL":{"Maccabi Haifa":[1,1,2,3,5]},"NL":{"Feyenoord":[3,1,2,3,2],"PSV Eindhoven":[2,2,1,1,1]},
            "RO":{"FCSB":[2,2,1,1,8]},"SC":{"Celtic":[1,1,1,1,1],"Heart of Midlothian":[3,4,3,7,2],"Rangers":[2,2,2,2,3]},
            "TR":{"Fenerbahçe":[2,2,2,2,2],"Galatasaray":[13,1,1,1,1]},"ZA":{"Orlando Pirates":[6,2,2,2,1]},
        }
        for c,clubs in expected.items():
            for n,ranks in clubs.items():
                with self.subTest(club=n):
                    d=self.get(c,n)
                    rows=sorted(d["official_final_observations"]+d["secondary_final_observations"],key=lambda r:r["season"])
                    self.assertEqual([r["rank"] for r in rows],ranks)
                    self.assertEqual(d["certified"],(c,n) in set(PRIORITY_SEVEN) | CONTINENTAL_CERTIFIABLE | set(HEARTS_CHELSEA) | {("EN","Liverpool")})
                    self.assertEqual(len(d["european_qualification_coverage"]),0 if c=="ZA" else 5)
    def test_new_market_tables_and_no_premature_certification(self):
        counts={c:5 for c in ("IT","DK","GR","IL","NL","RO","SC","TR","ZA")}
        for c,num in counts.items():
            rows=[r for r in market_load() if (r["country"],r["division"])==(c,1)]
            self.assertEqual(len(rows),num)
            self.assertTrue(all(r["historical_roster_matches_archive"] and r["effective_date"] is None for r in rows))
        d=self.get("IT","Juventus")
        self.assertEqual(d["user_approved_level"],"TOP2")
        self.assertEqual([r["rank_min"] for r in d["season_market_comparisons"]],[1,4,4,2,2])
        self.assertEqual(d["division_transition_coverage_years"],[2022,2023,2024,2025])
        self.assertEqual(d["certified_level"],"TOP2")
    def test_seven_new_complete_market_dossiers_not_certified(self):
        expected = {
            ("DK","FC Midtjylland"): [2,2,3,3,2],
            ("GR","PAOK Thessaloniki"): [2,2,2,2,3],
            ("IL","Maccabi Haifa"): [2,2,2,2,2],
            ("RO","FCSB"): [1,1,1,1,2],
            ("TR","Fenerbahçe"): [1,2,2,2,2],
            ("TR","Galatasaray"): [2,1,1,1,1],
            ("ZA","Orlando Pirates"): [2,2,2,2,2],
        }
        for (c,n), ranks in expected.items():
            with self.subTest(club=n):
                d=self.get(c,n)
                self.assertEqual(d["comparable_season_market_years"], list(range(2021,2026)))
                self.assertEqual([r["rank_min"] for r in d["season_market_comparisons"]], ranks)
                self.assertTrue(all(r["rank_min"]==r["rank_max"] for r in d["season_market_comparisons"]))
                self.assertEqual(d["certified"],(c,n) in CONTINENTAL_CERTIFIABLE)
                self.assertEqual(d["user_approved_level"],CONTINENTAL_SEVEN[c,n][0])
                self.assertFalse(self.get(c,n,"2026-12-26")["certified"])
        tables=market_load()
        new=[r for r in tables if r["country"] in ("DK","GR","IL","RO","TR","ZA")
            and r["source_access"]=="direct_browser_visible_season_table"]
        self.assertEqual(len(new),18)
        self.assertEqual(sum(r["market_clubs"] for r in new),265)
        self.assertTrue(all(r["historical_roster_matches_archive"] and r["effective_date"] is None for r in new))

    def test_continental_campaigns_and_positive_d1_membership(self):
        for c,n in (("DK","FC Midtjylland"),("GR","PAOK Thessaloniki"),
            ("IL","Maccabi Haifa"),("RO","FCSB"),("TR","Fenerbahçe"),("TR","Galatasaray"),
            ("ZA","Orlando Pirates")):
            with self.subTest(club=n):
                d=self.get(c,n)
                obs=d["sporting_context_observations"]
                participating={v["season_start"] for v in obs if v["competition"] in
                    ("UCL","UEL","UECL","CAF_CL","CAF_CC")}
                self.assertEqual(participating,set(range(2021,2026))-
                    ({2022} if n in ("Galatasaray","Orlando Pirates") else set()))
                self.assertTrue(d["continuous_d1_five_seasons"])
                self.assertEqual(d["verified_d1_membership_years"],list(range(2021,2026)))
                self.assertEqual(d["certified"],(c,n) in CONTINENTAL_CERTIFIABLE)
                self.assertFalse(self.get(c,n,division=2)["continuous_d1_five_seasons"])
                self.assertFalse(self.get(c,n,"2026-12-26")["continuous_d1_five_seasons"])
                if c in ("GR","IL","RO","ZA"):
                    self.assertEqual(d["division_transition_coverage_years"],[2022,2023,2024,2025])
                    self.assertEqual(d["division_transition_observations"],[])
                    self.assertEqual(self.get(c,n,"2026-12-26")["division_transition_coverage_years"],[])
                if c=="ZA":
                    self.assertEqual([v["season_start"] for v in obs if
                        v["status"]=="documented_nonparticipation"],[2022])
                    self.assertFalse(any(v["competition"] in ("UCL","UEL","UECL") for v in obs))
        # Losing one independently matched seasonal roster removes continuity.
        altered=copy.deepcopy(self.data)
        next(r for r in altered[3] if r["country"]=="DK" and r["season_start"]==2022)["historical_roster_matches_archive"]=False
        self.assertFalse(self.get("DK","FC Midtjylland",data=altered)["continuous_d1_five_seasons"])

    def test_continental_user_approval_and_full_transition_gate(self):
        for (c,n),(level,_) in CONTINENTAL_SEVEN.items():
            with self.subTest(club=n):
                d=self.get(c,n)
                self.assertEqual(d["user_approved_level"],level)
                self.assertIsNone(self.get(c,n,"2026-12-26")["user_approved_level"])
                self.assertFalse(self.get(c,n,division=2)["certified"])
                self.assertEqual(d["certified_level"],level)
                cert=d["individual_certification"]
                self.assertTrue(bound(d,cert["provider_league_id"],cert["provider_team_id"]))
                self.assertFalse(bound(d,cert["provider_league_id"],"wrong"))
                altered=copy.deepcopy(self.data)
                row=next(r for r in altered[6]["clubs"] if r["club"]==n)
                row["market_comparisons"][0][3]+=1
                self.assertFalse(self.get(c,n,data=altered)["certified"])
                altered=copy.deepcopy(self.data)
                altered[0].pop((c,2))
                self.assertFalse(self.get(c,n,data=altered)["certified"])

    def test_caf_certification_separate_from_uefa(self):
        d = self.get("ZA","Orlando Pirates")
        self.assertTrue(d["certified"])
        self.assertEqual(d["individual_certification"]["europe_participation_years"],[])
        self.assertEqual(d["individual_certification"]["continental_participation_years"],[2021,2023,2024,2025])
        for status in ("final","documented_nonparticipation","qualifying_only"):
            altered=copy.deepcopy(self.data)
            altered[4][:]=[r for r in altered[4] if not (r["country"]=="ZA" and r["status"]==status)]
            self.assertFalse(self.get("ZA","Orlando Pirates",data=altered)["certified"])

    def test_priority_snapshot_matches_strict_dossiers(self):
        path = Path(__file__).resolve().parents[1] / "docs/priority-20-club-review-2026-12-27.json"
        rows = json.loads(path.read_text())["clubs"]
        for row in rows:
            with self.subTest(club=row["club"]):
                d = self.get(row["country"], row["club"], division=row["division"])
                self.assertEqual(row["approved_level"], d["user_approved_level"])
                self.assertEqual(row["certified"], d["certified"])

    def test_split_final_scope_and_tamper(self):
        self.assertEqual(self.get("SC","Celtic","2026-12-26")["secondary_final_observations"],[])
        self.assertEqual(self.get("SC","Celtic",division=2)["secondary_final_observations"],[])
        broken=copy.deepcopy(self.data)
        club=next(r for r in broken[5]["priority_final_archive"]["clubs"] if r["club"]=="Celtic")
        club["seasons"][0]["source_url"]="https://example.com/"
        self.assertEqual(self.get("SC","Celtic",data=broken)["secondary_final_observations"],[])

    def test_seven_approved_clubs_cutoff_identity_and_tamper(self):
        for (c,n),(level,_) in PRIORITY_SEVEN.items():
            with self.subTest(club=n):
                d=self.get(c,n)
                self.assertEqual(d["certified_level"],level)
                self.assertFalse(self.get(c,n,"2026-12-26")["certified"])
                self.assertFalse(self.get(c,n,division=2)["certified"])
                cert=d["individual_certification"]
                self.assertTrue(bound(d,cert["provider_league_id"],cert["provider_team_id"]))
                self.assertFalse(bound(d,cert["provider_league_id"],"wrong"))
                changed=copy.deepcopy(self.data)
                row=next(r for r in changed[6]["clubs"] if r["club"]==n)
                row["market_comparisons"][0][3]+=1
                self.assertFalse(self.get(c,n,data=changed)["certified"])
        changed=copy.deepcopy(self.data)
        row=next(r for r in changed[6]["clubs"] if r["club"]=="Juventus")
        row["ten_year_ranks"][0][1]=2
        self.assertFalse(self.get("IT","Juventus",data=changed)["certified"])

    def test_scotland_full_post_split_and_documented_opponents(self):
        for club,ranks in {"Aberdeen":[10,3,7,5,9],"Hibernian":[8,5,8,3,5],
                           "Motherwell":[5,7,9,8,4],"St. Mirren":[9,6,5,6,11]}.items():
            d=self.get("SC",club)
            self.assertEqual([r["rank"] for r in d["secondary_final_observations"]],ranks)
            self.assertTrue(d["ordinary_opponent_profile"])
            self.assertFalse(d["certified"])
        d=self.get("SC","Dundee United")
        self.assertEqual([(r["season"],r["rank"]) for r in d["secondary_final_observations"]],[(2021,4),(2022,12),(2024,4),(2025,7)])
        self.assertFalse(d["final_rank_market_review_ready"])
        self.assertIsNone(d["ordinary_opponent_profile"])
        self.assertEqual(len(d["division_transition_observations"]),2)
        self.assertIsNone(self.get("SC","Heart of Midlothian")["ordinary_opponent_profile"])

    def test_scotland_corrupt_roster_no_certification_or_ordinary_profile(self):
        data=copy.deepcopy(self.data)
        t=data[5]["scotland_secondary_archive"]["seasons"][0]
        t["rows"][3]["club"]="Unknown"
        d=self.get("SC","Aberdeen",data=data)
        self.assertFalse(d["final_rank_market_review_ready"])
        self.assertIsNone(d["ordinary_opponent_profile"])
