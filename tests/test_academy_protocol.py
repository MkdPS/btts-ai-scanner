import unittest
from experiments.team_goal_a.backtest import Match
from experiments.academy.protocol import (
    classify, top_facts, top_evaluation, ldem_facts, ldem_evaluation, status, claim
)


def game(day,h,a,score):
    return Match(day,h,a,score,None)


class AcademyTests(unittest.TestCase):
    def setUp(self):
        self.target=game("2024-02-20","H","A",(0,0))
        self.home=[game(f"2024-02-{d:02}","H" if i%2==0 else "X","X" if i%2==0 else "H",
                        (2,1) if i%2==0 else (1,2))
                   for i,d in enumerate((1,4,7,10,13))]
        self.away=[game("2024-02-01","B","A",(1,2)), game("2024-02-05","A","B",(3,0)),
                   game("2024-02-09","C","A",(1,3)), game("2024-02-12","A","C",(0,0))]
        self.common=dict(source_url="https://example.org/article",published_date="2024-02-19",
                         reviewer="test-reviewer",reason="synthetic test")
    def review(self,team,key,**kwargs):
        return dict(self.common,league="en.1",day=self.target.day,home="H",away="A",
                    team=team,criterion=key,outcome_blinded=True,decision=True,**kwargs)
    def test_ldem_facts_and_venue_correction(self):
        f,d=ldem_facts(self.target,self.home,self.away)
        self.assertEqual(status(f),"passed")
        self.assertEqual(d["home_goals_last_five"],[2]*5)
        self.assertEqual(d["away_conceded"],[1,1])
        a=self.away[:-1]+[game("2024-02-12","C","A",(1,0))]
        self.assertFalse(ldem_facts(self.target,self.home,a)[0]["favorite_home_setback"])
        a=self.away[:-1]+[game("2024-02-12","A","C",(0,1))]
        self.assertTrue(ldem_facts(self.target,self.home,a)[0]["favorite_home_setback"])
    def test_factual_criteria_and_unknown(self):
        self.assertIsNone(ldem_facts(self.target,[],[])[0]["outsider_seven_goals"])
        self.assertEqual(status(ldem_facts(self.target,[],[])[0]),"unknown")
        less=[game(m.day,m.home,m.away,(1,0) if m.home=="H" else (0,1)) for m in self.home]
        self.assertFalse(ldem_facts(self.target,less,self.away)[0]["outsider_seven_goals"])
        away=self.away[:2]+[game("2024-02-09","C","A",(0,3)),self.away[-1]]
        self.assertFalse(ldem_facts(self.target,self.home,away)[0]["favorite_conceded_two_away"])
    def test_future_and_duplicates_rejected(self):
        with self.assertRaises(ValueError):
            ldem_facts(self.target,self.home+[self.target],self.away)
        with self.assertRaises(ValueError):
            ldem_facts(self.target,self.home+self.home[:1],self.away)
    def test_top_venue(self):
        self.assertTrue(top_facts(self.target,"H",self.home,"TOP4")["eligible_top_venue"])
        self.assertFalse(top_facts(self.target,"A",self.away,"TOP4")["eligible_top_venue"])
        self.assertFalse(top_facts(self.target,"A",self.away,"TOP3")["eligible_top_venue"])
        self.assertTrue(top_facts(self.target,"A",self.away,"TOP2")["previous_opposite_venue"])
        self.assertEqual(top_evaluation(self.target,"en.1","A",self.away,{"A":"TOP2"},[])["status"],"unknown")
    def test_no_full_ldem_without_reviewed_context(self):
        self.assertEqual(ldem_evaluation(self.target,"en.1",self.home,self.away,{"A":"TOP2"},[])["status"],"unknown")
        c=[self.review("A","relative_strength"),self.review("A","stake",direction="defend",kind="title",concrete_consequence=True),
           self.review("A","favorite_scoring_capacity"),self.review("H","outsider_offensive_behaviour"),
           self.review("H","outsider_goal_distribution")]
        self.assertEqual(ldem_evaluation(self.target,"en.1",self.home,self.away,{"A":"TOP2"},c)["status"],"passed")
        self.assertEqual(ldem_evaluation(self.target,"en.1",self.home,self.away,{"A":"TOP2"},c[:-1])["status"],"unknown")
        self.assertIsNone(claim([dict(c[0],published_date=self.target.day)],self.target,"en.1","A","relative_strength"))
        self.assertIsNone(claim([c[0],c[0]],self.target,"en.1","A","relative_strength"))
    def test_five_seasons_and_true_top4(self):
        rows=[]
        for y,b in zip(range(2019,2024),["TOP1","TOP2","TOP2","TOP2","OTHER"]):
            e=dict(self.common,published_date=f"{y+1}-06-01")
            rows.append(dict(e,season=y,team="A",league="en.1",level=b,completed_season=True,
                             budget_evidence=e,ambition_evidence=e))
        self.assertEqual(classify(rows,"A","en.1",2024,"2024-08-01"),"TOP2")
        self.assertIsNone(classify(rows[:-1],"A","en.1",2024,"2024-08-01"))
        self.assertIsNone(classify(rows+[rows[0]],"A","en.1",2024,"2024-08-01"))
        rows=[dict(r,level="TOP4") for r in rows]
        self.assertIsNone(classify(rows,"A","en.1",2024,"2024-08-01"))
        self.assertEqual(classify([dict(r,maintenance_attested=True) for r in rows],"A","en.1",2024,"2024-08-01"),"TOP4")
        self.assertEqual(classify([dict(r,level="OTHER") for r in rows],"A","en.1",2024,"2024-08-01"),"OTHER")

if __name__=="__main__":
    unittest.main()
