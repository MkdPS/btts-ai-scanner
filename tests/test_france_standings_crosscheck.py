import copy
import json
import unittest
from urllib.error import HTTPError
from datetime import datetime, timedelta, timezone
from experiments.academy import france_standings_crosscheck as mod

NOW=datetime(2026,12,27,22,tzinfo=timezone.utc)

class FranceStandingsCrosscheckTests(unittest.TestCase):
    def setUp(self):
        self.ref=json.loads(mod.REFERENCE.read_text())
        rows=copy.deepcopy(self.ref["rows"])
        for r in rows:
            r["team_name"]="Paris Saint-Germain" if r["source_name"]=="PSG" else r["source_name"]
            r["rank_min"]=1+sum(o["points"]>r["points"] for o in rows)
            r["rank_max"]=sum(o["points"]>=r["points"] for o in rows)
            r.pop("rank")
        self.local={"season":"2026/2027","standings":rows}
        self.row={"research_identity":{"league_id":mod.LEAGUE,"season":"2026/2027",
            "home_team_id":rows[0]["team_id"],"away_team_id":rows[-1]["team_id"]},"missing":["stake"]}
        self.report={"status":"fresh","current_standings":{"as_of":NOW.isoformat(),
            "leagues":{mod.LEAGUE:self.local}},"rows":[self.row],"production_selections":0}
        self.payload={"competition":{"code":"FL1","type":"LEAGUE"},
            "season":{"startDate":"2026-08-21","endDate":"2027-06-06"},
            "standings":[{"type":"TOTAL","group":None,"table":[
                {"position":i+1,"team":{"id":i+1,"name":mod.ALIASES[r["team_name"]][0]},
                 **{field:r[k] for k,field in zip(mod.FIELDS[:-1],mod.API_FIELDS)}}
                for i,r in enumerate(rows)]}]}

    def enrich(self,token=None):
        def fetch(t):
            self.assertEqual(t,"secret")
            return self.payload
        return mod.enrich(self.report,NOW,token,fetch,self.ref)["france_table_crosscheck"]

    def test_archive_matches_all_18_without_new_api_calls(self):
        result=self.enrich()
        self.assertEqual(result["archive_status"],"reconciled_internal_totals")
        self.assertEqual(result["flashscore_reference"]["matching_clubs"],18)
        self.assertEqual(result["independent_api"]["status"],"not_configured")
        self.assertFalse(result["flashscore_reference"]["automatic_refresh"])
        self.assertFalse(result["admission_use"])
        self.assertEqual(self.row["missing"],["stake"])

    def test_api_exact_table_and_penalty(self):
        result=self.enrich("secret")
        self.assertEqual(result["independent_api"]["status"],"agrees")
        self.assertEqual(result["independent_api"]["matching_clubs"],18)
        self.assertIsNone(result["independent_api"]["source_updated_at"])
        self.assertFalse(result["independent_api"]["official"])
        self.assertNotIn("secret",json.dumps(result))
        self.assertEqual(self.report["production_selections"],0)

    def test_api_future_or_wrong_season(self):
        self.payload["season"]["startDate"]="2027-08-21"
        self.assertEqual(self.enrich("secret")["independent_api"]["status"],"unavailable")

    def test_duplicate_or_unknown_team_rejected(self):
        table=self.payload["standings"][0]["table"]
        table[1]["team"]=copy.deepcopy(table[0]["team"])
        self.assertEqual(self.enrich("secret")["independent_api"]["status"],"unavailable")
        table[1]["team"]={"id":2,"name":"Unknown FC"}
        self.assertEqual(self.enrich("secret")["independent_api"]["status"],"unavailable")

    def test_incomplete_table_rejected(self):
        self.payload["standings"][0]["table"].pop()
        self.assertEqual(self.enrich("secret")["independent_api"]["status"],"unavailable")

    def test_penalty_conflict_detected_without_overwrite(self):
        self.payload["standings"][0]["table"][1]["points"]=27
        result=self.enrich("secret")["independent_api"]
        self.assertEqual(result["status"],"disagrees")
        self.assertEqual(result["matching_clubs"],17)
        self.assertEqual(self.local["standings"][1]["points"],26)
        self.assertEqual(result["unexplained_difference_clubs"],[self.local["standings"][1]["team_id"]])
        self.assertEqual(result["reviewed_administrative_only_clubs"],[])

    def test_reviewed_deduction_is_diagnostic_only(self):
        tid=self.local["standings"][1]["team_id"]
        self.local["administrative_adjustments"]=[{
            "league_id":mod.LEAGUE,"season":"2026/2027","team_id":tid,
            "status":"effective","points_delta":-1,"effective_date":"2026-12-17",
            "reviewed_date":"2026-12-27","sources":["https://example.org/reviewed-decision"]}]
        self.payload["standings"][0]["table"][1]["points"]=27
        result=self.enrich("secret")["independent_api"]
        self.assertEqual(result["reviewed_administrative_only_clubs"],[tid])
        self.assertEqual(result["unexplained_difference_clubs"],[])
        self.assertEqual(result["differences"][0]["kind"],"reviewed_deduction_not_reflected_by_api")
        self.assertEqual((result["status"],result["matching_clubs"]),("disagrees",17))
        self.assertFalse(result["admission_use"])
        self.assertEqual(self.local["standings"][1]["points"],26)
        self.assertEqual(self.report["production_selections"],0)
        self.assertEqual(self.row["missing"],["stake"])
        self.local["administrative_adjustments"][0]["reviewed_date"]="2026-12-28"
        result=self.enrich("secret")["independent_api"]
        self.assertEqual(result["unexplained_difference_clubs"],[tid])
        self.local["administrative_adjustments"][0]["reviewed_date"]="2026-12-27"
        self.local["administrative_adjustments"][0]["points_delta"]=-2
        result=self.enrich("secret")["independent_api"]
        self.assertEqual(result["unexplained_difference_clubs"],[tid])

    def test_new_result_requires_history_refresh(self):
        table=self.payload["standings"][0]["table"]
        h,a=table[0],table[-1]
        h.update(playedGames=h["playedGames"]+1,won=h["won"]+1,points=h["points"]+3,
                 goalsFor=h["goalsFor"]+1,goalDifference=h["goalDifference"]+1)
        a.update(playedGames=a["playedGames"]+1,lost=a["lost"]+1,
                 goalsAgainst=a["goalsAgainst"]+1,goalDifference=a["goalDifference"]-1)
        self.assertEqual(self.enrich("secret")["independent_api"]["status"],"disagrees")
        self.assertTrue(self.row["history_refresh_required"])
        self.assertIn("recent_history_refresh",self.row["missing"])

    def test_stale_archive_no_api(self):
        self.report["current_standings"]["as_of"]="2026-12-25T22:00:00Z"
        self.assertEqual(self.enrich("secret")["independent_api"]["status"],"not_configured")
        self.assertEqual(self.report["france_table_crosscheck"]["archive_status"],"unavailable")

    def test_source_error_does_not_expose_secret(self):
        def fetch(token):
            raise OSError(token)
        result=mod.enrich(self.report,NOW,"secret",fetch,self.ref)["france_table_crosscheck"]
        self.assertEqual(result["independent_api"]["status"],"unavailable")
        self.assertNotIn("secret",json.dumps(result))

    def test_old_reference_never_becomes_official(self):
        later=datetime(2027,1,1,22,tzinfo=timezone.utc)
        self.report["current_standings"]["as_of"]=later.isoformat()
        result=mod.enrich(self.report,later,reference=self.ref)["france_table_crosscheck"]
        self.assertEqual(result["flashscore_reference"]["observed_date"],"2026-12-27")
        self.assertFalse(result["official"])
        self.assertFalse(result["flashscore_reference"]["admission_use"])

    def test_explicit_safe_rejection_reason(self):
        self.payload["season"]["startDate"]="2027-08-21"
        result=self.enrich("secret")["independent_api"]
        self.assertEqual((result["stage"],result["reason"]),("parse","wrong_season"))
        self.assertFalse(self.report["france_table_crosscheck"]["admission_use"])

    def test_rate_limit_diagnostic(self):
        def fetch(token):
            raise HTTPError(mod.SOURCE,429,token,{},None)
        result=mod.enrich(self.report,NOW,"secret",fetch,self.ref)["france_table_crosscheck"]["independent_api"]
        self.assertEqual((result["stage"],result["reason"],result["http_status"]),("fetch","rate_limited",429))
        self.assertNotIn("secret",json.dumps(result))

    def test_untrusted_validation_reason_redacted(self):
        def fetch(token):
            raise mod.ValidationFailure(token)
        result=mod.enrich(self.report,NOW,"secret",fetch,self.ref)["france_table_crosscheck"]["independent_api"]
        self.assertEqual(result["reason"],"validation_failed")
        self.assertNotIn("secret",json.dumps(result))

    def test_unique_labeled_regular_season_full_table(self):
        total=self.payload["standings"][0]
        total.update(group="Season standing label",stage="REGULAR_SEASON")
        result=self.enrich("secret")["independent_api"]
        self.assertEqual((result["status"],result["matching_clubs"]),("agrees",18))

    def test_labeled_table_requires_regular_season_and_full_roster(self):
        total=self.payload["standings"][0]
        total.update(group="Season standing label",stage="GROUP_STAGE")
        self.assertEqual(self.enrich("secret")["independent_api"]["reason"],"ambiguous_total")
        total.update(group="GROUP_A",stage="REGULAR_SEASON")
        self.assertEqual(self.enrich("secret")["independent_api"]["reason"],"ambiguous_total")
        total["group"]="Season standing label"
        total["table"].pop()
        self.assertEqual(self.enrich("secret")["independent_api"]["reason"],"incomplete_table")

    def test_multiple_totals_still_rejected(self):
        self.payload["standings"].append(copy.deepcopy(self.payload["standings"][0]))
        self.assertEqual(self.enrich("secret")["independent_api"]["reason"],"ambiguous_total")

    def test_daily_cache_recompares_and_keeps_original_observation(self):
        first=self.enrich("secret")
        prior=copy.deepcopy(self.report)
        later=NOW+timedelta(minutes=30)
        current=copy.deepcopy(self.report)
        current["current_standings"]["as_of"]=later.isoformat()
        local=current["current_standings"]["leagues"][mod.LEAGUE]["standings"][1]
        local.update(points=27,administrative_delta=0)
        def no_fetch(token):
            self.fail("same Paris day must not request the provider again")
        result=mod.enrich(current,later,"secret",no_fetch,self.ref,previous=prior)["france_table_crosscheck"]["independent_api"]
        self.assertTrue(result["cache_hit"])
        self.assertEqual(result["observed_at"],first["independent_api"]["observed_at"])
        self.assertEqual(result["checked_at"],later.isoformat())
        self.assertEqual((result["status"],result["matching_clubs"]),("disagrees",17))
        self.assertFalse(result["admission_use"])

    def test_failed_attempt_persists_through_stale_worklist(self):
        def fail(token):
            raise HTTPError(mod.SOURCE,429,token,{},None)
        mod.enrich(self.report,NOW,"secret",fail,self.ref)
        stale=mod.enrich({"status":"unavailable"},NOW,previous=self.report)
        self.assertIn("football_data_daily_cache",stale)
        def no_fetch(token):
            self.fail("failed daily attempt must not cause repeated requests")
        result=mod.enrich(self.report,NOW,"secret",no_fetch,self.ref,previous=stale)["france_table_crosscheck"]["independent_api"]
        self.assertEqual(result["reason"],"daily_attempt_consumed")
        self.assertTrue(result["cache_hit"])

    def test_new_paris_day_allows_new_attempt(self):
        self.enrich("secret")
        prior=copy.deepcopy(self.report)
        later=NOW+timedelta(hours=1)
        self.report["current_standings"]["as_of"]=later.isoformat()
        calls=[]
        def fetch(token):
            calls.append(token)
            return self.payload
        result=mod.enrich(self.report,later,"secret",fetch,self.ref,previous=prior)["france_table_crosscheck"]["independent_api"]
        self.assertEqual(calls,["secret"])
        self.assertFalse(result["cache_hit"])
        self.assertEqual(self.report["football_data_daily_cache"]["day"],"2026-12-28")


