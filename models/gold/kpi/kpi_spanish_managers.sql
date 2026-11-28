-- KPI mart: which people managers have at least one Spanish-speaking direct report.
-- Grain: one row per manager with active direct reports.
with reports as (
    select manager_id,
           count(*)                                               as direct_reports,
           sum(case when is_spanish_speaker then 1 else 0 end)    as spanish_speaking_reports
    from {{ ref('dim_employee') }}
    where is_active and manager_id is not null
    group by manager_id
)

select
    r.manager_id,
    m.region                                    as manager_region,
    m.location_id                               as manager_location_id,
    m.job_profile_id                            as manager_job_profile_id,
    r.direct_reports,
    r.spanish_speaking_reports,
    r.spanish_speaking_reports > 0              as has_spanish_speaking_report
from reports r
join {{ ref('dim_employee') }} m on m.employee_id = r.manager_id
