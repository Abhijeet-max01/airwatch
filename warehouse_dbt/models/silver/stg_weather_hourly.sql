with ranked as (
    select
        city,
        ts_utc,
        (ts_utc at time zone 'Asia/Kolkata') as ts_ist,
        source,
        temperature_c,
        humidity_pct,
        wind_speed_ms,
        wind_direction_deg,
        pressure_msl_hpa,
        precipitation_mm,
        boundary_layer_height_m,
        weather_code,
        row_number() over (
            partition by city, ts_utc
            order by case when source = 'open_meteo' then 1 else 2 end
        ) as rn
    from {{ source('bronze', 'raw_weather_hourly') }}
)
select
    city,
    ts_utc,
    ts_ist,
    source,
    temperature_c,
    humidity_pct,
    wind_speed_ms,
    wind_direction_deg,
    pressure_msl_hpa,
    precipitation_mm,
    boundary_layer_height_m,
    weather_code
from ranked
where rn = 1
