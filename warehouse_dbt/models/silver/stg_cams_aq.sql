select
    city,
    ts_utc,
    (ts_utc at time zone 'Asia/Kolkata') as ts_ist,
    is_forecast,
    pm25_ugm3 as cams_pm25,
    pm10_ugm3 as cams_pm10,
    no2_ugm3 as cams_no2,
    o3_ugm3 as cams_o3,
    dust_ugm3 as cams_dust,
    uv_index
from {{ source('bronze', 'raw_cams_aq_hourly') }}
