select
    city,
    obs_date,
    solar_radiation_kwh_m2,
    clear_sky_rad_kwh_m2,
    case
        when clear_sky_rad_kwh_m2 > 0
        then round((solar_radiation_kwh_m2 / clear_sky_rad_kwh_m2)::numeric, 3)
        else null
    end as clearness_index,
    temp_2m_c,
    rh_2m_pct,
    wind_10m_ms,
    precip_mm
from {{ source('bronze', 'raw_nasa_power_daily') }}
