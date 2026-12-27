# Sensor telemetry quality checks

The UFC Apis mellifera data (Zenodo DOI: 10.5281/zenodo.20399470) shows
why missing telemetry and unusual weight readings must be separated from
colony-health inference.

## Observed dataset behaviour

Both files have a median sampling interval of about 10.4 minutes.

- Hive 1: 17 gaps exceed 30 minutes. The February 13 reading drops by about
  7.66 kg and returns by about 7.14 kg at the next sample, a strong candidate
  for an isolated transient reading.
- Hive 2: 105 gaps exceed 30 minutes, including seven over two hours. Several
  very large weight changes follow long gaps. Other large changes occur during
  regular sampling and need review.

These patterns do not establish sensor failure, harvest, feeding, hive
movement, calibration, or a colony-health issue.

## Detector rules

Run tests with:

~~~bash
python3 -m unittest discover -s tests -p 'test_sensor_quality.py' -v
~~~

Run the detector on the downloaded CSV files:

~~~bash
python3 - <<'PY'
import pandas as pd
from sensor_quality import assess_sensor_quality

for filename in ["dadosColmeia1Apis.csv", "dadosColmeia2Apis.csv"]:
    source = f"data/real_hive/{filename}"
    result = assess_sensor_quality(pd.read_csv(source))
    flagged = result[result["quality_flags"] != ""]
    print(f"\\n=== {filename}: {len(flagged)} flagged rows ===")
    print(flagged[["time", "weight", "weight_change_kg",
                   "telemetry_gap_minutes", "quality_flags"]].to_string(index=False))
    result.to_csv(source.replace(".csv", "_quality_checked.csv"), index=False)
PY
~~~

- `telemetry_gap`: more than 30 minutes since the previous reading.
- `possible_transient_weight_spike`: one reading differs from stable
  neighbouring windows, which agree with each other.
- `return_after_transient_spike`: the next reading follows a flagged spike.
- `possible_persistent_weight_shift`: five stable readings before and five
  after a boundary differ by at least 3 kg, with no long gaps in those windows.
- `large_weight_change_after_gap`: a large change follows a long telemetry gap.
- `large_weight_change_review`: a large change remains uncertain.

The thresholds are screening heuristics, not validated fault classifications.
The five-reading level-shift test is intentionally stricter than the previous
three-reading rule. It reduces premature shift labels but may miss gradual
changes or changes with noisy measurements.

## Interpretation boundary

These checks assess data quality only. They do not diagnose disease, infer
colony health, estimate honey yield, or prove a sensor fault. A possible
persistent weight shift could reflect a real mass change, sensor adjustment,
calibration change, or another unknown cause. Review flagged events against
inspection, maintenance, harvest, feeding, and calibration logs where
available.

Keep these flags separate from Isolation Forest anomaly scores and any future
expert-labelled health model.


## Live API and dashboard

The backend exposes `GET /api/sensor-data/<device_id>/quality?limit=200`. It assesses up to 500 recent stored readings and returns per-reading flags, a distinct flagged-row count, and counts by flag. Unknown devices return 404; invalid limits return 400. The owner dashboard requests this summary for provisioned devices and displays it separately from the health/yield prediction cards.
