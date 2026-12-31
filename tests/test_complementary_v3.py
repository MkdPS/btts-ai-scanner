import unittest
from datetime import datetime, timezone, timedelta
from urllib.error import HTTPError
from experiments.academy.complementary_v3 import event_facts, parse_stats, collect, enrich

NOW = datetime(2026,12,26,22,tzinfo=timezone.utc)

def match(i="m_1"):
    return dict(id=i,date="2026-12-20",league_id="L",season="S",home_team_id="H",away_team_id="A",score_home=2,score_away=1)

def goal(team, minute, added=0):
    return dict(event_type="goal",team_id=team,minute=minute,minute_added=added)

def payload():
    return {"data":{"home_team":{"id":"H"},"away_team":{"id":"A"},"periods":[
        {"period":"ALL","groups":[{"items":[{"key":"ballPossession","home":"55%","away":"45%"},
           {"key":"totalShots","home":12,"away":7},{"key":"expectedGoals","home":"1.75","away":"0.66"},
           {"key":"corners","home":4,"away":4}]}]},
        {"period":"1ST","groups":[{"items":[{"key":"totalShots","home":1,"away":2}]}]}]}}

class ComplementaryTests(unittest.TestCase):
    def test_halves_and_recovery(self):
        facts = event_facts(match(), [goal("A",20),goal("H",45,2),goal("H",46)], "H")
        self.assertTrue(all(facts.values()))
        self.assertFalse(event_facts(match(), [goal("A",20),goal("H",45,2),goal("H",46)], "A")["came_back"])
    def test_wrong_score_and_ambiguous_time(self):
        self.assertTrue(all(x is None for x in event_facts(match(),[goal("H",1)],"H").values()))
        f = event_facts(match(), [goal("A",45),goal("H",45),goal("H",80)], "H")
        self.assertTrue(f["both_halves"])
        self.assertIsNone(f["came_back"])
    def test_stats_identity_full_time_conflicts(self):
        p = payload()
        self.assertEqual(parse_stats(p,match()), {"possession":[55,45],"shots":[12,7],"xg":[1.75,.66],"corners":[4,4]})
        p["data"]["periods"][0]["groups"][0]["items"].append({"key":"totalShots","home":13,"away":7})
        self.assertNotIn("shots",parse_stats(p,match()))
        p["data"]["away_team"]["id"]="wrong"
        self.assertEqual(parse_stats(p,match()),{})
    def test_capped_and_dedup(self):
        ids = ["m_"+str(i) for i in range(10)]
        archive = {i:match(i) for i in ids}
        row = dict(kickoff_datetime_utc="2026-12-27T18:00:00Z",structural_status="structural_certified",structural_admission=True,recent_match_ids={"home":ids[:5],"away":ids[5:]},
                   research_identity={"home_team_id":"H","away_team_id":"A"})
        report = {"status":"fresh","rows":[row,row.copy()]}
        calls=[]
        def fetch(i,key):
            calls.append(i)
            return payload()
        state = collect(report,archive,None,NOW,"key",fetch)
        self.assertEqual(len(calls),8)
        state = collect(report,archive,state,NOW,"key",fetch)
        self.assertEqual(len(calls),10)
        state = collect(report,archive,state,NOW,"key",fetch)
        self.assertEqual(len(calls),10)
        enrich(report,archive,{},state,NOW)
        self.assertTrue(row["complementary"]["home"]["metrics"]["shots"]["four_of_five"])
        self.assertFalse(row["complementary"]["home"]["metrics"]["corners"]["four_of_five"])
        self.assertIsNone(row["complementary"]["away"]["metrics"]["shots_on_target"]["four_of_five"])
    def test_daily_stop_on_limit(self):
        row = dict(kickoff_datetime_utc="2026-12-27T18:00:00Z",structural_status="structural_certified",structural_admission=True,recent_match_ids={"home":["m_1"],"away":["m_2"]})
        report = {"status":"fresh","rows":[row]}
        archive = {i:match(i) for i in ("m_1","m_2")}
        def limited(i,key):
            raise HTTPError("https://example.test",429,"",{},None)
        state = collect(report,archive,None,NOW,"key",limited)
        self.assertEqual(state["attempts"],1)
        self.assertEqual(state["stop_reason"],"http_429")
        collect(report,archive,state,NOW,"key",limited)
        self.assertEqual(state["attempts"],1)
        state["stop_reason"]=None
        state["attempts"]=48
        collect(report,archive,state,NOW,"key",limited)
        self.assertEqual(state["attempts"],48)


    def test_certified_candidates_first_without_increasing_budget(self):
        ids = ["m_"+str(i) for i in range(12)]
        archive = {i:match(i) for i in ids}
        def row(status, selected):
            return dict(kickoff_datetime_utc="2026-12-27T18:00:00Z",structural_status=status, structural_admission=status=="structural_certified", side="home",
                        structural_dossiers={"home":{"user_approved_level":"TOP2"}} if status=="structural_review_pending" else {},
                        recent_match_ids={"home":selected,"away":[]})
        report = {"status":"fresh","rows":[
            row("structural_review_pending",ids[:6]),
            row("structural_certified",ids[6:]), row("rejected",["m_forbidden"])]}
        calls=[]
        state = collect(report,archive,None,NOW,"key",lambda i,key: (calls.append(i),payload())[1])
        self.assertEqual(calls,ids[6:]+ids[:2])
        self.assertEqual(state["attempts"],8)

    def test_certified_target_with_unresolved_opponent_precedes_generic_dossier(self):
        ids=["m_"+str(i) for i in range(12)]
        archive={i:match(i) for i in ids}
        rows=[dict(kickoff_datetime_utc="2026-12-27T18:00:00Z",structural_status="structural_review_pending",recent_match_ids={"home":ids[:6],"away":[]},division=2,side="home"),
              dict(kickoff_datetime_utc="2026-12-27T18:00:00Z",structural_status="structural_review_pending",recent_match_ids={"home":ids[6:],"away":[]},division=1,side="home",structural_dossiers={"home":{"certified":True}})]
        calls=[]
        collect({"status":"fresh","rows":rows},archive,None,NOW,"key",lambda i,key:(calls.append(i),payload())[1])
        self.assertEqual(calls,ids[6:])

    def test_defers_unclassified_documented_and_history_holds(self):
        rows=[dict(side="home",structural_status="structural_review_pending",recent_match_ids={"home":["not_requested"],"away":[]}),
              dict(side="home",structural_admission=True,history_refresh_required=True, recent_match_ids={"home":["not_requested"],"away":[]}),
              dict(side="home",structural_status="documented_non_top12",recent_match_ids={"home":["not_requested"],"away":[]})]
        report={"status":"fresh","rows":rows}
        state=collect(report,{},None,NOW,"key",lambda *a: self.fail("unnecessary request"))
        self.assertEqual(state["attempts"],0)
        self.assertEqual(report["stats_collector"]["deferred_by_stage"],{"unclassified_target":1,"history_hold":1,"documented_block":1})


    def test_optional_requests_only_within_48_hours_and_keep_cached_evidence(self):
        def row(kick,mid):
            return dict(kickoff_datetime_utc=kick,side="home",structural_admission=True,
                        recent_match_ids={"home":[mid],"away":[]},
                        research_identity={"home_team_id":"H","away_team_id":"A"})
        rows=[row("2026-12-28T22:00:01Z","far"),row("2026-12-26T22:00:00Z","started"),
              row(None,"unknown"),row("2026-12-28T22:00:00Z","near")]
        archive={i:match(i) for i in ("far","started","unknown","near")}
        report={"status":"fresh","rows":rows}
        calls=[]
        state=collect(report,archive,None,NOW,"key",lambda i,key:(calls.append(i),payload())[1])
        self.assertEqual(calls,["near"])
        self.assertEqual(report["stats_collector"]["deferred_by_time"],
            {"outside_optional_window":1,"already_started":1,"missing_kickoff":1})
        from datetime import timedelta
        later=NOW+timedelta(seconds=1)
        state=collect(report,archive,state,later,"key",lambda i,key:(calls.append(i),payload())[1])
        self.assertEqual(calls,["near","far"])
        self.assertEqual(state["attempts"],2)
        enrich(report,archive,{},state,later)
        self.assertEqual(rows[0]["complementary"]["home"]["metrics"]["shots"]["known_matches"],0)
        # Evidence from a cached historical match is still valid when a
        # different fixture lies outside the request window.
        rows[0]["kickoff_datetime_utc"]="2026-12-31T12:00:00Z"
        state=collect(report,archive,state,later,"key",lambda i,key:(calls.append(i),payload())[1])
        self.assertEqual(calls,["near","far"])
        self.assertIn("shots",state["records"]["far"]["metrics"])
        enrich(report,archive,{},state,later)
        self.assertEqual(rows[0]["complementary_status"],"descriptive_only")


    def test_optional_stats_deferred_for_documented_gap_not_unknown_stake(self):
        def row(mid,reason,verified=True,stake=None):
            return dict(kickoff_datetime_utc="2026-12-27T18:00:00Z",side="home",
                        structural_admission=True,research_identity={"home_team_id":"H","away_team_id":"A"},
                        recent_match_ids={"home":[mid],"away":[]},
                        automatic_context={"official":{"fixture":verified,"stake":stake,
                            "stake_diagnostic":{"status":reason}}})
        rows=[row("blocked","outside_approved_gap"),
              row("unknown","crossing_not_proven"),
              row("unverified","outside_approved_gap",False),
              row("verified","outside_approved_gap",True,True)]
        archive={i:match(i) for i in ("blocked","unknown","unverified","verified")}
        report={"status":"fresh","rows":rows}
        calls=[]
        state=collect(report,archive,None,NOW,"key",lambda i,key:(calls.append(i),payload())[1])
        self.assertNotIn("blocked",calls)
        self.assertEqual(set(calls),{"unknown","unverified","verified"})
        self.assertEqual(report["stats_collector"]["deferred_by_context"],{"outside_approved_gap":1})
        rows[0]["automatic_context"]["official"]["stake_diagnostic"]["status"]="crossing_not_proven"
        state=collect(report,archive,state,NOW,"key",lambda i,key:(calls.append(i),payload())[1])
        self.assertEqual(calls.count("blocked"),1)
        self.assertEqual(len(calls),4)
        rows[0]["automatic_context"]["official"]["stake_diagnostic"]["status"]="outside_approved_gap"
        # A full five-match window can still display retained metrics.
        for i in ("cached_missing_1","cached_missing_2","cached_missing_3","cached_missing_4"):
            archive[i]=match(i)
            rows[0]["recent_match_ids"]["home"].append(i)
        enrich(report,archive,{},state,NOW)
        self.assertEqual(rows[0]["complementary"]["home"]["metrics"]["shots"]["known_matches"],1)

    def test_complete_finished_stats_reused_longer_but_identity_change_refreshes(self):
        from experiments.academy.complementary_v3 import COMPLETE_STATS_CACHE_DAYS
        archive={"m_1":match()}
        row=dict(kickoff_datetime_utc=(NOW+timedelta(days=1)).isoformat(),structural_admission=True,
                 recent_match_ids={"home":["m_1"],"away":[]})
        report={"status":"fresh","rows":[row]}
        complete=payload()
        complete["data"]["periods"][0]["groups"][0]["items"].append({"key":"shotsOnTarget","home":5,"away":3})
        calls=[]
        def fetch(i,key):
            calls.append(i)
            return complete
        state=collect(report,archive,None,NOW,"key",fetch)
        self.assertEqual(len(state["records"]["m_1"]["metrics"]),5)
        later=NOW+timedelta(days=14)
        row["kickoff_datetime_utc"]=(later+timedelta(days=1)).isoformat()
        state=collect(report,archive,state,later,"key",fetch)
        self.assertEqual(calls,["m_1"])
        self.assertEqual(report["stats_collector"]["cache_reused_this_run"],{"complete":1})
        self.assertEqual(state["records"]["m_1"]["fetched_at"],NOW.isoformat())
        archive["m_1"]["score_home"]=3
        state=collect(report,archive,state,later,"key",fetch)
        self.assertEqual(len(calls),2)
        expiry=later+timedelta(days=COMPLETE_STATS_CACHE_DAYS)
        row["kickoff_datetime_utc"]=(expiry+timedelta(days=1)).isoformat()
        collect(report,archive,state,expiry,"key",fetch)
        self.assertEqual(len(calls),3)

    def test_partial_and_invalid_cache_do_not_get_complete_reuse(self):
        from experiments.academy.complementary_v3 import cache_reuse, identity
        m=match()
        prior={"identity":identity(m),"fetched_at":NOW.isoformat(),"status":"available",
               "metrics":{"possession":[55,45],"shots":[12,7],"shots_on_target":[5,3],"corners":[4,4],"xg":[1.75,.66]}}
        self.assertEqual(cache_reuse(prior,m,NOW+timedelta(days=8)),"complete")
        prior["metrics"]["possession"]=[120,-20]
        self.assertIsNone(cache_reuse(prior,m,NOW+timedelta(days=8)))
        self.assertEqual(cache_reuse(prior,m,NOW+timedelta(days=2)),"partial")
        prior["metrics"]={"shots":[True,3]}
        self.assertIsNone(cache_reuse(prior,m,NOW+timedelta(days=1)))
        self.assertEqual(cache_reuse(prior,m,NOW),"same_day_attempt")

