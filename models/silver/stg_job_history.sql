-- Silver: hire, rehire and promotion events from the latest extract.
with latest as (
    {{ latest_extract(source('hris', 'job_history')) }}
)

select
    trim(employee_id) as employee_id,
    effective_date,
    trim(event_type) as event_type,
    trim(job_profile_id) as job_profile_id,
    trim(prior_job_profile_id) as prior_job_profile_id,
    trim(location_id) as location_id,
    trim(salary_grade) as salary_grade,
    annual_base_salary,
    hourly_rate,
    _file_name                                  as source_file,
    _loaded_at
from latest
