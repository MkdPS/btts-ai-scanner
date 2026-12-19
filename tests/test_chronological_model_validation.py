import unittest
from unittest.mock import patch
from experiments.model_validation.chronological import (
    calibrated, clean_archive, collect, compare, fit_calibration, metrics,
)


def game(i, day, home="h", away="a", league="l_3hvsne"):
    return {"id":str(i),"date":day,"status":"finished","league_id":league,
            "source_catalogue":"PitchAPI /leagues","country":"GER","season":"2026/2027",
            "home_team_id":home,"away_team_id":away,"score_home":1,"score_away":0}


class ChronologicalValidationTests(unittest.TestCase):
    def test_strict_domestic_cutoff_and_duplicates(self):
        rows=[game(1,"2026-10-01"),game(2,"2026-12-19"),game(3,"2026-10-01",league="l_0bfbkO"),
              game(4,"2026-10-01"),game(4,"2026-10-01")]
        groups, exclusions=clean_archive(rows,"2026-12-18")
        self.assertEqual(sum(map(len,groups.values())),1)
        self.assertEqual(exclusions["duplicate_id"],2)
        self.assertEqual(exclusions["after_cutoff"],1)
        self.assertEqual(exclusions["outside_domestic_whitelist"],1)

    def test_quarantine_ambiguous_team_date(self):
        rows, quality=collect([game(1,"2026-10-01"),game(2,"2026-10-01","h","b")],{},"2026-12-18")
        self.assertEqual(quality["eligible_domestic_rows"],0)
        self.assertEqual(quality["excluded"]["ambiguous_team_date_rows"],2)
        self.assertFalse(rows["btts"])

    def test_current_day_never_enters_history(self):
        from datetime import date,timedelta
        start=date(2026,1,1)
        games=[game(i,(start+timedelta(days=i)).isoformat()) for i in range(30)]
        target_day="2026-02-01"
        games += [game(31,target_day),game(32,target_day,"b","c")]
        calls=[]
        def history(prior, events):
            calls.append([r["date"] for r in prior]); return {"teams":{}}
        with patch("experiments.model_validation.chronological.build_team_history",side_effect=history):
            collect(games,{},target_day)
        self.assertEqual(len(calls),1)
        self.assertEqual(len(calls[0]),30)
        self.assertTrue(all(d<target_day for d in calls[0]))

    def test_test_target_cannot_change_calibration(self):
        train=[{"date":"2026-10-01","league":"l_3hvsne","outcome":i%2==0,
                "current":30 if i%2 else 70,"league_rate":50,"venue_market_rate":60,
                "smoothed_poisson":60} for i in range(100)]
        test=dict(train[0],date="2026-11-01")
        a=compare({"btts":train+[test]})["btts"]
        b=compare({"btts":train+[dict(test,outcome=not test["outcome"])]})["btts"]
        self.assertEqual(a["calibration_parameters"],b["calibration_parameters"])
        self.assertEqual(a["training_n"],100)

    def test_calibration_and_score_metrics(self):
        self.assertIsNone(fit_calibration([(50,True)]*100))
        p=fit_calibration([(20,False),(80,True)]*50)
        self.assertLess(calibrated(20,p),calibrated(80,p))
        m=metrics([{"current":75,"outcome":True}],"current",False)
        self.assertEqual(m["selected"],1)
        self.assertIsNone(m["brier"])
        self.assertIsNone(metrics([{"current":74.99,"outcome":True}],"current",True)["hit_rate"])

if __name__=="__main__":
    unittest.main()
