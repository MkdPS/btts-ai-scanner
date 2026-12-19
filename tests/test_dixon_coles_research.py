import math
import unittest
from unittest.mock import patch
from experiments.model_validation.dixon_coles import (
    btts_probability_dc, collect, effective_rho, evaluate, fit_rho, recency_lambdas, tau, time_weight,
)


class DixonColesTests(unittest.TestCase):
    def test_independence_zero_rho(self):
        lh,la=1.6,1.3
        self.assertAlmostEqual(btts_probability_dc(lh,la,0),round(100*(1-math.exp(-lh))*(1-math.exp(-la)),2))

    def test_total_probability_preserved(self):
        for lh,la,rho in [(1.4,1.1,-.15),(6.,.2,-.25),(5.,4.,.25)]:
            p=lambda rate,n: math.exp(-rate)*rate**n/math.factorial(n)
            adjusted=sum(p(lh,h)*p(la,a)*tau(h,a,lh,la,rho) for h in range(2) for a in range(2))
            base=sum(p(lh,h)*p(la,a) for h in range(2) for a in range(2))
            self.assertAlmostEqual(adjusted,base,places=12)
            self.assertTrue(all(tau(h,a,lh,la,rho)>0 for h in range(2) for a in range(2)))

    def test_btts_closed_form_agrees_with_joint_probability(self):
        lh,la,rho=2.3,1.4,-.19
        actual=sum(math.exp(-lh-la)*lh**h*la**a/math.factorial(h)/math.factorial(a)*tau(h,a,lh,la,rho)
                   for h in range(1,30) for a in range(1,30))
        self.assertAlmostEqual(btts_probability_dc(lh,la,rho),round(100*actual,2))
        self.assertLess(btts_probability_dc(lh,la,0),btts_probability_dc(lh,la,rho))

    def test_recent_weight_and_leakage_guard(self):
        self.assertEqual(time_weight("2026-01-01","2026-04-01"),.5)
        self.assertGreater(time_weight("2026-03-31","2026-04-01"),.5)
        for day in ("2026-04-01","2026-04-02"):
            with self.assertRaises(ValueError):
                time_weight(day,"2026-04-01")
        match={"date":"2026-04-15","home_team_id":"h","away_team_id":"a"}
        past=[{"date":"2026-01-01","home_team_id":"h","away_team_id":"b","score_home":0,"score_away":0} for _ in range(4)]
        past += [{"date":"2026-04-14","home_team_id":"h","away_team_id":"b","score_home":4,"score_away":0}]
        past += [{"date":"2026-04-14","home_team_id":"c","away_team_id":"a","score_home":1,"score_away":1} for _ in range(5)]
        lh,_=recency_lambdas(match,past,1.,1.)
        self.assertGreater(lh,1.)

    def test_rho_fit_training_only_and_zero_data(self):
        sample={"score_home":1,"score_away":1,"lambda_regular":(1.,1.)}
        self.assertIsNone(fit_rho([sample]*29,"lambda_regular"))
        self.assertLess(fit_rho([sample]*100,"lambda_regular"),0)

    def test_holdout_labels_cannot_change_training_parameters(self):
        rows=[{"date":"2026-10-01","league":"l_3hvsne","score_home":1,"score_away":i%2,
               "outcome":bool(i%2),"lambda_regular":(1.,1.),"lambda_recent":(1.1,1.2),
               "current":60.,"league_rate":50.,"venue_market_rate":60.,"smoothed_poisson":45.,"recent_poisson":45.}
              for i in range(100)]
        test=dict(rows[0],date="2026-11-01")
        r1=evaluate(rows+[test]); r2=evaluate(rows+[dict(test,score_away=1,outcome=True)])
        for k in ("rho_regular","rho_recent","calibration_params"):
            self.assertEqual(r1[k],r2[k])

    def test_collect_same_day_not_in_features(self):
        from datetime import date,timedelta
        start=date(2026,1,1)
        def game(i,day,home="h",away="a"):
            return {"id":str(i),"date":day,"status":"finished","league_id":"l_3hvsne",
                    "source_catalogue":"PitchAPI /leagues","country":"GER","season":"2026",
                    "home_team_id":home,"away_team_id":away,"score_home":1,"score_away":0}
        games=[game(i,(start+timedelta(days=i)).isoformat()) for i in range(30)]
        target="2026-02-01"
        games+=[game(31,target),game(32,target,"b","c")]
        calls=[]
        def hist(prior,events):
            calls.append([r["date"] for r in prior]);return {"teams":{}}
        with patch("experiments.model_validation.dixon_coles.build_team_history",side_effect=hist):
            collect(games,target)
        self.assertEqual(len(calls),1)
        self.assertEqual(len(calls[0]),30)
        self.assertTrue(all(d<target for d in calls[0]))


if __name__=="__main__":
    unittest.main()
