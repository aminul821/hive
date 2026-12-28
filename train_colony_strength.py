"""Predict bee frames at inspection from the previous 7 days of sensor data (MSPB D3/D4)."""
import re
from pathlib import Path
import numpy as np, pandas as pd, joblib
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import GroupKFold

BASE = Path("data/real_hive/mspb2/D3_D4")
MONTHS = {"may": 5, "june": 6, "july": 7, "aug": 8, "august": 8, "sept": 9, "september": 9,
          "oct": 10, "october": 10, "nov": 11, "november": 11}
rows = []
for season in ("D3", "D4"):
    s = pd.read_csv(BASE / season / f"{season}_sensor_data.csv", low_memory=False,
                    usecols=["published_at", "tag_number", "temperature", "humidity", "audio_density_ratio", "density_variation"])
    s["t"] = pd.to_datetime(s["published_at"], utc=True, format="mixed")
    tags = dict(tuple(s.groupby("tag_number")))
    p = pd.read_excel(BASE / season / f"{season}_phenotypic_data.xlsx", sheet_name=0)
    for col in p.columns:
        m = re.match(r"\s*([A-Za-z]+)\.? (\d+).*bees? frames", str(col), re.I)
        if not m or m[1].lower() not in MONTHS:
            continue
        day = pd.Timestamp(2021, MONTHS[m[1].lower()], int(m[2]), tz="UTC")
        for _, r in p.iterrows():
            y = pd.to_numeric(r[col], errors="coerce")
            tag = pd.to_numeric(r["Brood chamber"], errors="coerce")
            x = next((v for k, v in tags.items() if pd.notna(tag) and int(k) % 10000 == int(tag) % 10000), None)
            if pd.isna(y) or x is None:
                continue
            w = x[(x.t < day) & (x.t >= day - pd.Timedelta(days=7))]
            if len(w) < 100:
                continue
            f = {"hive": r["Hive"], "date": day, "y": float(y)}
            for c in ("temperature", "humidity", "audio_density_ratio", "density_variation"):
                f[c + "_mean"], f[c + "_std"] = w[c].mean(), w[c].std()
            rows.append(f)

d = pd.DataFrame(rows)
if d.empty or d.hive.nunique() < 5:
    raise SystemExit(f"Not enough matched data: {len(d)} rows")
X, y = d.drop(columns=["hive", "date", "y"]), d.y
model = make_pipeline(SimpleImputer(), RandomForestRegressor(n_estimators=300, min_samples_leaf=3, random_state=42))
err, base = [], []
for tr, te in GroupKFold(5).split(X, y, d.hive):
    model.fit(X.iloc[tr], y.iloc[tr])
    err += list(np.abs(model.predict(X.iloc[te]) - y.iloc[te]))
    base += list(np.abs(y.iloc[tr].mean() - y.iloc[te]))
print(f"rows={len(d)} hives={d.hive.nunique()} inspection_dates={d.date.nunique()}")
print(f"model MAE={np.mean(err):.2f} frames | guess-the-average MAE={np.mean(base):.2f}")
model.fit(X, y)
Path("models").mkdir(exist_ok=True)
joblib.dump({"model": model, "features": list(X.columns), "cv_mae": float(np.mean(err))}, "models/colony_strength.joblib")

# Stricter check: does the model beat simply knowing the inspection date?
date_err = []
for tr, te in GroupKFold(5).split(X, y, d.hive):
    means = y.iloc[tr].groupby(d.date.iloc[tr]).mean()
    date_err += list(np.abs(d.date.iloc[te].map(means).fillna(y.iloc[tr].mean()) - y.iloc[te]))
print(f"guess-from-date MAE={np.mean(date_err):.2f} frames")
