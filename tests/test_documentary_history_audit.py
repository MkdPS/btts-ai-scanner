import unittest
from experiments.academy import documentary_history_audit as audit

YEARS = range(2021, 2026)
CUTOFF = "2026-12-31"


class DocumentaryHistoryAuditTests(unittest.TestCase):
    def test_dubai_new_club_not_five_seasons(self):
        path = [{"season_start": y} for y in (2023, 2024, 2025)]
        rows = audit.evidence("AE", 1, "Dubai United", YEARS, CUTOFF, path)
        self.assertEqual([(r["season_start"], r["division"]) for r in rows], [(2022, 3)])
        self.assertEqual(audit.evidence("AE", 1, "Dubai United", YEARS, CUTOFF, path+rows), [])
        self.assertEqual(audit.evidence("AE", 1, "Dubai United II", YEARS, CUTOFF, path), [])
        self.assertEqual(audit.evidence("AE", 2, "Dubai United", YEARS, CUTOFF, path), [])
        self.assertEqual(audit.evidence("AE", 1, "Dubai United", YEARS, "2026-12-30", path), [])
        notes = audit.foundation_notes("AE", 1, "Dubai United", YEARS, CUTOFF)
        result = audit.disposition(YEARS, [r["season_start"] for r in path+rows], notes, CUTOFF)
        self.assertEqual(result["status"], "documented_gaps")
        self.assertEqual(result["actual_years"], [2022, 2023, 2024, 2025])
        self.assertEqual(result["explained_missing_years"], [2021])
        self.assertEqual(result["unexplained_missing_years"], [])
        self.assertFalse(result["admission_use"])

    def test_notes_do_not_mask_unknown_or_future_evidence(self):
        note = audit.foundation_notes("AE", 1, "Dubai United", YEARS, CUTOFF)[0]
        for n in ({**note, "source_url": "http://example.org"},
                  {**note, "admission_use": True}, {**note, "reviewed_date": "2027-01-01"}):
            result = audit.disposition(YEARS, [2022, 2023, 2024, 2025], [n], CUTOFF)
            self.assertEqual(result["status"], "unexplained_gaps")
        result = audit.disposition(YEARS, [2023, 2024, 2025], [note], CUTOFF)
        self.assertEqual(result["unexplained_missing_years"], [2022])
        result = audit.disposition(YEARS, YEARS, [note], CUTOFF)
        self.assertEqual(result["status"], "complete_five_seasons")
        self.assertEqual(result["explained_missing_years"], [])

    def test_summary_separates_identity_and_history(self):
        complete = audit.disposition(YEARS, YEARS, [], CUTOFF)
        leagues = [{"country":"IT", "division":2, "clubs":[
            {"club":"Vicenza", "team_id":"a", "documentary_history_audit":audit.unresolved_identity()},
            {"club":"LR Vicenza", "team_id":"b", "documentary_history_audit":audit.unresolved_identity()},
            {"club":"Other", "team_id":"c", "documentary_history_audit":complete}]}]
        report = audit.summarize(leagues)
        self.assertEqual(report["status_counts"], {"identity_unresolved":2,"complete_five_seasons":1})
        self.assertEqual(len(report["exceptions"]), 2)
        self.assertFalse(report["admission_use"])