class EnglandStandingsCrosscheckTests(unittest.TestCase):
    def setUp(self):
        self.spec=mod.ENGLAND
        self.rows=[]
        self.table=[]
        for i,(name,aliases) in enumerate(self.spec.aliases.items()):
            wins=int(i<10)
            losses=1-wins
            vals=dict(played=1,wins=wins,draws=0,losses=losses,
                      goals_for=wins,goals_against=losses,goal_difference=wins-losses,
                      points=3*wins,administrative_delta=0)
            self.rows.append(dict(team_id=str(i),team_name=name,rank_min=1 if wins else 11,
                                  rank_max=10 if wins else 20,**vals))
            self.table.append({"position":i+1,"team":{"id":i+1,"name":aliases[0]},
                               **{field:vals[k] for k,field in zip(mod.FIELDS[:-1],mod.API_FIELDS)}})
        self.payload={"competition":{"code":"PL","type":"LEAGUE"},
            "season":{"startDate":"2026-08-21","endDate":"2027-06-06"},
            "standings":[{"type":"TOTAL","stage":"REGULAR_SEASON","group":"Premier League",
                          "table":self.table}]}
        self.row={"research_identity":{"league_id":self.spec.league,"season":"2026/2027",
            "home_team_id":"0","away_team_id":"19"},"missing":["stake"]}
        self.report={"status":"fresh","current_standings":{"as_of":NOW.isoformat(),
            "leagues":{self.spec.league:{"season":"2026/2027","standings":self.rows}}},
            "production_selections":0,"rows":[self.row]}

    def enrich(self,previous=None,fetch=None):
        return mod.enrich(self.report,NOW,"secret",fetch or (lambda token:self.payload),
                          previous=previous,spec=self.spec)[self.spec.report_key]["independent_api"]

    def test_exact_premier_league_roster(self):
        result=self.enrich()
        self.assertEqual((result["status"],result["matching_clubs"]),("agrees",20))
        self.assertEqual(result["source"],self.spec.source)
        self.assertFalse(result["admission_use"])
        self.assertNotIn("flashscore_reference",self.report[self.spec.report_key])
        self.assertNotIn("football_data_daily_cache",self.report)
        self.assertEqual(self.report["production_selections"],0)

    def test_wrong_competition_and_incomplete_roster(self):
        self.payload["competition"]["code"]="FL1"
        self.assertEqual(self.enrich()["reason"],"wrong_competition")
        self.payload["competition"]["code"]="PL"
        self.table.pop()
        self.assertEqual(self.enrich()["reason"],"incomplete_table")

    def test_independent_daily_cache(self):
        self.enrich()
        prior=copy.deepcopy(self.report)
        def no_fetch(token):
            self.fail("daily PL request must be cached")
        result=self.enrich(prior,no_fetch)
        self.assertTrue(result["cache_hit"])
        self.assertEqual(result["matching_clubs"],20)

    def test_provider_rate_limit_prevents_second_league_call(self):
        self.report[mod.FRANCE.cache_key]={"rate_limited":True,"day":NOW.date().isoformat()}
        def no_fetch(token):
            self.fail("must respect provider-wide HTTP 429")
        self.assertEqual(self.enrich(fetch=no_fetch)["reason"],"provider_daily_rate_limit")

    def test_ahead_reference_blocks_only_matching_league(self):
        home,away=self.table[0],self.table[-1]
        home.update(playedGames=2,won=2,points=6,goalsFor=2,goalDifference=2)
        away.update(playedGames=2,lost=2,goalsAgainst=2,goalDifference=-2)
        other=copy.deepcopy(self.row)
        other["research_identity"]["league_id"]=mod.LEAGUE
        self.report["rows"].append(other)
        result=self.enrich()
        self.assertEqual(result["status"],"disagrees")
        self.assertTrue(self.row["history_refresh_required"])
        self.assertIn("recent_history_refresh",self.row["missing"])
        self.assertNotIn("history_refresh_required",other)


