"""Multi-source meteorology, Copernicus CAMS AQ, and NASA POWER ingestion into Bronze."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from airwatch.config import get_pipeline_config, get_settings
from airwatch.db import fetch_all, get_conn
from airwatch.logging_utils import setup_logging, track_pipeline_run
from airwatch.quality.contracts import WeatherHourlyContract
from airwatch.sources.nasa_power import NasaPowerClient
from airwatch.sources.open_meteo import OpenMeteoClient
from airwatch.sources.openweather import OpenWeatherClient
from pydantic import ValidationError

logger = setup_logging("airwatch.pipelines.ingest_weather")


def ingest_weather_and_satellite(backfill_days_override: int | None = None) -> dict[str, int]:
    """Ingest Open-Meteo Weather (incl. 7d forecast) + CAMS AQ + NASA POWER (+ optional OpenWeather)."""
    cfg = get_pipeline_config()
    settings = get_settings()
    backfill_days = backfill_days_override or int(cfg["ingest"]["backfill_days"])

    with track_pipeline_run("ingest_weather_satellite", source_name="open_meteo+nasa_power") as tracker:
        cities = fetch_all("SELECT city, lat, lon FROM bronze.raw_cities ORDER BY city")
        if not cities:
            raise RuntimeError("No cities in bronze.raw_cities. Run sync-stations or sync-cities first.")

        now_utc = datetime.now(timezone.utc)
        today_utc = now_utc.date()
        weather_rows_total = 0
        cams_rows_total = 0
        nasa_rows_total = 0
        rejected_total = 0

        with OpenMeteoClient() as om, NasaPowerClient() as np_client:
            ow_client = (
                OpenWeatherClient(settings.openweather_api_key)
                if settings.openweather_api_key
                else None
            )
            try:
                for c in cities:
                    city, lat, lon = str(c["city"]), float(c["lat"]), float(c["lon"])

                    with get_conn() as conn:
                        with conn.cursor() as cur:
                            cur.execute(
                                "SELECT COUNT(*) FROM bronze.raw_weather_hourly WHERE city = %s AND source = 'open_meteo' AND apparent_temperature_c IS NOT NULL",
                                (city,),
                            )
                            has_weather = cur.fetchone()[0] > 0
                            cur.execute(
                                "SELECT COUNT(*) FROM bronze.raw_cams_aq_hourly WHERE city = %s",
                                (city,),
                            )
                            has_cams = cur.fetchone()[0] > 0
                            cur.execute(
                                "SELECT MAX(obs_date) FROM bronze.raw_nasa_power_daily WHERE city = %s",
                                (city,),
                            )
                            last_nasa_date = cur.fetchone()[0]

                    w_past_days = 3 if has_weather else min(backfill_days, 90)
                    c_past_days = 3 if has_cams else min(backfill_days, 90)

                    # 1. Open-Meteo Hourly Meteorology + 7-day Forecast + PBLH
                    w_raw = om.fetch_weather_hourly(
                        lat=lat, lon=lon, past_days=w_past_days, forecast_days=7
                    )
                    w_rows: list[tuple[Any, ...]] = []
                    for r in w_raw:
                        try:
                            ts_dt = datetime.fromisoformat(r["ts_utc"])
                            contract = WeatherHourlyContract(
                                city=city,
                                ts_utc=ts_dt,
                                source="open_meteo",
                                is_forecast=ts_dt > now_utc,
                                temperature_c=r["temperature_c"],
                                apparent_temperature_c=r["apparent_temperature_c"],
                                humidity_pct=r["humidity_pct"],
                                precipitation_prob_pct=r["precipitation_prob_pct"],
                                wind_speed_ms=r["wind_speed_ms"],
                                wind_direction_deg=r["wind_direction_deg"],
                                pressure_msl_hpa=r["pressure_msl_hpa"],
                                precipitation_mm=r["precipitation_mm"],
                                cloud_cover_pct=r["cloud_cover_pct"],
                                visibility_m=r["visibility_m"],
                                boundary_layer_height_m=r["boundary_layer_height_m"],
                                uv_index=r["uv_index"],
                                weather_code=r["weather_code"],
                            )
                            w_rows.append(
                                (
                                    contract.city,
                                    contract.ts_utc,
                                    contract.source,
                                    contract.is_forecast,
                                    contract.temperature_c,
                                    contract.apparent_temperature_c,
                                    contract.humidity_pct,
                                    contract.precipitation_prob_pct,
                                    contract.wind_speed_ms,
                                    contract.wind_direction_deg,
                                    contract.pressure_msl_hpa,
                                    contract.precipitation_mm,
                                    contract.cloud_cover_pct,
                                    contract.visibility_m,
                                    contract.boundary_layer_height_m,
                                    contract.uv_index,
                                    contract.weather_code,
                                )
                            )
                        except (ValueError, ValidationError):
                            rejected_total += 1

                    # 2. Optional OpenWeather Current Observation Cross-check
                    if ow_client:
                        ow_obs = ow_client.fetch_current(lat, lon)
                        if ow_obs:
                            w_rows.append(
                                (
                                    city,
                                    ow_obs["ts_utc"],
                                    "openweather",
                                    False,
                                    ow_obs["temperature_c"],
                                    None,
                                    ow_obs["humidity_pct"],
                                    None,
                                    ow_obs["wind_speed_ms"],
                                    ow_obs["wind_direction_deg"],
                                    ow_obs["pressure_msl_hpa"],
                                    ow_obs["precipitation_mm"],
                                    None,
                                    None,
                                    None,
                                    None,
                                    ow_obs["weather_code"],
                                )
                            )

                    # 3. Copernicus CAMS Air Quality (past + 5d forecast)
                    cams_raw = om.fetch_cams_air_quality(
                        lat=lat, lon=lon, past_days=c_past_days, forecast_days=5
                    )
                    cams_rows: list[tuple[Any, ...]] = []
                    for r in cams_raw:
                        ts = datetime.fromisoformat(r["ts_utc"])
                        cams_rows.append(
                            (
                                city,
                                ts,
                                ts > now_utc,
                                r["pm25_ugm3"],
                                r["pm10_ugm3"],
                                r["no2_ugm3"],
                                r["o3_ugm3"],
                                r["dust_ugm3"],
                                r["uv_index"],
                            )
                        )

                    # 4. NASA POWER Daily Solar Irradiance (2-5d satellite lag)
                    nasa_end = today_utc - timedelta(days=2)
                    nasa_start = (
                        max(last_nasa_date - timedelta(days=3), today_utc - timedelta(days=backfill_days))
                        if last_nasa_date
                        else today_utc - timedelta(days=backfill_days)
                    )
                    nasa_rows: list[tuple[Any, ...]] = []
                    if nasa_start <= nasa_end:
                        try:
                            np_raw = np_client.fetch_daily(lat, lon, nasa_start, nasa_end)
                            for r in np_raw:
                                nasa_rows.append(
                                    (
                                        city,
                                        r["obs_date"],
                                        r["solar_radiation_kwh_m2"],
                                        r["clear_sky_rad_kwh_m2"],
                                        r["temp_2m_c"],
                                        r["rh_2m_pct"],
                                        r["wind_10m_ms"],
                                        r["precip_mm"],
                                    )
                                )
                        except Exception as exc:
                            logger.warning("NASA POWER skipped for %s: %s", city, exc)

                    with get_conn() as conn:
                        with conn.cursor() as cur:
                            if w_rows:
                                cur.executemany(
                                    """
                                    INSERT INTO bronze.raw_weather_hourly (
                                        city, ts_utc, source, is_forecast, temperature_c,
                                        apparent_temperature_c, humidity_pct, precipitation_prob_pct,
                                        wind_speed_ms, wind_direction_deg, pressure_msl_hpa,
                                        precipitation_mm, cloud_cover_pct, visibility_m,
                                        boundary_layer_height_m, uv_index, weather_code
                                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                                    ON CONFLICT (city, ts_utc, source) DO UPDATE SET
                                        is_forecast = EXCLUDED.is_forecast,
                                        temperature_c = EXCLUDED.temperature_c,
                                        apparent_temperature_c = EXCLUDED.apparent_temperature_c,
                                        humidity_pct = EXCLUDED.humidity_pct,
                                        precipitation_prob_pct = EXCLUDED.precipitation_prob_pct,
                                        wind_speed_ms = EXCLUDED.wind_speed_ms,
                                        wind_direction_deg = EXCLUDED.wind_direction_deg,
                                        pressure_msl_hpa = EXCLUDED.pressure_msl_hpa,
                                        precipitation_mm = EXCLUDED.precipitation_mm,
                                        cloud_cover_pct = EXCLUDED.cloud_cover_pct,
                                        visibility_m = EXCLUDED.visibility_m,
                                        boundary_layer_height_m = EXCLUDED.boundary_layer_height_m,
                                        uv_index = EXCLUDED.uv_index,
                                        weather_code = EXCLUDED.weather_code,
                                        ingested_at = NOW()
                                    """,
                                    w_rows,
                                )
                            if cams_rows:
                                cur.executemany(
                                    """
                                    INSERT INTO bronze.raw_cams_aq_hourly (
                                        city, ts_utc, is_forecast, pm25_ugm3, pm10_ugm3,
                                        no2_ugm3, o3_ugm3, dust_ugm3, uv_index
                                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                                    ON CONFLICT (city, ts_utc, is_forecast) DO UPDATE SET
                                        pm25_ugm3 = EXCLUDED.pm25_ugm3,
                                        pm10_ugm3 = EXCLUDED.pm10_ugm3,
                                        no2_ugm3 = EXCLUDED.no2_ugm3,
                                        o3_ugm3 = EXCLUDED.o3_ugm3,
                                        dust_ugm3 = EXCLUDED.dust_ugm3,
                                        uv_index = EXCLUDED.uv_index,
                                        ingested_at = NOW()
                                    """,
                                    cams_rows,
                                )
                            if nasa_rows:
                                cur.executemany(
                                    """
                                    INSERT INTO bronze.raw_nasa_power_daily (
                                        city, obs_date, solar_radiation_kwh_m2, clear_sky_rad_kwh_m2,
                                        temp_2m_c, rh_2m_pct, wind_10m_ms, precip_mm
                                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                                    ON CONFLICT (city, obs_date) DO UPDATE SET
                                        solar_radiation_kwh_m2 = EXCLUDED.solar_radiation_kwh_m2,
                                        clear_sky_rad_kwh_m2 = EXCLUDED.clear_sky_rad_kwh_m2,
                                        temp_2m_c = EXCLUDED.temp_2m_c,
                                        rh_2m_pct = EXCLUDED.rh_2m_pct,
                                        wind_10m_ms = EXCLUDED.wind_10m_ms,
                                        precip_mm = EXCLUDED.precip_mm,
                                        ingested_at = NOW()
                                    """,
                                    nasa_rows,
                                )
                        conn.commit()

                    weather_rows_total += len(w_rows)
                    cams_rows_total += len(cams_rows)
                    nasa_rows_total += len(nasa_rows)
                    logger.info(
                        "Weather+CAMS+NASA synced for %-12s | weather=%d cams=%d nasa=%d",
                        city,
                        len(w_rows),
                        len(cams_rows),
                        len(nasa_rows),
                    )
            finally:
                if ow_client:
                    ow_client.close()

        total_rows = weather_rows_total + cams_rows_total + nasa_rows_total
        tracker.add_metric("rows_ingested", total_rows)
        tracker.add_metric("rows_rejected", rejected_total)
        tracker.add_metric("weather_rows", weather_rows_total)
        tracker.add_metric("cams_rows", cams_rows_total)
        tracker.add_metric("nasa_rows", nasa_rows_total)
        return {
            "weather_rows": weather_rows_total,
            "cams_rows": cams_rows_total,
            "nasa_rows": nasa_rows_total,
        }
