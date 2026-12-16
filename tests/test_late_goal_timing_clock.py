import unittest

from app.scan_service import _live_clock, _live_minute


class LiveClockTests(unittest.TestCase):
    def test_clock_string_preserves_elapsed_stoppage_time(self):
        self.assertEqual(_live_clock({"clock": "90+4"}, {}), (90, 4, None))
        self.assertEqual(_live_minute({"clock": "90+4"}, {}), 90)

    def test_match_minute_string_and_official_added_time(self):
        self.assertEqual(
            _live_clock(None, {"minute": "90+4", "added_time": 6}),
            (90, 4, 6),
        )

    def test_clock_object_preserves_elapsed_and_total_added_time(self):
        payload = {"data": {"clock": {"minute": "90+2", "added_time_total": 7}}}
        self.assertEqual(_live_clock(payload, {}), (90, 2, 7))

    def test_integer_elapsed_minute_after_90_is_normalized(self):
        self.assertEqual(_live_clock(None, {"minute": 93, "added_time_total": 5}), (90, 3, 5))

    def test_missing_official_added_time_stays_unknown(self):
        self.assertEqual(_live_clock(None, {"minute": "90+3"}), (90, 3, None))


if __name__ == "__main__":
    unittest.main()
