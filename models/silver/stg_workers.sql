-- Silver: one row per worker from the latest extract. Pay stays in silver (Phase 6 masks it) and is not carried into gold.
-- Sensitive columns are masked for anyone outside HR_ANALYST (see macros/masking.sql).
{{ config(post_hook="{{ apply_masking({'gender': 'string', 'race_ethnicity': 'string', 'employee_age': 'number', 'annual_base_salary': 'number', 'hourly_rate': 'number'}) }}") }}

with latest as (
    {{ latest_extract(source('hris', 'workers')) }}
)

select
    trim(employee_id) as employee_id,
    trim(worker_status) as worker_status,
    trim(location_id) as location_id,
    trim(region) as region,
    trim(manager_id) as manager_id,
    employee_age,
    employee_tenure as employee_tenure_years,
    trim(race_ethnicity) as race_ethnicity,
    trim(gender) as gender,
    trim(salary_hourly) as salary_hourly,
    last_date_of_hire,
    original_date_of_hire,
    termination_date,
    trim(job_profile_id) as job_profile_id,
    trim(business_title) as business_title,
    trim(salary_grade) as salary_grade,
    annual_base_salary,
    hourly_rate,
    worker_status = 'Active'                    as is_active,
    last_date_of_hire <> original_date_of_hire  as is_rehire,
    _file_name                                  as source_file,
    _loaded_at
from latest
