"""Per-hive baseline anomaly screening.

Compares the latest reading with the same hive's own recent history, so no
training file or other hive's data is needed. It flags sudden departures only:
slow drift moves the baseline with it. It is not a disease diagnosis.
"""
import numpy as np
import pandas as pd

WINDOW = "3D"
MIN_HISTORY = 50
THRESHOLD = 5.0
# Smallest spread assumed for each signal, so a very steady hive is not oversensitive.
FLOORS = {"temperature": 0.5, "humidity": 3.0}
WEIGHT_STEP_KG = 0.5


def predict(readings):
    if not readings:
        raise ValueError("No sensor readings available")

    df = pd.DataFrame(readings).copy()
    df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce", utc=True)
    columns = ["temperature", "humidity", "weight"]
    for col in columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = (
        df.replace([np.inf, -np.inf], np.nan)
        .dropna(subset=["created_at", *columns])
        .sort_values("created_at")
        .drop_duplicates("created_at")
        .set_index("created_at")
    )
    if df.empty:
        raise ValueError("No valid sensor readings")

    latest_time = df.index[-1]
    latest = df.iloc[-1]
    history = df.iloc[:-1]
    history = history[history.index >= latest_time - pd.Timedelta(WINDOW)]

    result = {
        "model": "Per-hive 3-day baseline (experimental)",
        "label_semantics": "sudden_change_screening_not_disease_diagnosis",
        "readings_used": len(df),
        "history_readings": len(history),
    }
    if len(history) < MIN_HISTORY:
        return {**result, "status": "learning_baseline", "anomaly": None,
                "decision_score": None, "signals": []}

    scores = {}
    for col, floor in FLOORS.items():
        median = history[col].median()
        spread = max(1.4826 * (history[col] - median).abs().median(), floor)
        scores[col] = abs(latest[col] - median) / spread

    # Weight is compared with the last hour only, because it moves with forage.
    recent = history[history.index >= latest_time - pd.Timedelta("60min")]
    if not recent.empty:
        scores["weight"] = abs(latest["weight"] - recent["weight"].median()) / WEIGHT_STEP_KG

    signals = [col for col, score in scores.items() if score > THRESHOLD]
    return {**result, "status": "ok", "anomaly": bool(signals),
            "decision_score": round(float(max(scores.values())), 3),
            "signals": signals}
