# Real-data anomaly models v2

Run:

```bash
python3 -m py_compile train_real_anomaly_v2.py
python3 train_real_anomaly_v2.py
```

This experimental trainer uses the two *Apis mellifera* CSV files from the UFC Apiary Zenodo dataset (DOI: 10.5281/zenodo.20399470, CC BY 4.0). It creates chronological 80/20 splits independently for each hive and compares two hive-specific Isolation Forest pipelines with one pooled pipeline evaluated on the combined per-hive holdouts.

## Data handling

- Internal temperature, humidity, and weight are required observed measurements.
- Paired external temperature/humidity zeros are treated as unavailable external-sensor readings, not real environmental values.
- External features are imputed with medians learned from each model's training partition only.
- Temporal differences are calculated after sorting timestamps. Differences across gaps outside 30 seconds to 30 minutes are left missing and imputed from training data.
- Hour-of-day is represented cyclically.
- Scaling and imputation are fitted inside each training pipeline to avoid holdout leakage.

## Outputs

- `models/hive_real_anomaly_models_v2.joblib`: two hive-specific pipelines and one pooled pipeline.
- `models/hive_real_anomaly_models_v2_report.json`: row counts, holdout anomaly fractions, and median anomaly scores.

## Scientific limitations

The holdout anomaly fraction is not accuracy. The dataset does not provide expert-verified disease labels or a ground-truth healthy/unhealthy classification. An anomaly is an unusual multivariate sensor pattern, not a disease diagnosis. This dataset also does not provide validated honey-yield targets, so these models do not predict yield. Results are from two Brazilian apiary hives and are not validated for Indian apiaries or other sensor installations.

The v2 trainer is experimental and does not replace or modify the existing trainer, model artifacts, or production prediction API.
