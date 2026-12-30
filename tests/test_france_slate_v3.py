import copy
import unittest
from datetime import datetime,timezone
from test_france_calendar_v3 import fixture,NOW
from experiments.academy import france_calendar_v3 as calendar
from experiments.academy.france_slate_v3 import assemble,card_kickoff
from experiments.academy.context_v3 import official_context

class FranceSlateTests(unittest.TestCase):
    def setUp(self):
        html,self.local,self.report=fixture()
        self.html=html
        self.table,self.cards,_=calendar.parse(html,self.local)
        self.scan=[]
        for i,c in enumerate(self.cards):
            c.update(displayed_day="samedi 2 jan." if i<5 else "dimanche 3 jan.",displayed_round="Journée 15")
            k=card_kickoff(c,self.local["season"],NOW)
            self.scan.append(dict(match_id=f"m{i}",research_identity=dict(league_id=calendar.LEAGUE,season=self.local["season"],
                home_team_id=c["home_team_id"],away_team_id=c["away_team_id"]),
                kickoff_datetime_utc=k.isoformat(),status="not_started",date_missing_from_provider=False))
        self.registry=dict(snapshots=[],fixture_checks=[])

    def test_exact_card_time_round_and_stake(self):
        snap,why=assemble(self.table,self.cards,self.local,NOW,NOW,self.scan,self.registry)
        self.assertEqual(why,"verified")
        self.assertEqual(len(snap["fixtures"]),9)
        self.assertEqual(snap["fixtures"][2]["kickoff_datetime_utc"],"2027-01-02T20:00:00+00:00")
        row=dict(self.scan[2],side="home",method="team_goal",division=1,context_roster_ids=[t["team_id"] for t in self.table])
        self.assertTrue(official_context(row,snap,NOW)["fixture"])
        self.assertTrue(official_context(row,snap,NOW)["stake"])

    def test_mismatch_and_started_round_never_pass(self):
        for corruption in ("weekday","round","provider_time","provider_status","played","duplicate","negative_review"):
            cards,table,scan,registry=copy.deepcopy((self.cards,self.table,self.scan,self.registry))
            if corruption=="weekday":cards[0]["displayed_day"]="lundi 2 jan."
            if corruption=="round":cards[0]["displayed_round"]="Journée 14"
            if corruption=="provider_time":scan[0]["kickoff_datetime_utc"]="2027-01-02T21:00:00+00:00"
            if corruption=="provider_status":scan[0]["status"]="finished"
            if corruption=="played":table[0]["played"]+=1
            if corruption=="duplicate":scan[1]["match_id"]=scan[0]["match_id"]
            if corruption=="negative_review":registry["fixture_checks"].append(dict(match_id="m0",confirmed=False))
            self.assertIsNone(assemble(table,cards,self.local,NOW,NOW,scan,registry)[0],corruption)

    def test_unannotated_raw_is_not_admission_evidence(self):
        calendar.enrich(self.report,NOW,lambda:self.html,scan_matches=self.scan,registry=self.registry)
        self.assertEqual(self.registry["snapshots"],[])
        self.assertFalse(self.report["france_official_calendar"]["kickoff_verified"])

    def test_rendered_annotated_cards_register_snapshot(self):
        html=self.html
        for i,c in enumerate(self.cards):
            key=f'href="/fr/match-sheet/l1_championship_match_{i+100}"'
            html=html.replace(key,key+f' data-academy-day="{c["displayed_day"]}" data-academy-round="{c["displayed_round"]}"')
        calendar.enrich(self.report,NOW,lambda:"<title>Calendrier Ligue 1</title>",lambda:html,
                        scan_matches=self.scan,registry=self.registry)
        self.assertEqual(len(self.registry["snapshots"]),1)
        self.assertTrue(self.report["france_official_calendar"]["kickoff_verified"])


    def test_daily_checkpoint_reused_without_extending_observation(self):
        from datetime import timedelta
        snap,why=assemble(self.table,self.cards,self.local,NOW,NOW,self.scan,self.registry)
        self.assertEqual(why,"verified")
        previous={"france_full_slate_evidence":dict(schema="lfp-full-slate-v1",
                    observed_at=NOW.isoformat(),snapshot=snap)}
        later=NOW+timedelta(hours=1)
        calendar.enrich(self.report,later,lambda:self.fail("duplicate official fetch"),
                        scan_matches=self.scan,registry=self.registry,previous=previous)
        self.assertEqual(self.registry["snapshots"],[snap])
        d=self.report["france_official_calendar"]
        self.assertTrue(d["cache_hit"])
        self.assertEqual(d["source_observed_at"],NOW.isoformat())
        self.assertEqual(self.report["france_full_slate_evidence"],previous["france_full_slate_evidence"])
        self.assertEqual(self.registry["snapshots"][0]["as_of"],NOW.isoformat())

    def test_cache_refuses_changed_provider_conflicting_table_or_stale_observation(self):
        from datetime import timedelta
        snap,why=assemble(self.table,self.cards,self.local,NOW,NOW,self.scan,self.registry)
        self.assertEqual(why,"verified")
        previous={"france_full_slate_evidence":dict(schema="lfp-full-slate-v1",
                    observed_at=NOW.isoformat(),snapshot=snap)}
        for fault in ("time","id","explicit","table","previous_conflict","stale"):
            local,scan,registry,p=copy.deepcopy((self.local,self.scan,self.registry,previous))
            later=NOW+timedelta(hours=1)
            if fault=="time":scan[0]["kickoff_datetime_utc"]="2027-01-02T21:00:00+00:00"
            if fault=="id":scan[0]["match_id"]="different"
            if fault=="explicit":registry["fixture_checks"].append(dict(match_id="m0",confirmed=False))
            if fault=="table":local["standings"][0]["points"]+=1
            if fault=="previous_conflict":p["france_official_calendar"]={"status":"table_disagrees"}
            if fault=="stale":later=NOW+timedelta(hours=25)
            self.assertIsNone(calendar.reuse_verified_slate(p["france_full_slate_evidence"],p,local,
                              NOW,later,scan,registry),fault)


    def test_cache_requires_prematch_recheck(self):
        from datetime import timedelta
        initial=datetime(2027,1,2,17,tzinfo=timezone.utc)
        snap,why=assemble(self.table,self.cards,self.local,initial,initial,self.scan,self.registry)
        self.assertEqual(why,"verified")
        p=dict(schema="lfp-full-slate-v1",observed_at=initial.isoformat(),snapshot=snap)
        self.assertIsNotNone(calendar.reuse_verified_slate(p,{},self.local,initial,
                                  initial+timedelta(minutes=30),self.scan,self.registry))
        self.assertIsNone(calendar.reuse_verified_slate(p,{},self.local,initial,
                                  initial+timedelta(hours=1),self.scan,self.registry))
