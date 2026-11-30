select
    h.city,
    c.state,
    c.region,
    c.lat,
    c.lon,
    c.elevation_m,
    c.population_millions,
    h.ts_utc,
    h.ts_ist,
    h.pm25,
    h.pm10,
    h.no2,
    h.o3,
    h.stations_reporting,
    h.aqi_value,
    h.dominant_pollutant,
    h.aqi_category,
    w.temperature_c,
    w.humidity_pct,
    w.wind_speed_ms,
    w.wind_direction_deg,
    w.pressure_msl_hpa,
    w.precipitation_mm,
    w.boundary_layer_height_m,
    w.weather_code,
    cams.cams_pm25,
    cams.cams_dust,
    cams.uv_index
from {{ ref('int_city_hourly_clean') }} h
join {{ source('bronze', 'raw_cities') }} c
  on c.city = h.city
left join {{ ref('stg_weather_hourly') }} w
  on w.city = h.city
 and w.ts_utc = h.ts_utc
left join {{ ref('stg_cams_aq') }} cams
  on cams.city = h.city
 and cams.ts_utc = h.ts_utc
 and cams.is_forecast = false
