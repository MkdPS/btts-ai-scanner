"""Regression tests for the public API query contracts."""
import unittest

from app.main import app


class ApiContractTests(unittest.TestCase):
    def test_recurrence_window_is_an_integer_query_parameter(self):
        """The browser sends '10'/'20' as URL strings; FastAPI must coerce them."""
        operation = app.openapi()["paths"]["/api/recurrence/fixtures"]["get"]
        parameters = {item["name"]: item for item in operation["parameters"]}
        window = parameters["window"]

        self.assertEqual(window["in"], "query")
        self.assertEqual(window["schema"]["type"], "integer")
        self.assertEqual(window["schema"]["minimum"], 10)
        self.assertEqual(window["schema"]["maximum"], 20)
        self.assertEqual(window["schema"]["multipleOf"], 10)

    def test_manual_odds_capture_only_accepts_live_observations(self):
        schema = app.openapi()["components"]["schemas"]["LiveOddsCapture"]["properties"]
        self.assertIn("live_entry", str(schema["capture_type"]))
        self.assertNotIn("pre_validation_goal", str(schema["capture_type"]))
        self.assertNotIn("captured_at", schema)


if __name__ == "__main__":
    unittest.main()
