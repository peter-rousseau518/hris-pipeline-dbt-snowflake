-- Silver: one row per employee per survey year.
with latest as (
    {{ latest_extract(source('hris', 'engagement_survey')) }}
)

select
    trim(employee_id) as employee_id,
    survey_year,
    survey_date,
    engagement_score,
    _file_name                                  as source_file,
    _loaded_at
from latest
