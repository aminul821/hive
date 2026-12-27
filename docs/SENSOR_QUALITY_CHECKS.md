# Sensor telemetry quality checks

The observed UFC Apis mellifera telemetry (Zenodo DOI: 10.5281/zenodo.20399470)
shows that data-quality events should be separated from possible colony-health
signals.

## Findings from the current dataset inspection

Both files have a typical sampling interval of about 10.4 minutes.

- Hive 1: 17 gaps exceed 30 minutes and one exceeds two hours. Its largest
  weight changes (about -7.66 kg and +7.14 kg) occur roughly 10.4 minutes
  apart and return toward the previous level. This pattern is consistent with
  an isolated transient reading, but the cause is unknown.
- Hive 2: 105 gaps exceed 30 minutes and seven exceed two hours. Its largest
  changes include +8.40 kg after about 563 minutes, +7.83 kg after about
  5,187 minutes, and -8.82 kg after about 154 minutes. Those changes follow
  substantial telemetry gaps and should not be interpreted as bee-health
  events. Other large changes occur within normal sampling intervals and
  require review.

These observations do not establish a faulty sensor, calibration event,
harvest, feeding, hive movement, or colony-health issue. The dataset alone
does not identify the physical cause.

## Run the quality checks

~~~bash
python3 - <<'PY'
import pandas as pd
from sensor_quality import assess_sensor_quality

for filename in ["dadosColmeia1Apis.csv", "dadosColmeia2Apis.csv"]:
    path = f"data/real_hive/{filename}"
    df = pd.read_csv(path)
    checked = assess_sensor_quality(df)
    print(f"\\n=== {filename} ===")
    flagged = checked[checked["quality_flags"] != ""]
    print(flagged[
        ["time", "weight", "weight_change_kg", "telemetry_gap_minutes",
         "quality_flags", "quality_note"]
    ].to_string(index=False))
    output = path.replace(".csv", "_quality_checked.csv")
    checked.to_csv(output, index=False)
    print(f"Saved {output}")
PY
~~~

## Flag meanings

- telemetry_gap: more than 30 minutes since the previous recorded sample.
- possible_transient_weight_spike: a reading differs sharply from adjacent
  readings and the following reading returns near the prior level.
- return_after_transient_spike: the next reading returns toward the
  surrounding level after a flagged isolated spike.
- possible_persistent_weight_shift: at least three subsequent readings
  remain near a new level and away from the prior level.
- large_weight_change_after_gap: a large weight change follows a long gap.
- large_weight_change_review: a large change is not clearly transient or
  persistent, or there are too few later readings to assess it.

The thresholds are initial screening heuristics, not validated fault
classification thresholds. Review flagged records against maintenance,
inspection, harvest, feeding, and sensor-calibration logs where available.

## Important boundary

These checks assess telemetry quality only. They do not diagnose disease,
infer colony health, estimate honey yield, or prove a sensor fault. Keep these
flags separate from the unsupervised Isolation Forest anomaly scores and from
any future expert-labelled health model.
