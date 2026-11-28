-- Gold: calendar spine, one row per day from the start of history to the extract date.
-- Month-end rows (is_month_end) are the snapshot dates for headcount.
with days as (
    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="cast('" ~ var('history_start') ~ "' as date)",
        end_date=dbt.dateadd('day', 1, as_of_date())
    ) }}
)

select
    cast(date_day as date)                                            as date_day,
    extract(year from date_day)                                       as calendar_year,
    extract(month from date_day)                                      as calendar_month,
    cast({{ dbt.date_trunc('month', 'date_day') }} as date)            as month_start,
    -- the current month ends at the extract date, not the calendar month-end
    least(cast({{ dbt.last_day('date_day', 'month') }} as date), {{ as_of_date() }}) as month_end,
    cast(date_day as date) = least(cast({{ dbt.last_day('date_day', 'month') }} as date), {{ as_of_date() }})
                                                                      as is_month_end
from days
