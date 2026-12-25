with daily_base as (
    select
        city,
        state,
        region,
        population_millions,
        ts_ist::date as reading_date,
        round(avg(pm25)::numeric, 1) as avg_pm25,
        round(max(pm25)::numeric, 1) as peak_pm25,
        round(avg(pm10)::numeric, 1) as avg_pm10,
        round(avg(no2)::numeric, 1) as avg_no2,
        round(avg(o3)::numeric, 1) as avg_o3,
        round(avg(temperature_c)::numeric, 1) as avg_temp_c,
        round(avg(apparent_temperature_c)::numeric, 1) as avg_feels_like_c,
        round(avg(humidity_pct)::numeric, 1) as avg_humidity_pct,
        round(avg(wind_speed_ms)::numeric, 2) as avg_wind_speed_ms,
        round(avg(boundary_layer_height_m)::numeric, 0) as avg_pblh_m,
        round(sum(coalesce(precipitation_mm, 0))::numeric, 1) as total_precip_mm,
        round(avg(cloud_cover_pct)::numeric, 0) as avg_cloud_cover_pct,
        round(avg(visibility_m)::numeric, 0) as avg_visibility_m,
        round(max(uv_index)::numeric, 1) as max_uv_index,
        round(avg(cams_pm25)::numeric, 1) as avg_cams_pm25,
        round(avg(cams_dust)::numeric, 1) as avg_cams_dust,
        count(*) filter (where pm25 is not null) as hours_reporting,
        bool_or(is_official_naqi) as has_official_naqi
    from {{ ref('mart_city_hourly') }}
    group by 1, 2, 3, 4, 5
),
scored as (
    select
        d.*,
        np.solar_radiation_kwh_m2,
        np.clearness_index,
        (
            (case when d.avg_pm25 is not null then 1 else 0 end)
            + (case when d.avg_pm10 is not null then 1 else 0 end)
            + (case when d.avg_no2 is not null then 1 else 0 end)
            + (case when d.avg_o3 is not null then 1 else 0 end)
        ) as pollutants_reporting,
        {{ cpcb_pm25_subindex('d.avg_pm25') }} as aqi_pm25,
        {{ cpcb_pm10_subindex('d.avg_pm10') }} as aqi_pm10,
        {{ cpcb_no2_subindex('d.avg_no2') }} as aqi_no2,
        {{ cpcb_o3_subindex('d.avg_o3') }} as aqi_o3
    from daily_base d
    left join {{ ref('stg_nasa_power') }} np
      on np.city = d.city
     and np.obs_date = d.reading_date
)
select
    city,
    state,
    region,
    population_millions,
    reading_date,
    avg_pm25,
    peak_pm25,
    avg_pm10,
    avg_no2,
    avg_o3,
    avg_temp_c,
    avg_feels_like_c,
    avg_humidity_pct,
    avg_wind_speed_ms,
    avg_pblh_m,
    total_precip_mm,
    avg_cloud_cover_pct,
    avg_visibility_m,
    max_uv_index,
    avg_cams_pm25,
    avg_cams_dust,
    solar_radiation_kwh_m2,
    clearness_index,
    hours_reporting,
    (hours_reporting >= {{ var('min_hours_per_day') }}) as is_complete_day,
    pollutants_reporting,
    (pollutants_reporting >= 3 and (avg_pm25 is not null or avg_pm10 is not null)) as is_official_naqi,
    greatest(coalesce(aqi_pm25, 0), coalesce(aqi_pm10, 0), coalesce(aqi_no2, 0), coalesce(aqi_o3, 0)) as aqi_value,
    {{ naqi_category_label("greatest(coalesce(aqi_pm25, 0), coalesce(aqi_pm10, 0), coalesce(aqi_no2, 0), coalesce(aqi_o3, 0))") }} as aqi_category,
    coalesce(avg_pm25 > {{ var('naaqs_pm25_24h') }}, false) as above_naaqs,
    coalesce(avg_pm25 > {{ var('who_pm25_24h') }}, false) as above_who
from scored
