-- Gold: one row per promotion.
select
    employee_id,
    effective_date                                                    as promotion_date,
    cast({{ dbt.date_trunc('month', 'effective_date') }} as date)      as month_start,
    prior_job_profile_id                                              as from_job_profile_id,
    job_profile_id                                                    as to_job_profile_id,
    location_id,
    salary_grade                                                      as new_salary_grade
from {{ ref('stg_job_history') }}
where event_type = 'Promotion'
