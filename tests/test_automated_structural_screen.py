import unittest
from experiments.academy.automated_structural_screen import screen

class AutomatedStructuralScreenTests(unittest.TestCase):
    def test_scope_and_no_activation(self):
        report = screen()
        leagues = report["leagues"]
        self.assertEqual(len(leagues), 33)
        keys = {(x["country"], x["division"]) for x in leagues}
        self.assertEqual(len(keys), 33)
        self.assertTrue(keys.isdisjoint({("AT",2),("SC",2),("GR",2),("CH",2),("TR",2),("BE",2),("NL",2),("DK",2),("PT",2)}))
        self.assertEqual(sum(d == 1 for _, d in keys), 28)
        self.assertEqual(sum(d == 2 for _, d in keys), 5)
        self.assertNotIn(("PT",2), keys)
        self.assertFalse(report["production_activation"])
        for league in leagues:
            self.assertFalse(league["certified"])
            self.assertFalse(league["activation"])
            for club in league["clubs"]:
                self.assertFalse(club["certified"])
                self.assertFalse(club["activation"])

    def test_existing_history_is_consumed(self):
        leagues = {(x["country"],x["division"]):x for x in screen()["leagues"]}
        self.assertGreaterEqual(leagues["PT",1]["tables"], 5)
        self.assertTrue(leagues["PT",1]["clubs"])
