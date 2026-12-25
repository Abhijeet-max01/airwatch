"""Environmental risk classification, city pollution regime clustering, and alerting."""

from __future__ import annotations

import uuid
from typing import Any

import joblib
import numpy as np
import pandas as pd
from airwatch.config import ARTIFACTS_DIR, get_pipeline_config
from airwatch.db import fetch_all, get_conn
from airwatch.logging_utils import setup_logging, track_pipeline_run
from airwatch.ml.features import FEATURE_COLUMNS, build_hourly_feature_frame
from airwatch.ml.forecast import _load_gold_hourly_dataframe
from sklearn.cluster import KMeans
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

logger = setup_logging("airwatch.ml.risk")


def train_risk_classifier() -> dict[str, Any]:
    """Train a 24h NAAQS exceedance classifier (`pm25 > 60 ug/m3`) with chronological validation."""
    ml_cfg = get_pipeline_config()["ml"]
    threshold = float(ml_cfg["naaqs_pm25_24h_threshold"])
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    with track_pipeline_run("ml_train_risk_classifier", source_name="gold.mart_city_hourly") as tracker:
        df_hourly = _load_gold_hourly_dataframe()
        if df_hourly.empty or len(df_hourly) < 120:
            return {"status": "skipped", "rows": len(df_hourly)}

        feat_df, city_mapping = build_hourly_feature_frame(
            df_hourly, horizon_hours=24, include_target=True
        )
        if len(feat_df) < 120:
            return {"status": "skipped", "rows": len(feat_df)}

        y = (feat_df["pm25_target"].values > threshold).astype(int)
        if len(np.unique(y)) < 2:
            return {"status": "skipped", "reason": "single_class_in_history"}

        X = feat_df[FEATURE_COLUMNS].astype(np.float64)
        tscv = TimeSeriesSplit(n_splits=int(ml_cfg["validation_folds"]))
        f1s, aucs = [], []

        clf_pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
                (
                    "model",
                    HistGradientBoostingClassifier(
                        max_depth=4, learning_rate=0.05, max_iter=180, random_state=42
                    ),
                ),
            ]
        )

        for train_idx, val_idx in tscv.split(X):
            if len(np.unique(y[train_idx])) < 2 or len(np.unique(y[val_idx])) < 2:
                continue
            clf_pipe.fit(X.iloc[train_idx], y[train_idx])
            probs = clf_pipe.predict_proba(X.iloc[val_idx])[:, 1]
            preds = (probs >= 0.5).astype(int)
            f1s.append(f1_score(y[val_idx], preds, zero_division=0))
            aucs.append(roc_auc_score(y[val_idx], probs))

        clf_pipe.fit(X, y)
        artifact_path = ARTIFACTS_DIR / "risk_classifier_24h.joblib"
        joblib.dump(
            {"pipeline": clf_pipe, "city_mapping": city_mapping, "threshold": threshold},
            artifact_path,
        )

        mean_f1 = round(float(np.mean(f1s)), 4) if f1s else None
        mean_auc = round(float(np.mean(aucs)), 4) if aucs else None

        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE ml.model_runs SET is_champion = FALSE WHERE task_type = 'risk_classification'"
                )
                cur.execute(
                    """
                    INSERT INTO ml.model_runs (
                        model_run_id, model_name, task_type, horizon_hours,
                        train_start, train_end, n_train_rows, f1_score, roc_auc,
                        is_champion, artifact_path
                    ) VALUES (%s, 'hist_gradient_boosting_clf', 'risk_classification', 24,
                              %s, %s, %s, %s, %s, TRUE, %s)
                    """,
                    (
                        str(uuid.uuid4()),
                        feat_df["origin_ts_utc"].min().to_pydatetime(),
                        feat_df["origin_ts_utc"].max().to_pydatetime(),
                        int(len(feat_df)),
                        mean_f1,
                        mean_auc,
                        str(artifact_path),
                    ),
                )
            conn.commit()

        tracker.add_metric("f1_score", mean_f1)
        tracker.add_metric("roc_auc", mean_auc)
        return {"f1_score": mean_f1, "roc_auc": mean_auc, "rows": int(len(feat_df))}


