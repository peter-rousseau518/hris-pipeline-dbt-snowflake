-- Silver: one row per location.
with latest as (
    {{ latest_extract(source('hris', 'locations')) }}
)

select
    trim(location_id) as location_id,
    trim(location_name) as location_name,
    trim(state) as state,
    trim(area) as area,
    trim(area_id) as area_id,
    trim(region) as region,
    trim(division) as division,
    trim(location_type) as location_type,
    trim(location_requires_spanish_speaker) as location_requires_spanish_speaker,
    trim(branch_size) as branch_size,
    location_requires_spanish_speaker = 'Y'     as requires_spanish_speaker,
    _file_name                                  as source_file,
    _loaded_at
from latest
