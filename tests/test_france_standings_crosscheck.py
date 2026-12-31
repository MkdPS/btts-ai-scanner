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


    def test_authenticated_belgian_snapshot_2026_12_30(self):
        # Sanitized numeric snapshot and exact names from the one-off diagnostic.
        fixture=json.loads("""
{"local":{"season":"2026/2027","standings":[
{"team_id":"t_3pK6v1","team_name":"Union St.Gilloise","played":16,"wins":13,"draws":3,"losses":0,"goals_for":43,"goals_against":10,"points":42,"administrative_delta":0,"goal_difference":33,"rank_min":1,"rank_max":1},
{"team_id":"t_1mTmMO","team_name":"Club Brugge","played":16,"wins":11,"draws":3,"losses":2,"goals_for":39,"goals_against":18,"points":36,"administrative_delta":0,"goal_difference":21,"rank_min":2,"rank_max":2},
{"team_id":"t_2J5yFC","team_name":"Anderlecht","played":16,"wins":10,"draws":3,"losses":3,"goals_for":23,"goals_against":14,"points":32,"administrative_delta":-1,"goal_difference":9,"rank_min":3,"rank_max":4},
{"team_id":"t_3CeUfH","team_name":"Gent","played":16,"wins":10,"draws":2,"losses":4,"goals_for":28,"goals_against":15,"points":32,"administrative_delta":0,"goal_difference":13,"rank_min":3,"rank_max":4},
{"team_id":"t_3UiOcj","team_name":"Sporting Charleroi","played":16,"wins":9,"draws":3,"losses":4,"goals_for":32,"goals_against":23,"points":30,"administrative_delta":0,"goal_difference":9,"rank_min":5,"rank_max":5},
{"team_id":"t_3o2Gex","team_name":"Genk","played":16,"wins":6,"draws":4,"losses":6,"goals_for":27,"goals_against":23,"points":22,"administrative_delta":0,"goal_difference":4,"rank_min":6,"rank_max":6},
{"team_id":"t_0BmLrB","team_name":"SK Beveren","played":16,"wins":6,"draws":3,"losses":7,"goals_for":19,"goals_against":24,"points":21,"administrative_delta":0,"goal_difference":-5,"rank_min":7,"rank_max":9},
{"team_id":"t_0xsWjs","team_name":"Standard Liège","played":16,"wins":6,"draws":3,"losses":7,"goals_for":25,"goals_against":27,"points":21,"administrative_delta":0,"goal_difference":-2,"rank_min":7,"rank_max":9},
{"team_id":"t_2Ylrj9","team_name":"Lommel","played":16,"wins":5,"draws":6,"losses":5,"goals_for":21,"goals_against":20,"points":21,"administrative_delta":0,"goal_difference":1,"rank_min":7,"rank_max":9},
{"team_id":"t_0n3xxl","team_name":"Zulte Waregem","played":16,"wins":5,"draws":4,"losses":7,"goals_for":24,"goals_against":29,"points":19,"administrative_delta":0,"goal_difference":-5,"rank_min":10,"rank_max":11},
{"team_id":"t_4GqgXb","team_name":"Cercle Brugge","played":16,"wins":5,"draws":4,"losses":7,"goals_for":22,"goals_against":29,"points":19,"administrative_delta":0,"goal_difference":-7,"rank_min":10,"rank_max":11},
{"team_id":"t_0wF6Y2","team_name":"Westerlo","played":16,"wins":5,"draws":3,"losses":8,"goals_for":30,"goals_against":37,"points":18,"administrative_delta":0,"goal_difference":-7,"rank_min":12,"rank_max":13},
{"team_id":"t_11R95l","team_name":"St.Truiden","played":16,"wins":4,"draws":6,"losses":6,"goals_for":36,"goals_against":32,"points":18,"administrative_delta":0,"goal_difference":4,"rank_min":12,"rank_max":13},
{"team_id":"t_3rAYPk","team_name":"OH Leuven","played":16,"wins":4,"draws":5,"losses":7,"goals_for":16,"goals_against":21,"points":17,"administrative_delta":0,"goal_difference":-5,"rank_min":14,"rank_max":14},
{"team_id":"t_0E5vxj","team_name":"Royal Antwerp","played":16,"wins":4,"draws":4,"losses":8,"goals_for":23,"goals_against":32,"points":16,"administrative_delta":0,"goal_difference":-9,"rank_min":15,"rank_max":16},
{"team_id":"t_3HWU9N","team_name":"KV Mechelen","played":16,"wins":4,"draws":4,"losses":8,"goals_for":18,"goals_against":34,"points":16,"administrative_delta":0,"goal_difference":-16,"rank_min":15,"rank_max":16},
{"team_id":"t_1vesUg","team_name":"RAAL La Louvière","played":16,"wins":3,"draws":3,"losses":10,"goals_for":20,"goals_against":33,"points":12,"administrative_delta":0,"goal_difference":-13,"rank_min":17,"rank_max":17},
{"team_id":"t_3F5Qx8","team_name":"Kortrijk","played":16,"wins":1,"draws":3,"losses":12,"goals_for":8,"goals_against":33,"points":6,"administrative_delta":0,"goal_difference":-25,"rank_min":18,"rank_max":18}
]},"api":[
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":3,"overall_league_GA":10,"overall_league_GF":43,"overall_league_L":0,"overall_league_PTS":42,"overall_league_W":13,"overall_league_payed":16,"overall_league_position":1,"team_id":1373,"team_name":"Royale Union SG"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":3,"overall_league_GA":18,"overall_league_GF":39,"overall_league_L":2,"overall_league_PTS":36,"overall_league_W":11,"overall_league_payed":16,"overall_league_position":2,"team_id":94,"team_name":"Club Brugge KV"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":2,"overall_league_GA":15,"overall_league_GF":28,"overall_league_L":4,"overall_league_PTS":32,"overall_league_W":10,"overall_league_payed":16,"overall_league_position":3,"team_id":109,"team_name":"Gent"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":3,"overall_league_GA":14,"overall_league_GF":23,"overall_league_L":3,"overall_league_PTS":32,"overall_league_W":10,"overall_league_payed":16,"overall_league_position":4,"team_id":1361,"team_name":"Anderlecht"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":3,"overall_league_GA":23,"overall_league_GF":32,"overall_league_L":4,"overall_league_PTS":30,"overall_league_W":9,"overall_league_payed":16,"overall_league_position":5,"team_id":173,"team_name":"Charleroi"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":4,"overall_league_GA":23,"overall_league_GF":27,"overall_league_L":6,"overall_league_PTS":22,"overall_league_W":6,"overall_league_payed":16,"overall_league_position":6,"team_id":1359,"team_name":"Genk"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":3,"overall_league_GA":27,"overall_league_GF":25,"overall_league_L":7,"overall_league_PTS":21,"overall_league_W":6,"overall_league_payed":16,"overall_league_position":7,"team_id":148,"team_name":"St. Liege"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":3,"overall_league_GA":24,"overall_league_GF":19,"overall_league_L":7,"overall_league_PTS":21,"overall_league_W":6,"overall_league_payed":16,"overall_league_position":8,"team_id":1371,"team_name":"Beveren"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":6,"overall_league_GA":20,"overall_league_GF":21,"overall_league_L":5,"overall_league_PTS":21,"overall_league_W":5,"overall_league_payed":16,"overall_league_position":9,"team_id":1377,"team_name":"Lommel SK"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":4,"overall_league_GA":29,"overall_league_GF":24,"overall_league_L":7,"overall_league_PTS":19,"overall_league_W":5,"overall_league_payed":16,"overall_league_position":10,"team_id":1364,"team_name":"Waregem"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":4,"overall_league_GA":29,"overall_league_GF":22,"overall_league_L":7,"overall_league_PTS":19,"overall_league_W":5,"overall_league_payed":16,"overall_league_position":11,"team_id":1370,"team_name":"Cercle Brugge KSV"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":3,"overall_league_GA":37,"overall_league_GF":30,"overall_league_L":8,"overall_league_PTS":18,"overall_league_W":5,"overall_league_payed":16,"overall_league_position":12,"team_id":1379,"team_name":"Westerlo"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":6,"overall_league_GA":32,"overall_league_GF":36,"overall_league_L":6,"overall_league_PTS":18,"overall_league_W":4,"overall_league_payed":16,"overall_league_position":13,"team_id":1368,"team_name":"St. Truiden"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":5,"overall_league_GA":21,"overall_league_GF":16,"overall_league_L":7,"overall_league_PTS":17,"overall_league_W":4,"overall_league_payed":16,"overall_league_position":14,"team_id":1362,"team_name":"Leuven"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":4,"overall_league_GA":32,"overall_league_GF":23,"overall_league_L":8,"overall_league_PTS":16,"overall_league_W":4,"overall_league_payed":16,"overall_league_position":15,"team_id":165,"team_name":"Antwerp"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":4,"overall_league_GA":34,"overall_league_GF":18,"overall_league_L":8,"overall_league_PTS":16,"overall_league_W":4,"overall_league_payed":16,"overall_league_position":16,"team_id":1365,"team_name":"KV Mechelen"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":3,"overall_league_GA":33,"overall_league_GF":20,"overall_league_L":10,"overall_league_PTS":12,"overall_league_W":3,"overall_league_payed":16,"overall_league_position":17,"team_id":1372,"team_name":"RAAL La Louviere"},
{"country_name":"Belgium","league_id":63,"league_name":"First Division A","league_season":null,"overall_league_D":3,"overall_league_GA":33,"overall_league_GF":8,"overall_league_L":12,"overall_league_PTS":6,"overall_league_W":1,"overall_league_payed":16,"overall_league_position":18,"team_id":1367,"team_name":"Kortrijk"}
]}
""")
        rows,explicit=mod.parse_apifootball(fixture["api"],fixture["local"],mod.BELGIUM)
        self.assertFalse(explicit)
        check=mod.compare(fixture["local"]["standings"],rows,18)
        self.assertEqual(check["matching_clubs"],18)
        self.assertEqual(check["differences"],[])
        wrong=copy.deepcopy(fixture["api"])
        wrong[0]["team_id"]=999999
        with self.assertRaisesRegex(mod.ValidationFailure,"unknown_or_ambiguous_club"):
            mod.parse_apifootball(wrong,fixture["local"],mod.BELGIUM)


