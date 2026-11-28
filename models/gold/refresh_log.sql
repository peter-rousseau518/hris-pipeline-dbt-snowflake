-- One row per successful dbt build. The dashboard reads max(refreshed_at) to show "Data as of".
-- The depends_on lines make this run last: dbt build skips it if any KPI mart or its tests fail,
-- so a row here always means gold was rebuilt and tested.
-- depends_on: {{ ref('kpi_workforce_monthly') }}
-- depends_on: {{ ref('kpi_turnover_r12_by_group') }}
-- depends_on: {{ ref('kpi_engagement_by_year') }}
-- depends_on: {{ ref('kpi_engagement_by_group') }}
-- depends_on: {{ ref('kpi_spanish_locations') }}
-- depends_on: {{ ref('kpi_spanish_managers') }}
{{ config(materialized='incremental') }}

select
    cast({{ dbt.current_timestamp() }} as {{ dbt.type_timestamp() }}) as refreshed_at,
    '{{ invocation_id }}'               as invocation_id,
    '{{ target.name }}'                 as target_name
