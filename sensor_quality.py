"""Rule-based telemetry quality checks, separate from bee-health inference.

The rules identify suspicious measurements and data-collection gaps. They do not
diagnose colony health, identify the physical cause, or label a hive unhealthy.
"""
from __future__ import annotations

import pandas as pd

EXPECTED_INTERVAL_MINUTES = 30.0
LARGE_WEIGHT_CHANGE_KG = 3.0
ISOLATED_SPIKE_DEVIATION_KG = 3.0
PERSISTENCE_ROWS = 3


def assess_sensor_quality(
    data: pd.DataFrame,
    *,
    time_col: str = "time",
    weight_col: str = "weight",
    gap_threshold_minutes: float = EXPECTED_INTERVAL_MINUTES,
    weight_change_threshold_kg: float = LARGE_WEIGHT_CHANGE_KG,
) -> pd.DataFrame:
    """Return a time-ordered copy with telemetry-quality flags and explanations.

    A gap is flagged when consecutive timestamps are more than 30 minutes apart.
    A large weight step is called an isolated spike only when the next reading
    returns close to the prior level. Otherwise it is marked as a possible
    persistent level shift when at least three subsequent readings remain near
    the new level. Remaining large steps are marked for review. These are
    screening heuristics, not validated fault diagnoses.
    """
    missing = [c for c in (time_col, weight_col) if c not in data.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    out = data.copy()
    out[time_col] = pd.to_datetime(out[time_col], errors="coerce", utc=True)
    out[weight_col] = pd.to_numeric(out[weight_col], errors="coerce")
    out = out.dropna(subset=[time_col]).sort_values(time_col).reset_index(drop=True)

    out["telemetry_gap_minutes"] = out[time_col].diff().dt.total_seconds() / 60.0
    out["weight_change_kg"] = out[weight_col].diff()
    out["quality_flags"] = ""
    out["quality_note"] = ""

    def add_flag(index: int, flag: str, note: str) -> None:
        current = out.at[index, "quality_flags"]
        out.at[index, "quality_flags"] = f"{current};{flag}".strip(";")
        current_note = out.at[index, "quality_note"]
        out.at[index, "quality_note"] = f"{current_note} {note}".strip()

    for i in range(1, len(out)):
        gap = out.at[i, "telemetry_gap_minutes"]
        if pd.notna(gap) and gap > gap_threshold_minutes:
            add_flag(
                i, "telemetry_gap",
                f"No recorded sample for {gap:.1f} minutes before this reading."
            )

    weights = out[weight_col]
    for i in range(1, len(out) - 1):
        before, current, after = weights.iloc[i - 1], weights.iloc[i], weights.iloc[i + 1]
        if pd.isna(before) or pd.isna(current) or pd.isna(after):
            continue
        prev_gap = out.at[i, "telemetry_gap_minutes"]
        next_gap = out.at[i + 1, "telemetry_gap_minutes"]
        if (pd.isna(prev_gap) or pd.isna(next_gap)
                or prev_gap > gap_threshold_minutes or next_gap > gap_threshold_minutes):
            continue

        neighbor_level = (before + after) / 2.0
        if (abs(current - neighbor_level) >= ISOLATED_SPIKE_DEVIATION_KG
                and abs(after - before) <= weight_change_threshold_kg):
            add_flag(
                i, "possible_transient_weight_spike",
                "Weight differs sharply from adjacent readings and then returns near the prior level; inspect the load-cell record."
            )

    for i in range(1, len(out)):
        change = out.at[i, "weight_change_kg"]
        gap = out.at[i, "telemetry_gap_minutes"]
        if pd.isna(change) or abs(change) < weight_change_threshold_kg:
            continue
        if pd.isna(gap) or gap > gap_threshold_minutes:
            add_flag(
                i, "large_weight_change_after_gap",
                "Large weight change follows a long sampling gap; cause cannot be inferred from telemetry alone."
            )
            continue

        # If the previous sample was already identified as an isolated spike,
        # this step is likely its return toward baseline, not a new level shift.
        previous_flags = out.at[i - 1, "quality_flags"]
        if "possible_transient_weight_spike" in previous_flags:
            add_flag(
                i, "return_after_transient_spike",
                "This reading follows an isolated spike and returns toward the surrounding level."
            )
            continue

        # A step is only a possible persistent level shift if the next three
        # observations remain close to the new level and away from the old one.
        future = weights.iloc[i + 1:i + 1 + PERSISTENCE_ROWS].dropna()
        if len(future) < PERSISTENCE_ROWS:
            add_flag(
                i, "large_weight_change_review",
                "Large weight change has insufficient subsequent readings to assess persistence."
            )
            continue
        new_level = float(weights.iloc[i])
        old_level = float(weights.iloc[i - 1])
        stays_new = (future - new_level).abs().median() <= 1.5
        stays_away = (future - old_level).abs().median() >= 2.0
        if stays_new and stays_away:
            add_flag(
                i, "possible_persistent_weight_shift",
                "At least three following readings remain near the new level; this may reflect a real mass change, sensor adjustment, or calibration shift."
            )
        elif "possible_transient_weight_spike" not in out.at[i, "quality_flags"]:
            add_flag(
                i, "large_weight_change_review",
                "Large weight change is not clearly transient or persistent; manual review recommended."
            )

    return out
