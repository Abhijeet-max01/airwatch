"""Machine Learning forecasts, model benchmarks, backtests, drift monitoring, and anomalies."""

from __future__ import annotations

from typing import Any

from airwatch.db import fetch_all
from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/v1/ml", tags=["machine-learning"])


@router.get("/overview")
def get_ml_overview(city: str | None = Query(default=None)) -> dict[str, Any]:
    """Return multi-horizon forecasts, benchmarks, actual-vs-predicted backtests, regimes, and anomalies."""
    forecasts = fetch_all(
        """
        SELECT DISTINCT ON (city, horizon_hours)
            city, horizon_hours, issued_at, target_ts_utc, model_name,
            predicted_pm25, lower_ci_pm25, upper_ci_pm25,
            predicted_aqi, predicted_category, spike_risk_prob,
            risk_level, top_drivers
        FROM ml.forecasts
        ORDER BY city, horizon_hours, issued_at DESC
        """
    )

    model_runs = fetch_all(
        """
        SELECT model_run_id, model_name, task_type, horizon_hours,
               n_train_rows, n_val_rows, rmse, mae, r2,
               baseline_rmse, baseline_mae, f1_score, roc_auc,
               is_champion, feature_importances, created_at
        FROM ml.model_runs
        ORDER BY created_at DESC
        LIMIT 30
        """
    )

    regimes = fetch_all(
        """
        SELECT city, cluster_id, regime_label, avg_pm25, avg_wind_ms,
               avg_pblh_m, diurnal_amplitude, naaqs_exceedance_pct, summary, updated_at
        FROM ml.city_regimes
        ORDER BY avg_pm25 DESC
        """
    )

    anomalies = fetch_all(
        """
        SELECT a.location_id, s.name AS station_name, s.city, a.parameter,
               a.ts_utc, a.value, a.rolling_median, a.robust_z,
               a.hampel_flag, a.stuck_flag, a.iforest_flag, a.anomaly_reason
        FROM ml.anomaly_events a
        JOIN bronze.raw_stations s ON s.location_id = a.location_id
        WHERE a.is_anomaly = TRUE
        ORDER BY a.ts_utc DESC
        LIMIT 50
        """
    )

    if city:
        backtests = fetch_all(
            """
            SELECT city, horizon_hours, model_name, target_ts_utc,
                   actual_pm25, predicted_pm25, baseline_pm25, abs_error
            FROM ml.forecast_backtests
            WHERE LOWER(city) = LOWER(%s) AND horizon_hours = 24
            ORDER BY target_ts_utc ASC
            LIMIT 72
            """,
            (city,),
        )
    else:
        backtests = fetch_all(
            """
            SELECT city, horizon_hours, model_name, target_ts_utc,
                   actual_pm25, predicted_pm25, baseline_pm25, abs_error
            FROM ml.forecast_backtests
            WHERE city = 'Delhi' AND horizon_hours = 24
            ORDER BY target_ts_utc ASC
            LIMIT 72
            """
        )

    monitoring = fetch_all(
        """
        SELECT horizon_hours, model_name,
               COUNT(*) AS evaluated_points,
               ROUND(AVG(abs_error)::numeric, 2) AS realized_mae,
               ROUND(AVG(ABS(actual_pm25 - baseline_pm25))::numeric, 2) AS baseline_mae
        FROM ml.forecast_backtests
        GROUP BY horizon_hours, model_name
        ORDER BY horizon_hours ASC
        """
    )

    return {
        "forecasts": forecasts,
        "model_runs": model_runs,
        "regimes": regimes,
        "anomalies": anomalies,
        "backtests": backtests,
        "monitoring": monitoring,
    }
