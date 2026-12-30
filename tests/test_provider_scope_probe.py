import json
import unittest
from experiments.academy import provider_scope_probe as p
from test_provider_access_probe import Opener

class ProviderScopeTests(unittest.TestCase):
    def test_exact_country_and_league_not_a_cup_or_other_division(self):
        data=[{"country_name":"Japan","league_name":"J1 League","league_id":"5"},
              {"country_name":"Japan","league_name":"J2 League","league_id":"6"},
              {"country_name":"Japan","league_name":"J1 Cup","league_id":"7"},
              {"country_name":"Other","league_name":"J1 League","league_id":"8"}]
        o=Opener(data)
        r=p.probe("apifootball","secret",o)
        self.assertEqual(r["target_matches"]["Japan"],[{"provider_league_id":5,"name":"J1 League"}])
        self.assertFalse(r["standings_access_verified"])
        self.assertFalse(r["statistics_access_verified"])
        self.assertEqual(o.calls,1)

    def test_sportmonks_catalogue_and_partial_pagination(self):
        o=Opener({"data":[{"id":10,"name":"Superliga","country":{"name":"Denmark"},
                           "currentseason":{"id":100,"name":"2026/2027"}}],
                  "pagination":{"has_more":True}})
        r=p.probe("sportmonks","secret",o)
        self.assertEqual(r["leagues"][0]["current_season_id"],100)
        self.assertTrue(r["has_more"])
        self.assertFalse(r["statistics_access_verified"])
        self.assertEqual(o.calls,1)

    def test_token_not_returned_and_error_not_retried(self):
        o=Opener({"data":[{"id":10,"name":"secret","country":{"name":"secret"}}]})
        r=p.probe("sportmonks","secret",o)
        self.assertNotIn("secret",json.dumps(r))
        self.assertEqual(r["leagues"],[])
        o=Opener(code=429)
        self.assertEqual(p.probe("apifootball","secret",o)["status"],"rate_limited")
        self.assertEqual(o.calls,1)
