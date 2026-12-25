select
    city,
    ts_utc,
    (ts_utc at time zone 'Asia/Kolkata') as ts_ist,
    temperature_c,
    apparent_temperature_c,
    humidity_pct,
    precipitation_prob_pct,
    wind_speed_ms,
    wind_direction_deg,
    pressure_msl_hpa,
    precipitation_mm,
    cloud_cover_pct,
    visibility_m,
    boundary_layer_height_m,
    uv_index,
    weather_code
from {{ source('bronze', 'raw_weather_hourly') }}
where is_forecast = true
  and source = 'open_meteo'
  and ts_utc > now() - interval '1 hour'
