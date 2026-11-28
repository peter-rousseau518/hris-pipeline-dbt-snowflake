{#- Shared HR logic, defined once so every model groups people the same way. -#}

{% macro as_of_date() -%}
    cast('{{ var("as_of_date") }}' as date)
{%- endmacro %}

{#- Years between two dates, with a decimal (e.g. 2.6) -#}
{% macro years_between(start_date, end_date) -%}
    ({{ dbt.datediff(start_date, end_date, 'day') }} / 365.25)
{%- endmacro %}

{% macro tenure_group(years) -%}
    case
        when {{ years }} < 1  then '1. Under 1 Year'
        when {{ years }} < 3  then '2. 1-2 Years'
        when {{ years }} < 6  then '3. 3-5 Years'
        when {{ years }} < 11 then '4. 6-10 Years'
        when {{ years }} < 16 then '5. 11-15 Years'
        else '6. Over 15 Years'
    end
{%- endmacro %}

{% macro age_group(age) -%}
    case
        when {{ age }} <= 25 then '1. 18-25'
        when {{ age }} <= 35 then '2. 26-35'
        when {{ age }} <= 50 then '3. 36-50'
        when {{ age }} <= 65 then '4. 51-65'
        else '5. Over 65'
    end
{%- endmacro %}

{#- The HRIS reports employee_age as of the extract (or the termination date for leavers).
    This gives the age on an earlier date. -#}
{% macro age_on(employee_age, on_date, age_reference_date) -%}
    ({{ employee_age }} - floor({{ years_between(on_date, age_reference_date) }}))
{%- endmacro %}

{#- Silver reads only the newest extract of each report. Every nightly run lands a full
    snapshot, and file names sort by date and time, so the largest _file_name is the latest. -#}
{% macro latest_extract(source_relation) -%}
    select *
    from {{ source_relation }}
    where _file_name = (select max(_file_name) from {{ source_relation }})
{%- endmacro %}
