import unittest

from app.recurrence_engine import build_global_recurrence, build_recurrence_fixtures, _is_league_competition


class GlobalRecurrenceTests(unittest.TestCase):
    def _cache(self, recent, second_recent=None):
        teams = {
            "team-1": {
                "team_id": "team-1", "team_name": "Team One",
                "matches": len(recent), "recent_matches": recent,
            }
        }
        if second_recent is not None:
            teams["team-2"] = {
                "team_id": "team-2", "team_name": "Team Two",
                "matches": len(second_recent), "recent_matches": second_recent,
            }
        return {
            "generated_at": "2026-12-17T00:00:00Z",
            "source": "PitchAPI",
            "leagues": {
                "league-1": {
                    "league_id": "league-1", "league_name": "Test League",
                    "country": "Test", "competition_type": "league",
                    "season": "2026/2027", "teams": teams,
                }
            },
        }

    def _rows(self, venue, scored=True, conceded=False):
        rows = []
        for index in range(10):
            actual_venue = venue if index < 5 else ("away" if venue == "home" else "home")
            rows.append({
                "date": f"2026-12-{17-index:02d}",
                "venue": actual_venue,
                "event_available": True,
                "first_half_scored": scored if actual_venue == venue else False,
                "first_half_conceded": conceded if actual_venue == venue else False,
                "first_half_involvement": scored or conceded,
                "late_goal_scored": scored if actual_venue == venue else False,
                "late_goal_conceded": conceded if actual_venue == venue else False,
                "late_goal_involvement": scored or conceded,
            })
        return rows

    def test_recent_first_half_and_late_rates_are_separate(self):
        recent = []
        for index in range(10):
            recent.append({
                "date": f"2026-12-{17-index:02d}", "venue": "home",
                "event_available": True,
                "first_half_scored": index < 8,
                "first_half_conceded": False,
                "first_half_involvement": index < 9,
                "late_goal_scored": index < 7,
                "late_goal_conceded": index == 0,
                "late_goal_involvement": index < 8,
            })
        result = build_global_recurrence(self._cache(recent))
        team = result["teams"][0]
        self.assertEqual(team["first_half"]["10"]["scored_rate"], 80.0)
        self.assertTrue(team["first_half"]["10"]["qualified_rates"]["scored_rate"])
        self.assertFalse(team["late_goal"]["10"]["qualified_rates"]["scored_rate"])
        self.assertEqual(result["minimum_team_recurrence_rate"], 75.0)
        self.assertEqual(result["recurrence_levels"], {"10": "recent", "20": "confirmed"})
        self.assertEqual(team["first_half"]["10"]["involvement_rate"], 90.0)
        self.assertEqual(team["late_goal"]["10"]["scored_rate"], 70.0)
        self.assertTrue(team["first_half"]["10"]["eligible"])


    def test_exactly_75_percent_meets_team_recurrence_threshold(self):
        recent = []
        for index in range(10):
            valid = index < 8
            recent.append({
                "date": f"2026-12-{17-index:02d}", "venue": "home",
                "event_available": valid,
                "first_half_scored": index < 6 if valid else None,
                "first_half_conceded": False if valid else None,
                "first_half_involvement": index < 6 if valid else None,
                "late_goal_scored": False if valid else None,
                "late_goal_conceded": False if valid else None,
                "late_goal_involvement": False if valid else None,
            })
        result = build_global_recurrence(self._cache(recent))
        metrics = result["teams"][0]["first_half"]["10"]
        self.assertEqual(metrics["scored_rate"], 75.0)
        self.assertTrue(metrics["qualified_rates"]["scored_rate"])

    def test_missing_event_history_is_not_counted_as_zero(self):
        recent = [
            {"date": f"2026-12-{17-index:02d}", "venue": "home",
             "event_available": index < 7,
             "first_half_scored": True if index < 7 else None,
             "first_half_conceded": False if index < 7 else None,
             "first_half_involvement": True if index < 7 else None,
             "late_goal_scored": False if index < 7 else None,
             "late_goal_conceded": False if index < 7 else None,
             "late_goal_involvement": False if index < 7 else None}
            for index in range(10)
        ]
        result = build_global_recurrence(self._cache(recent))
        metrics = result["teams"][0]["first_half"]["10"]
        self.assertEqual(metrics["sample_matches"], 7)
        self.assertEqual(metrics["scored_rate"], 100.0)
        self.assertFalse(metrics["eligible"])
        self.assertEqual(metrics["coverage_percent"], 70.0)

    def test_twenty_match_window_requires_fifteen_verified_events(self):
        recent = [
            {"date": f"2026-{12 if index < 17 else 11:02d}-{17-index if index < 17 else 30-index:02d}",
             "venue": "home", "event_available": True,
             "first_half_scored": False, "first_half_conceded": False,
             "first_half_involvement": False, "late_goal_scored": False,
             "late_goal_conceded": False, "late_goal_involvement": False}
            for index in range(20)
        ]
        result = build_global_recurrence(self._cache(recent))
        self.assertTrue(result["teams"][0]["first_half"]["20"]["eligible"])

    def test_fixture_radar_crosses_home_and_away_recent_patterns(self):
        home_recent = self._rows("home", scored=True, conceded=False)
        away_recent = self._rows("away", scored=False, conceded=True)
        cache = self._cache(home_recent, away_recent)
        fixtures = [{
            "id": "fixture-1", "date": "2026-12-18",
            "time_utc": "2026-12-18T18:00:00Z",
            "league": {"id": "league-1", "name": "Test League", "country": "Test"},
            "home_team": {"id": "team-1", "name": "Team One"},
            "away_team": {"id": "team-2", "name": "Team Two"},
        }]
        result = build_recurrence_fixtures(fixtures, cache, "first_half", 10, "scored_rate")
        self.assertEqual(result["candidates_count"], 1)
        candidate = result["fixtures"][0]
        self.assertEqual(candidate["home_signal"], 100.0)
        self.assertEqual(candidate["home_basis"], "home")
        self.assertEqual(candidate["away_basis"], "away")
        self.assertEqual(candidate["unit"], "descriptive_index_not_probability")

    def test_fixture_radar_excludes_matches_without_both_team_profiles(self):
        cache = self._cache(self._rows("home"))
        fixtures = [{
            "id": "fixture-1", "league": {"id": "league-1"},
            "home_team": {"id": "team-1"}, "away_team": {"id": "missing"},
        }]
        result = build_recurrence_fixtures(fixtures, cache)
        self.assertEqual(result["candidates_count"], 0)
        self.assertEqual(result["fixtures_without_eligible_team_profiles"], 1)

    def test_old_cache_without_recent_history_is_reported(self):
        cache = self._cache([])
        del cache["leagues"]["league-1"]["teams"]["team-1"]["recent_matches"]
        result = build_global_recurrence(cache)
        self.assertEqual(result["teams_missing_recent_history"], 1)
        self.assertEqual(result["teams_count"], 0)



    def test_global_recurrence_excludes_cups_and_international_competitions(self):
        cache = self._cache(self._rows("home"))
        cache["leagues"]["cup-1"] = {
            "league_id": "cup-1", "league_name": "FA Cup",
            "country": "England", "teams": {
                "team-1": {
                    "team_id": "team-1", "team_name": "Team One",
                    "matches": 10, "recent_matches": self._rows("home"),
                }
            },
        }
        cache["leagues"]["international-1"] = {
            "league_id": "international-1", "league_name": "Champions League",
            "country": "International", "teams": {
                "team-1": {
                    "team_id": "team-1", "team_name": "Team One",
                    "matches": 10, "recent_matches": self._rows("home"),
                }
            },
        }
        result = build_global_recurrence(cache)
        self.assertEqual(result["teams_count"], 1)
        self.assertEqual(result["excluded_cup_or_international_competitions"], 2)
        self.assertEqual(result["scope"], "domestic_league_competitions_only")
        self.assertEqual(result["teams"][0]["league_name"], "Test League")

    def test_fixture_radar_does_not_use_cup_team_profiles(self):
        cache = self._cache(self._rows("home"), self._rows("away"))
        cache["leagues"]["cup-1"] = {
            "league_id": "cup-1", "league_name": "Copa Nacional",
            "country": "Test", "teams": {
                "team-1": {
                    "team_id": "team-1", "team_name": "Team One",
                    "matches": 10, "recent_matches": self._rows("home"),
                },
                "team-2": {
                    "team_id": "team-2", "team_name": "Team Two",
                    "matches": 10, "recent_matches": self._rows("away"),
                },
            },
        }
        fixture = [{
            "id": "cup-fixture", "league": {"id": "cup-1", "name": "Copa Nacional"},
            "home_team": {"id": "team-1"}, "away_team": {"id": "team-2"},
        }]
        result = build_recurrence_fixtures(fixture, cache)
        self.assertEqual(result["candidates_count"], 0)
        self.assertEqual(result["fixtures_without_eligible_team_profiles"], 1)



    def test_verified_turkish_1_lig_overrides_international_provider_country(self):
        self.assertTrue(_is_league_competition({
            "league_id": "l_1BFfna",
            "league_name": "1. Lig",
            "country": "INT",
            "country_code": "INT",
        }))

    def test_classifier_excludes_continental_leagues_even_with_generic_league_metadata(self):
        cache = self._cache(self._rows("home"))
        for key, name, country in (
            ("ucl", "UEFA Champions League", "Europe"),
            ("uel", "UEFA Europa League", "UEFA"),
            ("uecl", "UEFA Conference League", "International"),
            ("lib", "Copa Libertadores", "South America"),
            ("cup", "League Cup", "England"),
            ("taca", "Taça de Portugal", "Portugal"),
        ):
            cache["leagues"][key] = {
                "league_id": key,
                "league_name": name,
                "country": country,
                "competition_type": "league",
                "teams": {
                    "team-1": {
                        "team_id": "team-1", "team_name": "Team One",
                        "matches": 10, "recent_matches": self._rows("home"),
                    }
                },
            }

        result = build_global_recurrence(cache)
        self.assertEqual(result["teams_count"], 1)
        self.assertEqual(result["excluded_cup_or_international_competitions"], 6)
        self.assertEqual(result["teams"][0]["league_name"], "Test League")

    def test_classifier_uses_country_code_when_country_name_is_missing(self):
        from app.recurrence_engine import _is_league_competition

        self.assertTrue(_is_league_competition({
            "league_name": "Premier Division",
            "country_code": "ENG",
        }))
        self.assertTrue(_is_league_competition({
            "league_name": "1. Division",
            "country_code": "DEN",
        }))
        self.assertTrue(_is_league_competition({
            "league_name": "Premier Division",
            "country_code": "ENG",
            "competition_type": "league",
        }))
        self.assertFalse(_is_league_competition({
            "league_name": "Premier Division",
            "country_code": "INT",
        }))

    def test_classifier_rejects_country_only_ambiguous_competitions(self):
        from app.recurrence_engine import _is_league_competition

        self.assertTrue(_is_league_competition({
            "league_name": "Premier Division",
            "country": "England",
        }))
        self.assertFalse(_is_league_competition({
            "league_name": "FA Cup",
            "country": "England",
        }))
        self.assertFalse(_is_league_competition({
            "league_name": "Puchar Polski",
            "country": "Poland",
        }))
        self.assertFalse(_is_league_competition({
            "league_name": "Turkish Cup",
            "country": "Turkey",
        }))
        self.assertFalse(_is_league_competition({
            "league_name": "National Competition",
            "country": "France",
            "competition_type": "tournament",
        }))

    def test_classifier_rejects_competitions_without_domestic_country_evidence(self):
        cache = self._cache(self._rows("home"))
        cache["leagues"]["ambiguous"] = {
            "league_id": "ambiguous",
            "league_name": "Premier Division",
            "teams": {
                "team-1": {
                    "team_id": "team-1", "team_name": "Team One",
                    "matches": 10, "recent_matches": self._rows("home"),
                }
            },
        }
        result = build_global_recurrence(cache)
        self.assertEqual(result["teams_count"], 1)
        self.assertEqual(result["excluded_cup_or_international_competitions"], 1)


if __name__ == "__main__":
    unittest.main()
