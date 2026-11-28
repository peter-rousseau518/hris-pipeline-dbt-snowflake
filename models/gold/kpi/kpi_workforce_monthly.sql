-- KPI mart: one row per month. Headcount, movement, and the rolling-12 turnover the business reports.
--   Average headcount (R12) = sum of the last 12 month-end headcounts / 12
--   Turnover (R12)          = terminations in the last 12 months / average headcount (R12)
-- R12 values are null until 12 months of history exist.
with months as (
    select month_start, month_end
    from {{ ref('dim_date') }}
    where is_month_end
),

headcount as (
    select month_start, count(*) as headcount
    from {{ ref('fct_headcount_monthly') }}
    group by month_start
),

terminations as (
    select
        month_start,
        count(*)                                        as terminations,
        sum(case when is_voluntary then 1 else 0 end)   as voluntary_terminations
    from {{ ref('fct_terminations') }}
    group by month_start
),

promotions as (
    select month_start, count(*) as promotions
    from {{ ref('fct_promotions') }}
    group by month_start
),

hires as (
    select cast({{ dbt.date_trunc('month', 'effective_date') }} as date) as month_start, count(*) as hires
    from {{ ref('stg_job_history') }}
    where event_type in ('Hire', 'Rehire')
    group by 1
),

monthly as (
    select
        m.month_start,
        m.month_end,
        extract(year from m.month_start)                    as calendar_year,
        coalesce(h.headcount, 0)                            as headcount,
        coalesce(hi.hires, 0)                               as hires,
        coalesce(t.terminations, 0)                         as terminations,
        coalesce(t.voluntary_terminations, 0)               as voluntary_terminations,
        coalesce(p.promotions, 0)                           as promotions,
        row_number() over (order by m.month_start)          as month_number
    from months m
    left join headcount h     on h.month_start = m.month_start
    left join hires hi        on hi.month_start = m.month_start
    left join terminations t  on t.month_start = m.month_start
    left join promotions p    on p.month_start = m.month_start
),

rolling as (
    select
        *,
        sum(headcount)              over (order by month_start rows between 11 preceding and current row) / 12.0 as avg_headcount_r12,
        sum(terminations)           over (order by month_start rows between 11 preceding and current row)        as terminations_r12,
        sum(voluntary_terminations) over (order by month_start rows between 11 preceding and current row)        as voluntary_terminations_r12,
        sum(promotions)             over (partition by calendar_year order by month_start
                                          rows between unbounded preceding and current row)                      as promotions_ytd
    from monthly
)

select
    month_start,
    month_end,
    calendar_year,
    headcount,
    hires,
    terminations,
    voluntary_terminations,
    promotions,
    promotions_ytd,
    case when month_number >= 12 then round(avg_headcount_r12, 1) end                             as avg_headcount_r12,
    case when month_number >= 12 then terminations_r12 end                                        as terminations_r12,
    case when month_number >= 12 then round(terminations_r12 / avg_headcount_r12, 6) end          as turnover_rate_r12,
    case when month_number >= 12 then round(voluntary_terminations_r12 / avg_headcount_r12, 6) end as voluntary_turnover_rate_r12
from rolling
