import unittest
from datetime import datetime, timedelta, timezone

import real_anomaly


def series(count=100, **last):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    rows = [{"created_at": start + timedelta(minutes=10 * i),
             "temperature": 35.0, "humidity": 65.0, "weight": 40.0}
            for i in range(count)]
    rows[-1].update(last)
    return rows


class RealAnomalyTests(unittest.TestCase):
    def test_steady_readings_are_normal(self):
        self.assertFalse(real_anomaly.predict(series())["anomaly"])

    def test_sudden_changes_are_flagged(self):
        for name, value in (("temperature", 30.0), ("humidity", 90.0), ("weight", 36.0)):
            result = real_anomaly.predict(series(**{name: value}))
            self.assertEqual(result["signals"], [name])

    def test_short_history_gives_no_verdict(self):
        self.assertIsNone(real_anomaly.predict(series(10))["anomaly"])

    def test_order_does_not_matter(self):
        rows = series(temperature=30.0)
        self.assertTrue(real_anomaly.predict(rows[::-1])["anomaly"])


if __name__ == "__main__":
    unittest.main()
