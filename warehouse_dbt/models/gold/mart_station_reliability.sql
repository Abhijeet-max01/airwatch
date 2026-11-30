select
    *,
    row_number() over (
        partition by city
        order by is_usable desc, reliability_score desc, coverage desc
    ) as rank_in_city
from {{ ref('int_station_quality') }}
