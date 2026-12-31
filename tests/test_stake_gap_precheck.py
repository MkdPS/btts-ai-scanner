"""Independent gap triage: never convert points alone into an admitted stake."""
import copy
import json
import unittest
from datetime import datetime, timedelta, timezone
from experiments.academy import stake_gap_precheck as mod
from experiments.academy import france_standings_crosscheck as crosscheck
from experiments.academy import admission_v3

NOW=datetime(2026,12,31,9,tzinfo=timezone.utc)
SEASON="2026/2027"


def candidate(league,ids,target,other,method="team_goal"):
    return dict(match_id="m_demo",method=method,division=1,side="home",
        kickoff_datetime_utc=(NOW+timedelta(days=2)).isoformat(),
        research_identity=dict(league_id=league,season=SEASON,home_team_id=target,away_team_id=other),
        context_roster_ids=ids,missing=["stake"],structural_admission=False)


def france_report(deduction=False):
    reference=json.loads(crosscheck.REFERENCE.read_text())
    rows=[dict(v,rank_min=v["rank"],rank_max=v["rank"]) for v in reference["rows"]]
    api_rows=copy.deepcopy(reference["rows"])
    local=dict(season=SEASON,division=1,standings=rows)
    if deduction:
        api_rows[1].update(points=27,administrative_delta=0)
        local["administrative_adjustments"]=[dict(league_id=crosscheck.LEAGUE,season=SEASON,
            team_id=rows[1]["team_id"],status="effective",points_delta=-1,effective_date="2026-12-17",
            reviewed_date="2026-12-27",sources=["https://www.lfp.fr/article/decision-de-la-commission-de-controle-des-clubs-professionnels-du-17-12-2026"])]
    check=crosscheck.compare(rows,api_rows)
    check.update(crosscheck.classify_differences(check,local,NOW))
    check.update(source=crosscheck.SOURCE,observed_at=NOW.isoformat(),season_explicitly_verified=True,
                 status="disagrees" if deduction else "agrees")
    ids=[v["team_id"] for v in rows]
    return dict(status="fresh",rows=[candidate(crosscheck.LEAGUE,ids,ids[4],ids[10])],
        current_standings=dict(status="reconstructed",as_of=NOW.isoformat(),leagues={crosscheck.LEAGUE:local}),
        france_table_crosscheck=dict(independent_api=check),
        football_data_daily_cache=dict(day="2026-12-31",season=SEASON,season_explicitly_verified=True,
                                      observed_at=NOW.isoformat(),rows=api_rows))


def scotland_report():
    league=mod.spfl.LEAGUE
    rows=[dict(team_id=f"team{i}",played=11,wins=11-i,draws=0,losses=i,goals_for=11-i,
        goals_against=i,points=3*(11-i),goal_difference=11-2*i,administrative_delta=0,
        rank_min=i+1,rank_max=i+1) for i in range(12)]
    ids=[v["team_id"] for v in rows]
    ref=[{k:v[k] for k in ("team_id","played","points","goal_difference","rank_min","rank_max")} for v in rows]
    return dict(status="fresh",rows=[candidate(league,ids,ids[4],ids[10])],
        current_standings=dict(status="reconstructed",as_of=NOW.isoformat(),
                              leagues={league:dict(division=1,season=SEASON,standings=rows)}),
        official_table_crosscheck=dict(status="verified",official=True,completed_match_reconciled=True,
            source=mod.spfl.SOURCE,league_id=league,season=SEASON,as_of=NOW.isoformat(),standings=ref))


