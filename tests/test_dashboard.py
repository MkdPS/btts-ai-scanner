import unittest
import shutil
import subprocess
from pathlib import Path


class DashboardSafetyTests(unittest.TestCase):
    def test_history_displays_fixture_kickoff_date_not_selection_date(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertIn("function kickoffDateLabel(item)", dashboard)
        self.assertIn("const values=[kickoffDateLabel(row)", dashboard)
        self.assertIn("row.kickoff_datetime_utc||row.date||\"\"", dashboard)
        self.assertNotIn("const values=[row.selected_at?new Date(row.selected_at)", dashboard)

    def test_dashboard_uses_text_nodes_for_dynamic_content(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertNotIn(".innerHTML", dashboard)
        self.assertIn('function node(tag,className,text)', dashboard)
        self.assertIn('function renderDiagnostics()', dashboard)


    def test_selected_matches_are_sorted_by_kickoff_and_grouped_in_paris_time(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertIn("function kickoffTimestamp(item)", dashboard)
        self.assertIn('timeZone:"Europe/Paris"', dashboard)
        self.assertIn("return ta-tb;", dashboard)
        self.assertIn("const dayA=localDayKey(a.item),dayB=localDayKey(b.item);", dashboard)
        self.assertIn("if(timedA!==timedB)return timedA?-1:1;", dashboard)
        self.assertIn("function localDayKey(item)", dashboard)
        self.assertIn("const day=localDayKey(item);", dashboard)

    def test_dashboard_does_not_invent_midnight_for_date_only_fixtures(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertIn('if(!/T\\d{2}:\\d{2}/.test(String(raw)))return "Horaire non communiqué";', dashboard)
        self.assertIn('return raw.trim();', dashboard)

    def test_dashboard_shows_global_historical_event_coverage(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertIn("Historique PitchAPI", dashboard)
        self.assertIn("leagues_with_complete_event_history", dashboard)
        self.assertIn("history_generated_at", dashboard)

    def test_dashboard_exposes_retained_and_below_threshold_evaluation_tracking(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="evaluationgrid"', dashboard)
        self.assertIn("performanceData.evaluations", dashboard)
        self.assertIn("Sous le seuil", dashboard)
        self.assertIn("market_outcome", dashboard)

    def test_versioned_audit_is_separate_from_raw_journal(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertIn("performanceData.prospective_audit", dashboard)
        self.assertIn('id="rawEvaluationGrid"', dashboard)
        self.assertIn("heure de publication certifiée", dashboard)
        self.assertIn("Aucun ROI sans cotes vérifiées", dashboard)
        self.assertIn("Aucune observation versionnée admissible", dashboard)

    def test_dashboard_displays_btts_threshold_reliability_and_calibration(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertIn("Fiabilité observée · BTTS ≥ 75/100", dashboard)
        self.assertIn('thresholds.BTTS?.["75"]', dashboard)
        self.assertIn("Le score /100 sert au classement", dashboard)
        self.assertIn("réussite observée", dashboard)

    def test_dashboard_has_no_duplicate_selection_container_ids(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertEqual(dashboard.count('id="cards"'), 1)
        self.assertEqual(dashboard.count('id="listTitle"'), 1)
        self.assertEqual(dashboard.count('id="listCount"'), 1)

    def test_manual_live_odds_picker_only_lists_pending_btts_selections(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertIn('row.scanner==="BTTS"&&(row.status==="pending"||!row.status)', dashboard)
        self.assertIn('capture_type:"live_entry"', dashboard)
        self.assertNotIn('pre_validation_goal</option>', dashboard)

    def test_dashboard_exposes_data_quality_and_calibration_notes(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="diaggrid"', dashboard)
        self.assertIn("Échantillon insuffisant", dashboard)
        self.assertIn("non encore calibrée", dashboard)
        self.assertIn("Échantillon encore limité", dashboard)


    @unittest.skipUnless(shutil.which("node"), "Node.js absent : tests des fonctions d’affichage ignorés")
    def test_dashboard_live_status_and_scan_freshness(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        helpers = dashboard[dashboard.index("function scanAgeMs("):dashboard.index("function selectionsFor(")]
        checks = """
const assert=require("node:assert/strict");
const now=Date.parse("2026-12-19T21:00:00Z");
const past={kickoff_datetime_utc:"2026-12-19T20:00:00Z"};
const future={kickoff_datetime_utc:"2026-12-20T20:00:00Z"};
const fresh="2026-12-19T20:59:30Z";
const old="2026-12-19T19:00:00Z";
assert.equal(statusLabel("not_started",past,fresh,now),"COUP D’ENVOI PASSÉ · STATUT À VÉRIFIER");
assert.equal(statusLabel("not_started",future,fresh,now),"À VENIR");
assert.equal(statusLabel("not_started",{date:"2026-12-19"},fresh,now),"PROGRAMMÉ · HORAIRE NON VÉRIFIÉ");
assert.equal(statusLabel("live",past,fresh,now),"EN DIRECT AU SCAN");
assert.equal(statusLabel("live",past,old,now),"LIVE AU DERNIER SCAN · À VÉRIFIER");
assert.equal(statusLabel("live",future,fresh,now),"STATUT INCOHÉRENT · À VÉRIFIER");
assert.equal(statusLabel("finished",past,old,now),"TERMINÉ");
assert.equal(statusLabel("not_live",past,fresh,now),"STATUT NON CONFIRMÉ");
assert.equal(scanFreshness(old,now).warning,true);
assert.equal(scanFreshness(fresh,now).warning,false);
assert.equal(scanFreshness("2026-12-19",now).warning,true);
assert.equal(scanFreshness("2026-12-19T22:00:00Z",now).warning,true);
"""
        subprocess.run(["node", "-e", helpers + checks], check=True)

    def test_dashboard_distinguishes_empty_live_evaluation_from_below_threshold(self):
        dashboard = Path("app/dashboard.html").read_text(encoding="utf-8")
        self.assertIn("Aucun match live admissible évalué lors du dernier scan", dashboard)
        self.assertIn("Scan planifié toutes les 30 min (retards possibles)", dashboard)
        self.assertIn("scanFreshness(data.generated_at)", dashboard)


if __name__ == "__main__":
    unittest.main()
