import unittest
from scripts.validate_scan import validate


class ScanValidationTests(unittest.TestCase):
    def base_scan(self):
        return {
            "status": "ok",
            "generated_at": "2026-12-16T10:00:00+00:00",
            "matches_checked": 12,
            "selections_count": 1,
            "selections": [{
                "match_id": "match-1",
                "scanners": {
                    "BTTS": {
                        "selected": True, "score": 78.5,
                        "threshold": 75, "unit": "percent"
                    }
                }
            }]
        }

    def test_valid_selection(self):
        self.assertEqual(validate(self.base_scan())["status"], "valid")

    def test_rejects_missing_provider_id(self):
        scan = self.base_scan()
        scan["selections"][0].pop("match_id")
        with self.assertRaises(ValueError):
            validate(scan)

    def test_rejects_score_below_threshold(self):
        scan = self.base_scan()
        scan["selections"][0]["scanners"]["BTTS"]["score"] = 74.9
        with self.assertRaises(ValueError):
            validate(scan)

    def test_rejects_duplicate_selection(self):
        scan = self.base_scan()
        scan["selections"][0]["scanners"]["First Half Goal"] = {
            "selected": True, "score": 80, "threshold": 75,
            "unit": "points_out_of_100"
        }
        scan["selections"][0]["scanners"]["BTTS"]["unit"] = "percent"
        scan["selections"].append(scan["selections"][0])
        scan["selections_count"] = 2
        with self.assertRaises(ValueError):
            validate(scan)


if __name__ == "__main__":
    unittest.main()
