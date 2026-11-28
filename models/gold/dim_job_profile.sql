-- Gold: one row per job profile.
select
    job_profile_id,
    job_profile_name,
    job_family,
    salary_hourly,
    salary_grade,
    eeo1_category,
    exempt = 'Y' as is_exempt
from {{ ref('stg_job_profiles') }}
