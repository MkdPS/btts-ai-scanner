import unittest
from experiments.academy import provider_standings_probe as p
from test_provider_access_probe import Opener

class ProviderStandingsTests(unittest.TestCase):
    def test_api_football_coverage_not_season_certification(self):
        row={"league_id":"63","team_id":"10",**{k:"1" for k in
            ("overall_league_position","overall_league_payed","overall_league_W","overall_league_D",
             "overall_league_L","overall_league_GF","overall_league_GA","overall_league_PTS")}}
        o=Opener([row])
        r=p.probe("apifootball","secret",63,None,o)
        self.assertEqual(r["complete_numeric_rows"],1)
        self.assertFalse(r["season_explicitly_verified"])
        self.assertEqual(o.calls,1)
        self.assertEqual(p.probe("apifootball","secret",308,None,Opener([row]))["status"],"identity_mismatch")

    def test_sportmonks_requires_exact_season(self):
        data={"data":[{"league_id":271,"season_id":27897,"participant_id":10,"position":1,
                       "points":20,"details":[{"type_id":1,"value":10}]}]}
        r=p.probe("sportmonks","secret",271,27897,Opener(data))
        self.assertEqual(r["rows_with_details"],1)
        self.assertTrue(r["season_explicitly_verified"])
        self.assertEqual(p.probe("sportmonks","secret",271,1,Opener(data))["status"],"identity_mismatch")
