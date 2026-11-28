-- Silver: one row per job profile.
with latest as (
    {{ latest_extract(source('hris', 'job_profiles')) }}
)

select
    trim(job_profile_id) as job_profile_id,
    trim(job_profile_name) as job_profile_name,
    trim(job_family) as job_family,
    trim(salary_hourly) as salary_hourly,
    trim(eeo1_category) as eeo1_category,
    trim(standard_occupational_code) as standard_occupational_code,
    trim(workers_compensation_code) as workers_compensation_code,
    trim(exempt) as exempt,
    trim(salary_grade) as salary_grade,
    _file_name                                  as source_file,
    _loaded_at
from latest
