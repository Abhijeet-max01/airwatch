{{ config(severity='warn') }}
select max(ts_utc) as newest_reading
from {{ ref('stg_aq_measurements') }}
having max(ts_utc) < now() - interval '{{ var("max_data_age_hours") }} hours'
