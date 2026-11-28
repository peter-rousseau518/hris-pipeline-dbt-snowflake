-- Every termination must belong to a worker whose status is Terminated on that same date,
-- so turnover and headcount count the same people. Returns the mismatches.
select t.employee_id, t.termination_date, w.worker_status, w.termination_date as worker_termination_date
from {{ ref('stg_terminations') }} t
left join {{ ref('stg_workers') }} w on w.employee_id = t.employee_id
where w.worker_status is distinct from 'Terminated'
   or w.termination_date is distinct from t.termination_date
