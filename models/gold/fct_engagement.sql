-- Gold: engagement survey. Grain: one row per employee per survey year,
-- with the employee's groupings on the survey date.
-- Sensitive columns are masked for anyone outside HR_ANALYST (see macros/masking.sql).
{{ config(post_hook="{{ apply_masking({'gender': 'string', 'race_ethnicity': 'string', 'age_group': 'string'}) }}") }}

with workers as (
    select *, coalesce(termination_date, {{ as_of_date() }}) as reference_date
    from {{ ref('stg_workers') }}
)

select
    s.employee_id,
    s.survey_year,
    s.survey_date,
    s.engagement_score,
    w.location_id,
    w.region,
    w.job_profile_id,
    w.gender,
    w.race_ethnicity,
    {{ tenure_group(years_between('w.last_date_of_hire', 's.survey_date')) }}              as tenure_group,
    {{ age_group(age_on('w.employee_age', 's.survey_date', 'w.reference_date')) }}        as age_group
from {{ ref('stg_engagement_survey') }} s
join workers w on w.employee_id = s.employee_id
