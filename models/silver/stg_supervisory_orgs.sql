-- Silver: one row per manager position.
with latest as (
    {{ latest_extract(source('hris', 'supervisory_orgs')) }}
)

select
    trim(supervisory_org_id) as supervisory_org_id,
    trim(manager_position) as manager_position,
    trim(manager_id) as manager_id,
    trim(manager_job_profile_id) as manager_job_profile_id,
    trim(org_level) as org_level,
    trim(location_id) as location_id,
    trim(scope) as scope,
    _file_name                                  as source_file,
    _loaded_at
from latest
