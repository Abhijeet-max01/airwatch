"""Incremental multi-detector anomaly engine (Hampel + Stuck Sensor + Isolation Forest)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd
from airwatch.config import get_pipeline_config
from airwatch.db import fetch_all, get_conn
from airwatch.logging_utils import setup_logging, track_pipeline_run
from sklearn.ensemble import IsolationForest

logger = setup_logging("airwatch.ml.anomaly")


def _mad_scale(x: np.ndarray) -> float:
    med = float(np.nanmedian(x))
    return float(1.4826 * np.nanmedian(np.abs(x - med)))


def compute_sensor_anomalies(
    df: pd.DataFrame,
    hampel_window: int = 25,
    hampel_k: float = 6.0,
    stuck_hours: int = 12,
    physical_max: float = 1000.0,
) -> pd.DataFrame:
    """Detect spikes, frozen sensors, and multivariate anomalies per (location_id, sensor_id)."""
    if df.empty:
        return pd.DataFrame()

    parts: list[pd.DataFrame] = []
    for (loc_id, sensor_id), grp in df.groupby(["location_id", "sensor_id"]):
        g = grp.drop_duplicates("ts_utc").sort_values("ts_utc").copy()
        g["hr"] = pd.to_datetime(g["ts_utc"], utc=True).dt.floor("h")
        g = g.drop_duplicates("hr").set_index("hr").sort_index()
        if g.empty:
            continue

        grid = pd.date_range(g.index.min(), g.index.max(), freq="h", tz="UTC")
        s = g["value"].astype(float).reindex(grid)

        roll = s.rolling(hampel_window, center=True, min_periods=max(4, hampel_window // 3))
        med = roll.median()
        scale = roll.apply(_mad_scale, raw=True)
        scale_floor = pd.Series(
            np.maximum.reduce(
                [scale.fillna(0).values, (0.15 * med).fillna(0).values, np.full(len(s), 3.0)]
            ),
            index=s.index,
        )
        z = (s - med) / scale_floor

        # Stuck sensor: identical non-null value for >= stuck_hours consecutive real readings
        v = g["value"].astype(float)
        run_id = (v != v.shift()).cumsum()
        stuck_real = v.groupby(run_id).transform("size") >= stuck_hours

        log_v = np.log1p(np.maximum(s, 0.0))
        d1 = log_v - log_v.shift(1)
        d24 = log_v - np.log1p(np.maximum(med, 0.0))
        vol6 = s.rolling(6, min_periods=3).std() / (s.rolling(6, min_periods=3).mean() + 1.0)

        out = pd.DataFrame(
            {
                "location_id": int(loc_id),
                "sensor_id": int(sensor_id),
                "parameter": g["parameter"].to_numpy(),
                "ts_utc": g.index.to_pydatetime(),
                "value": g["value"].astype(float).values,
                "rolling_median": med.loc[g.index].values,
                "robust_z": z.loc[g.index].values,
                "stuck_flag": stuck_real.values,
                "f_level": log_v.loc[g.index].values,
                "f_jump": d1.loc[g.index].values,
                "f_vs_median": d24.loc[g.index].values,
                "f_vol": vol6.loc[g.index].values,
            }
        )
        parts.append(out)

    if not parts:
        return pd.DataFrame()

    res = pd.concat(parts, ignore_index=True)
    res["rule_physical_bound"] = (res["value"] < 0.0) | (res["value"] > physical_max)
    res["hampel_flag"] = res["robust_z"].abs().fillna(0.0) > hampel_k

    feats = ["f_level", "f_jump", "f_vs_median", "f_vol"]
    X = res[feats].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    if len(res) >= 20:
        iso = IsolationForest(n_estimators=150, contamination=0.004, random_state=42)
        res["iforest_flag"] = iso.fit_predict(X) == -1
    else:
        res["iforest_flag"] = False

    res["is_anomaly"] = (
        res["rule_physical_bound"]
        | res["hampel_flag"]
        | res["stuck_flag"]
        | (res["iforest_flag"] & (res["robust_z"].abs().fillna(0.0) > 3.0))
    )

    def _reason(r: Any) -> str | None:
        tags: list[str] = []
        if r.rule_physical_bound:
            tags.append("physical_bound")
        if r.hampel_flag:
            tags.append("hampel_spike")
        if r.stuck_flag:
            tags.append("stuck_sensor")
        if r.iforest_flag and abs(r.robust_z or 0.0) > 3.0:
            tags.append("isolation_forest")
        return "+".join(tags) if tags else None

    res["anomaly_reason"] = [_reason(r) for r in res.itertuples()]
    return res


def run_anomaly_detection(window_days: int = 35) -> dict[str, Any]:
    """Run incremental windowed anomaly detection and upsert flagged events into `ml.anomaly_events`."""
    qcfg = get_pipeline_config()["quality"]

    with track_pipeline_run("ml_anomaly_detection", source_name="bronze.raw_aq_measurements") as tracker:
        since_utc = datetime.now(timezone.utc) - timedelta(days=window_days)
        rows = fetch_all(
            """
            SELECT location_id, sensor_id, parameter, ts_utc, value
            FROM bronze.raw_aq_measurements
            WHERE value IS NOT NULL
              AND ts_utc >= %s
            ORDER BY location_id, sensor_id, ts_utc
            """,
            (since_utc,),
        )
        if not rows:
            logger.info("No measurements found in trailing %d days for anomaly detection.", window_days)
            return {"analyzed": 0, "anomalies_flagged": 0}

        df = pd.DataFrame(rows)
        res = compute_sensor_anomalies(
            df,
            hampel_window=int(qcfg["hampel_window_hours"]),
            hampel_k=float(qcfg["hampel_k"]),
            stuck_hours=int(qcfg["stuck_hours_threshold"]),
            physical_max=float(qcfg["pm25_max"]),
        )
        flagged = res[res["is_anomaly"] | res["rule_physical_bound"]]

        if not flagged.empty:
            payload = [
                (
                    int(r.location_id),
                    int(r.sensor_id),
                    str(r.parameter),
                    pd.Timestamp(r.ts_utc).to_pydatetime(),
                    float(r.value),
                    None if pd.isna(r.rolling_median) else float(r.rolling_median),
                    None if pd.isna(r.robust_z) else float(r.robust_z),
                    bool(r.rule_physical_bound),
                    bool(r.hampel_flag),
                    bool(r.stuck_flag),
                    bool(r.iforest_flag),
                    bool(r.is_anomaly),
                    r.anomaly_reason,
                )
                for r in flagged.itertuples()
            ]
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.executemany(
                        """
                        INSERT INTO ml.anomaly_events (
                            location_id, sensor_id, parameter, ts_utc, value,
                            rolling_median, robust_z, rule_physical_bound,
                            hampel_flag, stuck_flag, iforest_flag, is_anomaly, anomaly_reason, detected_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                        ON CONFLICT (location_id, sensor_id, ts_utc) DO UPDATE SET
                            value = EXCLUDED.value,
                            rolling_median = EXCLUDED.rolling_median,
                            robust_z = EXCLUDED.robust_z,
                            rule_physical_bound = EXCLUDED.rule_physical_bound,
                            hampel_flag = EXCLUDED.hampel_flag,
                            stuck_flag = EXCLUDED.stuck_flag,
                            iforest_flag = EXCLUDED.iforest_flag,
                            is_anomaly = EXCLUDED.is_anomaly,
                            anomaly_reason = EXCLUDED.anomaly_reason,
                            detected_at = NOW()
                        """,
                        payload,
                    )
                conn.commit()

        tracker.add_metric("rows_ingested", len(flagged))
        tracker.add_metric("rows_analyzed", len(res))
        return {
            "analyzed": int(len(res)),
            "anomalies_flagged": int(flagged["is_anomaly"].sum()) if not flagged.empty else 0,
            "stuck_flagged": int(flagged["stuck_flag"].sum()) if not flagged.empty else 0,
            "hampel_flagged": int(flagged["hampel_flag"].sum()) if not flagged.empty else 0,
        }
