-- KPI mart: average engagement by survey year and by each filter.
-- Grain: one row per dimension, group and survey year.
{% set dimensions = {
    'Region': 'e.region',
    'Gender': 'e.gender',
    'Race / Ethnicity': 'e.race_ethnicity',
    'Job Profile': 'j.job_profile_name',
    'Tenure Group': 'e.tenure_group',
    'Age Group': 'e.age_group'
} %}

with responses as (
    select e.*, j.job_profile_name
    from {{ ref('fct_engagement') }} e
    join {{ ref('dim_job_profile') }} j on j.job_profile_id = e.job_profile_id
)

{% for label, col in dimensions.items() %}
select
    '{{ label }}'                                   as dimension,
    {{ col.split('.')[1] }}                         as group_value,
    survey_year,
    count(*)                                        as responses,
    round(avg(engagement_score), 2)                 as avg_engagement_score,
    count(*) < {{ var('min_group_size') }}          as is_small_group
from responses
group by 1, 2, 3
{% if not loop.last %}union all{% endif %}
{% endfor %}
