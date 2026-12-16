import unittest
from pathlib import Path


class DashboardSafetyTests(unittest.TestCase):
    def test_dashboard_uses_text_nodes_for_dynamic_content(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertNotIn(".innerHTML", dashboard)
        self.assertIn('function node(tag,className,text)', dashboard)
        self.assertIn('function renderDiagnostics()', dashboard)

    def test_dashboard_exposes_data_quality_and_calibration_notes(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="diaggrid"', dashboard)
        self.assertIn("Échantillon insuffisant", dashboard)
        self.assertIn("non encore calibrée", dashboard)
        self.assertIn("Échantillon encore limité", dashboard)


if __name__ == "__main__":
    unittest.main()
