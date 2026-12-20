import unittest
from datetime import date
from experiments.team_goal_a.context_features import (
    Goal, Observation, profile, event_indicators, four_directions, combined_state,
)

D=date(2026,12,20)
def obs(id, day, scored=1, conceded=0, level=2, venue="home", goals=None, ht_s=None, ht_c=None, competition="league"):
    return Observation(str(id),date(2026,12,day),venue,"Opponent "+str(id),level,scored,conceded,ht_s,ht_c,goals,competition)

class ContextTests(unittest.TestCase):
    def test_strict_cutoff_cups_duplicate_and_missing_level(self):
        rows=[obs(1,19),obs(2,20),obs(3,21),obs(4,18,competition="cup"),
              obs(5,17),obs(5,17),obs(6,16,level=None),obs(7,15,level=4)]
        p=profile(rows,D,2)
        self.assertEqual(p["matches"],3)
        self.assertEqual(p["metrics"]["scored"]["n"],3)
        self.assertEqual(p["metrics"]["reference"]["n"],1)
        self.assertEqual(p["metrics"]["conceded_comparable_or_weaker"]["n"],2)
        self.assertEqual(p["event_known"],0)
        self.assertIsNone(p["metrics"]["reaction"]["rate_pct"])
    def test_venue_fixed_window(self):
        rows=[obs(i,i,venue="home" if i<14 else "away") for i in range(10,20)]
        self.assertEqual(profile(rows,D,3,5,"home")["matches"],0)
        self.assertEqual(profile(rows,D,3,10,"home")["matches"],4)
    def test_reaction_without_equalizing(self):
        goals=(Goal("opponent",1,15),Goal("opponent",1,18),Goal("team",2,80,"penalty"))
        e=event_indicators(obs(1,12,1,2,goals=goals,ht_s=0,ht_c=2))
        self.assertTrue(e["reaction"])
        self.assertFalse(e["equalized"])
        self.assertTrue(e["late_scored"])
        self.assertFalse(e["scored_excl_penalty_og"])
        self.assertIsNone(e["lead_lost"])
    def test_lead_loss_and_regain_equal_minute(self):
        g=(Goal("team",1,10,"open_play"),Goal("opponent",1,35),Goal("team",1,35,"own_goal"))
        e=event_indicators(obs(1,12,2,1,goals=g,ht_s=2,ht_c=1))
        self.assertTrue(e["opening"]);self.assertTrue(e["lead_lost"]);self.assertTrue(e["regain"])
        self.assertTrue(e["scored_excl_penalty_og"])
    def test_event_errors_and_ht_unknown(self):
        a=obs(1,12,1,1,goals=(Goal("team",1,10),))
        self.assertEqual(event_indicators(a),{})
        b=obs(2,13,0,0,goals=())
        self.assertFalse(event_indicators(b)["opening"])
        p=profile([a,b],D,2)
        self.assertEqual(p["metrics"]["first_half_scored"]["n"],1)
        self.assertEqual(p["metrics"]["opening"]["n"],1)
    def test_btts_no_probability_missing_one_direction(self):
        a=profile([obs(i,i,level=2) for i in range(10,14)],D,2)
        b=profile([],D,2)
        self.assertEqual(combined_state(four_directions(a,b).values()),"insufficient")
    def test_unknown_goal_type_not_negative(self):
        e=event_indicators(obs(1,12,1,0,goals=(Goal("team",1,47),)))
        self.assertIsNone(e["scored_excl_penalty_og"])
        self.assertFalse(e["late_scored"])

if __name__=="__main__":unittest.main()
