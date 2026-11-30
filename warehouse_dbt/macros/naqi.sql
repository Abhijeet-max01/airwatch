{% macro cpcb_pm25_subindex(col) -%}
    case
        when {{ col }} is null then null
        when {{ col }} <= 30 then round((({{ col }} / 30.0) * 50.0)::numeric)::int
        when {{ col }} <= 60 then round((51.0 + (({{ col }} - 30.0) / 30.0) * 49.0)::numeric)::int
        when {{ col }} <= 90 then round((101.0 + (({{ col }} - 60.0) / 30.0) * 99.0)::numeric)::int
        when {{ col }} <= 120 then round((201.0 + (({{ col }} - 90.0) / 30.0) * 99.0)::numeric)::int
        when {{ col }} <= 250 then round((301.0 + (({{ col }} - 120.0) / 130.0) * 99.0)::numeric)::int
        else least(500, round((401.0 + (({{ col }} - 250.0) / 150.0) * 99.0)::numeric)::int)
    end
{%- endmacro %}

{% macro cpcb_pm10_subindex(col) -%}
    case
        when {{ col }} is null then null
        when {{ col }} <= 50 then round((({{ col }} / 50.0) * 50.0)::numeric)::int
        when {{ col }} <= 100 then round((51.0 + (({{ col }} - 50.0) / 50.0) * 49.0)::numeric)::int
        when {{ col }} <= 250 then round((101.0 + (({{ col }} - 100.0) / 150.0) * 99.0)::numeric)::int
        when {{ col }} <= 350 then round((201.0 + (({{ col }} - 250.0) / 100.0) * 99.0)::numeric)::int
        when {{ col }} <= 430 then round((301.0 + (({{ col }} - 350.0) / 80.0) * 99.0)::numeric)::int
        else least(500, round((401.0 + (({{ col }} - 430.0) / 170.0) * 99.0)::numeric)::int)
    end
{%- endmacro %}

{% macro cpcb_no2_subindex(col) -%}
    case
        when {{ col }} is null then null
        when {{ col }} <= 40 then round((({{ col }} / 40.0) * 50.0)::numeric)::int
        when {{ col }} <= 80 then round((51.0 + (({{ col }} - 40.0) / 40.0) * 49.0)::numeric)::int
        when {{ col }} <= 180 then round((101.0 + (({{ col }} - 80.0) / 100.0) * 99.0)::numeric)::int
        when {{ col }} <= 280 then round((201.0 + (({{ col }} - 180.0) / 100.0) * 99.0)::numeric)::int
        when {{ col }} <= 400 then round((301.0 + (({{ col }} - 280.0) / 120.0) * 99.0)::numeric)::int
        else least(500, round((401.0 + (({{ col }} - 400.0) / 150.0) * 99.0)::numeric)::int)
    end
{%- endmacro %}

{% macro cpcb_o3_subindex(col) -%}
    case
        when {{ col }} is null then null
        when {{ col }} <= 50 then round((({{ col }} / 50.0) * 50.0)::numeric)::int
        when {{ col }} <= 100 then round((51.0 + (({{ col }} - 50.0) / 50.0) * 49.0)::numeric)::int
        when {{ col }} <= 168 then round((101.0 + (({{ col }} - 100.0) / 68.0) * 99.0)::numeric)::int
        when {{ col }} <= 208 then round((201.0 + (({{ col }} - 168.0) / 40.0) * 99.0)::numeric)::int
        when {{ col }} <= 748 then round((301.0 + (({{ col }} - 208.0) / 540.0) * 99.0)::numeric)::int
        else least(500, round((401.0 + (({{ col }} - 748.0) / 252.0) * 99.0)::numeric)::int)
    end
{%- endmacro %}

{% macro naqi_category_label(aqi_col) -%}
    case
        when {{ aqi_col }} is null then 'Unknown'
        when {{ aqi_col }} <= 50 then 'Good'
        when {{ aqi_col }} <= 100 then 'Satisfactory'
        when {{ aqi_col }} <= 200 then 'Moderate'
        when {{ aqi_col }} <= 300 then 'Poor'
        when {{ aqi_col }} <= 400 then 'Very Poor'
        else 'Severe'
    end
{%- endmacro %}
