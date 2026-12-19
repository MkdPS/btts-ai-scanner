import json
from pathlib import Path
import tempfile
import unittest
from experiments.team_goal_a.backtest import (Match,classify,proxy_band,official_history,strict_stakes,
    metrics,evaluate,read_season,proxy_history)


class TeamGoalATests(unittest.TestCase):
    def test_four_of_five_and_mixed(self):
        self.assertEqual(classify([1,1,1,1,4]),1)
        self.assertEqual(classify([1,2,2,2,4]),2)
        self.assertEqual(classify([1,2,3,3,4]),3)
        self.assertEqual(classify([4,4,4,4,3]),4)
        self.assertIsNone(classify([1,1,2,4,4]))
        self.assertIsNone(classify([1,1,1,1]))
        self.assertIsNone(classify([1,1,1,1,None]))
        self.assertIsNone(proxy_band((4,5)))

    def test_historical_and_stakes_evidence_require_pre_match_source(self):
        common=dict(source_url="https://league.example/history",reason="documented qualification",reviewer="reviewer")
        rows=[dict(common,team="A",league="en.1",season=y,band=3,published_date=f"{y+1}-06-01") for y in range(2018,2023)]
        self.assertEqual(official_history("A",2023,"en.1","2023-08-01",rows),3)
        self.assertIsNone(official_history("A",2023,"en.1","2023-08-01",rows[:-1]))
        self.assertIsNone(official_history("A",2023,"en.1","2023-08-01",rows+rows[:1]))
        rows[-1]["published_date"]="2023-08-02"
        self.assertIsNone(official_history("A",2023,"en.1","2023-08-01",rows))
        m=Match("2024-01-03","A","B",(1,1),(1,0))
        e=dict(common,league="en.1",day=m.day,home="A",away="B",team="A",kind="survival",direction="defend",
               concrete_consequence=True,outcome_blinded=True,published_date="2024-01-02")
        self.assertEqual(strict_stakes(m,"en.1","A",[e]),"survival")
        self.assertIsNone(strict_stakes(m,"en.1","A",[dict(e,outcome_blinded=False)]))
        self.assertIsNone(strict_stakes(m,"en.1","A",[dict(e,published_date=m.day)]))
        self.assertIsNone(strict_stakes(m,"en.1","A",[dict(e,kind="unknown")]))

    def test_venue_and_setback_and_controls(self):
        # Official structural context is independent from the current standings.
        m1=Match("2023-08-03","B","A",(1,1),None)
        m2=Match("2023-08-10","A","B",(1,0),(1,0))
        m3=Match("2023-08-17","B","A",(1,2),(0,1))
        m4=Match("2023-08-24","A","B",(0,1),(0,1))
        games=[m1,m2,m3,m4]
        common=dict(source_url="https://league.example/evidence",reason="reviewed",reviewer="reviewer")
        seasonal=[dict(common,team=t,league="en.1",season=y,band=b,published_date=f"{y+1}-06-01")
                  for y in range(2018,2023) for t,b in (("A",3),("B",4))]
        stakes=[dict(common,league="en.1",day=m.day,home=m.home,away=m.away,team="A",kind="survival",direction="defend",
                   concrete_consequence=True,outcome_blinded=True,published_date="2023-08-01") for m in games]
        _,_,strict,_=evaluate(games,"en.1",2023,{},dict(seasonal=seasonal,stakes=stakes))
        self.assertEqual([(r["side"],r["setback"],r["won"]) for r in strict],[("home",True,True),("home",False,False)])
        # TOP3 away is excluded, even when the outcome would be positive.
        self.assertTrue(all(r["side"]=="home" for r in strict))
        # TOP2 away accepted and previous win is a control.
        for r in seasonal:
            if r["team"]=="A":r["band"]=2
        _,_,strict,_=evaluate(games,"en.1",2023,{},dict(seasonal=seasonal,stakes=stakes))
        self.assertEqual([r["side"] for r in strict],["home","away","home"])
        self.assertFalse(strict[1]["setback"])
        # Previous defeat is also a setback independent of opponent's rank.
        _,_,strict,_=evaluate([Match(m1.day,"B","A",(2,1),None),m2],"en.1",2023,{},dict(seasonal=seasonal,stakes=stakes))
        self.assertTrue(strict[0]["setback"])

    def test_first_half_unknown_not_counted_as_failure(self):
        self.assertIsNone(Match("2024-01-01","A","B",(1,1),None).first_half("A"))
        self.assertFalse(Match("2024-01-01","A","B",(0,1),None).first_half("A"))
        x=metrics([{"won":True,"first_half":True},{"won":True,"first_half":None},{"won":False,"first_half":False}])
        self.assertEqual(x["first_half_known"],2)
        self.assertEqual(x["first_half_lower_pct"],33.33)
        self.assertEqual(x["first_half_upper_pct"],66.67)
        self.assertIsNone(metrics([])["rate_pct"])

    def test_incomplete_or_duplicate_schedule_excluded(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"2023-24_de.1.json"
            row=dict(round="Matchday 1",date="2023-08-11",team1="A",team2="B",score={"ft":[1,0]})
            p.write_text(json.dumps({"matches":[row,row]}))
            self.assertIsNone(read_season(Path(td),2023,"de.1")[0])
            p.write_text(json.dumps({"matches":[row]}))
            self.assertIsNone(read_season(Path(td),2023,"de.1")[0])


if __name__=="__main__":
    unittest.main()
