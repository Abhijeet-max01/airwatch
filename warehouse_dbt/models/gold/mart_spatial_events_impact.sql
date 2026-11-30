select
    e.event_id,
    e.title,
    e.category,
    e.status,
    e.event_date,
    e.event_date_ist,
    e.event_lat,
    e.event_lon,
    e.city,
    e.distance_km,
    e.source_url,
    d0.avg_pm25 as city_pm25_event_day,
    d1.avg_pm25 as city_pm25_next_day,
    round((d1.avg_pm25 - d0.avg_pm25)::numeric, 1) as next_day_pm25_delta
from {{ ref('stg_env_events') }} e
left join {{ ref('mart_city_daily') }} d0
  on d0.city = e.city
 and d0.reading_date = e.event_date_ist
left join {{ ref('mart_city_daily') }} d1
  on d1.city = e.city
 and d1.reading_date = e.event_date_ist + 1
