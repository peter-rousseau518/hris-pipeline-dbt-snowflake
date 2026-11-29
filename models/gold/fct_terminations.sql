-- Gold: one row per termination, with the worker's groupings at the termination date.
-- Sensitive columns are masked for anyone outside HR_ANALYST (see macros/masking.sql).
{{ config(post_hook="{{ apply_masking({'gender': 'string', 'race_ethnicity': 'string', 'age_group': 'string'}) }}") }}

select
    t.employee_id,
    t.termination_date,
    cast({{ dbt.date_trunc('month', 't.termination_date') }} as date)  as month_start,
    t.termination_type,
    t.is_voluntary,
    t.termination_reason,
    t.regrettable = 'Y'                                                as is_regrettable,
    t.eligible_for_rehire = 'Y'                                        as is_eligible_for_rehire,
    t.location_id,
    w.region,
    w.job_profile_id,
    t.manager_id,
    w.gender,
    w.race_ethnicity,
    {{ tenure_group(years_between('w.last_date_of_hire', 't.termination_date')) }} as tenure_group,
    {{ age_group('w.employee_age') }}                                  as age_group
from {{ ref('stg_terminations') }} t
join {{ ref('stg_workers') }} w on w.employee_id = t.employee_id
