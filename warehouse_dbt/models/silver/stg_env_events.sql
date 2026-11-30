with distances as (
    select
        e.event_id,
        e.title,
        e.category,
        e.status,
        e.event_date,
        (e.event_date at time zone 'Asia/Kolkata')::date as event_date_ist,
        e.lat as event_lat,
        e.lon as event_lon,
        e.magnitude_value,
        e.magnitude_unit,
        e.source_url,
        c.city,
        round((
            6371.0 * acos(
                least(1.0, greatest(-1.0,
                    cos(radians(c.lat)) * cos(radians(e.lat))
                    * cos(radians(e.lon) - radians(c.lon))
                    + sin(radians(c.lat)) * sin(radians(e.lat))
                ))
            )
        )::numeric, 1) as distance_km
    from {{ source('bronze', 'raw_env_events') }} e
    cross join {{ source('bronze', 'raw_cities') }} c
)
select *
from distances
where distance_km <= {{ var('eonet_impact_radius_km') }}
