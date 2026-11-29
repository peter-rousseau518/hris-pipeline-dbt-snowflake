-- Gold: one row per worker, current attributes and the groupings used by every KPI.
-- Deliberately has no pay columns: the KPIs don't need them (data minimisation).
-- Sensitive columns are masked for anyone outside HR_ANALYST (see macros/masking.sql).
{{ config(post_hook="{{ apply_masking({'gender': 'string', 'race_ethnicity': 'string', 'age_group': 'string', 'employee_age': 'number'}) }}") }}

with workers as (
    select
        *,
        coalesce(termination_date, {{ as_of_date() }}) as reference_date   -- the date employee_age refers to
    from {{ ref('stg_workers') }}
),

spanish as (
    select distinct employee_id
    from {{ ref('stg_languages') }}
    where language = 'Spanish'
),

direct_reports as (
    select manager_id, count(*) as active_direct_reports
    from workers
    where is_active
    group by manager_id
),

certifications as (
    select employee_id, count(*) as active_certifications
    from {{ ref('stg_certifications') }}
    where expiration_date is null or expiration_date > {{ as_of_date() }}
    group by employee_id
)

select
    w.employee_id,
    w.worker_status,
    w.is_active,
    w.location_id,
    w.region,
    w.manager_id,
    w.job_profile_id,
    w.business_title,
    w.salary_hourly,
    w.gender,
    w.race_ethnicity,
    w.employee_age,
    {{ age_group('w.employee_age') }}                                   as age_group,
    round({{ years_between('w.last_date_of_hire', 'w.reference_date') }}, 1) as tenure_years,
    {{ tenure_group(years_between('w.last_date_of_hire', 'w.reference_date')) }} as tenure_group,
    w.original_date_of_hire,
    w.last_date_of_hire,
    w.termination_date,
    w.is_rehire,
    s.employee_id is not null                                           as is_spanish_speaker,
    coalesce(r.active_direct_reports, 0)                                as active_direct_reports,
    coalesce(r.active_direct_reports, 0) > 0                            as is_people_manager,
    e.highest_education,
    coalesce(c.active_certifications, 0)                                as active_certifications
from workers w
left join spanish s         on s.employee_id = w.employee_id
left join direct_reports r  on r.manager_id = w.employee_id
left join {{ ref('stg_education') }} e on e.employee_id = w.employee_id
left join certifications c  on c.employee_id = w.employee_id
