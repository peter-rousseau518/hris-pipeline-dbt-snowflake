-- Silver: one row per employee certification.
with latest as (
    {{ latest_extract(source('hris', 'certifications')) }}
)

select
    trim(employee_id) as employee_id,
    trim(certification) as certification,
    issue_date,
    expiration_date,
    _file_name                                  as source_file,
    _loaded_at
from latest
