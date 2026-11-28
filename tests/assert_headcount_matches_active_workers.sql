-- The latest month's headcount must equal the number of active workers in the latest extract.
-- A mismatch means the month-end logic or the hire/termination dates are off. Returns rows on failure.
with latest_month as (
    select headcount
    from {{ ref('kpi_workforce_monthly') }}
    qualify row_number() over (order by month_start desc) = 1
),

active as (
    select count(*) as active_workers
    from {{ ref('stg_workers') }}
    where is_active
)

select l.headcount, a.active_workers
from latest_month l cross join active a
where l.headcount <> a.active_workers
