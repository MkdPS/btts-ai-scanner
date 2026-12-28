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

    def complete_day(self):
        day="Sunday 27th December 2026"
        names=[("Dundee United","Celtic"),*[(str(i),str(i+1)) for i in range(0,10,2)]]
        html="".join(card(id=f"g{i+100}",home=h,away=a,day=day) for i,(h,a) in enumerate(names))
        cards=f.parse_spfl(html,self.cache,self.now)
        raw=[dict(match_id="m" if j==0 else f"m{j}",research_identity=
                  {k:c[k] for k in ("season","home_team_id","away_team_id")}|{"league_id":f.LEAGUE},
                  kickoff_datetime_utc=c["kickoff_datetime_utc"],status="not_started",date_missing_from_provider=False)
             for j,c in enumerate(cards)]
        points=[32,30,20,19,18,17,16,15,14,13,12,11]
        order=["a","h",*[str(i) for i in range(10)]]
        standings=[dict(team_id=t,rank_min=i,rank_max=i,points=pt,played=15) for i,(t,pt) in enumerate(zip(order,points),1)]
        report={"status":"fresh","rows":[self.row],
                "official_table_crosscheck":{"status":"verified","official":True,"completed_match_reconciled":True,
                "source":f.TABLE_SOURCE,"league_id":f.LEAGUE,"season":"2026/2027","as_of":"2026-12-27T13:56:00Z",
                "standings":standings}}
        self.row["kickoff_datetime_utc"]=cards[0]["kickoff_datetime_utc"]
        return html,cards,raw,report

    def test_complete_reconciled_day_automates_defence(self):
        html,cards,raw,report=self.complete_day()
        result=f.collect(report,self.cache,self.registry,self.now,lambda:html,scan_matches=raw)
        self.assertEqual(len(result["snapshots"]),1)
        self.assertEqual(report["official_round_collection"]["matched_fixtures"],6)
        context_v3.enrich(report,self.cache,result,self.now)
        self.assertTrue(self.row["automatic_context"]["official"]["stake"])
        self.assertEqual(self.row["automatic_context"]["official"]["evidence"]["kind"],"title")
        self.assertEqual(self.row["missing"],[])
        self.assertFalse(any(b["kind"]=="champions_league" for b in result["snapshots"][0]["boundaries"]))

    def split_slate(self):
        html,cards,raw,report=self.complete_day()
        for c,r in zip(cards[3:],raw[3:]):
            c["kickoff_datetime_utc"]="2026-12-28T19:45:00+00:00"
            r["kickoff_datetime_utc"]=c["kickoff_datetime_utc"]
        return cards,raw,report

    def test_club_pages_complete_imminent_slate_with_bounded_requests(self):
        from unittest.mock import patch
        html,cards,raw,report=self.complete_day()
        day="Sunday 27th December 2026"
        base="".join(card(id=f"g{i+100}",home=h,away=a,day=day)
                     for i,(h,a) in enumerate([("Dundee United","Celtic"),("0","1"),("2","3")]))
        sources={str(i):f"https://spfl.co.uk/clubs/club-{i}/fixtures" for i in (4,6,8)}
        pages={sources[str(i)]:card(id=f"g{j+100}",home=str(i),away=str(i+1),day=day)
               for j,i in enumerate((4,6,8),3)}
        calls=[]
        def fetch(url):
            calls.append(url)
            return pages[url]
        with patch.dict(f.CLUB_SOURCES,sources,clear=True):
            result=f.collect(report,self.cache,self.registry,self.now,lambda:base,scan_matches=raw,fetch_club=fetch)
        self.assertEqual(len(result["snapshots"]),1)
        self.assertEqual(len(calls),3)
        self.assertEqual(report["official_fixture_collection"]["initial_cards"],3)
        self.assertEqual(len(result["snapshots"][0]["calendar_sources"]),4)
        # A conflicting kickoff is not filled by the provider alone.
        pages[sources["8"]]=card(id="g105",home="8",away="9",day=day,kick="19:46")
        with patch.dict(f.CLUB_SOURCES,sources,clear=True):
            result=f.collect(report,self.cache,self.registry,self.now,lambda:base,scan_matches=raw,fetch_club=fetch)
        self.assertEqual(result["snapshots"],[])

    def test_club_requests_deferred_when_slate_not_imminent(self):
        _,cards,raw,report=self.complete_day()
        for r in raw:r["kickoff_datetime_utc"]="2026-12-30T19:45:00Z"
        def fail(url):self.fail("Unexpected club request")
        result,diag=f.supplement_cards(cards[:3],self.cache,raw,self.now,fail)
        self.assertEqual(len(result),3)
        self.assertEqual(diag["club_requests"],0)

    def test_exact_positive_manual_review_can_coexist_with_round(self):
        from copy import deepcopy
        _,cards,raw,report=self.complete_day()
        check=dict(match_id="m",confirmed=True,competition_type="league",division=1,
                   research_identity=raw[0]["research_identity"],kickoff_datetime_utc=raw[0]["kickoff_datetime_utc"],
                   source_url=f.SOURCE,reviewed_at=self.now.isoformat(),official_fixture_id=cards[0]["official_fixture_id"])
        reg={**self.registry,"fixture_checks":[check]}
        self.assertIsNotNone(f.assemble_daily_snapshot(report,self.cache,cards,raw,reg,self.now))
        for bad in ([check,check],[dict(check,confirmed=False)],[dict(check,official_fixture_id="g999")],
                    [dict(check,reviewed_at="2026-12-01T12:00:00Z")]):
            self.assertIsNone(f.assemble_daily_snapshot(report,self.cache,cards,raw,{**reg,"fixture_checks":bad},self.now))

    def test_spread_out_complete_slate_automates_same_verified_stake(self):
        cards,raw,report=self.split_slate()
        snap=f.assemble_daily_snapshot(report,self.cache,cards,raw,self.registry,self.now)
        self.assertIsNotNone(snap)
        self.assertEqual(report["official_round_collection"]["slate_kind"],"complete_next_slate")
        self.assertEqual(len(snap["fixtures"]),6)
        context_v3.enrich(report,self.cache,{**self.registry,"snapshots":[snap]},self.now)
        self.assertTrue(self.row["automatic_context"]["official"]["stake"])

    def test_spread_out_slate_refuses_intervening_or_missing_fixtures(self):
        from copy import deepcopy
        cards,raw,report=self.split_slate()
        for case in ("earlier", "missing", "extra_at_boundary", "started", "duplicate_club", "too_far"):
            c,r,p=deepcopy((cards,raw,report))
            if case=="earlier":
                extra=deepcopy(r[0]);extra["match_id"]="earlier";extra["kickoff_datetime_utc"]="2026-12-27T18:00:00Z";r.append(extra)
            if case=="missing":r.pop()
            if case=="extra_at_boundary":
                extra=deepcopy(c[-1]);extra["official_fixture_id"]="extra";c.append(extra)
            if case=="started":
                extra=deepcopy(r[0]);extra["match_id"]="started";extra["kickoff_datetime_utc"]="2026-12-27T16:00:00Z";extra["status"]="live";r.append(extra)
            if case=="duplicate_club":c[0]["home_team_id"]=c[-1]["away_team_id"]
            if case=="too_far":
                for card,match in zip(c,r):
                    card["kickoff_datetime_utc"]="2026-12-29T19:45:00Z"
                    match["kickoff_datetime_utc"]=card["kickoff_datetime_utc"]
            with self.subTest(case=case):
                self.assertIsNone(f.assemble_daily_snapshot(p,self.cache,c,r,self.registry,self.now))
                self.assertEqual(p["official_round_collection"]["status"],"not_verified")

    def test_day_snapshot_fails_closed(self):
        from copy import deepcopy
        html,cards,raw,report=self.complete_day()
        for case in ("missing_card","missing_raw","wrong_time","started","nonofficial","previous_day","roster","duplicate_id","manual","season"):
            c,r,p,reg,cache=deepcopy((cards,raw,report,self.registry,self.cache))
            if case=="missing_card":c.pop()
            if case=="missing_raw":r.pop()
            if case=="wrong_time":r[0]["kickoff_datetime_utc"]="2026-12-27T19:46:00Z"
            if case=="started":r[0]["status"]="live"
            if case=="nonofficial":p["official_table_crosscheck"]["completed_match_reconciled"]=False
            if case=="previous_day":p["official_table_crosscheck"]["as_of"]="2026-12-26T23:59:00Z"
            if case=="roster":c[0]["home_team_id"]="0"
            if case=="duplicate_id":r[0]["match_id"]=r[1]["match_id"]
            if case=="manual":reg["fixture_checks"]=[{"match_id":"m","confirmed":False}]
            if case=="season":cache["leagues"][f.LEAGUE]["season"]="2027/2028"
            with self.subTest(case=case):
                self.assertIsNone(f.assemble_daily_snapshot(p,cache,c,r,reg,self.now))
                self.assertEqual(p["official_round_collection"]["status"],"not_verified")

    def test_expired_positive_snapshot_can_be_refreshed_without_erasing_history(self):
        html,cards,raw,report=self.complete_day()
        expired={"league_id":f.LEAGUE,"season":"2026/2027","verified":True,
                 "as_of":"2026-12-25T13:56:00Z","table_source":f.TABLE_SOURCE,
                 "calendar_source":f.SOURCE,"rules_source":f.RULES_SOURCE}
        reg={**self.registry,"snapshots":[expired]}
        result=f.collect(report,self.cache,reg,self.now,lambda:html,scan_matches=raw)
        self.assertEqual(len(result["snapshots"]),2)
        self.assertEqual(len(result["fixture_checks"]),1)
        self.assertEqual(reg["snapshots"],[expired])
        context_v3.enrich(report,self.cache,result,self.now)
        self.assertTrue(self.row["automatic_context"]["official"]["stake"])
        for blocked in (dict(expired,verified=False),dict(expired,as_of=None),
                        dict(expired,as_of="2026-12-27T13:56:00Z")):
            self.assertIsNone(f.assemble_daily_snapshot(report,self.cache,cards,raw,
                {**self.registry,"snapshots":[blocked]},self.now))

    def test_targeted_collector_reuses_partial_calendar_and_reconciled_table(self):
        _,cards,raw,report=self.complete_day()
        self.now=datetime(2026,12,28,17,tzinfo=timezone.utc)
        day="Monday 28th December 2026"
        for c,r in zip(cards,raw):
            c["kickoff_datetime_utc"]="2026-12-28T19:45:00+00:00"
            r["kickoff_datetime_utc"]=c["kickoff_datetime_utc"]
        self.row["kickoff_datetime_utc"]=cards[0]["kickoff_datetime_utc"]
        report["official_table_crosscheck"]["as_of"]="2026-12-28T13:56:00Z"
        html=card(id="g100",day=day)
        reg=f.collect(report,self.cache,self.registry,self.now,lambda:html,scan_matches=raw)
        self.assertEqual(len(reg["snapshots"]),1)
        self.assertEqual(reg["snapshots"][0]["calendar_mode"],"targeted")
        self.assertEqual(report["targeted_calendar_collection"]["matched_fixtures"],1)
        context_v3.enrich(report,self.cache,reg,self.now)
        self.assertTrue(self.row["automatic_context"]["official"]["stake"])
        self.assertEqual(self.row["missing"],[])
        # Another direct competitor now needs its own official card.
        report["official_table_crosscheck"]["standings"][2]["points"]=30
        reg=f.collect(report,self.cache,self.registry,self.now,lambda:html,scan_matches=raw)
        context_v3.enrich(report,self.cache,reg,self.now)
        self.assertIsNone(self.row["automatic_context"]["official"]["stake"])
        # Duplicate/contradictory fixture, stale table, and explicit refusal.
        self.assertIsNone(f.assemble_targeted_snapshot(report,self.cache,cards[:1]*2,raw,self.registry,self.now))
        bad={**self.registry,"fixture_checks":[{"match_id":"m","confirmed":False}]}
        self.assertIsNone(f.assemble_targeted_snapshot(report,self.cache,cards[:1],raw,bad,self.now))
        report["official_table_crosscheck"]["as_of"]="2026-12-26T13:56:00Z"
        self.assertIsNone(f.assemble_targeted_snapshot(report,self.cache,cards[:1],raw,self.registry,self.now))


if __name__=="__main__":
    unittest.main()
