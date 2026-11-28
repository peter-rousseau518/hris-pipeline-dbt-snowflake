-- Silver: one row per employee language.
with latest as (
    {{ latest_extract(source('hris', 'languages')) }}
)

select
    trim(employee_id) as employee_id,
    trim(language) as language,
    trim(proficiency) as proficiency,
    _file_name                                  as source_file,
    _loaded_at
from latest
