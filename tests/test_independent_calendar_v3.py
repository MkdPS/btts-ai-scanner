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
    def test_background_daily_collection_finds_missing_primary_fixtures_without_admission(self):
        report,payload,scan=inputs()
        report["stake_gap_research"]["calendar_priorities"]["fixtures"]=[]
        report["current_standings"]["leagues"]["another_league"]={"season":SEASON,"standings":[]}
        calls=[]
        def fetch(token,source,quota):
            calls.append(source)
            return payload
        mod.enrich(report,NOW,scan_matches=scan[:1],token="test-secret",fetch=fetch,coverage=True)
        audit=report["independent_calendar_coverage"]
        entry=audit["leagues"][FRANCE.league]
        self.assertEqual((entry["primary_fixtures"],entry["secondary_fixtures"],entry["exact_matches"]),(1,2,1))
        self.assertEqual(entry["secondary_unconfirmed"][0]["reason"],"not_in_primary_scan")
        self.assertFalse(entry["admission_use"])
        self.assertEqual(audit["leagues"]["another_league"]["status"],"independent_calendar_not_configured")
        later,_,_=inputs()
        later["stake_gap_research"]["calendar_priorities"]["fixtures"]=[]
        mod.enrich(later,NOW,scan_matches=scan,previous=report,token="test-secret",fetch=fetch,coverage=True)
        self.assertEqual(len(calls),1)
        self.assertEqual(later["independent_calendar_coverage"]["leagues"][FRANCE.league]["exact_matches"],2)

    def test_background_priorities_and_budget_share_cache(self):
        report,payload,scan=inputs()
        other=next(spec for spec in mod.SPECS.values() if spec.league!=FRANCE.league)
        local={"season":SEASON,"standings":[{"team_id":f"o{i}","team_name":name,**dict.fromkeys(FIELDS,0)}
                                          for i,name in enumerate(other.aliases)]}
        report["current_standings"]["leagues"][other.league]=local
        comp={"code":other.code,"type":"LEAGUE"}
        empty={"competition":comp,"filters":{"season":"2026"},"resultSet":{"count":0},"matches":[]}
        calls=[]
        def fetch(token,source,quota):
            calls.append(source)
            return payload if f"/{FRANCE.code}/" in source else empty
        mod.enrich(report,NOW,scan_matches=scan,token="test-secret",fetch=fetch,coverage=True)
        self.assertEqual(len(calls),2)
        self.assertIn(f"/{FRANCE.code}/",calls[0])
        self.assertEqual(report["independent_calendar_coverage"]["attempted_today"],2)
        self.assertEqual(report["independent_calendar_coverage"]["leagues"][other.league]["secondary_fixtures"],0)
        self.assertEqual(report["independent_calendar_research"]["max_daily_requests"],8)

    def test_background_respects_exhausted_quota_and_detects_time_disagreement(self):
        report,payload,scan=inputs()
        report["stake_gap_research"]["calendar_priorities"]["fixtures"]=[]
        cards=mod.parse(payload,report["current_standings"]["leagues"][FRANCE.league],FRANCE,*mod.query(FRANCE,SEASON,NOW)[1:])
        scan[0]["kickoff_datetime_utc"]="2027-01-02T20:15:00Z"
        compare=mod.calendar_comparison(cards,FRANCE.league,SEASON,scan,NOW,{f"t{i}" for i in range(FRANCE.size)})
        self.assertEqual(compare["exact_matches"],1)
        self.assertEqual(compare["primary_unconfirmed_match_ids"],["m1"])
        self.assertEqual(compare["secondary_unconfirmed"][0]["reason"],"different_or_unconfirmed_kickoff")
        previous={FRANCE.cache_key:{"day":mod.day_of(NOW),"rate_limited":True}}
        mod.enrich(report,NOW,scan_matches=scan,token="test-secret",previous=previous,
                   fetch=lambda *a:self.fail("rate limit ignored"),coverage=True)
        self.assertEqual(report["independent_calendar_research"]["new_requests"],0)

    def test_scheduled_day_agreement_is_not_exact_or_admissible(self):
        report,payload,scan=inputs()
        # Midnight is not in the future, but the match's date is meaningful.
        payload["matches"][0].update(status="SCHEDULED",utcDate="2026-12-31T00:00:00Z")
        scan[0]["kickoff_datetime_utc"]="2026-12-31T15:00:00Z"
        p=report["stake_gap_research"]["calendar_priorities"]["fixtures"][0]
        p["kickoff_datetime_utc"]=scan[0]["kickoff_datetime_utc"]
        mod.enrich(report,NOW,scan_matches=scan,token="test-secret",fetch=lambda *a:payload,coverage=True)
        result=report["independent_calendar_research"]["fixtures"][0]
        self.assertEqual(result["status"],"candidate_not_confirmed")
        self.assertEqual(result["reason"],"scheduled_date_agreement_time_pending")
        self.assertTrue(result["manual_time_confirmation_required"])
        self.assertFalse(result["admission_use"])
        self.assertFalse(result["stake_verified"])
        self.assertEqual(result["stake_projections"],[])
        audit=report["independent_calendar_coverage"]["leagues"][FRANCE.league]
        self.assertEqual(audit["exact_matches"],1)
        self.assertEqual(audit["scheduled_date_matches"],1)
        self.assertEqual(audit["scheduled_date_match_ids"],["m1"])
        self.assertEqual(audit["primary_unconfirmed_match_ids"],["m1"])

    def test_scheduled_date_does_not_match_wrong_day_or_ambiguous_pair(self):
        report,payload,scan=inputs()
        payload["matches"][0]["status"]="SCHEDULED"
        cards=mod.parse(payload,report["current_standings"]["leagues"][FRANCE.league],FRANCE,*mod.query(FRANCE,SEASON,NOW)[1:])
        roster={f"t{i}" for i in range(FRANCE.size)}
        def compare(c,s):
            return mod.calendar_comparison(c,FRANCE.league,SEASON,s,NOW,roster)
        self.assertEqual(compare(cards,scan)["scheduled_date_matches"],1)
        wrong=[{**scan[0],"kickoff_datetime_utc":"2027-01-03T20:00:00Z"},scan[1]]
        self.assertEqual(compare(cards,wrong)["scheduled_date_matches"],0)
        self.assertEqual(compare(cards,[*scan,{**scan[0],"match_id":"other"}])["scheduled_date_matches"],0)
        self.assertEqual(compare([*cards,{**cards[0],"provider_match_id":10}],scan)["scheduled_date_matches"],0)
        self.assertEqual(compare(cards,[{**scan[0],"date_missing_from_provider":True},scan[1]])["scheduled_date_matches"],0)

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
