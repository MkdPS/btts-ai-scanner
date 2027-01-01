"""Current Spanish D2 market evidence, independent of classification."""
from copy import deepcopy
from datetime import datetime, timezone
import unittest
from experiments.academy import d2_relegation_disparity as mod

NOW=datetime(2027,1,1,12,tzinfo=timezone.utc)
LEAGUE="l_3kyHLd"
SEASON="2026/2027"


class SpanishMarketTests(unittest.TestCase):
    def setUp(self):
        self.snapshots=mod.load()
        self.snapshot=next(s for s in self.snapshots if s["league_id"]==LEAGUE)
        self.cache={"leagues":{LEAGUE:{"season":SEASON,"league_id":LEAGUE,
                    "teams":{r["team_id"]:{"team_name":r["team_name"]} for r in self.snapshot["rows"]}}}}
        self.row={"division":2,"method":"team_goal","side":"home","home_team":"Girona","away_team":"Sabadell",
                  "kickoff_datetime_utc":"2027-01-02T15:15:00Z",
                  "research_identity":{"league_id":LEAGUE,"season":SEASON,
                       "home_team_id":"t_1pKstK","away_team_id":"t_0zUYIo"}}

    def pair(self,row=None,cache=None,snapshots=None):
        return mod.market_pair(self.row if row is None else row,
                               self.cache if cache is None else cache,NOW,
                               self.snapshots if snapshots is None else snapshots)

    def test_exact_roster_and_two_observed_values(self):
        proof=self.pair()
        self.assertIsNotNone(proof)
        self.assertEqual(proof["roster_count"],22)
        self.assertEqual(proof["total_eur_m"],612.55)
        self.assertIsNone(proof["valuation_date"])
        a,b=proof["clubs"]["t_1pKstK"],proof["clubs"]["t_0zUYIo"]
        self.assertEqual((a["rank"],a["eur_m"],b["rank"],b["eur_m"]),(2,63.65,20,12.60))
        self.assertEqual(proof["source_basis"],"direct_browser_visible_current_season_table")

    def test_invalid_source_total_or_roster_fail_closed(self):
        for mutation in ("wrong_country","wrong_code","wrong_source","wrong_total","missing_club","duplicate_source_name","wrong_season","duplicate_snapshot"):
            with self.subTest(mutation=mutation):
                s=deepcopy(self.snapshot)
                if mutation=="wrong_country":s["country"]="EN"
                if mutation=="wrong_code":s["market_competition"]="GB2"
                if mutation=="wrong_source":s["source_url"]="https://example.com"
                if mutation=="wrong_total":s["total_eur_m"]=612
                if mutation=="missing_club":s["rows"].pop()
                if mutation=="duplicate_source_name":s["rows"][0]["source_club_name"]=s["rows"][1]["source_club_name"]
                if mutation=="wrong_season":s["season"]="2025/2026"
                self.assertIsNone(self.pair(snapshots=[s,s] if mutation=="duplicate_snapshot" else [s]))
        cache=deepcopy(self.cache)
        cache["leagues"][LEAGUE]["teams"].pop("t_0zUYIo")
        self.assertIsNone(self.pair(cache=cache))

    def test_expired_same_competition_or_wrong_identity_rejected(self):
        self.assertIsNone(self.pair(row={**self.row,"kickoff_datetime_utc":"2027-02-01T15:15:00Z"}))
        self.assertIsNone(self.pair(row={**self.row,"away_team":"CE Sabadell FC"}))
        self.assertIsNone(self.pair(row={**self.row,"division":1}))
