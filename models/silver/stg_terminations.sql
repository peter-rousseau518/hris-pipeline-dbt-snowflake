-- Silver: one row per termination from the latest extract.
with latest as (
    {{ latest_extract(source('hris', 'terminations')) }}
)

select
    trim(employee_id) as employee_id,
    termination_date,
    trim(termination_type) as termination_type,
    trim(termination_reason) as termination_reason,
    trim(regrettable) as regrettable,
    trim(eligible_for_rehire) as eligible_for_rehire,
    trim(job_profile_id) as job_profile_id,
    trim(location_id) as location_id,
    trim(manager_id) as manager_id,
    termination_type = 'Voluntary'              as is_voluntary,
    _file_name                                  as source_file,
    _loaded_at
from latest
