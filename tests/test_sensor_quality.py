import unittest

import pandas as pd

from sensor_quality import assess_sensor_quality


class SensorQualityTests(unittest.TestCase):
    def frame(self, weights, gap_minutes=10):
        times = [pd.Timestamp("2025-01-01T00:00:00Z") +
                 pd.Timedelta(minutes=gap_minutes * i)
                 for i in range(len(weights))]
        return pd.DataFrame({"time": times, "weight": weights})

    def test_isolated_spike_and_recovery(self):
        result = assess_sensor_quality(self.frame([30, 30.1, 29.9, 22, 30, 30.1, 29.9]))
        self.assertIn("possible_transient_weight_spike", result.loc[3, "quality_flags"])
        self.assertIn("return_after_transient_spike", result.loc[4, "quality_flags"])

    def test_gap_is_flagged_and_large_change_not_called_health_event(self):
        df = self.frame([50, 50.1, 58, 58.1, 58.0, 58.2])
        df.loc[2:, "time"] = df.loc[2:, "time"] + pd.Timedelta(hours=4)
        result = assess_sensor_quality(df)
        self.assertIn("telemetry_gap", result.loc[2, "quality_flags"])
        self.assertIn("large_weight_change_after_gap", result.loc[2, "quality_flags"])

    def test_stable_level_shift_requires_windows(self):
        result = assess_sensor_quality(self.frame([40, 40.1, 39.9, 40, 40.1, 45, 45.1, 44.9, 45, 45.1]))
        self.assertIn("possible_persistent_weight_shift", result.loc[5, "quality_flags"])

    def test_unstable_change_is_review_not_level_shift(self):
        result = assess_sensor_quality(self.frame([40, 40.1, 39.9, 40, 40.1, 45, 42, 47, 43, 46]))
        self.assertNotIn("possible_persistent_weight_shift", result.loc[5, "quality_flags"])
        self.assertIn("large_weight_change_review", result.loc[5, "quality_flags"])

    def test_input_is_not_mutated(self):
        source = self.frame([30, 30, 30])
        original_columns = list(source.columns)
        assess_sensor_quality(source)
        self.assertEqual(list(source.columns), original_columns)


if __name__ == "__main__":
    unittest.main()
