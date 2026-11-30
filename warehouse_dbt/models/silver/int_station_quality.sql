with pm25_stats as (
    select
        location_id,
        station_name,
        city,
        agency,
        provider,
        lat,
        lon,
        count(*) as readings,
        count(distinct ts_utc) as hours_present,
        min(ts_utc) as first_reading,
        max(ts_utc) as last_reading,
        avg(case when is_stuck then 1.0 else 0.0 end) as stuck_share,
        avg(case when is_anomaly then 1.0 else 0.0 end) as anomaly_share
    from {{ ref('stg_aq_measurements') }}
    where parameter = 'pm25'
    group by 1, 2, 3, 4, 5, 6, 7
),
scored as (
    select
        *,
        least(
            1.0,
            hours_present / greatest(extract(epoch from (last_reading - first_reading)) / 3600.0 + 1.0, 1.0)
        ) as coverage
    from pm25_stats
)
select
    location_id,
    station_name,
    city,
    agency,
    provider,
    lat,
    lon,
    readings,
    hours_present,
    first_reading,
    last_reading,
    round(stuck_share::numeric, 3) as stuck_share,
    round(anomaly_share::numeric, 3) as anomaly_share,
    round(coverage::numeric, 3) as coverage,
    (
        stuck_share <= {{ var('max_frozen_share') }}
        and coverage >= {{ var('min_coverage') }}
    ) as is_usable,
    round(
        greatest(
            0.0,
            least(
                100.0,
                (coverage * 60.0)
                + ((1.0 - least(stuck_share, 1.0)) * 25.0)
                + ((1.0 - least(anomaly_share, 1.0)) * 15.0)
            )
        )::numeric,
        1
    ) as reliability_score,
    case
        when stuck_share > {{ var('max_frozen_share') }} then 'frozen sensor'
        when coverage < {{ var('min_coverage') }} then 'too many gaps'
        else 'ok'
    end as quality_note
from scored
