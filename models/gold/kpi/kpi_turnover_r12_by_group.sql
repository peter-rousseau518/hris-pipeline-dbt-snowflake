-- KPI mart: rolling-12 turnover for the latest month, broken out by each filter the business uses.
-- Grain: one row per dimension and group (e.g. dimension = 'Region', group_value = 'Texas').
-- is_small_group flags groups under the minimum size so the dashboard can suppress them.
{% set dimensions = {
    'Region': 'region',
    'Gender': 'gender',
    'Race / Ethnicity': 'race_ethnicity',
    'Job Profile': 'job_profile_name',
    'Tenure Group': 'tenure_group',
    'Age Group': 'age_group'
} %}

with window_months as (
    select month_start
    from {{ ref('dim_date') }}
    where is_month_end
    qualify row_number() over (order by month_start desc) <= 12
),

headcount as (
    select h.*, j.job_profile_name
    from {{ ref('fct_headcount_monthly') }} h
    join {{ ref('dim_job_profile') }} j on j.job_profile_id = h.job_profile_id
    where h.month_start in (select month_start from window_months)
),

terminations as (
    select t.*, j.job_profile_name
    from {{ ref('fct_terminations') }} t
    join {{ ref('dim_job_profile') }} j on j.job_profile_id = t.job_profile_id
    where t.month_start in (select month_start from window_months)
),

by_group as (
    {% for label, col in dimensions.items() %}
    select
        '{{ label }}'                       as dimension,
        hc.group_value,
        hc.avg_headcount,
        coalesce(tm.terminations, 0)        as terminations,
        coalesce(tm.voluntary, 0)           as voluntary_terminations
    from (
        select {{ col }} as group_value, count(*) / 12.0 as avg_headcount
        from headcount group by 1
    ) hc
    left join (
        select {{ col }} as group_value,
               count(*) as terminations,
               sum(case when is_voluntary then 1 else 0 end) as voluntary
        from terminations group by 1
    ) tm on tm.group_value = hc.group_value
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
)

select
    dimension,
    group_value,
    round(avg_headcount, 1)                                     as avg_headcount_r12,
    terminations                                                as terminations_r12,
    voluntary_terminations                                      as voluntary_terminations_r12,
    round(terminations / avg_headcount, 6)                      as turnover_rate_r12,
    round(voluntary_terminations / avg_headcount, 6)            as voluntary_turnover_rate_r12,
    avg_headcount < {{ var('min_group_size') }}                 as is_small_group
from by_group
