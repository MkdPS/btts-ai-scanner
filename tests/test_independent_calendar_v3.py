import unittest
from datetime import datetime, timezone
from urllib.error import HTTPError
from experiments.academy import independent_calendar_v3 as mod
from experiments.academy.france_standings_crosscheck import FRANCE, FIELDS

NOW=datetime(2026,12,31,12,tzinfo=timezone.utc)
SEASON="2026/2027"
KICK="2027-01-02T20:00:00Z"


def inputs():
    names=list(FRANCE.aliases)
    local={"season":SEASON,"standings":[{"team_id":f"t{i}","team_name":name,**dict.fromkeys(FIELDS,0)}
                                          for i,name in enumerate(names)]}
    comp={"code":FRANCE.code,"type":"LEAGUE"}
    def match(i,h,a):
        return {"competition":comp,"season":{"startDate":"2026-08-01","endDate":"2027-05-30"},
                "id":i,"matchday":15,"stage":"REGULAR_SEASON","status":"TIMED","utcDate":KICK,
                "homeTeam":{"id":h+1,"name":names[h]},"awayTeam":{"id":a+1,"name":names[a]}}
    payload={"competition":comp,"filters":{"season":"2026"},"resultSet":{"count":2},
             "matches":[match(1,0,1),match(2,2,3)]}
    def raw(i,h,a):
        return {"match_id":f"m{i}","research_identity":{"league_id":FRANCE.league,"season":SEASON,
                "home_team_id":f"t{h}","away_team_id":f"t{a}"},
                "kickoff_datetime_utc":KICK,"status":"not_started","date_missing_from_provider":False}
    scan=[raw(1,0,1),raw(2,2,3)]
    p={"match_id":"m1","league_id":FRANCE.league,"season":SEASON,"home_team_id":"t0","away_team_id":"t1",
       "kickoff_datetime_utc":KICK,"direct_competitor_ids":["t1","t2"],
       "candidates":[{"method":"team_goal","side":"home"},{"method":"ldem","side":"home"}]}
    report={"status":"fresh","current_standings":{"leagues":{FRANCE.league:local}},
            "stake_gap_research":{"calendar_priorities":{"fixtures":[p]}}}
    return report,payload,scan


class IndependentCalendarTests(unittest.TestCase):
    def test_exact_deduplicated_calendar_and_daily_cache(self):
        report,payload,scan=inputs()
        calls=[]
        def fetch(token,source,quota):
            calls.append(source)
            self.assertNotIn(token,source)
            return payload
        mod.enrich(report,NOW,scan_matches=scan,token="test-secret",fetch=fetch)
        diag=report["independent_calendar_research"]
        self.assertEqual(diag["new_requests"],1)
        self.assertEqual(diag["fixtures"][0]["status"],"direct_competitor_calendars_agree")
        self.assertFalse(diag["fixtures"][0]["admission_use"])
        self.assertFalse(diag["fixtures"][0]["stake_verified"])
        second,_,_=inputs()
        mod.enrich(second,NOW,scan_matches=scan,token="test-secret",fetch=fetch,previous=report)
        self.assertEqual(len(calls),1)
        self.assertEqual(second["independent_calendar_research"]["new_requests"],0)

    def test_partial_conflicting_and_unconfirmed_fixtures(self):
        report,payload,scan=inputs()
        mod.enrich(report,NOW,scan_matches=scan[:1],token="test-secret",fetch=lambda *a:payload)
        result=report["independent_calendar_research"]["fixtures"][0]
        self.assertEqual(result["status"],"partial_calendar_agreement")
        self.assertEqual(result["unconfirmed_team_ids"],["t2"])
        report,payload,scan=inputs()
        payload["matches"][0]["status"]="SCHEDULED"
        mod.enrich(report,NOW,scan_matches=scan,token="test-secret",fetch=lambda *a:payload)
        self.assertEqual(report["independent_calendar_research"]["fixtures"][0]["status"],"candidate_not_confirmed")
        report,payload,scan=inputs()
        payload["matches"][1]["season"]["startDate"]="2025-08-01"
        mod.enrich(report,NOW,scan_matches=scan,token="test-secret",fetch=lambda *a:payload)
        self.assertEqual(report["independent_calendar_research"]["fixtures"][0]["status"],"calendar_unavailable")

    def test_rate_limit_shared_and_no_priority_no_request(self):
        report,payload,scan=inputs()
        calls=[]
        def fail(*args):
            calls.append(1)
            raise HTTPError("https://example.test",429,"rate limited",{},None)
        mod.enrich(report,NOW,scan_matches=scan,token="test-secret",fetch=fail)
        self.assertTrue(mod.provider_blocked(report,NOW))
        second,_,_=inputs()
        mod.enrich(second,NOW,scan_matches=scan,token="test-secret",fetch=fail,previous=report)
        self.assertEqual(len(calls),1)
        third,_,_=inputs()
        third["stake_gap_research"]["calendar_priorities"]["fixtures"]=[]
        mod.enrich(third,NOW,scan_matches=scan,token="test-secret",fetch=fail)
        self.assertEqual(len(calls),1)

    def test_already_proven_official_context_skips_request(self):
        report,payload,scan=inputs()
        report["rows"]=[{"match_id":"m1","method":method,"side":"home","automatic_context":{"official":{
            "stake_diagnostic":{"status":"crossing_not_proven"}}}} for method in ("team_goal","ldem")]
        def forbidden(*args):
            self.fail("unnecessary request")
        mod.enrich(report,NOW,scan_matches=scan,token="test-secret",fetch=forbidden)
        self.assertEqual(report["independent_calendar_research"]["new_requests"],0)

    def test_daily_budget_prevents_a_third_league(self):
        report,payload,scan=inputs()
        others=[spec for spec in mod.SPECS.values() if spec.league!=FRANCE.league][:2]
        previous={mod.CACHE_KEY:{spec.league:{"day":mod.day_of(NOW),"season":SEASON,
                   "observed_at":NOW.isoformat(),"source":mod.query(spec,SEASON,NOW)[0],
                   "status":"unavailable"} for spec in others}}
        def forbidden(*args):
            self.fail("daily budget exceeded")
        mod.enrich(report,NOW,scan_matches=scan,token="test-secret",fetch=forbidden,previous=previous)
        self.assertEqual(report["independent_calendar_research"]["new_requests"],0)
        self.assertEqual(report["independent_calendar_research"]["fixtures"][0]["status"],"not_requested")
