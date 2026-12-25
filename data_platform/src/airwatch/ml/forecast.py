"""Walk-forward PM2.5/AQI forecasting pipeline (1h, 6h, 24h, 48h, 72h) with backtests & uncertainty."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

import joblib
import numpy as np
import pandas as pd
from airwatch.config import ARTIFACTS_DIR, get_pipeline_config
from airwatch.db import fetch_all, get_conn
from airwatch.logging_utils import setup_logging, track_pipeline_run
from airwatch.ml.features import FEATURE_COLUMNS, build_hourly_feature_frame, pm25_to_naqi
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

logger = setup_logging("airwatch.ml.forecast")


def _candidate_models() -> dict[str, Any]:
    return {
        "ridge_regression": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
                ("scaler", StandardScaler()),
                ("model", Ridge(alpha=10.0)),
            ]
        ),
        "hist_gradient_boosting": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
                (
                    "model",
                    HistGradientBoostingRegressor(
                        max_depth=6,
                        min_samples_leaf=30,
                        l2_regularization=1.0,
                        learning_rate=0.05,
                        max_iter=240,
                        random_state=42,
                    ),
                ),
            ]
        ),
        "extra_trees": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
                (
                    "model",
                    ExtraTreesRegressor(
                        n_estimators=120,
                        max_depth=12,
                        min_samples_leaf=10,
                        n_jobs=-1,
                        random_state=42,
                    ),
                ),
            ]
        ),
    }


def _extract_feature_importances(
    pipe: Pipeline,
    feature_names: list[str],
    X_sample: pd.DataFrame | None = None,
    y_sample: np.ndarray | None = None,
) -> dict[str, float]:
    model = pipe.named_steps.get("model")
    if hasattr(model, "feature_importances_"):
        raw = np.asarray(model.feature_importances_, dtype=float)
    elif hasattr(model, "coef_"):
        raw = np.abs(np.asarray(model.coef_, dtype=float)).ravel()
    elif X_sample is not None and y_sample is not None and len(X_sample) >= 20:
        perm = permutation_importance(
            pipe,
            X_sample.iloc[-min(len(X_sample), 1000) :],
            y_sample[-min(len(y_sample), 1000) :],
            n_repeats=3,
            random_state=42,
        )
        raw = np.maximum(perm.importances_mean, 0.0)
    else:
        return {}
    total = float(raw.sum()) or 1.0
    return {
        name: round(float(val / total), 4)
        for name, val in sorted(zip(feature_names, raw), key=lambda x: x[1], reverse=True)[:10]
    }


def evaluate_models_chronological(
    feat_df: pd.DataFrame,
    n_splits: int = 3,
) -> list[dict[str, Any]]:
    """Evaluate persistence baseline vs ML candidates using strict chronological TimeSeriesSplit."""
    X = feat_df[FEATURE_COLUMNS].astype(np.float64)
    y = feat_df["pm25_target"].astype(np.float64).to_numpy()
    baseline_pred_all = feat_df["pm25_lag_0h"].astype(np.float64).to_numpy()

    tscv = TimeSeriesSplit(n_splits=n_splits)
    results: list[dict[str, Any]] = []

    for name, template in _candidate_models().items():
        rmses, maes, r2s, base_rmses, base_maes = [], [], [], [], []
        last_train_idx, last_val_idx = None, None
        last_val_preds = None

        for train_idx, val_idx in tscv.split(X):
            last_train_idx, last_val_idx = train_idx, val_idx
            pipe = template
            pipe.fit(X.iloc[train_idx], y[train_idx])
            preds = np.clip(pipe.predict(X.iloc[val_idx]), 0.0, 1000.0)
            last_val_preds = preds
            y_val = y[val_idx]
            b_val = baseline_pred_all[val_idx]

            rmses.append(root_mean_squared_error(y_val, preds))
            maes.append(mean_absolute_error(y_val, preds))
            r2s.append(r2_score(y_val, preds))
            base_rmses.append(root_mean_squared_error(y_val, b_val))
            base_maes.append(mean_absolute_error(y_val, b_val))

        backtest_df = pd.DataFrame()
        if last_val_idx is not None and last_val_preds is not None:
            sub = feat_df.iloc[last_val_idx]
            backtest_df = pd.DataFrame(
                {
                    "city": sub["city"].values,
                    "origin_ts_utc": sub["origin_ts_utc"].values,
                    "target_ts_utc": sub["target_ts_utc"].values,
                    "actual_pm25": np.round(y[last_val_idx], 1),
                    "predicted_pm25": np.round(last_val_preds, 1),
                    "baseline_pm25": np.round(baseline_pred_all[last_val_idx], 1),
                }
            )

        final_pipe = template
        final_pipe.fit(X, y)
        results.append(
            {
                "model_name": name,
                "pipeline": final_pipe,
                "n_train_rows": int(len(last_train_idx)) if last_train_idx is not None else len(X),
                "n_val_rows": int(len(last_val_idx)) if last_val_idx is not None else 0,
                "rmse": round(float(np.mean(rmses)), 3),
                "mae": round(float(np.mean(maes)), 3),
                "r2": round(float(np.mean(r2s)), 4),
                "baseline_rmse": round(float(np.mean(base_rmses)), 3),
                "baseline_mae": round(float(np.mean(base_maes)), 3),
                "feature_importances": _extract_feature_importances(
                    final_pipe, FEATURE_COLUMNS, X, y
                ),
                "backtest_df": backtest_df,
            }
        )

    results.sort(key=lambda r: r["rmse"])
    return results


def _load_gold_hourly_dataframe() -> pd.DataFrame:
    rows = fetch_all(
        """
        SELECT city, ts_utc, pm25, pm10, no2, o3,
               temperature_c, apparent_temperature_c, humidity_pct,
               wind_speed_ms, wind_direction_deg, pressure_msl_hpa,
               boundary_layer_height_m, precipitation_mm, cloud_cover_pct,
               cams_pm25, cams_dust
        FROM gold.mart_city_hourly
        WHERE pm25 IS NOT NULL
        ORDER BY city, ts_utc
        """
    )
    return pd.DataFrame(rows)


def train_and_evaluate_forecasters() -> dict[str, Any]:
    """Train & benchmark 1h, 6h, 24h, 48h, 72h PM2.5 forecasting models and save backtests."""
    ml_cfg = get_pipeline_config()["ml"]
    horizons = [int(h) for h in ml_cfg["forecast_horizons_hours"]]
    n_splits = int(ml_cfg["validation_folds"])
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    with track_pipeline_run("ml_train_forecasters", source_name="gold.mart_city_hourly") as tracker:
        df_hourly = _load_gold_hourly_dataframe()
        if df_hourly.empty or len(df_hourly) < 120:
            logger.warning("Insufficient Gold hourly rows (%d) for ML training.", len(df_hourly))
            return {"status": "skipped", "rows": len(df_hourly)}

        summary: dict[str, Any] = {}
        for horizon in horizons:
            feat_df, city_mapping = build_hourly_feature_frame(
                df_hourly, horizon_hours=horizon, include_target=True
            )
            if len(feat_df) < 120:
                summary[f"{horizon}h"] = {"status": "skipped", "rows": len(feat_df)}
                continue

            evaluated = evaluate_models_chronological(feat_df, n_splits=n_splits)
            champion = evaluated[0]
            train_start = feat_df["origin_ts_utc"].min().to_pydatetime()
            train_end = feat_df["origin_ts_utc"].max().to_pydatetime()

            artifact_path = ARTIFACTS_DIR / f"forecaster_{horizon}h.joblib"
            joblib.dump(
                {
                    "pipeline": champion["pipeline"],
                    "city_mapping": city_mapping,
                    "feature_columns": FEATURE_COLUMNS,
                    "val_rmse": champion["rmse"],
                    "val_mae": champion["mae"],
                    "baseline_rmse": champion["baseline_rmse"],
                    "model_name": champion["model_name"],
                    "feature_importances": champion["feature_importances"],
                    "trained_at": datetime.now(timezone.utc).isoformat(),
                },
                artifact_path,
            )

            bt_df: pd.DataFrame = champion.get("backtest_df", pd.DataFrame())
            bt_rows: list[tuple[Any, ...]] = []
            if not bt_df.empty:
                # Keep trailing 72 hours per city for fast Actual vs Predicted visualization
                bt_recent = (
                    bt_df.sort_values("target_ts_utc")
                    .groupby("city", group_keys=False)
                    .tail(72)
                )
                for r in bt_recent.itertuples():
                    bt_rows.append(
                        (
                            str(r.city),
                            horizon,
                            champion["model_name"],
                            pd.Timestamp(r.origin_ts_utc).tz_localize("UTC").to_pydatetime()
                            if pd.Timestamp(r.origin_ts_utc).tzinfo is None
                            else pd.Timestamp(r.origin_ts_utc).to_pydatetime(),
                            pd.Timestamp(r.target_ts_utc).tz_localize("UTC").to_pydatetime()
                            if pd.Timestamp(r.target_ts_utc).tzinfo is None
                            else pd.Timestamp(r.target_ts_utc).to_pydatetime(),
                            float(r.actual_pm25),
                            float(r.predicted_pm25),
                            float(r.baseline_pm25),
                            round(abs(float(r.actual_pm25) - float(r.predicted_pm25)), 2),
                        )
                    )

            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE ml.model_runs SET is_champion = FALSE WHERE task_type = 'forecast' AND horizon_hours = %s",
                        (horizon,),
                    )
                    for idx, item in enumerate(evaluated):
                        is_champ = idx == 0
                        cur.execute(
                            """
                            INSERT INTO ml.model_runs (
                                model_run_id, model_name, task_type, horizon_hours,
                                train_start, train_end, n_train_rows, n_val_rows,
                                rmse, mae, r2, baseline_rmse, baseline_mae,
                                is_champion, feature_importances, artifact_path
                            ) VALUES (%s, %s, 'forecast', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s)
                            """,
                            (
                                str(uuid.uuid4()),
                                item["model_name"],
                                horizon,
                                train_start,
                                train_end,
                                item["n_train_rows"],
                                item["n_val_rows"],
                                item["rmse"],
                                item["mae"],
                                item["r2"],
                                item["baseline_rmse"],
                                item["baseline_mae"],
                                is_champ,
                                json.dumps(item["feature_importances"]),
                                str(artifact_path) if is_champ else None,
                            ),
                        )
                    if bt_rows:
                        cur.execute(
                            "DELETE FROM ml.forecast_backtests WHERE horizon_hours = %s",
                            (horizon,),
                        )
                        cur.executemany(
                            """
                            INSERT INTO ml.forecast_backtests (
                                city, horizon_hours, model_name, origin_ts_utc, target_ts_utc,
                                actual_pm25, predicted_pm25, baseline_pm25, abs_error
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                            ON CONFLICT (city, horizon_hours, model_name, target_ts_utc) DO UPDATE SET
                                actual_pm25 = EXCLUDED.actual_pm25,
                                predicted_pm25 = EXCLUDED.predicted_pm25,
                                baseline_pm25 = EXCLUDED.baseline_pm25,
                                abs_error = EXCLUDED.abs_error
                            """,
                            bt_rows,
                        )
                conn.commit()

            summary[f"{horizon}h"] = {
                "champion": champion["model_name"],
                "rmse": champion["rmse"],
                "mae": champion["mae"],
                "r2": champion["r2"],
                "baseline_rmse": champion["baseline_rmse"],
            }
            logger.info(
                "Horizon %dh champion=%s RMSE=%.2f (baseline=%.2f)",
                horizon,
                champion["model_name"],
                champion["rmse"],
                champion["baseline_rmse"],
            )

        tracker.add_metric("horizons_trained", len(summary))
        return summary


def generate_forecasts() -> dict[str, Any]:
    """Generate multi-horizon city PM2.5/estimated-AQI forecasts with confidence bands."""
    ml_cfg = get_pipeline_config()["ml"]
    horizons = [int(h) for h in ml_cfg["forecast_horizons_hours"]]
    naaqs = float(ml_cfg["naaqs_pm25_24h_threshold"])

    with track_pipeline_run("ml_generate_forecasts", source_name="gold.mart_city_hourly") as tracker:
        df_hourly = _load_gold_hourly_dataframe()
        if df_hourly.empty:
            return {"forecasts_written": 0}

        if len(df_hourly) >= 120 and not all(
            (ARTIFACTS_DIR / f"forecaster_{h}h.joblib").exists() for h in horizons
        ):
            logger.info("Forecast artifacts missing on runner — running initial ML training...")
            train_and_evaluate_forecasters()

        issued_at = datetime.now(timezone.utc)
        rows_to_write: list[tuple[Any, ...]] = []

        for horizon in horizons:
            artifact_path = ARTIFACTS_DIR / f"forecaster_{horizon}h.joblib"
            bundle: dict[str, Any] | None = None
            if artifact_path.exists():
                loaded = joblib.load(artifact_path)
                # Ensure schema matches current FEATURE_COLUMNS
                if loaded.get("feature_columns") == FEATURE_COLUMNS:
                    bundle = loaded
                else:
                    logger.info("Stale feature schema on %dh bundle — retraining.", horizon)
                    train_and_evaluate_forecasters()
                    if artifact_path.exists():
                        bundle = joblib.load(artifact_path)

            city_map = bundle["city_mapping"] if bundle else None
            feat_df, _ = build_hourly_feature_frame(
                df_hourly,
                horizon_hours=horizon,
                city_mapping=city_map,
                include_target=False,
            )
            if feat_df.empty:
                continue

            latest_df = feat_df.sort_values("origin_ts_utc").groupby("city").tail(1).copy()

            if bundle is not None:
                pipe = bundle["pipeline"]
                preds = np.clip(
                    pipe.predict(latest_df[bundle["feature_columns"]].astype(np.float64)),
                    0.0,
                    900.0,
                )
                val_rmse = float(bundle.get("val_rmse") or 18.0)
                model_name = str(bundle.get("model_name") or "ridge_regression")
                drivers = [
                    {"feature": k, "importance": v}
                    for k, v in list((bundle.get("feature_importances") or {}).items())[:5]
                ]
            else:
                preds = latest_df["pm25_lag_0h"].astype(float).values
                val_rmse = 20.0
                model_name = "persistence_fallback"
                drivers = [{"feature": "pm25_lag_0h", "importance": 1.0}]

            margin = 1.28 * val_rmse  # ~80% empirical interval

            for row, pred in zip(latest_df.itertuples(), preds):
                pred_val = round(float(pred), 1)
                low_val = round(max(0.0, pred_val - margin), 1)
                high_val = round(pred_val + margin, 1)
                aqi_val, aqi_cat = pm25_to_naqi(pred_val)
                z_naaqs = (pred_val - naaqs) / max(val_rmse, 5.0)
                spike_prob = round(float(1.0 / (1.0 + np.exp(-1.5 * z_naaqs))), 3)
                risk_level = (
                    "High" if spike_prob >= 0.65 else "Moderate" if spike_prob >= 0.35 else "Low"
                )
                rows_to_write.append(
                    (
                        str(row.city),
                        issued_at,
                        pd.Timestamp(row.target_ts_utc).to_pydatetime(),
                        horizon,
                        model_name,
                        pred_val,
                        low_val,
                        high_val,
                        aqi_val,
                        aqi_cat,
                        spike_prob,
                        risk_level,
                        json.dumps(drivers),
                    )
                )

        if rows_to_write:
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.executemany(
                        """
                        INSERT INTO ml.forecasts (
                            city, issued_at, target_ts_utc, horizon_hours, model_name,
                            predicted_pm25, lower_ci_pm25, upper_ci_pm25,
                            predicted_aqi, predicted_category, spike_risk_prob,
                            risk_level, top_drivers
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                        ON CONFLICT (city, target_ts_utc, horizon_hours) DO UPDATE SET
                            issued_at = EXCLUDED.issued_at,
                            model_name = EXCLUDED.model_name,
                            predicted_pm25 = EXCLUDED.predicted_pm25,
                            lower_ci_pm25 = EXCLUDED.lower_ci_pm25,
                            upper_ci_pm25 = EXCLUDED.upper_ci_pm25,
                            predicted_aqi = EXCLUDED.predicted_aqi,
                            predicted_category = EXCLUDED.predicted_category,
                            spike_risk_prob = EXCLUDED.spike_risk_prob,
                            risk_level = EXCLUDED.risk_level,
                            top_drivers = EXCLUDED.top_drivers
                        """,
                        rows_to_write,
                    )
                conn.commit()

        tracker.add_metric("rows_ingested", len(rows_to_write))
        return {"forecasts_written": len(rows_to_write)}
