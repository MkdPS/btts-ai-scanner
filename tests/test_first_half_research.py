import unittest
from unittest.mock import patch
from datetime import date,timedelta
from experiments.model_validation.first_half_research import (
    FEATURES,collect,evaluate,feature_vector,fit_logistic,predict_logistic,verified_flags,venue_features,
)


def game(i,day,home="h",away="a"):
    return {"id":str(i),"date":day,"status":"finished","league_id":"l_3hvsne","source_catalogue":"PitchAPI /leagues",
            "country":"GER","season":"2026","home_team_id":home,"away_team_id":away,
            "score_home":1,"score_away":0}


class FirstHalfResearchTests(unittest.TestCase):
    def test_first_half_stoppage_and_invalid_events(self):
        games=[game(1,"2026-10-01"),game(2,"2026-10-02"),game(3,"2026-10-03"),game(4,"2026-10-04")]
        events={"1":[{"event_type":"goal","minute":45,"minute_added":3,"team_id":"h"}],
                "2":[{"event_type":"goal","minute":46,"minute_added":0,"team_id":"h"}],
                "3":[{"event_type":"goal","minute":44,"minute_added":2,"team_id":"h"}],
                "4":[]}
        verified,flags,counts=verified_flags(games,events)
        self.assertEqual(flags,{"1":True,"2":False})
        self.assertEqual(counts["1"],(1,0))
        self.assertEqual(counts["2"],(0,0))
        self.assertNotIn("3",verified);self.assertNotIn("4",verified)

    def test_whole_market_not_team_scoring_rate(self):
        prior=[];flags={};counts={}
        for i in range(30):
            r=game(i,(date(2026,1,1)+timedelta(days=i)).isoformat(),
                   "h" if i%2 else "b","a" if i%2 else "c")
            prior.append(r);flags[r["id"]]=True;counts[r["id"]]=(1,1)
        pair=({"last5_form":100.},{"last5_form":100.})
        result=venue_features(game(99,"2026-02-01"),prior,flags,counts,1.,pair)
        self.assertEqual(result["recent_venue_rate"],100)
        self.assertEqual(result["concordant_recent"],100)
        self.assertGreater(result["poisson_goals"],80)

    def test_concordance_requires_all_components(self):
        prior=[];flags={};counts={}
        for i in range(30):
            r=game(i,(date(2026,1,1)+timedelta(days=i)).isoformat(),"h","a")
            prior.append(r);flags[r["id"]]=True;counts[r["id"]]=(1,1)
        result=venue_features(game(99,"2026-02-01"),prior,flags,counts,1.,
                              ({"last5_form":0.},{"last5_form":0.}))
        self.assertEqual(result["recent_venue_rate"],100)
        self.assertLess(result["concordant_recent"],75)

    def test_insufficient_events_no_score(self):
        self.assertIsNone(venue_features(game(99,"2026-02-01"),[],{}, {},.8,
                                        ({"last5_form":80.},{"last5_form":80.})))

    def test_same_day_is_not_in_features(self):
        start=date(2026,1,1)
        games=[game(i,(start+timedelta(days=i)).isoformat()) for i in range(30)]
        target="2026-02-01"
        games+=[game(31,target),game(32,target,"b","c")]
        calls=[]
        def hist(prior,events):
            calls.append([r["date"] for r in prior]);return {"teams":{}}
        with patch("experiments.model_validation.first_half_research.build_team_history",side_effect=hist):
            collect(games,{},target)
        self.assertEqual(len(calls),1)
        self.assertEqual(len(calls[0]),30)
        self.assertTrue(all(d<target for d in calls[0]))

    def test_fit_and_test_targets_are_separate(self):
        train=[dict({k:30 if i%2 else 70 for k in FEATURES},date="2026-10-01",league="l_3hvsne",
                    outcome=i%2==0,venue_min=60.,concordant_recent=60.) for i in range(100)]
        params=fit_logistic(train)
        self.assertGreater(predict_logistic(train[0],params),predict_logistic(train[1],params))
        test=dict(train[0],date="2026-11-01")
        result=evaluate(train+[test]); changed=evaluate(train+[dict(test,outcome=False)])
        self.assertEqual(result["logistic_parameters"],changed["logistic_parameters"])
        self.assertEqual(result["calibration_parameters"],changed["calibration_parameters"])

    def test_bad_features_fail_closed(self):
        row={key:50 for key in FEATURES}
        row["current"]=101
        with self.assertRaises(ValueError):feature_vector(row)
        self.assertIsNone(fit_logistic([]))


if __name__=="__main__":
    unittest.main()
