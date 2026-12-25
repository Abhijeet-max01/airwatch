"""Tests for anomaly detection, leak-free ML feature engineering, and chronological evaluation."""

import numpy as np
import pandas as pd
from airwatch.ml.anomaly import compute_sensor_anomalies
from airwatch.ml.features import FEATURE_COLUMNS, build_hourly_feature_frame, pm25_to_naqi
from airwatch.ml.forecast import evaluate_models_chronological


def test_anomaly_detector_catches_spike_and_stuck_sensor():
    idx = pd.date_range("2026-10-01", periods=72, freq="h", tz="UTC")
    rng = np.random.default_rng(42)

    # Station 1: normal diurnal curve + 1 massive spike
    vals_1 = 45.0 + 10.0 * np.sin(np.arange(72) * 2 * np.pi / 24.0) + rng.normal(0, 2.0, 72)
    vals_1[36] = 920.0

    # Station 2: frozen sensor for 20 consecutive hours
    vals_2 = np.full(72, 65.1)

    df = pd.concat(
        [
            pd.DataFrame(
                {
                    "location_id": 1001,
                    "sensor_id": 1,
                    "parameter": "pm25",
                    "ts_utc": idx,
                    "value": vals_1,
                }
            ),
            pd.DataFrame(
                {
                    "location_id": 1002,
                    "sensor_id": 2,
                    "parameter": "pm25",
                    "ts_utc": idx,
                    "value": vals_2,
                }
            ),
        ],
        ignore_index=True,
    )

    res = compute_sensor_anomalies(df)
    st1_spike = res[(res["location_id"] == 1001) & (res["value"] > 900)]
    assert bool(st1_spike["is_anomaly"].iloc[0]) is True
    assert bool(st1_spike["hampel_flag"].iloc[0]) is True

    st2 = res[res["location_id"] == 1002]
    assert st2["stuck_flag"].all()
    assert st2["is_anomaly"].all()


def test_feature_builder_has_no_future_leakage_and_evaluates_chronologically():
    idx = pd.date_range("2026-09-01", periods=260, freq="h", tz="UTC")
    rng = np.random.default_rng(7)
    hours = np.arange(260)
    wind = 3.0 + 1.5 * np.sin(hours * 2 * np.pi / 24.0)
    pblh = 600.0 + 400.0 * np.sin(hours * 2 * np.pi / 24.0)
    pm25 = np.clip(95.0 - 8.0 * wind - 0.03 * pblh + rng.normal(0, 5.0, 260), 5.0, 400.0)

    df = pd.DataFrame(
        {
            "city": "Delhi",
            "ts_utc": idx,
            "pm25": pm25,
            "pm10": pm25 * 1.7,
            "no2": 35.0,
            "o3": 28.0,
            "temperature_c": 26.0,
            "humidity_pct": 58.0,
            "wind_speed_ms": wind,
            "pressure_msl_hpa": 1012.0,
            "boundary_layer_height_m": pblh,
            "precipitation_mm": 0.0,
            "cams_pm25": pm25 * 0.9,
            "cams_dust": 12.0,
        }
    )

    feat_df, cmap = build_hourly_feature_frame(df, horizon_hours=24, include_target=True)
    assert cmap == {"Delhi": 0}
    assert all(col in feat_df.columns for col in FEATURE_COLUMNS)
    assert not feat_df["pm25_target"].isna().any()

    # Modifying a future target timestamp must not alter earlier origin rows' features
    df_perturbed = df.copy()
    df_perturbed.loc[df_perturbed.index[-1], "pm25"] = 999.0
    feat_perturbed, _ = build_hourly_feature_frame(df_perturbed, horizon_hours=24, include_target=True)
    assert feat_df.iloc[10]["pm25_lag_0h"] == feat_perturbed.iloc[10]["pm25_lag_0h"]
    assert feat_df.iloc[10]["pm25_roll_mean_24h"] == feat_perturbed.iloc[10]["pm25_roll_mean_24h"]

    models = evaluate_models_chronological(feat_df, n_splits=3)
    assert len(models) == 3
    assert all(m["rmse"] >= 0 for m in models)
    assert "baseline_rmse" in models[0]
    assert "backtest_df" in models[0]
    assert not models[0]["backtest_df"].empty


def test_cpcb_naqi_conversion():
    assert pm25_to_naqi(15.0) == (25, "Good")
    assert pm25_to_naqi(60.0)[1] == "Satisfactory"
    assert pm25_to_naqi(110.0)[1] == "Poor"
    assert pm25_to_naqi(310.0)[1] == "Severe"
