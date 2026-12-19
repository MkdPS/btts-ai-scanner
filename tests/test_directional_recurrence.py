import unittest
from datetime import date, datetime, timedelta, timezone

from app.directional_recurrence import build_directional_watchlist, directional_profile, window_profile


class DirectionalTests(unittest.TestCase):
    def rows(self, scored=8, conceded=8, market="late_goal", venue="home", n=10):
        return [{"date": (date(2026,12,18)-timedelta(days=i)).isoformat(), "venue":venue if i<5 else ("away" if venue=="home" else "home"),
                 "event_available":True, f"{market}_scored":i<scored, f"{market}_conceded":i<conceded}
                for i in range(n)]

    def profile(self, scored, conceded, market="late_goal", venue="home"):
        return window_profile(self.rows(scored,conceded,market,venue),10,date(2026,12,19),venue,market)

    def test_strict_both_directions_not_average(self):
        for market in ("first_half","late_goal"):
            self.assertTrue(directional_profile(self.profile(8,0,market),self.profile(0,8,market,"away"))["rules"]["opponent_concordance"])
            self.assertFalse(directional_profile(self.profile(10,0,market),self.profile(0,6,market,"away"))["rules"]["opponent_concordance"])
            self.assertFalse(directional_profile(self.profile(0,8,market),self.profile(8,0,market,"away"))["rules"]["opponent_concordance"])

    def test_exact_75_on_twenty(self):
        a=window_profile(self.rows(15,0,n=20),20,date(2026,12,19),"home","late_goal")
        b=window_profile(self.rows(0,15,venue="away",n=20),20,date(2026,12,19),"away","late_goal")
        self.assertTrue(directional_profile(a,b)["rules"]["opponent_concordance"])

    def test_no_missing_or_same_day_leakage(self):
        rows=self.rows() 
        rows[0]["event_available"]=False
        self.assertIsNone(window_profile(rows,10,date(2026,12,19),"home","late_goal"))
        rows=self.rows()
        rows[0]["date"]="2026-12-19"
        self.assertIsNone(window_profile(rows,10,date(2026,12,19),"home","late_goal"))
        rows=self.rows()
        rows[0]["date"]=rows[1]["date"]
        self.assertIsNone(window_profile(rows,10,date(2026,12,19),"home","late_goal"))

    def test_venue_confirmation_is_separate(self):
        rows=self.rows()
        for row in rows: row["venue"]="away"
        a=window_profile(rows,10,date(2026,12,19),"home","late_goal")
        p=directional_profile(a,self.profile(0,8,venue="away"))
        self.assertTrue(p["rules"]["opponent_concordance"])
        self.assertFalse(p["rules"]["venue_concordance"])
        self.assertIsNone(p["team_venue_scored_rate"])

    def test_scheduled_only_both_markets_and_directed_team_identity(self):
        now=datetime(2026,12,19,12,tzinfo=timezone.utc)
        match={"id":"m","status":"scheduled","time_utc":"2026-12-20T15:00:00Z",
            "league":{"id":"l","name":"League"},"home_team":{"id":"h","name":"H"},"away_team":{"id":"a","name":"A"}}
        for market in ("first_half","late_goal"):
            cache={"generated_at":now.isoformat(),"leagues":{"l":{"country":"France","league_name":"League","season":"2026","teams":{
                "h":{"recent_matches":self.rows(8,0,market)}, "a":{"recent_matches":self.rows(0,8,market,"away")}}}}}
            result=build_directional_watchlist([match,dict(match,id="past",time_utc="2026-12-19T10:00:00Z"),
                dict(match,id="live",status="live"), dict(match,id="unknown",time_utc="2026-12-20")],cache,10,now,market)
            self.assertEqual(result["matches_count"],1)
            self.assertEqual(result["candidates"][0]["team_id"],"h")
            self.assertEqual(result["prediction_type"],"pre_match_directional_concordance")
            cache["leagues"]["l"]["league_name"]="Domestic Cup"
            self.assertEqual(build_directional_watchlist([match],cache,10,now,market)["matches_count"],0)
            cache["generated_at"]="2026-12-15T00:00:00Z"
            self.assertEqual(build_directional_watchlist([match],cache,10,now,market)["status"],"stale_history")

    def test_opposite_direction(self):
        now=datetime(2026,12,19,12,tzinfo=timezone.utc)
        match={"id":"m","status":"upcoming","time_utc":"2026-12-20T15:00:00Z","league":{"id":"l"},
               "home_team":{"id":"h"},"away_team":{"id":"a"}}
        cache={"generated_at":now.isoformat(),"leagues":{"l":{"country":"France","league_name":"Ligue 1","teams":{
            "h":{"recent_matches":self.rows(0,8)}, "a":{"recent_matches":self.rows(8,0,venue="away")}}}}}
        x=build_directional_watchlist([match],cache,10,now,"late_goal")
        self.assertEqual([(r["side"],r["team_id"]) for r in x["candidates"]],[("away","a")])
