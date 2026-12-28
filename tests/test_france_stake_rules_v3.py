import copy
import unittest
from datetime import datetime, timezone
from experiments.academy.context_v3 import official_context, official_url, verified_rule_source
from experiments.academy.france_stake_rules_v3 import approved_rules, LEAGUE, SEASON, SOURCE

NOW=datetime(2026,12,28,10,tzinfo=timezone.utc)

class FranceStakeRuleTests(unittest.TestCase):
    def setUp(self):
        names=list("ABCDEFGHIJKLMNOPQR")
        kick="2026-12-28T20:00:00Z"
        self.row=dict(match_id="m4",method="team_goal",side="home",division=1,
                      kickoff_datetime_utc=kick,context_roster_ids=names,
                      research_identity=dict(league_id=LEAGUE,season=SEASON,home_team_id="E",away_team_id="F"))
        self.snapshot=dict(league_id=LEAGUE,season=SEASON,division=1,
                           as_of="2026-12-28T09:00:00Z",verified=True,round_id="15",
                           table_source="https://ligue1.com/fr/calendar/ligue1",
                           calendar_source="https://ligue1.com/fr/calendar/ligue1",
                           standings=[dict(team_id=t,rank=i,points=p,played=14)
                                      for i,(t,p) in enumerate(zip(names,[40,35,30,27,23,22,18,17,16,15,14,13,12,11,10,9,8,7]),1)],
                           fixtures=[dict(match_id=f"m{i}",home_team_id=names[i],away_team_id=names[i+1],
                                          kickoff_datetime_utc=kick,round_id="15",status="not_started")
                                     for i in range(0,18,2)])
        self.snapshot.update(approved_rules(LEAGUE,SEASON,1,NOW))

    def test_scoped_approval_passes_only_rules_not_official_domain(self):
        self.assertFalse(official_url(SOURCE,LEAGUE))
        self.assertTrue(verified_rule_source(self.snapshot,NOW))
        v=official_context(self.row,self.snapshot,NOW)
        self.assertTrue(v["fixture"])
        self.assertTrue(v["stake"])
        self.assertEqual(v["evidence"]["kind"],"europa")
        self.assertEqual(v["evidence"]["direction"],"defend")
        self.assertEqual(v["evidence"]["rules_basis"],self.snapshot["rules_basis"])

    def test_other_seasons_divisions_and_mutations_rejected(self):
        for changes in (dict(season="2027/2028"),dict(division=2),dict(league_id="l_4WFCIZ"),
                        dict(rules_source="https://example.org"),dict(rules_basis=None),
                        dict(boundaries=[dict(rank=7,kind="europa")])):
            self.assertFalse(verified_rule_source(dict(self.snapshot,**changes),NOW),changes)
        self.assertFalse(verified_rule_source(self.snapshot,datetime(2026,12,27,tzinfo=timezone.utc)))

    def test_independent_calendar_still_mandatory(self):
        for changes in (dict(calendar_source=SOURCE),dict(table_source=SOURCE),
                        dict(as_of="2026-12-26T09:00:00Z"),
                        dict(fixtures=self.snapshot["fixtures"][1:])):
            self.assertIsNone(official_context(self.row,dict(self.snapshot,**changes),NOW)["stake"],changes)
