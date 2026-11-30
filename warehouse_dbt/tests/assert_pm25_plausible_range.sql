select c.city, c.ts_utc, c.pm25
from {{ ref('int_city_hourly_clean') }} c
where c.pm25 < 0 or c.pm25 > 1000