class StakeGapPrecheckTests(unittest.TestCase):
    def test_france_tied_points_and_reviewed_deduction_without_admission(self):
        for deduction in (False,True):
            with self.subTest(deduction=deduction):
                report=france_report(deduction)
                original=copy.deepcopy(report["rows"][0])
                mod.enrich(report,NOW)
                result=report["rows"][0].pop("stake_gap_precheck")
                self.assertEqual(report["rows"][0],original)
                self.assertEqual(result["status"],"potential_gap_calendar_required")
                self.assertEqual((result["target_rank_min"],result["target_rank_max"]),(4,6))
                self.assertFalse(result["stake_verified"])
                self.assertFalse(result["admission_use"])
                self.assertFalse(result["calendar_verified"])
                self.assertEqual(result["reviewed_administrative_clubs"],["t_2s2eyG"] if deduction else [])
                self.assertTrue(any(v["direction"]=="defend" and v["gap_points"]==0 for v in result["reviewed_boundaries"]))
                self.assertTrue(any(v["direction"]=="gain" and v["gap_points"]==0 for v in result["reviewed_boundaries"]))

    def test_scotland_outside_only_reviewed_boundaries_and_ldem_no_gain(self):
        report=scotland_report()
        report["rows"].append(copy.deepcopy(report["rows"][0]))
        report["rows"][1]["method"]="ldem"
        mod.enrich(report,NOW)
        for row in report["rows"]:
            e=row["stake_gap_precheck"]
            self.assertEqual(e["status"],"outside_reviewed_gaps_only")
            self.assertEqual(e["rules_basis"],"official_title_conference_and_direct_survival")
            self.assertEqual(e["european_rules_source"],"https://spfl.co.uk/news/fixtures-qa-51267")
            self.assertEqual(any(v["kind"]=="conference" and v["boundary_rank"]==3 for v in e["reviewed_boundaries"]),row["method"]=="team_goal")
            self.assertEqual(row["missing"],["stake"])
            self.assertFalse(e["admission_use"])
        self.assertTrue(all(v["direction"]=="defend" for v in report["rows"][1]["stake_gap_precheck"]["reviewed_boundaries"]))
        self.assertEqual(admission_v3.stake_research_status(report["rows"][0]),"outside_reviewed_gaps_only")
        report["rows"][0]["automatic_context"]={"official":{"fixture":True,"stake":None,
            "stake_diagnostic":{"status":"crossing_not_proven"}}}
        self.assertEqual(admission_v3.stake_research_status(report["rows"][0]),"crossing_not_proven")

    def test_stale_mismatched_unverified_or_unexplained_reference_fails_closed(self):
        for error in ("stale","future","wrong_season","unverified","unexplained","wrong_roster"):
            with self.subTest(error=error):
                r=france_report(True)
                c=r["football_data_daily_cache"]
                if error=="stale": c["observed_at"]=(NOW-timedelta(days=1,seconds=1)).isoformat()
                elif error=="future": c["observed_at"]=(NOW+timedelta(minutes=1)).isoformat()
                elif error=="wrong_season": c["season"]="2025/2026"
                elif error=="unverified": c["season_explicitly_verified"]=False
                elif error=="unexplained": r["current_standings"]["leagues"][crosscheck.LEAGUE]["administrative_adjustments"]=[]
                else: r["rows"][0]["context_roster_ids"].pop()
                mod.enrich(r,NOW)
                self.assertNotIn("stake_gap_precheck",r["rows"][0])
                self.assertEqual(r["stake_gap_research"]["counts"],{"table_or_identity_unverified":1})
                self.assertEqual(r["rows"][0]["missing"],["stake"])


def api_report(spec, boundary_rank, division=1):
    size=spec.size
    rows=[dict(team_id=f"club{i}",played=size-1,wins=size-1-i,draws=0,losses=i,goals_for=size-1-i,
        goals_against=i,points=3*(size-1-i),goal_difference=size-1-2*i,administrative_delta=0,
        rank_min=i+1,rank_max=i+1) for i in range(size)]
    api_rows=[dict(v,rank=i+1) for i,v in enumerate(rows)]
    ids=[v["team_id"] for v in rows]
    local=dict(season=SEASON,division=division,standings=rows)
    check=crosscheck.compare(rows,api_rows,spec.size)
    check.update(crosscheck.classify_differences(check,local,NOW,spec.league))
    check.update(source=spec.source,observed_at=NOW.isoformat(),season_explicitly_verified=True,status="agrees")
    candidates=[
        candidate(spec.league,ids,ids[boundary_rank-1],ids[0]),
        candidate(spec.league,ids,ids[boundary_rank],ids[0]),
        candidate(spec.league,ids,ids[boundary_rank],ids[0],"ldem")]
    for row in candidates: row["division"]=division
    return dict(status="fresh",rows=candidates,
        current_standings=dict(status="reconstructed",as_of=NOW.isoformat(),leagues={spec.league:local}),
        **{spec.report_key:dict(independent_api=check),
           spec.cache_key:dict(day="2026-12-31",season=SEASON,season_explicitly_verified=True,
                               observed_at=NOW.isoformat(),rows=api_rows)})


