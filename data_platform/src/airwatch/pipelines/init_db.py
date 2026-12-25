"""Idempotent PostgreSQL Medallion Schema & Migration Bootstrapper.

Creates schemas:
  - bronze: raw, immutable/upsert-safe external API payloads + ingestion watermarks
  - silver: dbt staging/intermediate cleaned & NAQI-standardized views/tables
  - gold:   dbt analytical marts & feature views
  - ml:     ML anomaly flags, forecasts, model registry, benchmarks, pollution regimes
  - ops:    pipeline execution runs, source registry, DQ checks, freshness, alerts
  - app:    cached AI reports & user-facing operational tables
"""

from airwatch.db import get_conn
from airwatch.logging_utils import setup_logging
from airwatch.sources.registry import SOURCE_REGISTRY

logger = setup_logging("airwatch.init_db")

DDL_STATEMENTS = [
    # 1. Schemas
    "CREATE SCHEMA IF NOT EXISTS bronze;",
    "CREATE SCHEMA IF NOT EXISTS silver;",
    "CREATE SCHEMA IF NOT EXISTS gold;",
    "CREATE SCHEMA IF NOT EXISTS ml;",
    "CREATE SCHEMA IF NOT EXISTS ops;",
    "CREATE SCHEMA IF NOT EXISTS app;",

    # 2. Bronze Layer Tables
    """
    CREATE TABLE IF NOT EXISTS bronze.raw_cities (
        city                TEXT PRIMARY KEY,
        state               TEXT NOT NULL,
        region              TEXT NOT NULL,
        lat                 DOUBLE PRECISION NOT NULL,
        lon                 DOUBLE PRECISION NOT NULL,
        elevation_m         DOUBLE PRECISION,
        population_millions DOUBLE PRECISION,
        updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS bronze.raw_stations (
        location_id         INTEGER PRIMARY KEY,
        name                TEXT NOT NULL,
        city                TEXT,
        locality            TEXT,
        agency              TEXT,
        provider            TEXT,
        lat                 DOUBLE PRECISION NOT NULL,
        lon                 DOUBLE PRECISION NOT NULL,
        elevation_m         DOUBLE PRECISION,
        parameters          TEXT[] NOT NULL DEFAULT '{}',
        sensor_map          JSONB NOT NULL DEFAULT '{}'::jsonb,
        last_utc            TIMESTAMPTZ,
        is_active           BOOLEAN NOT NULL DEFAULT FALSE,
        is_monitored        BOOLEAN NOT NULL DEFAULT FALSE,
        raw_payload         JSONB,
        ingested_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_raw_stations_city_active ON bronze.raw_stations (city, is_active);",
    """
    CREATE TABLE IF NOT EXISTS bronze.raw_aq_measurements (
        location_id         INTEGER NOT NULL REFERENCES bronze.raw_stations(location_id),
        sensor_id           INTEGER NOT NULL,
        parameter           TEXT NOT NULL,
        unit                TEXT NOT NULL DEFAULT 'µg/m³',
        ts_utc              TIMESTAMPTZ NOT NULL,
        value               DOUBLE PRECISION,
        source              TEXT NOT NULL DEFAULT 'openaq_v3',
        ingested_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        PRIMARY KEY (location_id, sensor_id, ts_utc)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_raw_aq_param_ts ON bronze.raw_aq_measurements (parameter, ts_utc DESC);",
    "CREATE INDEX IF NOT EXISTS idx_raw_aq_loc_ts ON bronze.raw_aq_measurements (location_id, ts_utc DESC);",
    """
    CREATE TABLE IF NOT EXISTS bronze.raw_weather_hourly (
        city                    TEXT NOT NULL REFERENCES bronze.raw_cities(city),
        ts_utc                  TIMESTAMPTZ NOT NULL,
        source                  TEXT NOT NULL DEFAULT 'open_meteo',
        is_forecast             BOOLEAN NOT NULL DEFAULT FALSE,
        temperature_c           DOUBLE PRECISION,
        apparent_temperature_c  DOUBLE PRECISION,
        humidity_pct            DOUBLE PRECISION,
        precipitation_prob_pct  DOUBLE PRECISION,
        wind_speed_ms           DOUBLE PRECISION,
        wind_direction_deg      DOUBLE PRECISION,
        pressure_msl_hpa        DOUBLE PRECISION,
        precipitation_mm        DOUBLE PRECISION,
        cloud_cover_pct         DOUBLE PRECISION,
        visibility_m            DOUBLE PRECISION,
        boundary_layer_height_m DOUBLE PRECISION,
        uv_index                DOUBLE PRECISION,
        weather_code            INTEGER,
        ingested_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        PRIMARY KEY (city, ts_utc, source)
    );
    """,
    "ALTER TABLE bronze.raw_weather_hourly ADD COLUMN IF NOT EXISTS is_forecast BOOLEAN NOT NULL DEFAULT FALSE;",
    "ALTER TABLE bronze.raw_weather_hourly ADD COLUMN IF NOT EXISTS apparent_temperature_c DOUBLE PRECISION;",
    "ALTER TABLE bronze.raw_weather_hourly ADD COLUMN IF NOT EXISTS precipitation_prob_pct DOUBLE PRECISION;",
    "ALTER TABLE bronze.raw_weather_hourly ADD COLUMN IF NOT EXISTS cloud_cover_pct DOUBLE PRECISION;",
    "ALTER TABLE bronze.raw_weather_hourly ADD COLUMN IF NOT EXISTS visibility_m DOUBLE PRECISION;",
    "ALTER TABLE bronze.raw_weather_hourly ADD COLUMN IF NOT EXISTS uv_index DOUBLE PRECISION;",
    "CREATE INDEX IF NOT EXISTS idx_raw_weather_ts ON bronze.raw_weather_hourly (ts_utc DESC);",
    "CREATE INDEX IF NOT EXISTS idx_raw_weather_forecast ON bronze.raw_weather_hourly (city, is_forecast, ts_utc DESC);",
    """
    CREATE TABLE IF NOT EXISTS bronze.raw_cams_aq_hourly (
        city                    TEXT NOT NULL REFERENCES bronze.raw_cities(city),
        ts_utc                  TIMESTAMPTZ NOT NULL,
        is_forecast             BOOLEAN NOT NULL DEFAULT FALSE,
        pm25_ugm3               DOUBLE PRECISION,
        pm10_ugm3               DOUBLE PRECISION,
        no2_ugm3                DOUBLE PRECISION,
        o3_ugm3                 DOUBLE PRECISION,
        dust_ugm3               DOUBLE PRECISION,
        uv_index                DOUBLE PRECISION,
        ingested_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        PRIMARY KEY (city, ts_utc, is_forecast)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_raw_cams_ts ON bronze.raw_cams_aq_hourly (ts_utc DESC);",
    """
    CREATE TABLE IF NOT EXISTS bronze.raw_nasa_power_daily (
        city                    TEXT NOT NULL REFERENCES bronze.raw_cities(city),
        obs_date                DATE NOT NULL,
        solar_radiation_kwh_m2  DOUBLE PRECISION,
        clear_sky_rad_kwh_m2    DOUBLE PRECISION,
        temp_2m_c               DOUBLE PRECISION,
        rh_2m_pct               DOUBLE PRECISION,
        wind_10m_ms             DOUBLE PRECISION,
        precip_mm               DOUBLE PRECISION,
        ingested_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        PRIMARY KEY (city, obs_date)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS bronze.raw_env_events (
        event_id            TEXT PRIMARY KEY,
        source              TEXT NOT NULL DEFAULT 'nasa_eonet',
        title               TEXT NOT NULL,
        category            TEXT NOT NULL,
        status              TEXT NOT NULL,
        event_date          TIMESTAMPTZ NOT NULL,
        lat                 DOUBLE PRECISION NOT NULL,
        lon                 DOUBLE PRECISION NOT NULL,
        magnitude_value     DOUBLE PRECISION,
        magnitude_unit      TEXT,
        source_url          TEXT,
        raw_payload         JSONB,
        ingested_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_raw_env_events_date ON bronze.raw_env_events (event_date DESC);",
    """
    CREATE TABLE IF NOT EXISTS bronze.ingestion_watermarks (
        source_name         TEXT NOT NULL,
        entity_key          TEXT NOT NULL,
        last_ts_utc         TIMESTAMPTZ NOT NULL,
        updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        PRIMARY KEY (source_name, entity_key)
    );
    """,

    # 3. ML Schema Tables
    """
    CREATE TABLE IF NOT EXISTS ml.anomaly_events (
        location_id         INTEGER NOT NULL,
        sensor_id           INTEGER NOT NULL,
        parameter           TEXT NOT NULL,
        ts_utc              TIMESTAMPTZ NOT NULL,
        value               DOUBLE PRECISION NOT NULL,
        rolling_median      DOUBLE PRECISION,
        robust_z            DOUBLE PRECISION,
        rule_physical_bound BOOLEAN NOT NULL DEFAULT FALSE,
        hampel_flag         BOOLEAN NOT NULL DEFAULT FALSE,
        stuck_flag          BOOLEAN NOT NULL DEFAULT FALSE,
        iforest_flag        BOOLEAN NOT NULL DEFAULT FALSE,
        is_anomaly          BOOLEAN NOT NULL DEFAULT FALSE,
        anomaly_reason      TEXT,
        detected_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        PRIMARY KEY (location_id, sensor_id, ts_utc)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_ml_anomalies_flag_ts ON ml.anomaly_events (is_anomaly, ts_utc DESC);",
    """
    CREATE TABLE IF NOT EXISTS ml.model_runs (
        model_run_id        TEXT PRIMARY KEY,
        model_name          TEXT NOT NULL,
        task_type           TEXT NOT NULL,
        horizon_hours       INTEGER,
        train_start         TIMESTAMPTZ,
        train_end           TIMESTAMPTZ,
        n_train_rows        INTEGER,
        n_val_rows          INTEGER,
        rmse                DOUBLE PRECISION,
        mae                 DOUBLE PRECISION,
        r2                  DOUBLE PRECISION,
        baseline_rmse       DOUBLE PRECISION,
        baseline_mae        DOUBLE PRECISION,
        f1_score            DOUBLE PRECISION,
        roc_auc             DOUBLE PRECISION,
        is_champion         BOOLEAN NOT NULL DEFAULT FALSE,
        feature_importances JSONB NOT NULL DEFAULT '{}'::jsonb,
        hyperparameters     JSONB NOT NULL DEFAULT '{}'::jsonb,
        artifact_path       TEXT,
        created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS ml.forecasts (
        city                TEXT NOT NULL,
        issued_at           TIMESTAMPTZ NOT NULL,
        target_ts_utc       TIMESTAMPTZ NOT NULL,
        horizon_hours       INTEGER NOT NULL,
        model_name          TEXT NOT NULL,
        predicted_pm25      DOUBLE PRECISION NOT NULL,
        lower_ci_pm25       DOUBLE PRECISION NOT NULL,
        upper_ci_pm25       DOUBLE PRECISION NOT NULL,
        predicted_aqi       INTEGER NOT NULL,
        predicted_category  TEXT NOT NULL,
        spike_risk_prob     DOUBLE PRECISION,
        risk_level          TEXT,
        top_drivers         JSONB NOT NULL DEFAULT '[]'::jsonb,
        PRIMARY KEY (city, target_ts_utc, horizon_hours)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_ml_forecasts_city_issued ON ml.forecasts (city, issued_at DESC);",
    """
    CREATE TABLE IF NOT EXISTS ml.city_regimes (
        city                TEXT PRIMARY KEY,
        cluster_id          INTEGER NOT NULL,
        regime_label        TEXT NOT NULL,
        avg_pm25            DOUBLE PRECISION NOT NULL,
        avg_wind_ms         DOUBLE PRECISION,
        avg_pblh_m          DOUBLE PRECISION,
        diurnal_amplitude   DOUBLE PRECISION,
        naaqs_exceedance_pct DOUBLE PRECISION,
        summary             TEXT NOT NULL,
        updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,

    # 4. Ops & Lineage Schema Tables
    """
    CREATE TABLE IF NOT EXISTS ops.source_registry (
        source_id           TEXT PRIMARY KEY,
        display_name        TEXT NOT NULL,
        category            TEXT NOT NULL,
        base_url            TEXT NOT NULL,
        auth_type           TEXT NOT NULL,
        cadence             TEXT NOT NULL,
        license             TEXT NOT NULL,
        reliability_notes   TEXT NOT NULL,
        limitations         TEXT NOT NULL,
        target_schema       TEXT NOT NULL,
        updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS ops.pipeline_runs (
        run_id              TEXT PRIMARY KEY,
        job_name            TEXT NOT NULL,
        source_name         TEXT NOT NULL,
        started_at          TIMESTAMPTZ NOT NULL,
        finished_at         TIMESTAMPTZ,
        duration_seconds    DOUBLE PRECISION,
        status              TEXT NOT NULL,
        rows_ingested       INTEGER NOT NULL DEFAULT 0,
        rows_rejected       INTEGER NOT NULL DEFAULT 0,
        error_message       TEXT,
        metadata            JSONB NOT NULL DEFAULT '{}'::jsonb
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_ops_runs_started ON ops.pipeline_runs (started_at DESC);",
    """
    CREATE TABLE IF NOT EXISTS ops.dq_checks (
        check_id            BIGSERIAL PRIMARY KEY,
        run_ts              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        layer               TEXT NOT NULL,
        table_name          TEXT NOT NULL,
        check_name          TEXT NOT NULL,
        status              TEXT NOT NULL,
        observed_value      TEXT,
        threshold           TEXT,
        details             TEXT
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_ops_dq_run_ts ON ops.dq_checks (run_ts DESC);",
    """
    CREATE TABLE IF NOT EXISTS ops.alerts (
        alert_id            BIGSERIAL PRIMARY KEY,
        city                TEXT NOT NULL,
        alert_type          TEXT NOT NULL,
        severity            TEXT NOT NULL,
        metric_name         TEXT NOT NULL,
        metric_value        DOUBLE PRECISION,
        threshold_value     DOUBLE PRECISION,
        title               TEXT NOT NULL,
        explanation         TEXT NOT NULL,
        is_active           BOOLEAN NOT NULL DEFAULT TRUE,
        created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_ops_alerts_active ON ops.alerts (is_active, created_at DESC);",

    # 5. Application / AI Schema Tables
    """
    CREATE TABLE IF NOT EXISTS ml.forecast_backtests (
        city                TEXT NOT NULL,
        horizon_hours       INTEGER NOT NULL,
        model_name          TEXT NOT NULL,
        origin_ts_utc       TIMESTAMPTZ NOT NULL,
        target_ts_utc       TIMESTAMPTZ NOT NULL,
        actual_pm25         DOUBLE PRECISION NOT NULL,
        predicted_pm25      DOUBLE PRECISION NOT NULL,
        baseline_pm25       DOUBLE PRECISION NOT NULL,
        abs_error           DOUBLE PRECISION NOT NULL,
        created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        PRIMARY KEY (city, horizon_hours, model_name, target_ts_utc)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_ml_backtests_city_horizon ON ml.forecast_backtests (city, horizon_hours, target_ts_utc DESC);",
    """
    CREATE TABLE IF NOT EXISTS app.ai_reports (
        report_id           TEXT PRIMARY KEY,
        report_type         TEXT NOT NULL,
        city                TEXT,
        title               TEXT NOT NULL,
        summary_markdown    TEXT NOT NULL,
        metrics_snapshot    JSONB NOT NULL DEFAULT '{}'::jsonb,
        provider            TEXT NOT NULL,
        created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS app.sensitive_locations (
        location_key        TEXT PRIMARY KEY,
        name                TEXT NOT NULL,
        category            TEXT NOT NULL,
        city                TEXT NOT NULL REFERENCES bronze.raw_cities(city),
        lat                 DOUBLE PRECISION NOT NULL,
        lon                 DOUBLE PRECISION NOT NULL,
        notes               TEXT,
        created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS app.community_reports (
        report_id           TEXT PRIMARY KEY,
        city                TEXT NOT NULL,
        area_name           TEXT NOT NULL,
        category            TEXT NOT NULL,
        description         TEXT NOT NULL,
        lat                 DOUBLE PRECISION,
        lon                 DOUBLE PRECISION,
        observed_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        moderation_status   TEXT NOT NULL DEFAULT 'pending_verification',
        reporter_hash       TEXT,
        created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_app_community_city_ts ON app.community_reports (city, created_at DESC);",
]

SENSITIVE_LOCATIONS_SEED = [
    ("del-aiims", "AIIMS Hospital Campus", "Hospital", "Delhi", 28.5672, 77.2100, "Major tertiary medical campus in South Delhi."),
    ("del-lodhi", "Lodhi Gardens", "Public Park", "Delhi", 28.5931, 77.2197, "High-footfall morning exercise & walking park."),
    ("del-dps-rk", "Delhi Public School R.K. Puram", "School", "Delhi", 28.5644, 77.1774, "School campus near South-West Ring Road corridor."),
    ("mum-kem", "KEM Hospital Parel", "Hospital", "Mumbai", 19.0022, 72.8421, "Major public hospital in Central Mumbai."),
    ("mum-shivaji", "Shivaji Park Dadar", "Public Park", "Mumbai", 19.0270, 72.8380, "Coastal community park & outdoor sports ground."),
    ("blr-cubbon", "Cubbon Park", "Public Park", "Bengaluru", 12.9764, 77.5929, "Central Bengaluru green lung and morning track."),
    ("blr-stjohns", "St. John's Medical College Hospital", "Hospital", "Bengaluru", 12.9293, 77.6213, "Hospital campus in Koramangala."),
    ("kol-sskm", "SSKM / IPGMER Hospital", "Hospital", "Kolkata", 22.5396, 88.3426, "Major referral hospital near Maidan."),
    ("kol-maidan", "Kolkata Maidan & Victoria Precinct", "Public Park", "Kolkata", 22.5515, 88.3465, "Central urban park and sports grounds."),
    ("che-mmc", "Rajiv Gandhi Govt General Hospital", "Hospital", "Chennai", 13.0815, 80.2768, "Major public hospital near Chennai Central."),
    ("che-marina", "Marina Beach Promenade", "Public Park", "Chennai", 13.0500, 80.2824, "Coastal walking corridor."),
    ("hyd-kbr", "KBR National Park Walkway", "Public Park", "Hyderabad", 17.4207, 78.4216, "Major urban park in Jubilee Hills."),
    ("pun-sassoon", "Sassoon General Hospital", "Hospital", "Pune", 18.5260, 73.8712, "Central Pune teaching hospital."),
    ("lko-kgmu", "King George's Medical University", "Hospital", "Lucknow", 26.8692, 80.9163, "Major medical campus in Chowk, Lucknow."),
    ("gur-medanta", "Medanta Hospital Sector 38", "Hospital", "Gurugram", 28.4395, 77.0405, "Major hospital near Sohna Road / NH-48."),
]


def seed_source_registry() -> None:
    """Upsert documented data source metadata into `ops.source_registry`."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            for src in SOURCE_REGISTRY:
                cur.execute(
                    """
                    INSERT INTO ops.source_registry (
                        source_id, display_name, category, base_url, auth_type,
                        cadence, license, reliability_notes, limitations, target_schema, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (source_id) DO UPDATE SET
                        display_name = EXCLUDED.display_name,
                        category = EXCLUDED.category,
                        base_url = EXCLUDED.base_url,
                        auth_type = EXCLUDED.auth_type,
                        cadence = EXCLUDED.cadence,
                        license = EXCLUDED.license,
                        reliability_notes = EXCLUDED.reliability_notes,
                        limitations = EXCLUDED.limitations,
                        target_schema = EXCLUDED.target_schema,
                        updated_at = NOW()
                    """,
                    (
                        src["source_id"],
                        src["display_name"],
                        src["category"],
                        src["base_url"],
                        src["auth_type"],
                        src["cadence"],
                        src["license"],
                        src["reliability_notes"],
                        src["limitations"],
                        src["target_schema"],
                    ),
                )
        conn.commit()


def seed_sensitive_locations() -> None:
    """Seed notable public institutions (schools, hospitals, parks) for exposure monitoring."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            for loc in SENSITIVE_LOCATIONS_SEED:
                cur.execute(
                    """
                    INSERT INTO app.sensitive_locations
                        (location_key, name, category, city, lat, lon, notes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (location_key) DO UPDATE SET
                        name = EXCLUDED.name,
                        category = EXCLUDED.category,
                        lat = EXCLUDED.lat,
                        lon = EXCLUDED.lon,
                        notes = EXCLUDED.notes
                    """,
                    loc,
                )
        conn.commit()


def init_database() -> None:
    """Execute all Medallion DDL migrations idempotently and register data sources."""
    logger.info("Applying AirWatch PostgreSQL Medallion DDL...")
    with get_conn() as conn:
        with conn.cursor() as cur:
            for stmt in DDL_STATEMENTS:
                cur.execute(stmt)
            # Mark future rows already stored from earlier runs as forecasts
            cur.execute(
                """
                UPDATE bronze.raw_weather_hourly
                SET is_forecast = TRUE
                WHERE is_forecast = FALSE
                  AND ts_utc > ingested_at + INTERVAL '1 hour'
                """
            )
        conn.commit()
    seed_source_registry()
    try:
        seed_sensitive_locations()
    except Exception:
        # bronze.raw_cities may not be seeded on a fresh empty DB until sync-cities runs
        pass
    logger.info("Database schemas, tables, indexes, and source registry initialized.")


if __name__ == "__main__":
    init_database()
