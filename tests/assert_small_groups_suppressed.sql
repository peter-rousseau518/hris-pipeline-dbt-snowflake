-- Privacy: no KPI may be shown for a group under the minimum size. Returns any row that leaks one.
select 'turnover' as mart, dimension, group_value
from {{ ref('kpi_turnover_r12_by_group') }}
where is_small_group
  and (avg_headcount_r12 is not null or terminations_r12 is not null or turnover_rate_r12 is not null)

union all

select 'engagement', dimension, group_value
from {{ ref('kpi_engagement_by_group') }}
where is_small_group and avg_engagement_score is not null
