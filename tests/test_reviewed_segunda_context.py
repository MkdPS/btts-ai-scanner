import json
import unittest
from copy import deepcopy
from datetime import datetime, timedelta

from experiments.academy.context_v3 import official_context, verified_rule_source
from experiments.academy.reviewed_league_calendar import ES2, apply
from experiments.academy.reviewed_segunda_context import TABLE, LEAGUE, SEASON, build, boundaries

NOW = datetime.fromisoformat("2027-01-01T20:56:00+00:00")


def inputs():
    data = json.loads(TABLE.read_text())
    # Reverse the reconstructed ordering to show the independent points and
    # match totals, not an arbitrary tie rank, are the crosscheck.
    local = dict(season=SEASON,division=2,matches=209,standings=list(reversed(data["standings"])))
    calendar = json.loads(ES2.read_text())
    scan = [dict(match_id=f["match_id"],research_identity=f["research_identity"],
                 kickoff_datetime_utc=f["kickoff_datetime_utc"],status="not_started",
                 date_missing_from_provider=False,division=2) for f in calendar["fixtures"]]
    report = dict(status="fresh",production_selections=0,rows=[],
                  current_standings=dict(status="reconstructed",as_of=NOW.isoformat(),leagues={LEAGUE:local}))
    return report, dict(fixture_checks=[],snapshots=[]), scan


def row(scan, snapshot, mid, side):
    return dict(next(r for r in scan if r["match_id"]==mid),
                method="team_goal",side=side,context_roster_ids=[r["team_id"] for r in snapshot["standings"]])


class ReviewedSegundaContextTests(unittest.TestCase):
    def test_complete_reconciled_table_and_girona_playoff_urgency(self):
        report,registry,scan=inputs()
        apply(report,registry,scan,NOW)
        self.assertEqual(report["spain_d2_stake_context"]["status"],"verified")
        self.assertEqual(report["spain_d2_stake_context"]["matched_clubs"],22)
        self.assertEqual(report["spain_d2_stake_context"]["matched_fixtures"],11)
        self.assertEqual(len(registry["snapshots"]),1)
        snap=registry["snapshots"][0]
        self.assertEqual(snap["boundaries"],boundaries())
        self.assertTrue(verified_rule_source(snap,NOW))
        result=official_context(row(scan,snap,"m_2IwNWz","home"),snap,NOW)
        self.assertTrue(result["fixture"])
        self.assertTrue(result["stake"])
        self.assertEqual((result["evidence"]["kind"],result["evidence"]["direction"],
                          result["evidence"]["gap_points"],result["evidence"]["urgency"]),
                         ("playoff","gain",1,"maximum"))
        self.assertEqual(report["production_selections"],0)
        apply(report,registry,scan,NOW)
        self.assertEqual(len(registry["snapshots"]),1)

    def test_reserve_cannot_get_automatic_stake(self):
        report,registry,scan=inputs()
        apply(report,registry,scan,NOW)
        snap=registry["snapshots"][0]
        result=official_context(row(scan,snap,"m_0O81tt","away"),snap,NOW)
        self.assertTrue(result["fixture"])
        self.assertIsNone(result["stake"])
        self.assertEqual(result["stake_diagnostic"]["status"],"reserve_target_requires_manual_review")
        for change in (dict(reserve_sources={}),dict(boundaries=[dict(rank=7,kind="playoff")]),
                       dict(season="2027/2028"),dict(rules_source=snap["table_source"])):
            self.assertFalse(verified_rule_source(dict(snap,**change),NOW))
        bad=deepcopy(snap)
        next(r for r in bad["standings"] if r["team_id"]=="t_2CjdmV")["points"]=30
        self.assertFalse(verified_rule_source(bad,NOW))

    def test_table_disagreement_or_stale_archive_never_builds(self):
        for field in ("points","played","goals_against"):
            report,registry,scan=inputs()
            report["current_standings"]["leagues"][LEAGUE]["standings"][0][field]+=1
            apply(report,registry,scan,NOW)
            self.assertEqual(len(registry["fixture_checks"]),11)
            self.assertEqual(registry["snapshots"],[])
            self.assertEqual(report["spain_d2_stake_context"]["status"],"table_or_calendar_unverified")
        report,registry,scan=inputs()
        report["current_standings"]["as_of"]=(NOW-timedelta(days=2)).isoformat()
        apply(report,registry,scan,NOW)
        self.assertEqual(registry["snapshots"],[])

    def test_missing_match_mismatch_or_start_of_round_never_builds(self):
        for variant in ("missing","changed","started","expired","future_review"):
            report,registry,scan=inputs()
            when=NOW
            if variant=="missing":
                scan.pop()
            elif variant=="changed":
                scan[0]["kickoff_datetime_utc"]="2027-01-02T13:15:00Z"
            elif variant=="started":
                when=datetime.fromisoformat("2027-01-02T13:01:00+00:00")
            elif variant=="expired":
                when=NOW+timedelta(days=2)
            else:
                when=NOW-timedelta(minutes=2)
                report["current_standings"]["as_of"]=when.isoformat()
            apply(report,registry,scan,when)
            self.assertEqual(registry["snapshots"],[],variant)
        report,registry,scan=inputs()
        apply(report,registry,scan,NOW)
        registry["fixture_checks"].append(registry["fixture_checks"][0])
        self.assertIsNone(build(report,registry,NOW))
