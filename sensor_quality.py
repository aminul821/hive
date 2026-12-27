"""Telemetry quality screening, deliberately separate from colony-health inference."""
from __future__ import annotations

import pandas as pd

EXPECTED_INTERVAL_MINUTES = 30.0
LARGE_WEIGHT_CHANGE_KG = 3.0
SPIKE_DEVIATION_KG = 3.0
SPIKE_BASELINE_TOLERANCE_KG = 1.5
LEVEL_WINDOW_ROWS = 5
LEVEL_WINDOW_SPREAD_KG = 2.5


def assess_sensor_quality(
    data: pd.DataFrame,
    *,
    time_col: str = "time",
    weight_col: str = "weight",
    gap_threshold_minutes: float = EXPECTED_INTERVAL_MINUTES,
    weight_change_threshold_kg: float = LARGE_WEIGHT_CHANGE_KG,
) -> pd.DataFrame:
    """Flag gaps, isolated spikes, candidate level shifts, and uncertain steps.

    Level shifts require five stable observations on both sides, separated by
    a meaningful median difference, with no long gaps in either window.
    All labels are screening hints; they do not identify physical causes.
    """
    missing = [c for c in (time_col, weight_col) if c not in data.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    out = data.copy()
    out[time_col] = pd.to_datetime(out[time_col], errors="coerce", utc=True)
    out[weight_col] = pd.to_numeric(out[weight_col], errors="coerce")
    out = out.dropna(subset=[time_col]).sort_values(time_col).reset_index(drop=True)
    out["telemetry_gap_minutes"] = out[time_col].diff().dt.total_seconds() / 60
    out["weight_change_kg"] = out[weight_col].diff()
    out["quality_flags"] = ""
    out["quality_note"] = ""

    def add(i: int, flag: str, note: str) -> None:
        existing = out.at[i, "quality_flags"]
        if flag not in existing.split(";"):
            out.at[i, "quality_flags"] = ";".join(x for x in (existing, flag) if x)
            out.at[i, "quality_note"] = " ".join(
                x for x in (out.at[i, "quality_note"], note) if x
            )

    weights = out[weight_col]
    gaps = out["telemetry_gap_minutes"]

    # A gap is a data-availability event, irrespective of weight movement.
    for i in range(1, len(out)):
        gap = gaps.iloc[i]
        if pd.notna(gap) and gap > gap_threshold_minutes:
            add(i, "telemetry_gap",
                f"No sample was recorded for {gap:.1f} minutes before this reading.")

    # Detect isolated points using local windows on both sides. Require regular
    # sampling around the point and agreement between the two baseline medians.
    for i in range(3, len(out) - 3):
        left = weights.iloc[i - 3:i]
        right = weights.iloc[i + 1:i + 4]
        local_gaps = gaps.iloc[i - 2:i + 4]
        value = weights.iloc[i]
        if (left.isna().any() or right.isna().any() or pd.isna(value)
                or local_gaps.isna().any()
                or (local_gaps > gap_threshold_minutes).any()):
            continue
        left_med, right_med = float(left.median()), float(right.median())
        baseline = (left_med + right_med) / 2
        if (abs(left_med - right_med) <= SPIKE_BASELINE_TOLERANCE_KG
                and abs(float(value) - baseline) >= SPIKE_DEVIATION_KG):
            add(i, "possible_transient_weight_spike",
                "This isolated reading differs from stable neighbouring windows; inspect the load-cell record.")

    # Candidate level shift: five stable observations before and after the
    # boundary, no long gaps, and a median step >= configured threshold.
    for i in range(LEVEL_WINDOW_ROWS, len(out) - LEVEL_WINDOW_ROWS + 1):
        before = weights.iloc[i - LEVEL_WINDOW_ROWS:i]
        after = weights.iloc[i:i + LEVEL_WINDOW_ROWS]
        window_gaps = gaps.iloc[i - LEVEL_WINDOW_ROWS + 1:i + LEVEL_WINDOW_ROWS]
        if (before.isna().any() or after.isna().any()
                or window_gaps.isna().any()
                or (window_gaps > gap_threshold_minutes).any()):
            continue
        if (float(before.max() - before.min()) > LEVEL_WINDOW_SPREAD_KG
                or float(after.max() - after.min()) > LEVEL_WINDOW_SPREAD_KG):
            continue
        delta = float(after.median() - before.median())
        if abs(delta) >= weight_change_threshold_kg:
            add(i, "possible_persistent_weight_shift",
                f"Two stable five-reading windows differ by {delta:+.2f} kg; physical cause is unknown.")

    # Large single-step changes not explained by a gap, spike, or sustained
    # stable shift remain explicitly uncertain.
    for i in range(1, len(out)):
        change = out.at[i, "weight_change_kg"]
        if pd.isna(change) or abs(float(change)) < weight_change_threshold_kg:
            continue
        flags = out.at[i, "quality_flags"].split(";")
        gap = gaps.iloc[i]
        if pd.notna(gap) and gap > gap_threshold_minutes:
            add(i, "large_weight_change_after_gap",
                "Large weight change follows a telemetry gap; do not infer its cause.")
        elif "possible_transient_weight_spike" in flags:
            continue
        elif "possible_persistent_weight_shift" not in flags:
            add(i, "large_weight_change_review",
                "Large weight change is not confidently classified; manual review is needed.")

    # A return immediately after a spike is labelled as recovery, not a new shift.
    for i in range(1, len(out)):
        if "possible_transient_weight_spike" in out.at[i - 1, "quality_flags"].split(";"):
            add(i, "return_after_transient_spike",
                "This reading follows an isolated spike and moves back toward the local baseline.")

    return out
