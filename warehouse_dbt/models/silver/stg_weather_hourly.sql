with ranked as (
    select
        city,
        ts_utc,
        (ts_utc at time zone 'Asia/Kolkata') as ts_ist,
        source,
        is_forecast,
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
        weather_code,
        row_number() over (
            partition by city, ts_utc
            order by case when source = 'open_meteo' then 1 else 2 end
        ) as rn
    from {{ source('bronze', 'raw_weather_hourly') }}
    where is_forecast = false
)
select
    city,
    ts_utc,
    ts_ist,
    source,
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
from ranked
where rn = 1
