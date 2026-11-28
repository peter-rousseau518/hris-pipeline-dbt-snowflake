-- KPI mart: one row per survey year. Response rate = responses / employees active on the survey date.
with surveys as (
    select
        survey_year,
        min(survey_date)                    as survey_date,
        count(*)                            as responses,
        round(avg(engagement_score), 2)     as avg_engagement_score
    from {{ ref('fct_engagement') }}
    group by survey_year
)

select
    s.survey_year,
    s.survey_date,
    s.responses,
    count(w.employee_id)                                    as eligible_employees,
    round(s.responses / nullif(count(w.employee_id), 0), 4) as response_rate,
    s.avg_engagement_score
from surveys s
left join {{ ref('stg_workers') }} w
  on w.last_date_of_hire <= s.survey_date
 and (w.termination_date is null or w.termination_date > s.survey_date)
group by s.survey_year, s.survey_date, s.responses, s.avg_engagement_score
