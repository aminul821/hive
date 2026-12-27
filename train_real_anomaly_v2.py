"""Experimental real-data anomaly models, separated by hive.

Uses only observed UFC Apis mellifera telemetry (Zenodo 10.5281/zenodo.20399470).
Compares hive-specific models with a pooled model using chronological holdouts.
Anomaly scores are not disease labels, health diagnoses, or yield predictions.
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "real_hive"
MODEL_DIR = ROOT / "models"
ZENODO_API = "https://zenodo.org/api/records/20399470"
FILES = ("dadosColmeia1Apis.csv", "dadosColmeia2Apis.csv")
BASE_FEATURES = ["temperature", "humidity", "weight"]
EXTERNAL_FEATURES = ["ext_temperature", "ext_humidity"]
FEATURES = [
    "temperature", "humidity", "weight",
    "ext_temperature", "ext_humidity",
    "inside_outside_temp_delta", "inside_outside_humidity_delta",
    "weight_change_per_hour", "temperature_change", "humidity_change",
    "hour_sin", "hour_cos",
]


def download_dataset() -> list[Path]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(ZENODO_API, headers={"User-Agent": "HiveTrustAI/1.0"})
    with urllib.request.urlopen(req, timeout=60) as response:
        record = json.load(response)
    remote = {item["key"]: item["links"]["self"] for item in record.get("files", [])}
    paths = []
    for filename in FILES:
        if filename not in remote:
            raise RuntimeError(f"{filename} not found in Zenodo record 20399470")
        target = DATA_DIR / filename
        if not target.exists():
            req = urllib.request.Request(remote[filename], headers={"User-Agent": "HiveTrustAI/1.0"})
            with urllib.request.urlopen(req, timeout=120) as response, target.open("wb") as out:
                out.write(response.read())
        paths.append(target)
    return paths


def load_hive(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [str(c).strip().lower() for c in df.columns]
    required = ["time", *BASE_FEATURES, *EXTERNAL_FEATURES]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{path.name} missing columns: {missing}")
    for col in BASE_FEATURES + EXTERNAL_FEATURES:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["time"] = pd.to_datetime(df["time"], errors="coerce", utc=True)
    df = df.replace([np.inf, -np.inf], np.nan)
    df = df.dropna(subset=["time", *BASE_FEATURES])
    df = df[
        df["temperature"].between(-5, 60)
        & df["humidity"].between(0, 100)
        & df["weight"].gt(0)
    ].copy()
    # Paired zero external readings are treated as unavailable sensor data.
    invalid_external = (df["ext_temperature"] == 0) & (df["ext_humidity"] == 0)
    df.loc[invalid_external, EXTERNAL_FEATURES] = np.nan
    df = df.sort_values("time").drop_duplicates(subset=["time"]).reset_index(drop=True)

    dt_hours = df["time"].diff().dt.total_seconds() / 3600.0
    valid_interval = dt_hours.between(1 / 120, 0.5)  # 30 seconds to 30 minutes
    df["weight_change_per_hour"] = df["weight"].diff() / dt_hours.where(valid_interval)
    df["temperature_change"] = df["temperature"].diff().where(valid_interval)
    df["humidity_change"] = df["humidity"].diff().where(valid_interval)
    df["inside_outside_temp_delta"] = df["temperature"] - df["ext_temperature"]
    df["inside_outside_humidity_delta"] = df["humidity"] - df["ext_humidity"]
    hour = df["time"].dt.hour + df["time"].dt.minute / 60.0
    df["hour_sin"] = np.sin(2 * np.pi * hour / 24.0)
    df["hour_cos"] = np.cos(2 * np.pi * hour / 24.0)
    return df


def make_pipeline() -> Pipeline:
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
        ("scaler", StandardScaler()),
        ("model", IsolationForest(
            n_estimators=300, contamination="auto",
            random_state=42, n_jobs=-1
        )),
    ])


def evaluate(name: str, train: pd.DataFrame, holdout: pd.DataFrame) -> dict:
    # Imputer and scaler are fitted only on training rows via the pipeline.
    pipeline = make_pipeline()
    pipeline.fit(train[FEATURES])
    scores = pipeline.decision_function(holdout[FEATURES])
    flags = pipeline.predict(holdout[FEATURES]) == -1
    result = {
        "name": name,
        "training_rows": int(len(train)),
        "holdout_rows": int(len(holdout)),
        "holdout_flagged_fraction": float(flags.mean()),
        "holdout_score_median": float(np.median(scores)),
        "features": FEATURES,
        "pipeline": pipeline,
        "label_semantics": "unsupervised_sensor_anomaly_not_disease_diagnosis",
    }
    print(
        f"{name}: train={len(train):,}, holdout={len(holdout):,}, "
        f"flagged={flags.mean():.1%}, median_score={np.median(scores):.4f}"
    )
    return result


def main() -> None:
    paths = download_dataset()
    hives = {path.stem: load_hive(path) for path in paths}
    splits = {}
    for name, df in hives.items():
        split = int(len(df) * 0.8)
        if split < 100 or len(df) - split < 20:
            raise RuntimeError(f"Insufficient observations for {name}")
        splits[name] = (df.iloc[:split].copy(), df.iloc[split:].copy())

    print("REAL-DATA MODEL COMPARISON (holdout rates are not accuracy)")
    results = {"dataset_doi": "10.5281/zenodo.20399470", "models": {}}
    model_artifacts = {}

    for name, (train, holdout) in splits.items():
        item = evaluate(f"hive_specific/{name}", train, holdout)
        model_artifacts[name] = item.pop("pipeline")
        results["models"][f"hive_specific/{name}"] = item

    pooled_train = pd.concat([pair[0] for pair in splits.values()], ignore_index=True)
    pooled_holdout = pd.concat([pair[1] for pair in splits.values()], ignore_index=True)
    pooled = evaluate("pooled/both_hives", pooled_train, pooled_holdout)
    model_artifacts["pooled"] = pooled.pop("pipeline")
    results["models"]["pooled/both_hives"] = pooled

    MODEL_DIR.mkdir(exist_ok=True)
    artifact = {
        "models": model_artifacts,
        "features": FEATURES,
        "dataset_doi": "10.5281/zenodo.20399470",
        "dataset_files": FILES,
        "evaluation": results,
        "external_zero_policy": "paired ext_temperature=0 and ext_humidity=0 treated as missing; training-median imputation",
        "time_gap_policy": "temporal differences excluded for intervals outside 30 seconds to 30 minutes",
        "label_semantics": "unsupervised_sensor_anomaly_not_disease_diagnosis",
    }
    output = MODEL_DIR / "hive_real_anomaly_models_v2.joblib"
    joblib.dump(artifact, output)
    report = MODEL_DIR / "hive_real_anomaly_models_v2_report.json"
    report.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Saved models: {output}")
    print(f"Saved evaluation report: {report}")
    print("No disease labels or yield targets were used. Flag rates are not accuracy.")


if __name__ == "__main__":
    main()
