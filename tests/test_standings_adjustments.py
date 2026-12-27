import unittest
from datetime import datetime, timezone, timedelta
from experiments.academy.standings_adjustments import DECISIONS, adjustments
from experiments.academy.current_standings import build
from tests.test_current_standings import sample, NOW, LID, SEASON

class StandingsAdjustmentsTests(unittest.TestCase):
    def test_decisions_scoped_and_appeal_expiry(self):
        for d in DECISIONS:
            teams={d["team_id"]: {"team_name":d["team_name"]}}
            args=(d["league_id"],d["season"],teams,NOW,NOW)
            self.assertEqual(adjustments(*args)[d["team_id"]]["points_delta"],-1)
            self.assertFalse(adjustments(d["league_id"],"2027/2028",teams,NOW,NOW))
            with self.assertRaises(ValueError):
                adjustments(*args,decisions=(d,d))
            annulled=dict(d,status="annulled",points_delta=0)
            self.assertEqual(adjustments(*args,decisions=(annulled,))[d["team_id"]]["points_delta"],0)
            if d["status"]=="appeal_pending":
                with self.assertRaises(ValueError):
                    adjustments(d["league_id"],d["season"],teams,NOW,NOW+timedelta(days=8))

    def test_adjusted_points_preserve_sporting_and_ranking(self):
        games,cache=sample()
        lid="l_3FJFUl"; team="t_2s2eyG"
        for g in games:
            g["league_id"]=lid
            if g["home_team_id"]=="a":g["home_team_id"]=team
        lc=cache["leagues"].pop(LID); lc["league_id"]=lid
        lc["teams"][team]=lc["teams"].pop("a"); lc["teams"][team]["team_name"]="Marseille"
        cache["leagues"][lid]=lc
        scope={"rows":[{"provider_id":lid,"status":"provider_candidate_with_matches","division":1}]}
        league=build(games,cache,scope,NOW)["leagues"][lid]
        row=next(r for r in league["standings"] if r["team_id"]==team)
        self.assertEqual((row["sporting_points"],row["administrative_delta"],row["points"],row["wins"]), (3,-1,2,1))
        self.assertEqual((row["rank_min"],row["rank_max"]),(2,2))

    def test_empty_new_season_never_reuses_previous_standings(self):
        games,cache=sample()
        cache["leagues"][LID].update(season="2027/2028",teams={},teams_count=0,matches_processed=0)
        report=build(games,cache,{"rows":[{"provider_id":LID,"status":"provider_candidate_with_matches","division":1}]},NOW)
        self.assertFalse(report["leagues"])
        self.assertEqual(report["unavailable"][LID],"empty_current_season_snapshot")
