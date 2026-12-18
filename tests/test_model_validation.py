import unittest
from experiments.model_validation.pilot import smooth, valid_events, metrics, btts_candidate

class PilotTests(unittest.TestCase):
    def test_smoothing_uses_only_given_counts_and_prior(self):
        self.assertAlmostEqual(smooth(1.0,5,0.0),0.5)
        self.assertAlmostEqual(smooth(1.0,10,1.0),1.0)
    def test_goal_event_data_requires_both_scores_and_valid_phase(self):
        match={"id":"m","home_team_id":"h","away_team_id":"a","score_home":1,"score_away":0}
        self.assertIsNone(valid_events(match,{"m":[{"event_type":"goal","minute":10,"team_id":"a"}]}))
        self.assertIsNone(valid_events(match,{"m":[{"event_type":"goal","minute":95,"team_id":"h"}]}))
        self.assertIsNotNone(valid_events(match,{"m":[{"event_type":"goal","minute":45,"team_id":"h"}]}))
    def test_no_selection_is_not_zero_percent_success(self):
        self.assertIsNone(metrics([(74,True)],True)["hit_rate"])
        self.assertIsNone(metrics([(80,True)],False)["brier"])
    def test_no_league_goals_means_no_estimate(self):
        self.assertIsNone(btts_candidate({}, {}, {}, [{"score_home":0,"score_away":0}]))
