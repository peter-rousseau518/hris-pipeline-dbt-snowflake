-- KPI mart: Spanish-speaker coverage by branch.
-- Grain: one row per branch. coverage_gap = the branch requires a Spanish speaker but has none on staff.
with active as (
    select location_id,
           count(*)                                               as active_employees,
           sum(case when is_spanish_speaker then 1 else 0 end)    as spanish_speakers
    from {{ ref('dim_employee') }}
    where is_active
    group by location_id
)

select
    l.location_id,
    l.location_name,
    l.state,
    l.area,
    l.region,
    l.division,
    l.requires_spanish_speaker,
    coalesce(a.active_employees, 0)                             as active_employees,
    coalesce(a.spanish_speakers, 0)                             as spanish_speakers,
    coalesce(a.spanish_speakers, 0) > 0                         as has_spanish_speaker,
    l.requires_spanish_speaker and coalesce(a.spanish_speakers, 0) = 0 as coverage_gap
from {{ ref('dim_location') }} l
left join active a on a.location_id = l.location_id
where l.location_type = 'Branch'
