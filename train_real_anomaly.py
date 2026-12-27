"""
Train a real-data hive anomaly detector from the UFC Apiary Zenodo dataset.

This intentionally does NOT create health labels, activity values, or yield targets.
It fits an unsupervised IsolationForest to observed Apis mellifera telemetry.
An anomaly is an unusual sensor pattern, not a diagnosis of disease.

Dataset: https://doi.org/10.5281/zenodo.20399470 (CC BY 4.0)
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import classification_report  # reserved for future labelled evaluation

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "real_hive"
MODEL_DIR = ROOT / "models"
ZENODO_API = "https://zenodo.org/api/records/20399470"
FILES = ("dadosColmeia1Apis.csv", "dadosColmeia2Apis.csv")
FEATURES = ["temperature", "humidity", "weight"]


def download_dataset() -> list[Path]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(ZENODO_API, headers={"User-Agent": "HiveTrustAI/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        record = json.load(response)

    remote = {item["key"]: item["links"]["self"] for item in record.get("files", [])}
    paths = []
    for filename in FILES:
        if filename not in remote:
            raise RuntimeError(f"{filename} was not found in Zenodo record 20399470")
        target = DATA_DIR / filename
        if not target.exists():
            req = urllib.request.Request(remote[filename], headers={"User-Agent": "HiveTrustAI/1.0"})
            with urllib.request.urlopen(req, timeout=120) as response, target.open("wb") as output:
                output.write(response.read())
        paths.append(target)
    return paths


def load_real_readings(paths: list[Path]) -> pd.DataFrame:
    frames = []
    for path in paths:
        frame = pd.read_csv(path, sep=None, engine="python")
        frame.columns = [str(column).strip().lower() for column in frame.columns]
        missing = [column for column in FEATURES if column not in frame.columns]
        if missing:
            raise ValueError(f"{path.name} missing required columns: {missing}; found {list(frame.columns)}")
        frame = frame[["time", *FEATURES]] if "time" in frame.columns else frame[FEATURES]
        for column in FEATURES:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        if "time" in frame.columns:
            frame["time"] = pd.to_datetime(frame["time"], errors="coerce", utc=True)
        frame = frame.replace([np.inf, -np.inf], np.nan).dropna(subset=FEATURES)
        frame["source_file"] = path.name
        frames.append(frame)

    data = pd.concat(frames, ignore_index=True)
    # Keep physically valid sensor values; do not fabricate or impute measurements.
    data = data[
        data["temperature"].between(-5, 60)
        & data["humidity"].between(0, 100)
        & data["weight"].gt(0)
    ].copy()
    if len(data) < 100:
        raise RuntimeError(f"Only {len(data)} valid real observations found; refusing to train.")
    return data


def main() -> None:
    paths = download_dataset()
    data = load_real_readings(paths)

    # Chronological holdout when timestamps are available. This is a
    # distribution check only, not a supervised accuracy measurement.
    if "time" in data.columns and data["time"].notna().sum() > 0:
        data = data.sort_values("time", na_position="last")
    split = max(1, int(len(data) * 0.8))
    train = data.iloc[:split]
    holdout = data.iloc[split:]
    if len(train) < 100 or len(holdout) < 20:
        raise RuntimeError("Not enough observations for a chronological train/holdout split.")

    model = IsolationForest(
        n_estimators=300,
        contamination="auto",
        random_state=42,
        n_jobs=-1,
    )
    model.fit(train[FEATURES])
    holdout_scores = model.decision_function(holdout[FEATURES])
    holdout_flags = model.predict(holdout[FEATURES]) == -1

    MODEL_DIR.mkdir(exist_ok=True)
    artifact = {
        "model": model,
        "features": FEATURES,
        "dataset_doi": "10.5281/zenodo.20399470",
        "dataset_files": FILES,
        "training_rows": int(len(train)),
        "holdout_rows": int(len(holdout)),
        "method": "IsolationForest",
        "label_semantics": "unsupervised_anomaly_not_disease_diagnosis",
    }
    joblib.dump(artifact, MODEL_DIR / "hive_real_anomaly_model.joblib")

    print("REAL DATA TRAINING COMPLETE")
    print(f"Dataset: Zenodo 10.5281/zenodo.20399470 (Apis mellifera)")
    print(f"Valid observed rows: {len(data):,}")
    print(f"Training rows: {len(train):,}; chronological holdout: {len(holdout):,}")
    print(f"Holdout flagged as unusual: {holdout_flags.mean():.1%}")
    print(f"Holdout score median: {float(np.median(holdout_scores)):.4f}")
    print("Saved: models/hive_real_anomaly_model.joblib")
    print("IMPORTANT: anomaly flags are not validated disease labels or health accuracy.")


if __name__ == "__main__":
    main()
