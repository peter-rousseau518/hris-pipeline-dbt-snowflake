-- Silver: one row per employee.
with latest as (
    {{ latest_extract(source('hris', 'education')) }}
)

select
    trim(employee_id) as employee_id,
    trim(highest_education) as highest_education,
    trim(field_of_study) as field_of_study,
    _file_name                                  as source_file,
    _loaded_at
from latest