class SportmonksDenmarkTests(unittest.TestCase):
    def setUp(self):
        # Reviewed local archive snapshot from 2026-12-30; API rows below are
        # deliberately synthetic parser fixtures, not a live provider result.
        self.local=json.loads(r'''{"season":"2026/2027","standings":[{"team_id":"t_0b9L5I","team_name":"FC Midtjylland","rank_min":1,"rank_max":1,"played":17,"wins":11,"draws":6,"losses":0,"goals_for":34,"goals_against":18,"goal_difference":16,"points":39,"administrative_delta":0},{"team_id":"t_4eCFHQ","team_name":"FC København","rank_min":2,"rank_max":2,"played":17,"wins":10,"draws":4,"losses":3,"goals_for":31,"goals_against":19,"goal_difference":12,"points":34,"administrative_delta":0},{"team_id":"t_4eVDVk","team_name":"Viborg","rank_min":3,"rank_max":3,"played":17,"wins":10,"draws":3,"losses":4,"goals_for":28,"goals_against":15,"goal_difference":13,"points":33,"administrative_delta":0},{"team_id":"t_4L4qT5","team_name":"Nordsjælland","rank_min":4,"rank_max":4,"played":17,"wins":7,"draws":6,"losses":4,"goals_for":32,"goals_against":20,"goal_difference":12,"points":27,"administrative_delta":0},{"team_id":"t_0CWBdu","team_name":"OB","rank_min":5,"rank_max":6,"played":17,"wins":6,"draws":6,"losses":5,"goals_for":22,"goals_against":23,"goal_difference":-1,"points":24,"administrative_delta":0},{"team_id":"t_4Mrl3A","team_name":"Brøndby IF","rank_min":5,"rank_max":6,"played":17,"wins":7,"draws":3,"losses":7,"goals_for":26,"goals_against":26,"goal_difference":0,"points":24,"administrative_delta":0},{"team_id":"t_0rrO78","team_name":"AGF","rank_min":7,"rank_max":7,"played":17,"wins":5,"draws":7,"losses":5,"goals_for":26,"goals_against":24,"goal_difference":2,"points":22,"administrative_delta":0},{"team_id":"t_4POeZG","team_name":"AC Horsens","rank_min":8,"rank_max":8,"played":17,"wins":5,"draws":5,"losses":7,"goals_for":28,"goals_against":27,"goal_difference":1,"points":20,"administrative_delta":0},{"team_id":"t_4EBz7e","team_name":"Randers FC","rank_min":9,"rank_max":9,"played":17,"wins":4,"draws":4,"losses":9,"goals_for":17,"goals_against":29,"goal_difference":-12,"points":16,"administrative_delta":0},{"team_id":"t_3rFzZU","team_name":"Silkeborg","rank_min":10,"rank_max":10,"played":17,"wins":3,"draws":6,"losses":8,"goals_for":20,"goals_against":33,"goal_difference":-13,"points":15,"administrative_delta":0},{"team_id":"t_0tDIZ5","team_name":"Lyngby","rank_min":11,"rank_max":11,"played":17,"wins":2,"draws":6,"losses":9,"goals_for":22,"goals_against":35,"goal_difference":-13,"points":12,"administrative_delta":0},{"team_id":"t_3W62M7","team_name":"Sønderjyske","rank_min":12,"rank_max":12,"played":17,"wins":2,"draws":4,"losses":11,"goals_for":21,"goals_against":38,"goal_difference":-17,"points":10,"administrative_delta":0}]}''')
        self.spec=mod.DENMARK
        data=[]
        for i,row in enumerate(self.local["standings"],1):
            data.append({"id":100+i,"participant_id":i,"sport_id":1,"league_id":271,
                "season_id":27897,"stage_id":42,"group_id":None,"position":i,
                "points":row["points"],"participant":{"id":i,"name":self.spec.aliases[row["team_name"]][-1]},
                "details":[{"standing_id":100+i,"type_id":k,"value":row[field]}
                           for k,field in mod.SM_FIELDS.items()]})
        self.payload={"data":data,"pagination":{"has_more":False}}
        self.report={"status":"fresh","current_standings":{"as_of":NOW.isoformat(),
            "leagues":{self.spec.league:self.local}},"rows":[],"production_selections":0}

    def enrich(self, previous=None, fetch=None):
        return mod.enrich(self.report,NOW,"secret",fetch or (lambda _:self.payload),
                          previous=previous,spec=self.spec)[self.spec.report_key]["independent_api"]

    def test_explicit_season_full_table_and_cache(self):
        result=self.enrich()
        self.assertEqual((result["status"],result["matching_clubs"]),("agrees",12))
        self.assertTrue(result["season_explicitly_verified"])
        self.assertFalse(result["admission_use"])
        self.assertNotIn("secret",json.dumps(self.report))
        previous=copy.deepcopy(self.report)
        self.report.pop(self.spec.cache_key)
        result=self.enrich(previous,lambda _:self.fail("daily cache must be reused"))
        self.assertTrue(result["cache_hit"])
        self.assertTrue(result["season_explicitly_verified"])
        self.assertEqual(result["matching_clubs"],12)

    def test_lyngby_full_name_requires_reviewed_id_pair(self):
        row=self.payload["data"][10]
        row["participant_id"]=2650
        row["participant"]={"id":2650,"name":"Lyngby Boldklub"}
        rows,explicit=mod.parse_sportmonks(self.payload,self.local,self.spec)
        self.assertTrue(explicit)
        self.assertEqual(mod.compare(self.local["standings"],rows,12)["matching_clubs"],12)
        self.assertEqual(mod.sportmonks_unmatched(self.payload,self.local,self.spec,"secret"),[])
        for mutation in ("provider_id","archive_id"):
            payload=copy.deepcopy(self.payload)
            local=copy.deepcopy(self.local)
            if mutation=="provider_id":
                payload["data"][10]["participant_id"]=2651
                payload["data"][10]["participant"]["id"]=2651
            else:
                local["standings"][10]["team_id"]="other_archive_team"
            with self.subTest(mutation=mutation):
                with self.assertRaisesRegex(mod.ValidationFailure,"unknown_or_ambiguous_club"):
                    mod.parse_sportmonks(payload,local,self.spec)
                self.assertEqual(len(mod.sportmonks_unmatched(payload,local,self.spec,"secret")),1)

    def test_wrong_season_group_or_stage_rejected(self):
        for field,value,reason in (("season_id",1,"wrong_season"),
                                  ("group_id",1,"ambiguous_total"),
                                  ("stage_id",43,"ambiguous_total"),
                                  ("league_id",999,"wrong_competition")):
            with self.subTest(field=field):
                payload=copy.deepcopy(self.payload)
                payload["data"][0][field]=value
                with self.assertRaisesRegex(mod.ValidationFailure,reason):
                    mod.parse_sportmonks(payload,self.local,self.spec)

    def test_duplicate_invalid_or_missing_detail_rejected(self):
        for mutation in ("duplicate","missing","wrong_standing","wrong_total"):
            with self.subTest(mutation=mutation):
                payload=copy.deepcopy(self.payload)
                row=payload["data"][0]
                details=row["details"]
                if mutation=="duplicate":
                    details.append(copy.deepcopy(details[0]))
                elif mutation=="missing":
                    details.pop()
                elif mutation=="wrong_standing":
                    details[0]["standing_id"]=0
                else:
                    details.append({"standing_id":row["id"],"type_id":187,"value":999})
                with self.assertRaisesRegex(mod.ValidationFailure,"invalid_details"):
                    mod.parse_sportmonks(payload,self.local,self.spec)

    def test_unknown_club_incomplete_pagination_or_duplicate_rejected(self):
        for mutation,reason in (("unknown","unknown_or_ambiguous_club"),
                                ("pagination","incomplete_table"),
                                ("duplicate","duplicate_api_team")):
            with self.subTest(mutation=mutation):
                payload=copy.deepcopy(self.payload)
                if mutation=="unknown":
                    payload["data"][0]["participant"]["name"]="unreviewed club"
                elif mutation=="pagination":
                    payload["pagination"]["has_more"]=True
                else:
                    payload["data"][1]["participant_id"]=1
                    payload["data"][1]["participant"]["id"]=1
                with self.assertRaisesRegex(mod.ValidationFailure,reason):
                    mod.parse_sportmonks(payload,self.local,self.spec)

    def test_failed_attempt_not_retried_same_day(self):
        self.payload["data"].pop()
        self.assertEqual(self.enrich()["status"],"unavailable")
        previous=copy.deepcopy(self.report)
        self.report.pop(self.spec.cache_key)
        result=self.enrich(previous,lambda _:self.fail("failed daily attempt must be reused"))
        self.assertEqual(result["reason"],"daily_attempt_consumed")


    def test_unknown_club_identity_saved_and_replayed_without_refetch(self):
        self.payload["data"][0]["participant"]["name"]="Unmapped Danish FC"
        self.payload["data"][1]["participant"]["name"]="secret"
        result=self.enrich()
        self.assertEqual(result["reason"],"unknown_or_ambiguous_club")
        self.assertEqual(result["unmatched_clubs"],[{"provider_id":1,"name":"Unmapped Danish FC"},{"provider_id":2}])
        previous=copy.deepcopy(self.report)
        self.report.pop(self.spec.cache_key)
        cached=self.enrich(previous,lambda _:self.fail("no second daily request"))
        self.assertEqual(cached["reason"],"daily_attempt_consumed")
        self.assertEqual(cached["previous_failure"]["reason"],"unknown_or_ambiguous_club")
        self.assertEqual(cached["previous_failure"]["unmatched_clubs"],result["unmatched_clubs"])
        self.assertNotIn("secret",json.dumps(previous))

    def test_invalid_cached_failure_metadata_is_not_replayed(self):
        self.assertIsNone(mod.cached_failure({"stage":"parse","reason":["unexpected"]},"secret"))
        self.assertEqual(mod.cached_failure({"stage":"parse","reason":"unknown_or_ambiguous_club",
            "unmatched_clubs":[{"provider_id":3,"name":"https://example.org?token=secret"}]},"secret"),
            {"stage":"parse","reason":"unknown_or_ambiguous_club","unmatched_clubs":[{"provider_id":3}]})


