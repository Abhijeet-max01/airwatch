select
    city,
    ts_utc,
    ts_ist,
    ts_ist::date as reading_date,
    pm25 as ground_pm25,
    cams_pm25 as satellite_cams_pm25,
    round((pm25 - cams_pm25)::numeric, 2) as ground_minus_cams_pm25,
    round(abs(pm25 - cams_pm25)::numeric, 2) as abs_error_pm25,
    cams_dust,
    uv_index,
    case
        when cams_pm25 is null or cams_pm25 = 0 then null
        when pm25 > cams_pm25 * 1.5 then 'Local Ground Hotspot > Satellite'
        when cams_pm25 > pm25 * 1.5 then 'Regional Plume / CAMS Overestimate'
        else 'Aligned'
    end as alignment_status
from {{ ref('mart_city_hourly') }}
where pm25 is not null
  and cams_pm25 is not null
