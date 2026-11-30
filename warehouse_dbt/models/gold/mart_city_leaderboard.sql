with latest as (
    select max(reading_date) as max_date
    from {{ ref('mart_city_daily') }}
),
windowed as (
    select d.*
    from {{ ref('mart_city_daily') }} d
    cross join latest l
    where d.reading_date > l.max_date - {{ var('leaderboard_days') }}
      and d.avg_pm25 is not null
),
station_counts as (
    select
        city,
        count(*) filter (where is_usable) as usable_stations,
        count(*) as total_stations,
        round(avg(reliability_score)::numeric, 1) as avg_station_reliability
    from {{ ref('int_station_quality') }}
    group by city
)
select
    w.city,
    max(w.state) as state,
    max(w.region) as region,
    max(w.population_millions) as population_millions,
    round(avg(w.avg_pm25)::numeric, 1) as avg_pm25,
    round(max(w.peak_pm25)::numeric, 1) as peak_pm25,
    round(avg(w.aqi_value)::numeric, 0) as avg_aqi,
    {{ naqi_category_label("round(avg(w.aqi_value)::numeric, 0)") }} as dominant_aqi_category,
    count(*) as days_tracked,
    count(*) filter (where w.is_complete_day) as complete_days,
    count(*) filter (where w.above_naaqs) as days_above_naaqs,
    count(*) filter (where w.above_who) as days_above_who,
    round((100.0 * count(*) filter (where w.above_naaqs) / greatest(count(*), 1))::numeric, 1) as pct_days_above_naaqs,
    round((avg(w.avg_pm25) * ln(greatest(max(w.population_millions), 1.0) + 1.0))::numeric, 1) as population_exposure_index,
    coalesce(sc.usable_stations, 0) as usable_stations,
    coalesce(sc.total_stations, 0) as total_stations,
    coalesce(sc.avg_station_reliability, 0.0) as avg_station_reliability,
    rank() over (order by avg(w.avg_pm25) desc) as pollution_rank
from windowed w
left join station_counts sc on sc.city = w.city
group by w.city, sc.usable_stations, sc.total_stations, sc.avg_station_reliability
