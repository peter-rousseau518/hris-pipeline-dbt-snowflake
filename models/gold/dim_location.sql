-- Gold: one row per location (306 branches and the corporate office).
select
    location_id,
    location_name,
    state,
    area_id,
    area,
    region,
    division,
    location_type,
    branch_size,
    requires_spanish_speaker
from {{ ref('stg_locations') }}
