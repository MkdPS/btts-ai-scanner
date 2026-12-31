import copy
import unittest
from pathlib import Path
from experiments.academy import afc_user_top3_exceptions as a


class ApprovedAfcExceptionsTests(unittest.TestCase):
    def fixture(self, country, club):
        registry = a.load(Path(__file__).resolve().parents[1])
        archive = registry["saudi"]["review"] if country == "SA" else registry["china"]
        r = next(r for r in archive["clubs"] if r["club"] == club)
        league, team, season = a.APPROVED[(country, club)]
        decision = dict(country=country, division=1, club=club, top=3, status="user_approved",
                        validation_basis="user_expert", expert_classification="TOP3", decision_date=a.DATE,
                        decision_reference=a.REF, historical_exception=True, league_id=league, team_id=team, season=season)
        d = dict(country=country, division=1, club=club, recorded_decision=decision, user_approved_level="TOP3",
                 user_expert_validation={k: decision[k] for k in ("expert_classification","decision_date","decision_reference","league_id","team_id","season")},
                 expected_seasons=a.YEARS, verified_d1_membership_years=a.YEARS,
                 continuous_d1_five_seasons=True, final_rank_market_review_ready=True,
                 comparable_season_market_years=a.YEARS, documented_other_division_years=[],
                 division_transition_observations=[], european_qualification_coverage=[],
                 official_final_observations=[], secondary_final_observations=[
                     dict(season=y,rank=rank,stage="overall_final") for y,rank in r["five_year_ranks"]],
                 season_market_comparisons=[dict(season_start=y,rank_min=lo,rank_max=hi,eur_m=value,
                      effective_date=None,historical_roster_matches_archive=True) for y,lo,hi,value in r["market_comparisons"]],
                 sporting_context_observations=[dict(season_start=y,competition=k,status=s,source_url=url)
                      for y,k,s,url in r.get("imported_campaigns",[])])
        return d,registry

    def test_exact_approved_exceptions(self):
        for country,club in a.APPROVED:
            d,registry=self.fixture(country,club)
            cert=a.verify(d,registry,a.DATE)
            self.assertEqual(cert["level"],"TOP3")
            self.assertEqual(cert["scope"],"club_structural_only")
            self.assertEqual(cert["decision_authority"],"explicit_user_approval")
            self.assertTrue(cert["historical_exception"])
            self.assertIsNone(a.verify(d,registry,"2026-12-30"))

    def test_no_generic_reclassification(self):
        d,registry=self.fixture("CN","Shandong Taishan")
        for field,value in (("club","Shanghai Shenhua"),("team_id","other"),("top",2),("historical_exception",False)):
            changed=copy.deepcopy(d)
            changed["recorded_decision"][field]=value
            self.assertIsNone(a.verify(changed,registry,a.DATE))
        d["secondary_final_observations"][0]["rank"]=7
        self.assertIsNone(a.verify(d,registry,a.DATE))