def england_report():
    return api_report(crosscheck.ENGLAND,17)


class EnglandStakeGapTests(unittest.TestCase):
    def test_title_initial_ucl_and_survival(self):
        report=england_report()
        mod.enrich(report,NOW)
        results=[row["stake_gap_precheck"] for row in report["rows"]]
        self.assertEqual([r["status"] for r in results],["potential_gap_calendar_required",
                         "potential_gap_calendar_required","no_reviewed_eligible_boundary"])
        self.assertTrue(any(v["direction"]=="defend" and v["boundary_rank"]==17 and v["gap_points"]==3
                            for v in results[0]["reviewed_boundaries"]))
        self.assertTrue(any(v["direction"]=="gain" and v["boundary_rank"]==17 and v["gap_points"]==3
                            for v in results[1]["reviewed_boundaries"]))
        for row,result in zip(report["rows"],results):
            self.assertEqual(result["rules_source"],mod.ENGLAND_RULES_SOURCE)
            self.assertTrue(all(v["boundary_rank"] in (1,4,17) for v in result["reviewed_boundaries"]))
            self.assertEqual(row["missing"],["stake"])
            self.assertFalse(result["stake_verified"])
            self.assertFalse(result["calendar_verified"])
            self.assertFalse(result["admission_use"])

    def test_reject_wrong_league_cache_roster_or_season(self):
        spec=crosscheck.ENGLAND
        for error in ("wrong_source","short_table","wrong_season","unknown_rule_season","wrong_division"):
            with self.subTest(error=error):
                report=england_report()
                local=report["current_standings"]["leagues"][spec.league]
                cache=report[spec.cache_key]
                if error=="wrong_source":
                    report[spec.report_key]["independent_api"]["source"]=crosscheck.FRANCE.source
                elif error=="short_table": cache["rows"].pop()
                elif error=="wrong_season": cache["season"]="2025/2026"
                elif error=="wrong_division": local["division"]=2
                else:
                    cache["season"]=local["season"]="2027/2028"
                    for row in report["rows"]: row["research_identity"]["season"]="2027/2028"
                mod.enrich(report,NOW)
                self.assertEqual(report["stake_gap_research"]["counts"],{"table_or_identity_unverified":3})
                self.assertTrue(all("stake_gap_precheck" not in row for row in report["rows"]))


