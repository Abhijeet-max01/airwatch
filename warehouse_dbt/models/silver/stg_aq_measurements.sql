select
    m.location_id,
    m.sensor_id,
    m.parameter,
    m.unit,
    m.ts_utc,
    (m.ts_utc at time zone 'Asia/Kolkata') as ts_ist,
    m.value as raw_value,
    s.name as station_name,
    s.city,
    s.agency,
    s.provider,
    s.lat,
    s.lon,
    coalesce(a.is_anomaly, false) as is_anomaly,
    coalesce(a.stuck_flag, false) as is_stuck,
    a.anomaly_reason
from {{ source('bronze', 'raw_aq_measurements') }} m
join {{ source('bronze', 'raw_stations') }} s
  on s.location_id = m.location_id
left join {{ source('ml', 'anomaly_events') }} a
  on a.location_id = m.location_id
 and a.sensor_id = m.sensor_id
 and a.ts_utc = m.ts_utc
where m.value is not null
  and s.city is not null
