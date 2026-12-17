import unittest

from scripts.audit_history import audit_history_cache


class HistoricalCacheAuditTests(unittest.TestCase):
    def _cache(self):
        team = {
            "matches": 2,
            "home": {
                "matches": 1,
                "first_half_scored_rate": 50.0,
                "first_half_conceded_rate": 0.0,
                "first_half_sample_matches": 1,
                "late_scored_rate": 0.0,
                "late_conceded_rate": 50.0,
                "late_sample_matches": 1,
            },
            "away": {
                "matches": 1,
                "first_half_scored_rate": 0.0,
                "first_half_conceded_rate": 50.0,
                "first_half_sample_matches": 1,
                "late_scored_rate": 50.0,
                "late_conceded_rate": 0.0,
                "late_sample_matches": 1,
            },
            "btts_rate": 50.0,
            "first_half": {
                "scored_rate": 50.0, "conceded_rate": 0.0,
                "last5_form": None, "sample_matches": 2,
                "last5_event_matches": 2, "last5_window_matches": 2,
            },
            "late_goal": {
                "scored_rate": 0.0, "conceded_rate": 50.0,
                "last5_form": None, "sample_matches": 2,
                "last5_event_matches": 2, "last5_window_matches": 2,
            },
            "recent_matches": [
                {"date": "2026-01-02", "venue": "home", "event_available": True,
                 "first_half_scored": False, "first_half_conceded": False, "first_half_involvement": False,
                 "late_goal_scored": False, "late_goal_conceded": False, "late_goal_involvement": False},
                {"date": "2026-01-01", "venue": "away", "event_available": True,
                 "first_half_scored": False, "first_half_conceded": False, "first_half_involvement": False,
                 "late_goal_scored": False, "late_goal_conceded": False, "late_goal_involvement": False},
            ],
        }
        return {
            "generated_at": "2026-01-03T00:00:00Z",
            "leagues": {
                "league-1": {
                    "league_name": "Premier Division",
                    "country_code": "ENG",
                    "matches_processed": 2,
                    "event_matches_expected": 2,
                    "event_matches_cached": 1,
                    "event_coverage_percent": 50.0,
                    "events_complete": False,
                    "teams": {"team-1": team},
                }
            },
        }

    def test_valid_cache_reports_partial_event_history_as_warning(self):
        result = audit_history_cache(self._cache())
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["domestic_leagues_count"], 1)
        self.assertEqual(result["event_coverage_percent"], 50.0)
        self.assertEqual(result["leagues_with_incomplete_event_history"], 1)
        self.assertTrue(result["warnings"])

    def test_event_coverage_uses_verified_not_merely_cached_event_lists(self):
        cache = self._cache()
        league = cache["leagues"]["league-1"]
        league["event_matches_cached"] = 2
        league["event_matches_verified"] = 1
        league["event_coverage_percent"] = 50.0
        result = audit_history_cache(cache)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["event_matches_cached"], 2)
        self.assertEqual(result["event_matches_verified"], 1)
        self.assertEqual(result["event_coverage_percent"], 50.0)
        self.assertEqual(result["leagues_with_incomplete_event_history"], 1)

    def test_malformed_count_values_fail_audit_without_crashing(self):
        cache = self._cache()
        league = cache["leagues"]["league-1"]
        team = league["teams"]["team-1"]
        league["event_matches_expected"] = "not-a-number"
        team["matches"] = "unknown"
        result = audit_history_cache(cache)
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("event_matches_expected" in error for error in result["errors"]))
        self.assertTrue(any("matches" in error for error in result["errors"]))

    def test_recent_match_event_flags_and_venue_are_validated(self):
        cache = self._cache()
        row = cache["leagues"]["league-1"]["teams"]["team-1"]["recent_matches"][0]
        row["venue"] = "neutral"
        row["event_available"] = False
        row["first_half_involvement"] = True
        result = audit_history_cache(cache)
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("lieu du match" in error for error in result["errors"]))
        self.assertTrue(any("event_available" in error for error in result["errors"]))
        self.assertTrue(any("sans événement vérifié" in error for error in result["errors"]))

    def test_recent_match_verified_events_require_involvement_flags(self):
        cache = self._cache()
        row = cache["leagues"]["league-1"]["teams"]["team-1"]["recent_matches"][0]
        row["first_half_involvement"] = None
        result = audit_history_cache(cache)
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("indicateur first_half_involvement absent" in error for error in result["errors"]))

    def test_inconsistent_venue_totals_and_rates_fail_audit(self):
        cache = self._cache()
        team = cache["leagues"]["league-1"]["teams"]["team-1"]
        team["home"]["matches"] = 0
        team["btts_rate"] = 120
        result = audit_history_cache(cache)
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("domicile + extérieur" in error for error in result["errors"]))
        self.assertTrue(any("btts_rate" in error for error in result["errors"]))


if __name__ == "__main__":
    unittest.main()