class DomesticBatchStakeGapTests(unittest.TestCase):
    def test_exact_boundaries_and_same_checks_for_all_new_leagues(self):
        for spec,division,bounds in (
                (crosscheck.SPAIN,1,[(1,"title"),(4,"champions_league"),(17,"survival")]),
                (crosscheck.ITALY,1,[(1,"title"),(4,"champions_league"),(17,"survival")]),
                (crosscheck.GERMANY,1,[(1,"title"),(4,"champions_league"),(15,"survival"),(16,"playoff")]),
                (crosscheck.PORTUGAL,1,[(1,"title"),(2,"champions_league"),(3,"champions_league"),(15,"survival"),(16,"playoff")]),
                (crosscheck.NETHERLANDS,1,[(1,"title"),(15,"survival"),(16,"playoff")]),
                (crosscheck.CHAMPIONSHIP,2,[(2,"promotion"),(8,"playoff"),(21,"survival")])):
            with self.subTest(league=spec.league):
                boundary_rank=bounds[-1][0]
                report=api_report(spec,boundary_rank,division)
                rules=mod.api_rules(spec.league,SEASON,NOW)
                self.assertEqual([(b["rank"],b["kind"]) for b in rules["boundaries"]],bounds)
                mod.enrich(report,NOW)
                for row in report["rows"]:
                    result=row["stake_gap_precheck"]
                    self.assertFalse(result["admission_use"])
                    self.assertFalse(result["stake_verified"])
                    self.assertFalse(result["calendar_verified"])
                    self.assertEqual(row["missing"],["stake"])
                    self.assertEqual(result["table_source"],spec.source)
                for row in report["rows"][:2]:
                    self.assertEqual(row["stake_gap_precheck"]["status"],"potential_gap_calendar_required")
                self.assertTrue(all(b["direction"]=="defend" for b in report["rows"][2]["stake_gap_precheck"]["reviewed_boundaries"]))
                for error in ("stale","wrong_source","wrong_division"):
                    report=api_report(spec,boundary_rank,division)
                    if error=="stale":
                        report[spec.cache_key]["observed_at"]=(NOW-timedelta(days=2)).isoformat()
                    elif error=="wrong_source":
                        report[spec.report_key]["independent_api"]["source"]=crosscheck.FRANCE.source
                    else:
                        report["rows"][0]["division"]=3-division
                    mod.enrich(report,NOW)
                    self.assertNotIn("stake_gap_precheck",report["rows"][0])

    def test_initial_top_four_ucl_research_never_admits(self):
        for spec in (crosscheck.ENGLAND,crosscheck.SPAIN,crosscheck.ITALY,crosscheck.GERMANY):
            with self.subTest(league=spec.league):
                report=api_report(spec,4)
                mod.enrich(report,NOW)
                for row,direction in zip(report["rows"][:2],("defend","gain")):
                    e=row["stake_gap_precheck"]
                    self.assertEqual(e["status"],"potential_gap_calendar_required")
                    self.assertEqual(e["european_rules_source"],mod.UEFA_INITIAL_ACCESS_SOURCE)
                    self.assertEqual(e["european_rules_corroboration"],mod.UEFA_RANKING_SOURCE)
                    self.assertTrue(any(v["boundary_rank"]==4 and v["kind"]=="champions_league"
                                        and v["direction"]==direction and v["gap_points"]==3
                                        for v in e["reviewed_boundaries"]))
                    self.assertFalse(any(v["boundary_rank"] in (5,6,7) for v in e["reviewed_boundaries"]))
                    self.assertFalse(e["stake_verified"])
                    self.assertFalse(e["calendar_verified"])
                    self.assertFalse(e["admission_use"])
                    self.assertEqual(row["missing"],["stake"])
                self.assertTrue(all(v["direction"]=="defend" for v in report["rows"][2]["stake_gap_precheck"]["reviewed_boundaries"]))

    def test_portugal_initial_champions_league_boundaries_are_research_only(self):
        for rank in (2,3):
            report=api_report(crosscheck.PORTUGAL,rank,1)
            mod.enrich(report,NOW)
            for row,direction in zip(report["rows"][:2],("defend","gain")):
                e=row["stake_gap_precheck"]
                self.assertEqual(e["european_rules_source"],mod.PORTUGAL_EUROPE_SOURCE)
                self.assertTrue(any(v["boundary_rank"]==rank and v["kind"]=="champions_league"
                                    and v["direction"]==direction and v["gap_points"]==3
                                    for v in e["reviewed_boundaries"]))
                self.assertFalse(any(v["boundary_rank"] in (4,5,6) for v in e["reviewed_boundaries"]))
                self.assertFalse(e["stake_verified"])
                self.assertFalse(e["admission_use"])
            self.assertTrue(all(v["direction"]=="defend" for v in report["rows"][2]["stake_gap_precheck"]["reviewed_boundaries"]))
        self.assertIsNone(mod.api_rules(crosscheck.PORTUGAL.league,"2025/2026",NOW))

    def test_championship_eighth_place_not_old_sixth_place(self):
        report=api_report(crosscheck.CHAMPIONSHIP,8,2)
        mod.enrich(report,NOW)
        for row,direction in zip(report["rows"][:2],("defend","gain")):
            self.assertTrue(any(v["boundary_rank"]==8 and v["direction"]==direction and v["gap_points"]==3
                                for v in row["stake_gap_precheck"]["reviewed_boundaries"]))
        self.assertFalse(any(b["boundary_rank"]==6 for row in report["rows"]
                             for b in row["stake_gap_precheck"]["reviewed_boundaries"]))
