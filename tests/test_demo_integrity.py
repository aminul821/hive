"""Tests for the safe, non-persistent demo integrity scenarios."""
import unittest

import demo_integrity


class DemoIntegrityTests(unittest.TestCase):
    def test_clean_harvest_passes(self):
        result = demo_integrity.run_scenario("clean")
        self.assertTrue(result["passed"])
        self.assertEqual(result["status"], "MATCH")

    def test_forged_weight_mismatch_is_detected(self):
        result = demo_integrity.run_scenario("forged")
        self.assertTrue(result["passed"])
        self.assertEqual(result["status"], "MISMATCH")
        self.assertTrue(result["reasons"])

    def test_duplicate_mismatches_trigger_repeat_signal(self):
        result = demo_integrity.run_scenario("duplicate")
        self.assertTrue(result["passed"])
        self.assertTrue(any(
            finding["check"] == "repeat_offender"
            for finding in result["report"]["findings"]
        ))

    def test_cross_hive_event_is_not_double_attributed(self):
        result = demo_integrity.run_scenario("cross-hive")
        self.assertTrue(result["passed"])
        self.assertEqual(
            result["report"]["harvests_with_multi_hive_attribution_gap"], 1
        )

    def test_scenarios_are_explicitly_non_persistent_test_data(self):
        for name in demo_integrity.scenarios():
            result = demo_integrity.run_scenario(name)
            self.assertTrue(result["test_data"])
            self.assertFalse(result["persisted"])


if __name__ == "__main__":
    unittest.main()
