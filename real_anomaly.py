from pathlib import Path
from datetime import datetime, timezone
import joblib
import numpy as np
import pandas as pd

MODEL_PATH = Path(__file__).resolve().parent / "models" / "hive_real_anomaly_models_v2.joblib"

_artifact = None


def load_model():
    global _artifact
    if _artifact is None:
        _artifact = joblib.load(MODEL_PATH)
    return _artifact


def predict(readings):
    if not readings:
        raise ValueError("No sensor readings available")

    df = pd.DataFrame(readings).copy()

    df["created_at"] = pd.to_datetime(
        df["created_at"], errors="coerce", utc=True
    )

    for col in ["temperature", "humidity", "weight"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = (
        df.replace([np.inf, -np.inf], np.nan)
        .dropna(subset=["created_at", "temperature", "humidity", "weight"])
        .sort_values("created_at")
        .drop_duplicates("created_at")
    )

    if df.empty:
        raise ValueError("No valid sensor readings")

    dt = df["created_at"].diff().dt.total_seconds() / 3600
    valid = dt.between(1 / 120, 0.5)

    df["weight_change_per_hour"] = (
        df["weight"].diff() / dt.where(valid)
    )
    df["temperature_change"] = df["temperature"].diff().where(valid)
    df["humidity_change"] = df["humidity"].diff().where(valid)

    # External sensors are not currently stored.
    # Leave unavailable measurements missing for pipeline imputation.
    df["ext_temperature"] = np.nan
    df["ext_humidity"] = np.nan
    df["inside_outside_temp_delta"] = np.nan
    df["inside_outside_humidity_delta"] = np.nan

    hour = (
        df["created_at"].dt.hour
        + df["created_at"].dt.minute / 60
    )
    df["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    df["hour_cos"] = np.cos(2 * np.pi * hour / 24)

    artifact = load_model()
    features = artifact["features"]
    pipeline = artifact["models"]["pooled"]

    latest = df.iloc[[-1]][features]
    score = float(pipeline.decision_function(latest)[0])
    prediction = int(pipeline.predict(latest)[0])

    return {
        "anomaly": prediction == -1,
        "decision_score": round(score, 6),
        "model": "Zenodo V2 IsolationForest - pooled",
        "dataset_doi": artifact["dataset_doi"],
        "label_semantics": artifact["label_semantics"],
        "readings_used": len(df),
        "external_weather_available": False,
    }
