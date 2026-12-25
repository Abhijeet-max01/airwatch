with clean_rows as (
    select
        m.city,
        date_trunc('hour', m.ts_utc) as ts_utc,
        date_trunc('hour', m.ts_ist) as ts_ist,
        m.parameter,
        m.location_id,
        m.raw_value
    from {{ ref('stg_aq_measurements') }} m
    join {{ ref('int_station_quality') }} q
      on q.location_id = m.location_id
    where q.is_usable = true
      and m.is_anomaly = false
      and m.raw_value >= 0
),
pivoted as (
    select
        city,
        ts_utc,
        ts_ist,
        round(avg(raw_value) filter (where parameter = 'pm25')::numeric, 2) as pm25,
        round(avg(raw_value) filter (where parameter = 'pm10')::numeric, 2) as pm10,
        round(avg(raw_value) filter (where parameter = 'no2')::numeric, 2) as no2,
        round(avg(raw_value) filter (where parameter = 'o3')::numeric, 2) as o3,
        count(distinct location_id) as stations_reporting
    from clean_rows
    group by 1, 2, 3
),
rolling_cpcb as (
    -- Official CPCB NAQI uses 24h rolling averages for PM2.5, PM10, NO2 and 8h rolling average for O3
    select
        *,
        round(avg(pm25) over (
            partition by city order by ts_utc
            range between interval '23 hours' preceding and current row
        )::numeric, 2) as pm25_24h_avg,
        round(avg(pm10) over (
            partition by city order by ts_utc
            range between interval '23 hours' preceding and current row
        )::numeric, 2) as pm10_24h_avg,
        round(avg(no2) over (
            partition by city order by ts_utc
            range between interval '23 hours' preceding and current row
        )::numeric, 2) as no2_24h_avg,
        round(avg(o3) over (
            partition by city order by ts_utc
            range between interval '7 hours' preceding and current row
        )::numeric, 2) as o3_8h_avg
    from pivoted
),
subindices as (
    select
        *,
        (
            (case when pm25_24h_avg is not null then 1 else 0 end)
            + (case when pm10_24h_avg is not null then 1 else 0 end)
            + (case when no2_24h_avg is not null then 1 else 0 end)
            + (case when o3_8h_avg is not null then 1 else 0 end)
        ) as pollutants_reporting,
        {{ cpcb_pm25_subindex('coalesce(pm25_24h_avg, pm25)') }} as aqi_pm25,
        {{ cpcb_pm10_subindex('coalesce(pm10_24h_avg, pm10)') }} as aqi_pm10,
        {{ cpcb_no2_subindex('coalesce(no2_24h_avg, no2)') }} as aqi_no2,
        {{ cpcb_o3_subindex('coalesce(o3_8h_avg, o3)') }} as aqi_o3
    from rolling_cpcb
)
select
    city,
    ts_utc,
    ts_ist,
    pm25,
    pm10,
    no2,
    o3,
    pm25_24h_avg,
    pm10_24h_avg,
    no2_24h_avg,
    o3_8h_avg,
    pollutants_reporting,
    (pollutants_reporting >= 3 and (pm25_24h_avg is not null or pm10_24h_avg is not null)) as is_official_naqi,
    case
        when pollutants_reporting >= 3 and (pm25_24h_avg is not null or pm10_24h_avg is not null)
        then 'CPCB 24h/8h Multi-Pollutant NAQI'
        else 'Estimated Sub-Index (<3 pollutants)'
    end as aqi_basis,
    stations_reporting,
    aqi_pm25,
    aqi_pm10,
    aqi_no2,
    aqi_o3,
    greatest(
        coalesce(aqi_pm25, 0),
        coalesce(aqi_pm10, 0),
        coalesce(aqi_no2, 0),
        coalesce(aqi_o3, 0)
    ) as aqi_value,
    case
        when greatest(coalesce(aqi_pm25, -1), coalesce(aqi_pm10, -1), coalesce(aqi_no2, -1), coalesce(aqi_o3, -1)) = -1 then null
        when coalesce(aqi_pm25, -1) >= greatest(coalesce(aqi_pm10, -1), coalesce(aqi_no2, -1), coalesce(aqi_o3, -1)) then 'PM2.5'
        when coalesce(aqi_pm10, -1) >= greatest(coalesce(aqi_pm25, -1), coalesce(aqi_no2, -1), coalesce(aqi_o3, -1)) then 'PM10'
        when coalesce(aqi_no2, -1) >= greatest(coalesce(aqi_pm25, -1), coalesce(aqi_pm10, -1), coalesce(aqi_o3, -1)) then 'NO2'
        else 'O3'
    end as dominant_pollutant,
    {{ naqi_category_label("greatest(coalesce(aqi_pm25, 0), coalesce(aqi_pm10, 0), coalesce(aqi_no2, 0), coalesce(aqi_o3, 0))") }} as aqi_category
from subindices
where pm25 is not null or pm10 is not null or no2 is not null or o3 is not null