def update_city_regimes_and_alerts() -> dict[str, int]:
    """Cluster cities into pollution regimes (KMeans) and generate active `ops.alerts`."""
    ml_cfg = get_pipeline_config()["ml"]
    naaqs = float(ml_cfg["naaqs_pm25_24h_threshold"])

    with track_pipeline_run("ml_regimes_and_alerts", source_name="gold.mart_city_hourly") as tracker:
        city_stats = fetch_all(
            """
            WITH diurnal AS (
                SELECT city, (MAX(avg_pm25) - MIN(avg_pm25)) AS diurnal_amp
                FROM gold.mart_city_diurnal_profile
                GROUP BY city
            )
            SELECT
                h.city,
                AVG(h.pm25) AS avg_pm25,
                AVG(h.wind_speed_ms) AS avg_wind_ms,
                AVG(h.boundary_layer_height_m) AS avg_pblh_m,
                100.0 * COUNT(*) FILTER (WHERE h.pm25 > %s) / GREATEST(COUNT(*), 1) AS naaqs_exceed_pct,
                COALESCE(d.diurnal_amp, 0.0) AS diurnal_amplitude
            FROM gold.mart_city_hourly h
            LEFT JOIN diurnal d ON d.city = h.city
            WHERE h.pm25 IS NOT NULL
            GROUP BY h.city, d.diurnal_amp
            """,
            (naaqs,),
        )

        regimes_written = 0
        if city_stats:
            df = pd.DataFrame(city_stats)
            k = min(int(ml_cfg["regime_clusters"]), len(df))
            feats = ["avg_pm25", "avg_wind_ms", "avg_pblh_m", "diurnal_amplitude", "naaqs_exceed_pct"]
            X = SimpleImputer(strategy="median").fit_transform(df[feats])
            X_scaled = StandardScaler().fit_transform(X)

            if k >= 2:
                km = KMeans(n_clusters=k, n_init=10, random_state=42)
                df["cluster_id"] = km.fit_predict(X_scaled)
            else:
                df["cluster_id"] = 0

            # Name clusters deterministically by mean PM2.5 rank
            cluster_order = (
                df.groupby("cluster_id")["avg_pm25"].mean().sort_values(ascending=False).index.tolist()
            )
            labels_palette = [
                "Poor Dispersion & High Burden",
                "High Urban Emissions Mix",
                "Wind-Driven Variable Conditions",
                "Relatively Clean & Ventilated",
            ]
            label_map = {
                cid: labels_palette[min(rank, len(labels_palette) - 1)]
                for rank, cid in enumerate(cluster_order)
            }

            with get_conn() as conn:
                with conn.cursor() as cur:
                    for r in df.itertuples():
                        r_label = label_map[int(r.cluster_id)]
                        summary = (
                            f"{r.city} averages {r.avg_pm25:.1f} µg/m³ PM2.5 with "
                            f"{r.naaqs_exceed_pct:.1f}% hours above NAAQS, mean wind "
                            f"{(r.avg_wind_ms or 0):.1f} m/s and PBLH {(r.avg_pblh_m or 0):.0f} m."
                        )
                        cur.execute(
                            """
                            INSERT INTO ml.city_regimes (
                                city, cluster_id, regime_label, avg_pm25, avg_wind_ms,
                                avg_pblh_m, diurnal_amplitude, naaqs_exceedance_pct, summary, updated_at
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                            ON CONFLICT (city) DO UPDATE SET
                                cluster_id = EXCLUDED.cluster_id,
                                regime_label = EXCLUDED.regime_label,
                                avg_pm25 = EXCLUDED.avg_pm25,
                                avg_wind_ms = EXCLUDED.avg_wind_ms,
                                avg_pblh_m = EXCLUDED.avg_pblh_m,
                                diurnal_amplitude = EXCLUDED.diurnal_amplitude,
                                naaqs_exceedance_pct = EXCLUDED.naaqs_exceedance_pct,
                                summary = EXCLUDED.summary,
                                updated_at = NOW()
                            """,
                            (
                                str(r.city),
                                int(r.cluster_id),
                                r_label,
                                round(float(r.avg_pm25), 1),
                                None if pd.isna(r.avg_wind_ms) else round(float(r.avg_wind_ms), 2),
                                None if pd.isna(r.avg_pblh_m) else round(float(r.avg_pblh_m), 0),
                                round(float(r.diurnal_amplitude), 1),
                                round(float(r.naaqs_exceed_pct), 1),
                                summary,
                            ),
                        )
                        regimes_written += 1
                conn.commit()

        # Generate real-time actionable alerts from latest Gold & ML tables
        alerts: list[tuple[Any, ...]] = []
        latest_cities = fetch_all(
            """
            SELECT DISTINCT ON (city)
                city, ts_ist, pm25, aqi_value, aqi_category, wind_speed_ms, boundary_layer_height_m
            FROM gold.mart_city_hourly
            WHERE pm25 IS NOT NULL
            ORDER BY city, ts_utc DESC
            """
        )
        for row in latest_cities:
            pm = float(row["pm25"])
            if pm > 120.0:
                alerts.append(
                    (
                        row["city"],
                        "air_quality_threshold",
                        "critical",
                        "pm25",
                        pm,
                        120.0,
                        f"{row['city']} in {row['aqi_category']} air quality ({pm:.0f} µg/m³)",
                        (
                            f"Latest clean ground reading reached {pm:.1f} µg/m³ (NAQI {row['aqi_value']}). "
                            f"Wind speed is {row['wind_speed_ms'] or 0:.1f} m/s with boundary layer "
                            f"{row['boundary_layer_height_m'] or 0:.0f} m."
                        ),
                    )
                )
            elif pm > naaqs:
                alerts.append(
                    (
                        row["city"],
                        "naaqs_exceedance",
                        "warning",
                        "pm25",
                        pm,
                        naaqs,
                        f"{row['city']} exceeds India 24h NAAQS ({pm:.0f} µg/m³)",
                        (
                            f"PM2.5 is {pm:.1f} µg/m³ against the 60 µg/m³ national threshold "
                            f"(NAQI {row['aqi_value']}, {row['aqi_category']})."
                        ),
                    )
                )

        bad_stations = fetch_all(
            """
            SELECT city, station_name, quality_note, stuck_share, coverage
            FROM gold.mart_station_reliability
            WHERE is_usable = FALSE
            """
        )
        for st in bad_stations:
            alerts.append(
                (
                    st["city"],
                    "sensor_health",
                    "info",
                    "station_coverage",
                    float(st["coverage"]),
                    0.40,
                    f"Station excluded in {st['city']}: {st['station_name'][:35]}",
                    (
                        f"Automatically excluded from clean Gold averages due to '{st['quality_note']}' "
                        f"(stuck_share={st['stuck_share']}, coverage={st['coverage']})."
                    ),
                )
            )

        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE ops.alerts SET is_active = FALSE WHERE is_active = TRUE;")
                if alerts:
                    cur.executemany(
                        """
                        INSERT INTO ops.alerts (
                            city, alert_type, severity, metric_name, metric_value,
                            threshold_value, title, explanation, is_active
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                        """,
                        alerts,
                    )
            conn.commit()

        tracker.add_metric("regimes_written", regimes_written)
        tracker.add_metric("alerts_active", len(alerts))
        return {"regimes_written": regimes_written, "alerts_active": len(alerts)}