class NetherlandsDailyCrosscheckTests(unittest.TestCase):
    def test_full_archive_fixture_and_daily_reuse(self):
        # Local archive snapshot; provider-format payload is synthetic.
        local=json.loads(r'''{"season":"2026/2027","standings":[{"team_id":"t_1jOgDP","team_name":"PSV Eindhoven","rank_min":1,"rank_max":1,"played":17,"wins":13,"draws":2,"losses":2,"goals_for":55,"goals_against":18,"goal_difference":37,"points":41,"administrative_delta":0},{"team_id":"t_3t08JG","team_name":"Ajax","rank_min":2,"rank_max":2,"played":17,"wins":10,"draws":6,"losses":1,"goals_for":42,"goals_against":17,"goal_difference":25,"points":36,"administrative_delta":0},{"team_id":"t_4OA2eZ","team_name":"SC Heerenveen","rank_min":3,"rank_max":3,"played":17,"wins":10,"draws":4,"losses":3,"goals_for":34,"goals_against":19,"goal_difference":15,"points":34,"administrative_delta":0},{"team_id":"t_0Q0ym3","team_name":"FC Twente","rank_min":4,"rank_max":4,"played":16,"wins":10,"draws":3,"losses":3,"goals_for":39,"goals_against":17,"goal_difference":22,"points":33,"administrative_delta":0},{"team_id":"t_1cDwJb","team_name":"AZ Alkmaar","rank_min":5,"rank_max":5,"played":17,"wins":9,"draws":3,"losses":5,"goals_for":34,"goals_against":22,"goal_difference":12,"points":30,"administrative_delta":0},{"team_id":"t_4KvHFN","team_name":"Feyenoord","rank_min":6,"rank_max":6,"played":17,"wins":7,"draws":5,"losses":5,"goals_for":45,"goals_against":32,"goal_difference":13,"points":26,"administrative_delta":0},{"team_id":"t_4CovDc","team_name":"Fortuna Sittard","rank_min":7,"rank_max":7,"played":17,"wins":6,"draws":6,"losses":5,"goals_for":23,"goals_against":25,"goal_difference":-2,"points":24,"administrative_delta":0},{"team_id":"t_0XuoVw","team_name":"FC Groningen","rank_min":8,"rank_max":9,"played":17,"wins":6,"draws":5,"losses":6,"goals_for":40,"goals_against":39,"goal_difference":1,"points":23,"administrative_delta":0},{"team_id":"t_20mGQ4","team_name":"NEC Nijmegen","rank_min":8,"rank_max":9,"played":17,"wins":6,"draws":5,"losses":6,"goals_for":28,"goals_against":26,"goal_difference":2,"points":23,"administrative_delta":0},{"team_id":"t_0maIeN","team_name":"Go Ahead Eagles","rank_min":10,"rank_max":10,"played":17,"wins":5,"draws":6,"losses":6,"goals_for":27,"goals_against":37,"goal_difference":-10,"points":21,"administrative_delta":0},{"team_id":"t_0YKcf0","team_name":"Excelsior","rank_min":11,"rank_max":11,"played":16,"wins":6,"draws":2,"losses":8,"goals_for":23,"goals_against":34,"goal_difference":-11,"points":20,"administrative_delta":0},{"team_id":"t_0oYO4I","team_name":"FC Utrecht","rank_min":12,"rank_max":13,"played":17,"wins":5,"draws":4,"losses":8,"goals_for":28,"goals_against":44,"goal_difference":-16,"points":19,"administrative_delta":0},{"team_id":"t_0xzKwf","team_name":"Cambuur","rank_min":12,"rank_max":13,"played":17,"wins":5,"draws":4,"losses":8,"goals_for":33,"goals_against":37,"goal_difference":-4,"points":19,"administrative_delta":0},{"team_id":"t_0IKBux","team_name":"PEC Zwolle","rank_min":14,"rank_max":14,"played":17,"wins":4,"draws":5,"losses":8,"goals_for":17,"goals_against":29,"goal_difference":-12,"points":17,"administrative_delta":0},{"team_id":"t_2SrGqX","team_name":"Sparta Rotterdam","rank_min":15,"rank_max":15,"played":16,"wins":4,"draws":4,"losses":8,"goals_for":26,"goals_against":40,"goal_difference":-14,"points":16,"administrative_delta":0},{"team_id":"t_0OrDTY","team_name":"Telstar","rank_min":16,"rank_max":16,"played":17,"wins":3,"draws":5,"losses":9,"goals_for":23,"goals_against":34,"goal_difference":-11,"points":14,"administrative_delta":0},{"team_id":"t_0aaGiw","team_name":"ADO Den Haag","rank_min":17,"rank_max":17,"played":16,"wins":2,"draws":4,"losses":10,"goals_for":19,"goals_against":35,"goal_difference":-16,"points":10,"administrative_delta":0},{"team_id":"t_0Y6Ely","team_name":"Willem II","rank_min":18,"rank_max":18,"played":17,"wins":1,"draws":5,"losses":11,"goals_for":14,"goals_against":45,"goal_difference":-31,"points":8,"administrative_delta":0}]}''')
        spec=mod.NETHERLANDS
        self.assertEqual(spec.source,"https://api.football-data.org/v4/competitions/DED/standings")
        payload={"competition":{"code":"DED","type":"LEAGUE"},
            "season":{"startDate":"2026-08-01","endDate":"2027-06-01"},
            "standings":[{"type":"TOTAL","group":None,"table":[
                {"position":i,"team":{"id":i,"name":spec.aliases[r["team_name"]][0]},
                 **{field:r[k] for k,field in zip(mod.FIELDS[:-1],mod.API_FIELDS)}}
                for i,r in enumerate(local["standings"],1)]}]}
        report={"status":"fresh","current_standings":{"as_of":NOW.isoformat(),
            "leagues":{spec.league:local}},"rows":[]}
        result=mod.enrich(report,NOW,"test-token",lambda _:payload,spec=spec)[spec.report_key]["independent_api"]
        self.assertEqual((result["status"],result["matching_clubs"]),("agrees",18))
        self.assertFalse(result["admission_use"])
        previous=copy.deepcopy(report)
        result=mod.enrich(report,NOW,"test-token",lambda _:self.fail("duplicate daily call"),
                          previous=previous,spec=spec)[spec.report_key]["independent_api"]
        self.assertTrue(result["cache_hit"])
        self.assertEqual(result["matching_clubs"],18)


