with latest as (
    select max(ts_ist) as max_ts from {{ ref('mart_city_hourly') }}
),
recent as (
    select h.*
    from {{ ref('mart_city_hourly') }} h
    cross join latest l
    where h.ts_ist >= l.max_ts - interval '{{ var("profile_days") }} days'
      and h.pm25 is not null
)
select
    city,
    extract(hour from ts_ist)::int as hour_of_day,
    round(avg(pm25)::numeric, 1) as avg_pm25,
    round(avg(pm10)::numeric, 1) as avg_pm10,
    round(avg(no2)::numeric, 1) as avg_no2,
    round(avg(o3)::numeric, 1) as avg_o3,
    round(avg(boundary_layer_height_m)::numeric, 0) as avg_pblh_m,
    round(avg(wind_speed_ms)::numeric, 2) as avg_wind_speed_ms,
    count(*) as samples,
    rank() over (partition by city order by avg(pm25) asc) as cleanest_rank
from recent
group by 1, 2
