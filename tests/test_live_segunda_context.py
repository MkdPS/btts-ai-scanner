"""Offline regression fixtures: all post-start scores here are synthetic."""
from copy import deepcopy
from datetime import datetime
from html import escape
import json
import unittest

from experiments.academy.reviewed_league_calendar import ES2, apply
from experiments.academy.reviewed_segunda_context import LEAGUE, SEASON, TABLE, FIELDS
from experiments.academy.live_segunda_context import add_final, parse_table, PROVIDER_SOURCE
from experiments.academy.context_v3 import official_context

BASE=json.loads(TABLE.read_text())["standings"]
CAL=json.loads(ES2.read_text())["fixtures"]
BEFORE=datetime.fromisoformat("2027-01-02T12:00:00+00:00")
AFTER=datetime.fromisoformat("2027-01-02T14:50:00+00:00")


def html(rows):
    # Reproduce the observed data attributes and duplicate mobile short name.
    parts=['<h1>Tabla de clasificación de LALIGA HYPERMOTION 2026/27</h1>']
    for rank,r in enumerate(rows,1):
        nums=[str(r[k]) for k in FIELDS]
        parts.append('<div><div data-position="true"><p>'+str(rank)+'</p></div>'
            '<div data-team="true"><div class="shield-mobile"><p>ABC</p></div>'
            '<div class="shield-desktop"><i class="shield-sprite"></i><p>'+escape(r["official_name"])+'</p></div></div>'
            +''.join('<div data-data="true"><p>'+n+'</p></div>' for n in nums)+'</div>')
    return '<html><body>'+''.join(parts)+'</body></html>'


def inputs(now):
    scan=[dict(match_id=f["match_id"],research_identity=f["research_identity"],
        kickoff_datetime_utc=f["kickoff_datetime_utc"],status="not_started",
        date_missing_from_provider=False,division=2)
        for f in CAL if datetime.fromisoformat(f["kickoff_datetime_utc"])>now]
    row=dict(next(f for f in scan if f["match_id"]=="m_2IwNWz"),method="team_goal",side="home",structural_admission=True,
             context_roster_ids=[r["team_id"] for r in BASE])
    report=dict(status="fresh",production_selections=0,rows=[row],
                current_standings=dict(status="reconstructed",as_of=now.isoformat(),
                    leagues={LEAGUE:dict(season=SEASON,division=2,matches=209,standings=deepcopy(BASE))}))
    return report,dict(fixture_checks=[],snapshots=[]),scan


def simulated_final():
    f=CAL[0]
    return dict(id=f["match_id"],date="2027-01-02",season=SEASON,league_id=LEAGUE,country="Spain",
                status="finished",source_catalogue="PitchAPI /leagues",score_home=1,score_away=0,
                home_team_id=f["research_identity"]["home_team_id"],away_team_id=f["research_identity"]["away_team_id"])


def changed_table(game):
    stats={r["team_id"]:deepcopy(r) for r in BASE}
    add_final(stats,game)
    return sorted(stats.values(),key=lambda r:-r["points"])


class LiveSegundaTests(unittest.TestCase):
    def test_parser_observed_markup(self):
        self.assertEqual(parse_table(html(BASE),BASE),BASE)
        for source in (html(BASE[:-1]),html(BASE).replace("2026/27","2025/26"),
                       html(BASE).replace('shield-desktop','shield-mobile'),
                       html(BASE).replace("CD Castellón","Unknown"),
                       html(BASE).replace('>46<','>47<',1),
                       html(BASE)+html(BASE)):
            with self.assertRaises(ValueError):
                parse_table(source,BASE)

    def test_match_day_before_first_kickoff(self):
        report,registry,scan=inputs(BEFORE)
        calls=[]
        apply(report,registry,scan,BEFORE,archive=[],fetch_segunda=lambda t:calls.append(t) or html(BASE))
        snapshot=registry["snapshots"][0]
        self.assertEqual(calls,[BEFORE])
        self.assertEqual(snapshot["as_of"],BEFORE.isoformat())
        self.assertEqual(snapshot["completed_round_finals"],[])
        self.assertEqual(report["spain_d2_stake_context"]["new_api_calls"],0)
        self.assertTrue(official_context(report["rows"][0],snapshot,BEFORE)["stake"])
        self.assertEqual(report["production_selections"],0)

    def test_unknown_started_result_stays_blocked(self):
        report,registry,scan=inputs(AFTER)
        calls=[]
        apply(report,registry,scan,AFTER,archive=[],fetch_segunda=lambda t:calls.append(t) or html(BASE))
        self.assertEqual(registry["snapshots"],[])
        self.assertFalse(calls)
        self.assertEqual(report["spain_d2_stake_context"]["reason"],"segunda_round_final_unconfirmed")

    def test_archived_final_and_current_table_reconcile(self):
        report,registry,scan=inputs(AFTER)
        game=simulated_final()
        apply(report,registry,scan,AFTER,archive=[game],fetch_segunda=lambda t:html(changed_table(game)))
        snap=registry["snapshots"][0]
        self.assertEqual(snap["fixtures"][0]["status"],"finished")
        self.assertTrue(snap["fixtures"][0]["included_in_standings"])
        self.assertEqual(len(snap["completed_round_finals"]),1)
        self.assertTrue(official_context(report["rows"][0],snap,AFTER)["stake"])
        self.assertEqual(report["current_standings"]["leagues"][LEAGUE]["matches"],209)
        self.assertEqual(report["production_selections"],0)

    def test_stale_table_or_final_identity_mismatch(self):
        for variant in ("stale_table","wrong_club","duplicate","provider_still_upcoming","wrong_local"):
            report,registry,scan=inputs(AFTER)
            game=simulated_final()
            rows=changed_table(game)
            archive=[game]
            if variant=="stale_table":rows=BASE
            if variant=="wrong_club":game["home_team_id"]="t_1pKstK"
            if variant=="duplicate":archive=[game,deepcopy(game)]
            if variant=="provider_still_upcoming":
                scan.append(dict(match_id=game["id"],status="not_started"))
            if variant=="wrong_local":
                report["current_standings"]["leagues"][LEAGUE]["standings"][0]["points"]+=1
            apply(report,registry,scan,AFTER,archive=archive,fetch_segunda=lambda t:html(rows))
            self.assertEqual(registry["snapshots"],[],variant)
            self.assertEqual(report["spain_d2_stake_context"]["status"],"match_day_refresh_unverified")

    def test_one_targeted_provider_request_only_in_final_hour(self):
        game=simulated_final()
        supplemental=dict(game,source=PROVIDER_SOURCE)
        report,registry,scan=inputs(AFTER)
        calls=[]
        apply(report,registry,scan,AFTER,archive=[],fetch_segunda=lambda t:html(changed_table(game)),
              fetch_segunda_recent=lambda t:calls.append(t) or [supplemental])
        self.assertEqual(calls,[AFTER])
        self.assertEqual(report["spain_d2_stake_context"]["new_api_calls"],1)
        self.assertEqual(registry["snapshots"][0]["completed_round_finals"][0]["source"],PROVIDER_SOURCE)
        early=datetime.fromisoformat("2027-01-02T14:20:00+00:00")
        report,registry,scan=inputs(early)
        apply(report,registry,scan,early,archive=[],fetch_segunda=lambda t:html(changed_table(game)),
              fetch_segunda_recent=lambda t:calls.append(t) or [supplemental])
        self.assertEqual(calls,[AFTER])
        self.assertEqual(registry["snapshots"],[])
