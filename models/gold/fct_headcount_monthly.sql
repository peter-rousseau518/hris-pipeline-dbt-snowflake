-- Gold: headcount snapshot. Grain: one row per employee per month-end they were active.
-- Active at month-end = hired on or before it, and not terminated on or before it.
-- Tenure and age groups are as of that month-end, so history doesn't shift as people age.
-- Sensitive columns are masked for anyone outside HR_ANALYST (see macros/masking.sql).
{{ config(post_hook="{{ apply_masking({'gender': 'string', 'race_ethnicity': 'string', 'age_group': 'string'}) }}") }}

with month_ends as (
    select month_start, month_end
    from {{ ref('dim_date') }}
    where is_month_end
),

workers as (
    select *, coalesce(termination_date, {{ as_of_date() }}) as reference_date
    from {{ ref('stg_workers') }}
)

select
    m.month_start,
    m.month_end,
    w.employee_id,
    w.location_id,
    w.region,
    w.job_profile_id,
    w.manager_id,
    w.gender,
    w.race_ethnicity,
    {{ tenure_group(years_between('w.last_date_of_hire', 'm.month_end')) }}               as tenure_group,
    {{ age_group(age_on('w.employee_age', 'm.month_end', 'w.reference_date')) }}         as age_group
from month_ends m
join workers w
  on w.last_date_of_hire <= m.month_end
 and (w.termination_date is null or w.termination_date > m.month_end)
