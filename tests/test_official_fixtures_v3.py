import unittest
from datetime import datetime, timezone
from experiments.academy import official_fixtures_v3 as f, context_v3


def card(id="g2643885",state="PreMatch",home="Dundee United",away="Celtic",
         day="Wednesday 30th December 2026",kick="19:45",competition="William Hill Premiership"):
    return f'''<div class="fixtures-list__group" data-fixture="{id}" data-state="{state}">
    <p class="fixtures-list__group__title">{competition}</p>
    <p class="fixtures-list__group__day">{day}</p>
    <dl class="fixtures-list__group__fixtures"><dt>{kick}</dt><dd>
    <span><a href="/clubs/dundee-united/fixtures">{home}</a> v
    <a href="/clubs/celtic/fixtures">{away}</a></span><svg><use></use></svg>
    </dd></dl></div>'''


class FixtureTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,27,17,tzinfo=timezone.utc)
        self.cache={"leagues":{f.LEAGUE:{"league_id":f.LEAGUE,"season":"2026/2027","teams":{
            "h":{"team_name":"Dundee United"},"a":{"team_name":"Celtic"},
            **{str(i):{"team_name":str(i)} for i in range(10)}}}}}
        self.row=dict(match_id="m",method="team_goal",side="away",division=1,missing=["league_fixture_verification","stake"],
                      research_identity=dict(league_id=f.LEAGUE,season="2026/2027",home_team_id="h",away_team_id="a"),
                      kickoff_datetime_utc="2026-12-30T19:45:00Z")
        self.registry={"schema":context_v3.SCHEMA,"snapshots":[],"fixture_checks":[]}

    def collect(self,html,rows=None):
        report={"status":"fresh","rows":[self.row] if rows is None else rows}
        reg=f.collect(report,self.cache,self.registry,self.now,lambda:html)
        return report,reg

    def test_exact_card_verified_not_stake(self):
        report,reg=self.collect(card())
        self.assertEqual(len(reg["fixture_checks"]),1)
        self.assertEqual(reg["fixture_checks"][0]["official_fixture_id"],"g2643885")
        context_v3.enrich(report,self.cache,reg,self.now)
        self.assertEqual(self.row["missing"],["stake"])
        self.assertTrue(self.row["automatic_context"]["fixture_check"])
        self.assertIsNone(self.row["automatic_context"]["official"]["stake"])

    def test_wrong_date_kickoff_status_competition_and_names_do_not_verify(self):
        for html in (card(kick="20:00"),card(day="Tuesday 30th December 2026"),
                     card(state="PostMatch"),card(competition="Scottish Cup"),
                     card(home="Dundee"),card(away="Celtic B"),card()+card(),
                     card()+card(id="g123")):
            with self.subTest(html=html):
                self.assertEqual(self.collect(html)[1]["fixture_checks"],[])

    def test_same_fixture_two_methods_and_conflicting_provider_ids(self):
        other=dict(self.row,method="ldem")
        self.assertEqual(len(self.collect(card(),[self.row,other])[1]["fixture_checks"]),1)
        other["match_id"]="another"
        self.assertEqual(self.collect(card(),[self.row,other])[1]["fixture_checks"],[])

    def test_manual_check_never_overwritten(self):
        self.registry["fixture_checks"]=[{"match_id":"m","confirmed":False}]
        self.assertEqual(self.collect(card())[1],self.registry)

    def test_unavailable_source(self):
        report={"status":"fresh","rows":[self.row]}
        def fail():raise OSError("down")
        self.assertEqual(f.collect(report,self.cache,self.registry,self.now,fail),self.registry)
        self.assertEqual(report["official_fixture_collection"]["status"],"unavailable")


if __name__=="__main__":
    unittest.main()