class ChampionshipDailyCrosscheckTests(unittest.TestCase):
    def setUp(self):
        # Actual local archive from 2026-12-30; synthetic provider-format rows.
        self.local=json.loads(r'''{"season":"2026/2027","standings":[{"team_id":"t_2LAIkv","team_name":"Middlesbrough","rank_min":1,"rank_max":1,"played":24,"wins":14,"draws":6,"losses":4,"goals_for":44,"goals_against":27,"goal_difference":17,"points":48,"administrative_delta":0},{"team_id":"t_1EHNP6","team_name":"Stoke City","rank_min":2,"rank_max":2,"played":24,"wins":14,"draws":3,"losses":7,"goals_for":36,"goals_against":27,"goal_difference":9,"points":45,"administrative_delta":0},{"team_id":"t_18kSmS","team_name":"Wolverhampton Wanderers","rank_min":3,"rank_max":3,"played":24,"wins":12,"draws":8,"losses":4,"goals_for":40,"goals_against":26,"goal_difference":14,"points":44,"administrative_delta":0},{"team_id":"t_2GnleH","team_name":"West Bromwich Albion","rank_min":4,"rank_max":4,"played":24,"wins":12,"draws":7,"losses":5,"goals_for":34,"goals_against":26,"goal_difference":8,"points":43,"administrative_delta":0},{"team_id":"t_3RXU7k","team_name":"Birmingham City","rank_min":5,"rank_max":6,"played":24,"wins":11,"draws":6,"losses":7,"goals_for":42,"goals_against":30,"goal_difference":12,"points":39,"administrative_delta":0},{"team_id":"t_4YyS8J","team_name":"Southampton","rank_min":5,"rank_max":6,"played":24,"wins":11,"draws":6,"losses":7,"goals_for":41,"goals_against":32,"goal_difference":9,"points":39,"administrative_delta":0},{"team_id":"t_4LT5Yy","team_name":"West Ham United","rank_min":7,"rank_max":7,"played":24,"wins":10,"draws":8,"losses":6,"goals_for":48,"goals_against":29,"goal_difference":19,"points":38,"administrative_delta":0},{"team_id":"t_2SNuEh","team_name":"Swansea City","rank_min":8,"rank_max":8,"played":24,"wins":10,"draws":7,"losses":7,"goals_for":39,"goals_against":32,"goal_difference":7,"points":37,"administrative_delta":0},{"team_id":"t_17wRA8","team_name":"Sheffield United","rank_min":9,"rank_max":10,"played":24,"wins":9,"draws":9,"losses":6,"goals_for":36,"goals_against":28,"goal_difference":8,"points":36,"administrative_delta":0},{"team_id":"t_45x9GW","team_name":"Norwich City","rank_min":9,"rank_max":10,"played":24,"wins":10,"draws":6,"losses":8,"goals_for":46,"goals_against":34,"goal_difference":12,"points":36,"administrative_delta":0},{"team_id":"t_1YgWVR","team_name":"Wrexham","rank_min":11,"rank_max":11,"played":24,"wins":9,"draws":8,"losses":7,"goals_for":28,"goals_against":26,"goal_difference":2,"points":35,"administrative_delta":0},{"team_id":"t_19qFjE","team_name":"Queens Park Rangers","rank_min":12,"rank_max":12,"played":24,"wins":8,"draws":10,"losses":6,"goals_for":34,"goals_against":29,"goal_difference":5,"points":34,"administrative_delta":0},{"team_id":"t_3x7xvo","team_name":"Bolton Wanderers","rank_min":13,"rank_max":13,"played":24,"wins":10,"draws":3,"losses":11,"goals_for":38,"goals_against":44,"goal_difference":-6,"points":33,"administrative_delta":0},{"team_id":"t_1xlP0n","team_name":"Blackburn Rovers","rank_min":14,"rank_max":14,"played":24,"wins":9,"draws":5,"losses":10,"goals_for":32,"goals_against":36,"goal_difference":-4,"points":32,"administrative_delta":0},{"team_id":"t_1RYJBe","team_name":"Cardiff City","rank_min":15,"rank_max":15,"played":24,"wins":8,"draws":7,"losses":9,"goals_for":44,"goals_against":45,"goal_difference":-1,"points":31,"administrative_delta":0},{"team_id":"t_107Djm","team_name":"Portsmouth","rank_min":16,"rank_max":17,"played":24,"wins":8,"draws":6,"losses":10,"goals_for":29,"goals_against":32,"goal_difference":-3,"points":30,"administrative_delta":0},{"team_id":"t_4KTkpO","team_name":"Millwall","rank_min":16,"rank_max":17,"played":24,"wins":8,"draws":6,"losses":10,"goals_for":35,"goals_against":38,"goal_difference":-3,"points":30,"administrative_delta":0},{"team_id":"t_2JTPLO","team_name":"Charlton Athletic","rank_min":18,"rank_max":18,"played":24,"wins":7,"draws":7,"losses":10,"goals_for":24,"goals_against":33,"goal_difference":-9,"points":28,"administrative_delta":0},{"team_id":"t_23E4u0","team_name":"Lincoln City","rank_min":19,"rank_max":20,"played":24,"wins":5,"draws":7,"losses":12,"goals_for":22,"goals_against":38,"goal_difference":-16,"points":22,"administrative_delta":0},{"team_id":"t_35ZYcd","team_name":"Watford","rank_min":19,"rank_max":20,"played":24,"wins":5,"draws":7,"losses":12,"goals_for":26,"goals_against":42,"goal_difference":-16,"points":22,"administrative_delta":0},{"team_id":"t_0S9tP7","team_name":"Derby County","rank_min":21,"rank_max":21,"played":24,"wins":4,"draws":9,"losses":11,"goals_for":23,"goals_against":40,"goal_difference":-17,"points":21,"administrative_delta":0},{"team_id":"t_0VMURm","team_name":"Burnley","rank_min":22,"rank_max":23,"played":24,"wins":3,"draws":11,"losses":10,"goals_for":32,"goals_against":45,"goal_difference":-13,"points":20,"administrative_delta":0},{"team_id":"t_4ACpEL","team_name":"Bristol City","rank_min":22,"rank_max":23,"played":24,"wins":5,"draws":5,"losses":14,"goals_for":21,"goals_against":45,"goal_difference":-24,"points":20,"administrative_delta":0},{"team_id":"t_3KJoux","team_name":"Preston North End","rank_min":24,"rank_max":24,"played":24,"wins":4,"draws":7,"losses":13,"goals_for":29,"goals_against":39,"goal_difference":-10,"points":19,"administrative_delta":0}]}''')
        self.spec=mod.CHAMPIONSHIP
        self.payload={"competition":{"code":"ELC","type":"LEAGUE"},
            "season":{"startDate":"2026-08-01","endDate":"2027-06-01"},
            "standings":[{"type":"TOTAL","group":None,"table":[
                {"position":i,"team":{"id":i,"name":self.spec.aliases[r["team_name"]][0]},
                 **{field:r[k] for k,field in zip(mod.FIELDS[:-1],mod.API_FIELDS)}}
                for i,r in enumerate(self.local["standings"],1)]}]}
        self.report={"status":"fresh","current_standings":{"as_of":NOW.isoformat(),
            "leagues":{self.spec.league:self.local}},"rows":[],"production_selections":0}

    def enrich(self, previous=None, fetch=None):
        return mod.enrich(self.report,NOW,"token",fetch or (lambda _:self.payload),
                          previous=previous,spec=self.spec)[self.spec.report_key]["independent_api"]

    def test_exact_24_club_roster_and_cache(self):
        self.assertEqual(self.spec.source,"https://api.football-data.org/v4/competitions/ELC/standings")
        result=self.enrich()
        self.assertEqual((result["status"],result["matching_clubs"]),("agrees",24))
        self.assertTrue(result["season_explicitly_verified"])
        self.assertFalse(result["admission_use"])
        self.assertEqual(self.report["production_selections"],0)
        cached=self.enrich(copy.deepcopy(self.report),lambda _:self.fail("no duplicate daily request"))
        self.assertTrue(cached["cache_hit"])
        self.assertEqual(cached["matching_clubs"],24)

    def test_wrong_competition_and_missing_club_fail_closed(self):
        self.payload["competition"]["code"]="PL"
        self.assertEqual(self.enrich()["reason"],"wrong_competition")
        self.payload["competition"]["code"]="ELC"
        self.payload["standings"][0]["table"].pop()
        self.assertEqual(self.enrich()["reason"],"incomplete_table")
