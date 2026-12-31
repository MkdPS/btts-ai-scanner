import copy
import unittest
from pathlib import Path
import json
from experiments.academy import user_confirmed_five_review as a


class FiveD1ReviewTests(unittest.TestCase):
    def fixture(self, country, club):
        root = Path(__file__).resolve().parents[1]
        registry = a.load(root)
        r = a.SPECS[(country, club)]
        top = r["level"] == "TOP4"
        register = json.loads((root / "docs/structural-consolidated-register-2026-12-22.json").read_text())
        rows = [v for v in register["clubs"] if (v["country"], v["club"], v["division"]) == (country, club, 1)]
        self.assertEqual(len(rows), 1)
        decision = rows[0]
        campaigns = []
        if country == "SA":
            campaigns = next(v for v in registry["saudi"]["review"]["clubs"] if v["club"] == club)["imported_campaigns"]
        d = dict(country=country, division=1, club=club, recorded_decision=decision, user_approved_level=r["level"] if top else None,
                 user_expert_validation={k: decision[k] for k in ("expert_classification","decision_date","decision_reference","league_id","team_id","season")},
                 expected_seasons=a.YEARS, verified_d1_membership_years=a.YEARS,
                 continuous_d1_five_seasons=True, final_rank_market_review_ready=True,
                 comparable_season_market_years=a.YEARS, documented_other_division_years=[],
                 division_transition_observations=[], european_qualification_coverage=[
                     dict(season_start=y,listed_qualified=False) for y in a.YEARS] if country=="RO" else [],
                 official_final_observations=[], secondary_final_observations=[
                     dict(season=y,rank=rank,stage="overall_final") for y,rank in r["five_year_ranks"]],
                 season_market_comparisons=[dict(season_start=y,rank_min=lo,rank_max=hi,eur_m=value,
                      effective_date=None,historical_roster_matches_archive=True) for y,lo,hi,value in r["market_comparisons"]],
                 sporting_context_observations=[dict(season_start=y,competition=k,status=s,source_url=url)
                      for y,k,s,url in campaigns])
        return d,registry,top

    def test_exact_five_and_scope(self):
        for country,club in a.SPECS:
            d,registry,top=self.fixture(country,club)
            cert=a.verify(d,registry,a.DATE,top=top)
            self.assertIsNotNone(cert, club)
            self.assertEqual(cert["decision_authority"],"explicit_user_approval")
            self.assertEqual(cert["scope"],"club_structural_only" if top else "documented_opponent_only")
            if not top:
                self.assertEqual(cert["classification"],"HORS_TOP")
                self.assertFalse(cert["weak_opponent_automatically"])
            self.assertIsNone(a.verify(d,registry,a.DATE,top=not top))
            self.assertIsNone(a.verify(d,registry,"2026-12-30",top=top))

    def test_exact_binding_and_complete_evidence(self):
        for country,club in a.SPECS:
            d,reg,top=self.fixture(country,club)
            for field,value in (("club","not approved"),("team_id","invalid"),("decision_reference","other")):
                c=copy.deepcopy(d)
                c["recorded_decision"][field]=value
                self.assertIsNone(a.verify(c,reg,a.DATE,top=top))
            c=copy.deepcopy(d)
            c["season_market_comparisons"].pop()
            self.assertIsNone(a.verify(c,reg,a.DATE,top=top))
            c=copy.deepcopy(d)
            c["secondary_final_observations"][0]["rank"]+=1
            self.assertIsNone(a.verify(c,reg,a.DATE,top=top))
