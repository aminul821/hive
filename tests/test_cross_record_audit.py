"""Regression tests for cross-record supply-chain audit attribution."""
import unittest

import integrity


class CrossRecordAuditTests(unittest.TestCase):
    def test_multi_hive_event_is_not_credited_in_full_to_each_hive(self):
        harvests = [{
            "hives": [
                {"hive": "H1", "before": 20, "after": 18},
                {"hive": "H2", "before": 30, "after": 28},
            ],
            "recorded": 4.0,
            "status": integrity.MATCH,
        }]
        batches = [{"hive": "H1", "qty": 3.0},
                   {"hive": "H2", "qty": 3.0}]
        report = integrity.audit_all(harvests, batches)
        self.assertEqual(report["harvests_with_multi_hive_attribution_gap"], 1)
        ledger_findings = [
            item for item in report["findings"]
            if item["check"] == "unaccounted_origin"
        ]
        self.assertEqual({item["hive"] for item in ledger_findings}, {"H1", "H2"})
        for item in ledger_findings:
            self.assertEqual(item["evidence"]["attributable_harvested_kg"], 0.0)
            self.assertEqual(item["evidence"]["ambiguous_multi_hive_harvests"], 1)

    def test_single_hive_harvest_reconciles_with_batch(self):
        harvests = [{
            "hives": [{"hive": "H1", "before": 20, "after": 18}],
            "recorded": 2.0,
            "status": integrity.MATCH,
        }]
        batches = [{"hive": "H1", "qty": 2.0}]
        status, reasons, evidence = integrity.check_hive_ledger(
            "H1", harvests, batches
        )
        self.assertEqual(status, integrity.MATCH, reasons)
        self.assertEqual(evidence["attributable_harvested_kg"], 2.0)

    def test_repeat_mismatch_is_reported_as_review_signal(self):
        harvests = [
            {"hives": [{"hive": "H1"}], "status": integrity.MISMATCH},
            {"hives": [{"hive": "H1"}], "status": integrity.MISMATCH},
        ]
        status, reasons, evidence = integrity.check_repeat_offender(
            "H1", harvests
        )
        self.assertEqual(status, integrity.MISMATCH)
        self.assertEqual(evidence["mismatches"], 2)
        self.assertTrue(reasons)

    def test_malformed_records_do_not_crash_audit(self):
        report = integrity.audit_all(
            [None, "bad", {"hives": "not-a-list"}],
            [None, {"hive": "H1", "qty": 1.0}],
        )
        self.assertEqual(report["hives_audited"], 1)
        self.assertIn("interpretation", report)

    def test_capacity_uses_only_attributable_single_hive_records(self):
        harvests = [
            {"hives": [{"hive": "H1"}], "recorded": 30.0},
            {"hives": [{"hive": "H1"}, {"hive": "H2"}],
             "recorded": 50.0},
        ]
        status, reasons, evidence = integrity.check_hive_capacity(
            "H1", harvests, max_per_season=40.0
        )
        self.assertEqual(status, integrity.MATCH, reasons)
        self.assertEqual(evidence["attributable_season_total_kg"], 30.0)
        self.assertEqual(evidence["ambiguous_multi_hive_harvests"], 1)


if __name__ == "__main__":
    unittest.main()
