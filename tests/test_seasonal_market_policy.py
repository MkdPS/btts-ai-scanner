import copy
import unittest
from datetime import datetime, timezone

from experiments.academy.structural_dossiers_v3 import dossier, load
from experiments.academy.structural_coverage_v3 import build


class SeasonalMarketPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load()

    def dossier(self,country,club,cutoff="2026-12-27",data=None,division=1):
        return dossier(country,division,club,"2026/2027",cutoff,data or self.data)

    def test_complete_seasonal_values_no_exact_date_required(self):
        for country,club in (("CH","Basel"),("PT","Benfica"),("BE","Anderlecht")):
            d=self.dossier(country,club,data=self.data[:6])
            req=d["structural_market_requirement"]
            self.assertEqual(req["status"],"documented")
            self.assertEqual(req["documented_seasons"],list(range(2021,2026)))
            self.assertFalse(req["exact_valuation_date_required"])
            self.assertEqual(req["missing_seasons"],[])
            self.assertNotIn("five_seasons_relative_transfermarkt",d["pending"])
            self.assertFalse(d["certified"])
            self.assertEqual(d["verified_relative_market_seasons"],[])

    def test_no_inference_from_partial_dated_or_unmatched_tables(self):
        data=list(self.data)
        data[3]=[t for t in data[3] if not (t["country"]=="PT" and t["season_start"]==2022 and t["effective_date"] is None)]
        d=self.dossier("PT","Benfica",data=data)
        self.assertEqual(d["structural_market_requirement"]["missing_seasons"],[2022])
        self.assertIn("five_seasons_relative_transfermarkt",d["pending"])
        self.assertFalse(d["certified"])
        self.assertEqual(self.dossier("PT","Porto",division=2)["structural_market_requirement"]["status"],"incomplete")

    def test_cutoff_and_mismatched_roster_fail_closed(self):
        self.assertEqual(self.dossier("BE","Anderlecht",cutoff="2026-12-25")["structural_market_requirement"]["status"],"incomplete")
        data=list(copy.deepcopy(self.data))
        for t in data[3]:
            if t["country"]=="CH" and t["season_start"]==2025 and t["effective_date"] is None:
                t["historical_roster_matches_archive"]=False
        d=self.dossier("CH","Basel",data=data)
        self.assertEqual(d["structural_market_requirement"]["missing_seasons"],[2025])
        self.assertEqual(d["comparable_dated_market_years"],[2025])

    def test_inventory_exposes_documented_market_not_certification(self):
        now=datetime(2026,12,27,6,tzinfo=timezone.utc)
        scope={"rows":[dict(country="PT",division=1,provider_id="L",status="provider_candidate_with_matches")]}
        cache={"generated_at":now.isoformat(),"leagues":{"L":{"league_id":"L","season":"2026/2027",
            "teams":{"a":{"team_name":"Benfica"},"b":{"team_name":"Alverca"}}}}}
        report=build(scope,cache,now,self.data)
        self.assertEqual(report["summary"]["coverage"]["market_requirement_documented"],1)
        self.assertEqual(report["certified_clubs"],0)
        self.assertFalse(report["production_activation"])
