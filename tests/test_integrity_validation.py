"""Focused regression tests for the Harvest Integrity Engine.

Run with: python -m unittest discover -s tests -v
"""
import unittest

import integrity


class HarvestIntegrityValidationTests(unittest.TestCase):
    def test_clean_harvest_uses_source_measurements(self):
        payload = {
            "hives": [{"hive": "H001", "before": 48.2, "after": 40.1}],
            "drop": 9999,  # untrusted aggregate must be ignored
            "extracted": 7.9,
            "recorded": 8.0,
            "moisture": 17.5,
        }
        status, reasons, evidence = integrity.evaluate(payload)
        self.assertEqual(status, integrity.MATCH, reasons)
        self.assertAlmostEqual(evidence["drop_kg"], 8.1, places=3)

    def test_missing_hives_fails_closed(self):
        status, reasons, _ = integrity.evaluate({"extracted": 1, "recorded": 1})
        self.assertEqual(status, integrity.MISMATCH)
        self.assertTrue(reasons)

    def test_missing_required_measurement_fails_closed(self):
        status, reasons, _ = integrity.evaluate({
            "hives": [{"hive": "H001", "before": 10, "after": 9}],
            "extracted": 1,
        })
        self.assertEqual(status, integrity.MISMATCH)
        self.assertTrue(any("recorded" in reason for reason in reasons))

    def test_negative_and_non_finite_values_fail_closed(self):
        for value in (-1, float("nan"), float("inf")):
            with self.subTest(value=value):
                status, reasons, _ = integrity.evaluate({
                    "hives": [{"hive": "H001", "before": 10, "after": 9}],
                    "extracted": value,
                    "recorded": 1,
                })
                self.assertEqual(status, integrity.MISMATCH)
                self.assertTrue(reasons)

    def test_duplicate_hive_measurements_are_rejected(self):
        status, reasons, _ = integrity.evaluate({
            "hives": [
                {"hive": "H001", "before": 10, "after": 9},
                {"hive": "H001", "before": 10, "after": 9},
            ],
            "extracted": 2,
            "recorded": 2,
        })
        self.assertEqual(status, integrity.MISMATCH)
        self.assertTrue(any("duplicate" in reason for reason in reasons))

    def test_invalid_moisture_is_rejected(self):
        for moisture in (-0.1, 100.1, "not-a-number"):
            with self.subTest(moisture=moisture):
                status, reasons, _ = integrity.evaluate({
                    "hives": [{"hive": "H001", "before": 10, "after": 9}],
                    "extracted": 1,
                    "recorded": 1,
                    "moisture": moisture,
                })
                self.assertEqual(status, integrity.MISMATCH)
                self.assertTrue(reasons)

    def test_non_object_payload_fails_closed(self):
        status, reasons, _ = integrity.evaluate(None)
        self.assertEqual(status, integrity.MISMATCH)
        self.assertTrue(reasons)


if __name__ == "__main__":
    unittest.main()
