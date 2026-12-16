import unittest

from app.scan_service import _kickoff_fields, _live_minute


class KickoffFieldTests(unittest.TestCase):
    def test_uses_time_utc_when_date_is_missing(self):
        result = _kickoff_fields({
            "date": None,
            "time_utc": "2026-12-17T19:45:00Z",
        })
        self.assertEqual(result["date"], "2026-12-17")
        self.assertEqual(result["kickoff_time_utc"], "2026-12-17T19:45:00Z")
        self.assertFalse(result["date_missing_from_provider"])
        self.assertEqual(result["date_source"], "time_utc")

    def test_preserves_provider_date_and_kickoff_time(self):
        result = _kickoff_fields({
            "date": "2026-12-17",
            "time_utc": "2026-12-17T19:45:00Z",
        })
        self.assertEqual(result["date"], "2026-12-17")
        self.assertEqual(result["date_source"], "date")
        self.assertEqual(result["kickoff_datetime_utc"], "2026-12-17T19:45:00Z")

    def test_does_not_invent_date_when_both_fields_are_missing(self):
        result = _kickoff_fields({})
        self.assertIsNone(result["date"])
        self.assertTrue(result["date_missing_from_provider"])
        self.assertIsNone(result["date_source"])


class LiveMinuteTests(unittest.TestCase):
    def test_reads_minute_from_live_clock_object(self):
        self.assertEqual(
            _live_minute({"data": {"clock": {"minute": 78}}}, {}),
            78,
        )

    def test_reads_stoppage_time_clock_string(self):
        self.assertEqual(
            _live_minute({"clock": "90+4"}, {}),
            90,
        )


if __name__ == "__main__":
    unittest.main()
