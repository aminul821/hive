# Real-data AI training

HiveTrust's original `train_model.py` generates synthetic examples and must not be described as training on observed field data.

The new `train_real_anomaly.py` downloads the two public **Apis mellifera** sensor CSVs from the UFC Federal University of Ceará apiary dataset and trains an unsupervised Isolation Forest using only measured internal temperature, humidity, and hive weight.

## Run

```bash
python3 -m pip install -r requirements.txt
python3 train_real_anomaly.py
```

The script downloads the CSVs into `data/real_hive/` and writes `models/hive_real_anomaly_model.joblib`. The data is licensed CC BY 4.0.

Dataset: Jucá dos Santos et al., *Hive Monitoring (Apis mellifera and Stingless Bees) and Rainfall Data - Federal University of Ceará (UFC) Apiary*, Zenodo, DOI: 10.5281/zenodo.20399470.

## Scientific limitations

- These files contain real sensor observations, not expert-confirmed healthy/diseased labels. The model therefore detects unusual sensor patterns; it does **not** diagnose disease or estimate clinical risk accuracy.
- The selected Apis mellifera files do not provide the four inputs required by the current predictor (bee activity is absent). The anomaly model uses only the three measured features.
- This dataset does not provide measured honey harvest/yield targets. Do not train or report a honey-yield model from these files.
- The dataset is from Brazil, not India. It is a real-data baseline, not locally validated for Indian apiaries.
- Keep the existing synthetic models and inference path separate until a labelled, relevant dataset is acquired and evaluated. Do not overwrite existing production model artifacts with this unsupervised artifact.

A future supervised health model needs inspection labels (for example Varroa infestation, queen status, colony population, or mortality) aligned to sensor history. A defensible yield model needs actual harvest measurements paired with pre-harvest observations.