class ExtendedStandingsCrosscheckTests(unittest.TestCase):
    def fixture(self,spec):
        rows=[]; table=[]
        for i,(name,aliases) in enumerate(spec.aliases.items()):
            wins=int(i<spec.size//2)
            losses=1-wins
            vals=dict(played=1,wins=wins,draws=0,losses=losses,
                      goals_for=wins,goals_against=losses,goal_difference=wins-losses,
                      points=3*wins,administrative_delta=0)
            rows.append(dict(team_id=str(i),team_name=name,rank_min=1 if wins else spec.size//2+1,
                             rank_max=spec.size//2 if wins else spec.size,**vals))
            table.append({"position":i+1,"team":{"id":i+1,"name":aliases[0]},
                          **{field:vals[k] for k,field in zip(mod.FIELDS[:-1],mod.API_FIELDS)}})
        payload={"competition":{"code":spec.code,"type":"LEAGUE"},
            "season":{"startDate":"2026-08-21","endDate":"2027-06-06"},
            "standings":[{"type":"TOTAL","stage":"REGULAR_SEASON","group":"Season table","table":table}]}
        report={"status":"fresh","current_standings":{"as_of":NOW.isoformat(),
            "leagues":{spec.league:{"season":"2026/2027","standings":rows}}},
            "production_selections":0,"rows":[]}
        return report,payload

    def test_four_more_exact_rosters_and_daily_cache(self):
        for spec in (mod.SPAIN,mod.GERMANY,mod.ITALY,mod.PORTUGAL):
            with self.subTest(spec=spec.code):
                report,payload=self.fixture(spec)
                result=mod.enrich(report,NOW,"secret",lambda token:payload,spec=spec)[spec.report_key]["independent_api"]
                self.assertEqual((result["status"],result["matching_clubs"]),("agrees",spec.size))
                self.assertFalse(result["admission_use"])
                prior=copy.deepcopy(report)
                def no_fetch(token):
                    self.fail("repeat request")
                result=mod.enrich(report,NOW,"secret",no_fetch,previous=prior,spec=spec)[spec.report_key]["independent_api"]
                self.assertTrue(result["cache_hit"])
                payload["standings"][0]["table"][0]["team"]["name"]="Unknown FC"
                self.assertEqual(mod.enrich(report,NOW,"secret",lambda token:payload,spec=spec)
                                 [spec.report_key]["independent_api"]["reason"],"unknown_or_ambiguous_club")

    def test_quota_exhausted_blocks_later_leagues_and_preserves_safe_metadata(self):
        from unittest.mock import patch
        report,payload=self.fixture(mod.SPAIN)
        def fetch(token,source,quota):
            quota.update({"X-RequestsAvailable":0,"X-RequestCounter-Reset":20})
            return payload
        with patch.object(mod,"fetch_api",side_effect=fetch):
            result=mod.enrich(report,NOW,"secret",spec=mod.SPAIN)[mod.SPAIN.report_key]["independent_api"]
        self.assertEqual(result["status"],"agrees")
        self.assertEqual(result["quota"]["X-RequestsAvailable"],0)
        self.assertTrue(report[mod.SPAIN.cache_key]["rate_limited"])
        later,_=self.fixture(mod.ITALY)
        def no_fetch(token):
            self.fail("provider budget exhausted")
        result=mod.enrich(later,NOW,"secret",no_fetch,previous=report,spec=mod.ITALY)[mod.ITALY.report_key]["independent_api"]
        self.assertEqual(result["reason"],"provider_daily_rate_limit")

    def test_only_safe_numeric_quota_headers_are_reported(self):
        from unittest.mock import patch, MagicMock
        _,payload=self.fixture(mod.GERMANY)
        response=MagicMock()
        response.geturl.return_value=mod.GERMANY.source
        response.headers.get_content_type.return_value="application/json"
        headers={"X-RequestsAvailable":"3","X-RequestCounter-Reset":"20","Retry-After":"secret"}
        response.headers.get.side_effect=headers.get
        response.read.return_value=json.dumps(payload).encode()
        with patch.object(mod,"build_opener") as opener:
            opener.return_value.open.return_value.__enter__.return_value=response
            quota={}
            self.assertEqual(mod.fetch_api("secret",mod.GERMANY.source,quota),payload)
        self.assertEqual(quota,{"X-RequestsAvailable":3,"X-RequestCounter-Reset":20})


    def test_bl1_competition_tie_preserves_reported_rank(self):
        report,payload=self.fixture(mod.GERMANY)
        table=payload["standings"][0]["table"]
        table[1]["position"]=1
        # The second club has equal points. The next club remains position 3.
        result=mod.enrich(report,NOW,"secret",lambda token:payload,spec=mod.GERMANY)[mod.GERMANY.report_key]["independent_api"]
        self.assertEqual((result["status"],result["matching_clubs"]),("agrees",18))
        self.assertEqual(report[mod.GERMANY.cache_key]["rows"][1]["rank"],1)
        prior=copy.deepcopy(report)
        def no_fetch(token):
            self.fail("cached tied ranks must not call API again")
        result=mod.enrich(report,NOW,"secret",no_fetch,previous=prior,spec=mod.GERMANY)[mod.GERMANY.report_key]["independent_api"]
        self.assertTrue(result["cache_hit"])
        self.assertEqual(result["matching_clubs"],18)

    def test_rank_gaps_and_unequal_points_ties_still_rejected(self):
        spec=mod.GERMANY
        for changes in ({1:1,2:2},{9:9},{1:3}):
            with self.subTest(changes=changes):
                report,payload=self.fixture(spec)
                table=payload["standings"][0]["table"]
                for index,position in changes.items():
                    table[index]["position"]=position
                result=mod.enrich(report,NOW,"secret",lambda token:payload,spec=spec)[spec.report_key]["independent_api"]
                self.assertEqual(result["reason"],"inconsistent_ranks")

    def test_unordered_transport_does_not_change_provider_ranks(self):
        report,payload=self.fixture(mod.GERMANY)
        payload["standings"][0]["table"].reverse()
        result=mod.enrich(report,NOW,"secret",lambda token:payload,spec=mod.GERMANY)[mod.GERMANY.report_key]["independent_api"]
        self.assertEqual((result["status"],result["matching_clubs"]),("agrees",18))

    def test_observed_bl1_rank_sequence(self):
        ranks=[1,2,3,4,5,6,7,8,9,9,11,12,13,14,15,16,17,18]
        points=[31,30,30,29,25,21,20,20,19,19,17,17,17,17,13,13,7,6]
        rows=[{"rank":rank,"points":point} for rank,point in zip(ranks,points)]
        self.assertEqual(mod.checked_ranks(rows,18),rows)


class APIFootballCrosscheckTests(unittest.TestCase):
    def fixture(self,spec):
        rows=[]; table=[]
        for i,(name,aliases) in enumerate(spec.aliases.items()):
            wins=int(i<spec.size//2); losses=1-wins
            vals=dict(played=1,wins=wins,draws=0,losses=losses,
                      goals_for=wins,goals_against=losses,goal_difference=wins-losses,
                      points=3*wins,administrative_delta=0)
            rows.append(dict(team_id=str(i),team_name=name,rank_min=1 if wins else spec.size//2+1,
                             rank_max=spec.size//2 if wins else spec.size,**vals))
            table.append({"league_id":spec.code,"country_name":spec.country,"league_name":spec.league_names[0],
                          "team_id":str(i+1),"team_name":aliases[0],"overall_league_position":str(i+1),
                          **{k:str(vals[f]) for k,f in zip(
                              ("overall_league_payed","overall_league_W","overall_league_D","overall_league_L",
                               "overall_league_GF","overall_league_GA","overall_league_PTS"),
                              ("played","wins","draws","losses","goals_for","goals_against","points"))}})
        row={"research_identity":{"league_id":spec.league,"season":"2026/2027",
            "home_team_id":"0","away_team_id":str(spec.size-1)},"missing":["stake"]}
        return {"status":"fresh","current_standings":{"as_of":NOW.isoformat(),
                "leagues":{spec.league:{"season":"2026/2027","standings":rows}}},"rows":[row],
                "production_selections":0},table

    def test_exact_roster_without_explicit_season_remains_diagnostic(self):
        for spec in mod.ALTERNATIVE_SPECS:
            with self.subTest(spec=spec.code):
                report,table=self.fixture(spec)
                result=mod.enrich(report,NOW,"secret",lambda token:table,spec=spec)[spec.report_key]["independent_api"]
                self.assertEqual((result["status"],result["matching_clubs"]),("agrees_season_unverified",spec.size))
                self.assertFalse(result["admission_use"])
                self.assertNotIn("secret",json.dumps(result))
                prior=copy.deepcopy(report)
                def no_fetch(token):
                    self.fail("daily alternative provider cache must be reused")
                result=mod.enrich(report,NOW,"secret",no_fetch,previous=prior,spec=spec)[spec.report_key]["independent_api"]
                self.assertTrue(result["cache_hit"])
                self.assertFalse(result["season_explicitly_verified"])

    def test_wrong_country_roster_or_season_rejected(self):
        for field,value,reason in (("country_name","Spain","wrong_competition"),
                ("team_name","Unmapped FC","unknown_or_ambiguous_club"),
                ("league_season","2025/2026","wrong_season")):
            with self.subTest(field=field):
                spec=mod.BELGIUM
                report,table=self.fixture(spec); table[0][field]=value
                result=mod.enrich(report,NOW,"secret",lambda token:table,spec=spec)[spec.report_key]["independent_api"]
                self.assertEqual(result["reason"],reason)

    def test_alternative_ahead_does_not_change_selection_or_history_gate(self):
        spec=mod.SWITZERLAND; report,table=self.fixture(spec)
        table[0].update(overall_league_payed="2",overall_league_W="2",overall_league_GF="2",overall_league_PTS="6")
        table[-1].update(overall_league_payed="2",overall_league_L="2",overall_league_GA="2")
        result=mod.enrich(report,NOW,"secret",lambda token:table,spec=spec)[spec.report_key]["independent_api"]
        self.assertEqual(result["status"],"disagrees_season_unverified")
        self.assertEqual(len(result["reference_ahead_clubs"]),2)
        self.assertEqual(report["rows"][0]["missing"],["stake"])
        self.assertNotIn("history_refresh_required",report["rows"][0])

    def test_provider_quotas_are_separate(self):
        spec=mod.BELGIUM; report,table=self.fixture(spec)
        report[mod.FRANCE.cache_key]={"rate_limited":True,"day":NOW.date().isoformat()}
        result=mod.enrich(report,NOW,"secret",lambda token:table,spec=spec)[spec.report_key]["independent_api"]
        self.assertEqual(result["matching_clubs"],18)
        report,table=self.fixture(mod.SWITZERLAND)
        report[mod.BELGIUM.cache_key]={"rate_limited":True,"day":NOW.date().isoformat()}
        def no_fetch(token):
            self.fail("must stop after provider rate limit")
        result=mod.enrich(report,NOW,"secret",no_fetch,spec=mod.SWITZERLAND)[mod.SWITZERLAND.report_key]["independent_api"]
        self.assertEqual(result["reason"],"provider_daily_rate_limit")
