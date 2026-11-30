select
    city,
    ts_utc,
    ts_ist,
    ts_ist::date as reading_date,
    pm25,
    pm10,
    no2,
    o3,
    aqi_value,
    temperature_c,
    humidity_pct,
    wind_speed_ms,
    wind_direction_deg,
    pressure_msl_hpa,
    precipitation_mm,
    boundary_layer_height_m,
    case
        when boundary_layer_height_m is null or wind_speed_ms is null then 'Unknown Dispersion'
        when boundary_layer_height_m < 400 and wind_speed_ms < 2.0 then 'Severe Inversion Trapping'
        when boundary_layer_height_m < 700 and wind_speed_ms < 3.0 then 'Low Ventilation'
        when wind_speed_ms >= 4.5 or precipitation_mm > 0.5 then 'Active Dispersion / Washout'
        else 'Moderate Mixing'
    end as dispersion_regime,
    case
        when wind_speed_ms < 1.5 then 'Calm (<1.5 m/s)'
        when wind_speed_ms < 3.5 then 'Light Breeze (1.5-3.5 m/s)'
        when wind_speed_ms < 6.0 then 'Moderate Wind (3.5-6 m/s)'
        else 'Strong Wind (6+ m/s)'
    end as wind_band
from {{ ref('mart_city_hourly') }}
where pm25 is not null
  and wind_speed_ms is not null
