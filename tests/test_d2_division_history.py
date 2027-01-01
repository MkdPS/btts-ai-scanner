import unittest
from experiments.academy.d2_division_history import review, final_table_path

YEARS=list(range(2021,2026))
CUTOFF="2027-01-01"


class D2DivisionHistoryTests(unittest.TestCase):
    def test_existing_five_club_records_fill_only_missing_years(self):
        for country,club,base_years,expected_tiers in (
            ("ES","Sabadell",[],[3,3,3,4,3]),
            ("ES","Celta Fortuna",[],[3,3,3,3,3]),
            ("ES","Córdoba",[2024,2025],[4,3,3,2,2]),
            ("FR","Nancy",[2021,2025],[2,3,3,3,2]),
            ("FR","Laval",[2022,2023,2024,2025],[3,2,2,2,2]),
            ("EN","Wrexham",[2025],[5,5,4,3,2]),
        ):
            with self.subTest(club=club):
                base=[dict(season_start=y,division=2,club=club) for y in base_years]
                missing=set(YEARS)-set(base_years)
                result=review(country,club,YEARS,CUTOFF,base,missing)
                self.assertEqual(result["known_division_years"],YEARS)
                self.assertEqual(result["missing_division_years"],[])
                self.assertEqual(result["missing_d2_market_unexplained"],[])
                self.assertFalse(result["admission_use"])
                path=final_table_path(country,club,YEARS,CUTOFF,base)
                self.assertEqual([x["division"] for x in path],expected_tiers)
                self.assertTrue(all(x["evidence"]["admission_use"] is False
                                    and "rank_in_archived_stage" not in x for x in path if x["division"]>2))

    def test_unknown_alias_duplicate_and_future_review_do_not_fill_missing_years(self):
        self.assertEqual(final_table_path("ES","Celta Vigo",YEARS,CUTOFF,[]),[])
        self.assertEqual(final_table_path("ES","Sabadell",YEARS,"2026-12-30",[]),[])
        base=[dict(season_start=2024,division=2)]*2
        self.assertEqual(final_table_path("ES","Sabadell",YEARS,CUTOFF,base),base)

    def test_other_membership_sources_are_documentary_only(self):
        # German federation match records establish membership, not final tables.
        r=review("DE","Energie Cottbus",YEARS,CUTOFF,[],YEARS)
        self.assertEqual(r["known_division_years"],YEARS)
        self.assertEqual([x["season_start"] for x in final_table_path("DE","Energie Cottbus",YEARS,CUTOFF,[])],[2024,2025])
