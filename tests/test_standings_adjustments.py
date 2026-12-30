import unittest
import json
from datetime import datetime, timezone, timedelta
from experiments.academy.standings_adjustments import DECISIONS, adjustments
from experiments.academy.current_standings import build
from tests.test_current_standings import sample, NOW, LID, SEASON

class StandingsAdjustmentsTests(unittest.TestCase):
    def test_decisions_scoped_and_appeal_expiry(self):
        for d in DECISIONS:
            teams={d["team_id"]: {"team_name":d["team_name"]}}
            reviewed=datetime.fromisoformat(d["reviewed_date"]).replace(tzinfo=timezone.utc)
            now=max(NOW,reviewed)
            args=(d["league_id"],d["season"],teams,NOW,now)
            self.assertEqual(adjustments(*args)[d["team_id"]]["points_delta"],d["points_delta"])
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


    def test_southampton_deduction_in_current_standings(self):
        games,cache=sample()
        lid="l_4DWyTT"; team="t_4YyS8J"
        now=NOW+timedelta(days=3)
        cache["generated_at"]=now.isoformat()
        for g in games:
            g["league_id"]=lid
            if g["home_team_id"]=="a":g["home_team_id"]=team
        lc=cache["leagues"].pop(LID); lc["league_id"]=lid
        lc["teams"][team]=lc["teams"].pop("a")
        lc["teams"][team]["team_name"]="Southampton"
        cache["leagues"][lid]=lc
        scope={"rows":[{"provider_id":lid,"status":"provider_candidate_with_matches","division":2}]}
        league=build(games,cache,scope,now)["leagues"][lid]
        row=next(r for r in league["standings"] if r["team_id"]==team)
        self.assertEqual((row["sporting_points"],row["administrative_delta"],row["points"],row["wins"]),
                         (3,-4,-1,1))
        self.assertEqual((row["rank_min"],row["rank_max"]),(6,6))
        self.assertEqual(len(league["administrative_adjustments"]),1)

    def test_real_championship_snapshot_reconciles_all_24_after_deduction(self):
        # Both sets are the actual normalized 2026-12-30 production snapshot,
        # not a generated provider response. No network request.
        from experiments.academy.france_standings_crosscheck import compare
        fixture=json.loads(r'''{"local":[{"team_id":"t_2LAIkv","team_name":"Middlesbrough","played":24,"wins":14,"draws":6,"losses":4,"goals_for":44,"goals_against":27,"goal_difference":17,"points":48,"sporting_points":48,"administrative_delta":0,"rank_min":1,"rank_max":1},{"team_id":"t_1EHNP6","team_name":"Stoke City","played":24,"wins":14,"draws":3,"losses":7,"goals_for":36,"goals_against":27,"goal_difference":9,"points":45,"sporting_points":45,"administrative_delta":0,"rank_min":2,"rank_max":2},{"team_id":"t_18kSmS","team_name":"Wolverhampton Wanderers","played":24,"wins":12,"draws":8,"losses":4,"goals_for":40,"goals_against":26,"goal_difference":14,"points":44,"sporting_points":44,"administrative_delta":0,"rank_min":3,"rank_max":3},{"team_id":"t_2GnleH","team_name":"West Bromwich Albion","played":24,"wins":12,"draws":7,"losses":5,"goals_for":34,"goals_against":26,"goal_difference":8,"points":43,"sporting_points":43,"administrative_delta":0,"rank_min":4,"rank_max":4},{"team_id":"t_3RXU7k","team_name":"Birmingham City","played":24,"wins":11,"draws":6,"losses":7,"goals_for":42,"goals_against":30,"goal_difference":12,"points":39,"sporting_points":39,"administrative_delta":0,"rank_min":5,"rank_max":6},{"team_id":"t_4YyS8J","team_name":"Southampton","played":24,"wins":11,"draws":6,"losses":7,"goals_for":41,"goals_against":32,"goal_difference":9,"points":39,"sporting_points":39,"administrative_delta":0,"rank_min":5,"rank_max":6},{"team_id":"t_4LT5Yy","team_name":"West Ham United","played":24,"wins":10,"draws":8,"losses":6,"goals_for":48,"goals_against":29,"goal_difference":19,"points":38,"sporting_points":38,"administrative_delta":0,"rank_min":7,"rank_max":7},{"team_id":"t_2SNuEh","team_name":"Swansea City","played":24,"wins":10,"draws":7,"losses":7,"goals_for":39,"goals_against":32,"goal_difference":7,"points":37,"sporting_points":37,"administrative_delta":0,"rank_min":8,"rank_max":8},{"team_id":"t_17wRA8","team_name":"Sheffield United","played":24,"wins":9,"draws":9,"losses":6,"goals_for":36,"goals_against":28,"goal_difference":8,"points":36,"sporting_points":36,"administrative_delta":0,"rank_min":9,"rank_max":10},{"team_id":"t_45x9GW","team_name":"Norwich City","played":24,"wins":10,"draws":6,"losses":8,"goals_for":46,"goals_against":34,"goal_difference":12,"points":36,"sporting_points":36,"administrative_delta":0,"rank_min":9,"rank_max":10},{"team_id":"t_1YgWVR","team_name":"Wrexham","played":24,"wins":9,"draws":8,"losses":7,"goals_for":28,"goals_against":26,"goal_difference":2,"points":35,"sporting_points":35,"administrative_delta":0,"rank_min":11,"rank_max":11},{"team_id":"t_19qFjE","team_name":"Queens Park Rangers","played":24,"wins":8,"draws":10,"losses":6,"goals_for":34,"goals_against":29,"goal_difference":5,"points":34,"sporting_points":34,"administrative_delta":0,"rank_min":12,"rank_max":12},{"team_id":"t_3x7xvo","team_name":"Bolton Wanderers","played":24,"wins":10,"draws":3,"losses":11,"goals_for":38,"goals_against":44,"goal_difference":-6,"points":33,"sporting_points":33,"administrative_delta":0,"rank_min":13,"rank_max":13},{"team_id":"t_1xlP0n","team_name":"Blackburn Rovers","played":24,"wins":9,"draws":5,"losses":10,"goals_for":32,"goals_against":36,"goal_difference":-4,"points":32,"sporting_points":32,"administrative_delta":0,"rank_min":14,"rank_max":14},{"team_id":"t_1RYJBe","team_name":"Cardiff City","played":24,"wins":8,"draws":7,"losses":9,"goals_for":44,"goals_against":45,"goal_difference":-1,"points":31,"sporting_points":31,"administrative_delta":0,"rank_min":15,"rank_max":15},{"team_id":"t_107Djm","team_name":"Portsmouth","played":24,"wins":8,"draws":6,"losses":10,"goals_for":29,"goals_against":32,"goal_difference":-3,"points":30,"sporting_points":30,"administrative_delta":0,"rank_min":16,"rank_max":17},{"team_id":"t_4KTkpO","team_name":"Millwall","played":24,"wins":8,"draws":6,"losses":10,"goals_for":35,"goals_against":38,"goal_difference":-3,"points":30,"sporting_points":30,"administrative_delta":0,"rank_min":16,"rank_max":17},{"team_id":"t_2JTPLO","team_name":"Charlton Athletic","played":24,"wins":7,"draws":7,"losses":10,"goals_for":24,"goals_against":33,"goal_difference":-9,"points":28,"sporting_points":28,"administrative_delta":0,"rank_min":18,"rank_max":18},{"team_id":"t_23E4u0","team_name":"Lincoln City","played":24,"wins":5,"draws":7,"losses":12,"goals_for":22,"goals_against":38,"goal_difference":-16,"points":22,"sporting_points":22,"administrative_delta":0,"rank_min":19,"rank_max":20},{"team_id":"t_35ZYcd","team_name":"Watford","played":24,"wins":5,"draws":7,"losses":12,"goals_for":26,"goals_against":42,"goal_difference":-16,"points":22,"sporting_points":22,"administrative_delta":0,"rank_min":19,"rank_max":20},{"team_id":"t_0S9tP7","team_name":"Derby County","played":24,"wins":4,"draws":9,"losses":11,"goals_for":23,"goals_against":40,"goal_difference":-17,"points":21,"sporting_points":21,"administrative_delta":0,"rank_min":21,"rank_max":21},{"team_id":"t_0VMURm","team_name":"Burnley","played":24,"wins":3,"draws":11,"losses":10,"goals_for":32,"goals_against":45,"goal_difference":-13,"points":20,"sporting_points":20,"administrative_delta":0,"rank_min":22,"rank_max":23},{"team_id":"t_4ACpEL","team_name":"Bristol City","played":24,"wins":5,"draws":5,"losses":14,"goals_for":21,"goals_against":45,"goal_difference":-24,"points":20,"sporting_points":20,"administrative_delta":0,"rank_min":22,"rank_max":23},{"team_id":"t_3KJoux","team_name":"Preston North End","played":24,"wins":4,"draws":7,"losses":13,"goals_for":29,"goals_against":39,"goal_difference":-10,"points":19,"sporting_points":19,"administrative_delta":0,"rank_min":24,"rank_max":24}],"reference":[{"team_id":"t_2LAIkv","rank":1,"played":24,"wins":14,"draws":6,"losses":4,"goals_for":44,"goals_against":27,"goal_difference":17,"points":48,"administrative_delta":0},{"team_id":"t_1EHNP6","rank":2,"played":24,"wins":14,"draws":3,"losses":7,"goals_for":36,"goals_against":27,"goal_difference":9,"points":45,"administrative_delta":0},{"team_id":"t_18kSmS","rank":3,"played":24,"wins":12,"draws":8,"losses":4,"goals_for":40,"goals_against":26,"goal_difference":14,"points":44,"administrative_delta":0},{"team_id":"t_2GnleH","rank":4,"played":24,"wins":12,"draws":7,"losses":5,"goals_for":34,"goals_against":26,"goal_difference":8,"points":43,"administrative_delta":0},{"team_id":"t_3RXU7k","rank":5,"played":24,"wins":11,"draws":6,"losses":7,"goals_for":42,"goals_against":30,"goal_difference":12,"points":39,"administrative_delta":0},{"team_id":"t_4LT5Yy","rank":6,"played":24,"wins":10,"draws":8,"losses":6,"goals_for":48,"goals_against":29,"goal_difference":19,"points":38,"administrative_delta":0},{"team_id":"t_2SNuEh","rank":7,"played":24,"wins":10,"draws":7,"losses":7,"goals_for":39,"goals_against":32,"goal_difference":7,"points":37,"administrative_delta":0},{"team_id":"t_45x9GW","rank":8,"played":24,"wins":10,"draws":6,"losses":8,"goals_for":46,"goals_against":34,"goal_difference":12,"points":36,"administrative_delta":0},{"team_id":"t_17wRA8","rank":9,"played":24,"wins":9,"draws":9,"losses":6,"goals_for":36,"goals_against":28,"goal_difference":8,"points":36,"administrative_delta":0},{"team_id":"t_4YyS8J","rank":10,"played":24,"wins":11,"draws":6,"losses":7,"goals_for":41,"goals_against":32,"goal_difference":9,"points":35,"administrative_delta":-4},{"team_id":"t_1YgWVR","rank":11,"played":24,"wins":9,"draws":8,"losses":7,"goals_for":28,"goals_against":26,"goal_difference":2,"points":35,"administrative_delta":0},{"team_id":"t_19qFjE","rank":12,"played":24,"wins":8,"draws":10,"losses":6,"goals_for":34,"goals_against":29,"goal_difference":5,"points":34,"administrative_delta":0},{"team_id":"t_3x7xvo","rank":13,"played":24,"wins":10,"draws":3,"losses":11,"goals_for":38,"goals_against":44,"goal_difference":-6,"points":33,"administrative_delta":0},{"team_id":"t_1xlP0n","rank":14,"played":24,"wins":9,"draws":5,"losses":10,"goals_for":32,"goals_against":36,"goal_difference":-4,"points":32,"administrative_delta":0},{"team_id":"t_1RYJBe","rank":15,"played":24,"wins":8,"draws":7,"losses":9,"goals_for":44,"goals_against":45,"goal_difference":-1,"points":31,"administrative_delta":0},{"team_id":"t_4KTkpO","rank":16,"played":24,"wins":8,"draws":6,"losses":10,"goals_for":35,"goals_against":38,"goal_difference":-3,"points":30,"administrative_delta":0},{"team_id":"t_107Djm","rank":17,"played":24,"wins":8,"draws":6,"losses":10,"goals_for":29,"goals_against":32,"goal_difference":-3,"points":30,"administrative_delta":0},{"team_id":"t_2JTPLO","rank":18,"played":24,"wins":7,"draws":7,"losses":10,"goals_for":24,"goals_against":33,"goal_difference":-9,"points":28,"administrative_delta":0},{"team_id":"t_35ZYcd","rank":19,"played":24,"wins":5,"draws":7,"losses":12,"goals_for":26,"goals_against":42,"goal_difference":-16,"points":22,"administrative_delta":0},{"team_id":"t_23E4u0","rank":20,"played":24,"wins":5,"draws":7,"losses":12,"goals_for":22,"goals_against":38,"goal_difference":-16,"points":22,"administrative_delta":0},{"team_id":"t_0S9tP7","rank":21,"played":24,"wins":4,"draws":9,"losses":11,"goals_for":23,"goals_against":40,"goal_difference":-17,"points":21,"administrative_delta":0},{"team_id":"t_0VMURm","rank":22,"played":24,"wins":3,"draws":11,"losses":10,"goals_for":32,"goals_against":45,"goal_difference":-13,"points":20,"administrative_delta":0},{"team_id":"t_4ACpEL","rank":23,"played":24,"wins":5,"draws":5,"losses":14,"goals_for":21,"goals_against":45,"goal_difference":-24,"points":20,"administrative_delta":0},{"team_id":"t_3KJoux","rank":24,"played":24,"wins":4,"draws":7,"losses":13,"goals_for":29,"goals_against":39,"goal_difference":-10,"points":19,"administrative_delta":0}]}''')
        rows=fixture["local"]
        reference=fixture["reference"]
        self.assertEqual(compare(rows,reference,24)["matching_clubs"],20)
        now=NOW+timedelta(days=3)
        by_id={row["team_id"]:row for row in rows}
        applied=adjustments("l_4DWyTT","2026/2027",by_id,now,now)
        self.assertEqual(set(applied),{"t_4YyS8J"})
        for row in rows:
            row["administrative_delta"]=applied.get(row["team_id"],{}).get("points_delta",0)
            row["points"]=row["sporting_points"]+row["administrative_delta"]
        for row in rows:
            row["rank_min"]=1+sum(o["points"]>row["points"] for o in rows)
            row["rank_max"]=sum(o["points"]>=row["points"] for o in rows)
        result=compare(rows,reference,24)
        self.assertEqual(result["matching_clubs"],24)
        self.assertEqual(result["differences"],[])
