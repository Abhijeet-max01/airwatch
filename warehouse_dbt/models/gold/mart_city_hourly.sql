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
    h.pm25_24h_avg,
    h.pm10_24h_avg,
    h.no2_24h_avg,
    h.o3_8h_avg,
    h.pollutants_reporting,
    h.is_official_naqi,
    h.aqi_basis,
    h.stations_reporting,
    h.aqi_pm25,
    h.aqi_pm10,
    h.aqi_no2,
    h.aqi_o3,
    h.aqi_value,
    h.dominant_pollutant,
    h.aqi_category,
    w.temperature_c,
    w.apparent_temperature_c,
    w.humidity_pct,
    w.precipitation_prob_pct,
    w.wind_speed_ms,
    w.wind_direction_deg,
    w.pressure_msl_hpa,
    w.precipitation_mm,
    w.cloud_cover_pct,
    w.visibility_m,
    w.boundary_layer_height_m,
    round((coalesce(w.wind_speed_ms, 0) * coalesce(w.boundary_layer_height_m, 0))::numeric, 1) as ventilation_index,
    coalesce(w.uv_index, cams.uv_index) as uv_index,
    w.weather_code,
    cams.cams_pm25,
    cams.cams_dust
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
