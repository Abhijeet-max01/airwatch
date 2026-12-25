"""Leak-free chronological feature engineering for AirWatch forecasting & risk models."""

from __future__ import annotations

import numpy as np
import pandas as pd

FEATURE_COLUMNS = [
    "pm25_lag_0h",
    "pm25_lag_1h",
    "pm25_lag_3h",
    "pm25_lag_6h",
    "pm25_lag_24h",
    "pm25_lag_48h",
    "pm25_delta_1h",
    "pm25_delta_6h",
    "pm25_delta_24h",
    "pm25_roll_mean_6h",
    "pm25_roll_std_6h",
    "pm25_roll_mean_24h",
    "pm25_roll_max_24h",
    "pm25_roll_mean_7d",
    "pm10_lag_0h",
    "no2_lag_0h",
    "o3_lag_0h",
    "temperature_c",
    "apparent_temperature_c",
    "humidity_pct",
    "wind_speed_ms",
    "wind_u_ms",
    "wind_v_ms",
    "pressure_msl_hpa",
    "boundary_layer_height_m",
    "ventilation_index",
    "precipitation_mm",
    "cloud_cover_pct",
    "cams_pm25",
    "cams_dust",
    "target_hour_sin",
    "target_hour_cos",
    "target_dow",
    "target_month",
    "city_code",
]


def build_hourly_feature_frame(
    df_hourly: pd.DataFrame,
    horizon_hours: int = 24,
    city_mapping: dict[str, int] | None = None,
    include_target: bool = True,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Build strictly causal hourly ML features for `horizon_hours` ahead prediction.

    All lag/rolling features use only observations at or before origin time `t`.
    Target `pm25_target` is the clean PM2.5 reading at `t + horizon_hours`.
    """
    if df_hourly.empty:
        return pd.DataFrame(), city_mapping or {}

    df = df_hourly.copy()
    df["ts_utc"] = pd.to_datetime(df["ts_utc"], utc=True)
    df = df.sort_values(["city", "ts_utc"])

    cities = sorted(df["city"].unique())
    if city_mapping is None:
        city_mapping = {c: idx for idx, c in enumerate(cities)}

    frames: list[pd.DataFrame] = []
    for city, grp in df.groupby("city"):
        if city not in city_mapping:
            continue
        g = grp.drop_duplicates("ts_utc").set_index("ts_utc").sort_index()
        grid = pd.date_range(g.index.min(), g.index.max(), freq="h", tz="UTC")
        g = g.reindex(grid)
        g["city"] = city

        s = pd.to_numeric(g["pm25"], errors="coerce").astype("float64")
        feat = pd.DataFrame(index=g.index)
        feat["origin_ts_utc"] = g.index
        feat["target_ts_utc"] = g.index + pd.Timedelta(hours=horizon_hours)
        feat["city"] = city
        feat["city_code"] = float(city_mapping[city])

        # Causal PM2.5 lags, momentum deltas, and rolling statistics (at or before origin t)
        feat["pm25_lag_0h"] = s
        feat["pm25_lag_1h"] = s.shift(1)
        feat["pm25_lag_3h"] = s.shift(3)
        feat["pm25_lag_6h"] = s.shift(6)
        feat["pm25_lag_24h"] = s.shift(24)
        feat["pm25_lag_48h"] = s.shift(48)

        feat["pm25_delta_1h"] = s - feat["pm25_lag_1h"]
        feat["pm25_delta_6h"] = s - feat["pm25_lag_6h"]
        feat["pm25_delta_24h"] = s - feat["pm25_lag_24h"]

        feat["pm25_roll_mean_6h"] = s.rolling(6, min_periods=2).mean()
        feat["pm25_roll_std_6h"] = s.rolling(6, min_periods=2).std().fillna(0.0)
        feat["pm25_roll_mean_24h"] = s.rolling(24, min_periods=6).mean()
        feat["pm25_roll_max_24h"] = s.rolling(24, min_periods=6).max()
        feat["pm25_roll_mean_7d"] = s.rolling(168, min_periods=24).mean()

        for col, out_col in [
            ("pm10", "pm10_lag_0h"),
            ("no2", "no2_lag_0h"),
            ("o3", "o3_lag_0h"),
        ]:
            feat[out_col] = (
                pd.to_numeric(g[col], errors="coerce").astype("float64")
                if col in g
                else np.nan
            )

        for col in [
            "temperature_c",
            "apparent_temperature_c",
            "humidity_pct",
            "wind_speed_ms",
            "pressure_msl_hpa",
            "boundary_layer_height_m",
            "precipitation_mm",
            "cloud_cover_pct",
            "cams_pm25",
            "cams_dust",
        ]:
            feat[col] = (
                pd.to_numeric(g[col], errors="coerce").astype("float64")
                if col in g
                else np.nan
            )

        # Wind vector components & atmospheric ventilation index (wind_speed * PBLH)
        wspd = feat["wind_speed_ms"]
        wdir = (
            pd.to_numeric(g["wind_direction_deg"], errors="coerce").astype("float64")
            if "wind_direction_deg" in g
            else pd.Series(np.nan, index=g.index)
        )
        wrad = np.deg2rad(wdir)
        feat["wind_u_ms"] = -wspd * np.sin(wrad)
        feat["wind_v_ms"] = -wspd * np.cos(wrad)
        feat["ventilation_index"] = wspd * feat["boundary_layer_height_m"]

        # Cyclic calendar features for target timestamp (known deterministically in advance)
        target_ist = feat["target_ts_utc"].dt.tz_convert("Asia/Kolkata")
        hour = target_ist.dt.hour
        feat["target_hour_sin"] = np.sin(2 * np.pi * hour / 24.0).astype("float64")
        feat["target_hour_cos"] = np.cos(2 * np.pi * hour / 24.0).astype("float64")
        feat["target_dow"] = target_ist.dt.day_of_week.astype("float64")
        feat["target_month"] = target_ist.dt.month.astype("float64")

        if include_target:
            feat["pm25_target"] = s.shift(-horizon_hours).astype("float64")

        frames.append(feat.reset_index(drop=True))

    if not frames:
        return pd.DataFrame(), city_mapping

    out = pd.concat(frames, ignore_index=True)
    out = out[out["pm25_lag_0h"].notna()].copy()
    if include_target:
        out = out[out["pm25_target"].notna()].copy()
    out = out.sort_values(["origin_ts_utc", "city"]).reset_index(drop=True)
    return out, city_mapping


def pm25_to_naqi(pm25: float) -> tuple[int, str]:
    """Convert PM2.5 concentration (ug/m3) to a PM2.5-derived CPCB sub-index estimate & category."""
    v = max(0.0, float(pm25))
    if v <= 30:
        aqi = round((v / 30.0) * 50.0)
        return aqi, "Good"
    if v <= 60:
        aqi = round(51.0 + ((v - 30.0) / 30.0) * 49.0)
        return aqi, "Satisfactory"
    if v <= 90:
        aqi = round(101.0 + ((v - 60.0) / 30.0) * 99.0)
        return aqi, "Moderate"
    if v <= 120:
        aqi = round(201.0 + ((v - 90.0) / 30.0) * 99.0)
        return aqi, "Poor"
    if v <= 250:
        aqi = round(301.0 + ((v - 120.0) / 130.0) * 99.0)
        return aqi, "Very Poor"
    aqi = min(500, round(401.0 + ((v - 250.0) / 150.0) * 99.0))
    return aqi, "Severe"
