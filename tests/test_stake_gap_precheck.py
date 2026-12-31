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
            self.assertEqual(e["rules_basis"],"official_title_and_direct_survival_only")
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
