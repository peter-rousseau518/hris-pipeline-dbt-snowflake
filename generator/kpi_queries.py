"""KPI queries over the 10 HRIS files (DuckDB). The same logic becomes the dbt gold models."""
import os

import duckdb

D = os.environ.get("HRIS_DATA", "source_system/reports")
ASOF = "DATE '2026-11-27'"
con = duckdb.connect()
for t in ["workers", "job_history", "terminations", "engagement_survey", "locations", "job_profiles",
          "supervisory_orgs", "certifications", "languages", "education"]:
    con.sql(f"create or replace view {t} as select * from read_csv_auto('{D}/{t}.csv', header=true)")

TENURE = """case when {y} < 1 then '1. Under 1 Year' when {y} < 3 then '2. 1-2 Years' when {y} < 6 then '3. 3-5 Years'
                 when {y} < 11 then '4. 6-10 Years' when {y} < 16 then '5. 11-15 Years' else '6. Over 15 Years' end"""
AGE = """case when {a} <= 25 then '1. 18-25' when {a} <= 35 then '2. 26-35' when {a} <= 50 then '3. 36-50'
              when {a} <= 65 then '4. 51-65' else '5. Over 65' end"""

con.sql(f"""
create or replace view months as
select m::date as month_start, least(last_day(m::date), {ASOF}) as month_end
from generate_series(date '2024-01-01', date '2026-11-01', interval 1 month) g(m)
""")
con.sql(f"""
create or replace view emp as
select w.*, j.Job_Profile_Name, j.Job_Family, l.Division, l.Area,
       coalesce(w.Termination_Date, {ASOF}) as asof_date
from workers w join job_profiles j using (Job_Profile_ID) join locations l using (Location_ID)
""")
# employee x month-end snapshot (headcount grain)
con.sql(f"""
create or replace view hc_snapshot as
select m.month_start, m.month_end, e.Employee_ID, e.Region, e.Location_ID, e.Manager_ID, e.Gender,
       e.Race_Ethnicity, e.Job_Profile_Name, e.Job_Family,
       {TENURE.format(y="datediff('day', e.Last_Date_of_Hire, m.month_end) / 365.25")} as tenure_group,
       {AGE.format(a="e.Employee_Age - floor(datediff('day', m.month_end, e.asof_date) / 365.25)")} as age_group
from months m join emp e
  on e.Last_Date_of_Hire <= m.month_end and (e.Termination_Date is null or e.Termination_Date > m.month_end)
""")
con.sql(f"""
create or replace view term_events as
select date_trunc('month', t.Termination_Date)::date as month_start, t.*, e.Region, e.Gender, e.Race_Ethnicity,
       e.Job_Profile_Name, e.Job_Family,
       {TENURE.format(y="datediff('day', e.Last_Date_of_Hire, t.Termination_Date) / 365.25")} as tenure_group,
       {AGE.format(a="e.Employee_Age")} as age_group
from terminations t join emp e using (Employee_ID)
""")


def q(sql):
    return con.sql(sql).df()


monthly = q("""
select m.month_start,
       (select count(*) from hc_snapshot h where h.month_start = m.month_start) as headcount,
       (select count(*) from terminations t where date_trunc('month', t.Termination_Date) = m.month_start) as terminations,
       (select count(*) from terminations t where date_trunc('month', t.Termination_Date) = m.month_start
            and t.Termination_Type = 'Voluntary') as voluntary_terminations,
       (select count(*) from job_history j where j.Event_Type = 'Promotion'
            and date_trunc('month', j.Effective_Date) = m.month_start) as promotions,
       (select count(*) from job_history j where j.Event_Type in ('Hire', 'Rehire')
            and date_trunc('month', j.Effective_Date) = m.month_start) as hires
from months m order by 1
""")

R12 = "month_start between date '2025-12-01' and date '2026-11-01'"


def r12_by(col):
    return q(f"""
with hc as (select {col} as grp, count(*) / 12.0 as avg_headcount from hc_snapshot where {R12} group by 1),
     tm as (select {col} as grp, count(*) as terminations,
                   count(*) filter (where Termination_Type = 'Voluntary') as voluntary
            from term_events where {R12} group by 1)
select hc.grp as "{col}", round(hc.avg_headcount, 1) as avg_headcount, coalesce(tm.terminations, 0) as terminations,
       coalesce(tm.voluntary, 0) as voluntary_terminations
from hc left join tm using (grp) order by 1
""")


r12 = {c: r12_by(c) for c in ["Region", "Gender", "Race_Ethnicity", "Job_Profile_Name", "tenure_group", "age_group"]}

engagement_year = q(f"""
select s.Survey_Year as survey_year, count(*) as responses,
       (select count(*) from emp e where e.Last_Date_of_Hire <= s.Survey_Date
          and (e.Termination_Date is null or e.Termination_Date > s.Survey_Date)) as eligible_employees,
       round(avg(s.Engagement_Score), 2) as avg_engagement_score
from engagement_survey s group by s.Survey_Year, s.Survey_Date order by 1
""")


def engagement_by(col, expr=None):
    expr = expr or f"e.{col}"
    return q(f"""
select {expr} as "{col}",
       round(avg(s.Engagement_Score) filter (where s.Survey_Year = 2024), 2) as "2024",
       round(avg(s.Engagement_Score) filter (where s.Survey_Year = 2025), 2) as "2025",
       round(avg(s.Engagement_Score) filter (where s.Survey_Year = 2026), 2) as "2026",
       count(*) filter (where s.Survey_Year = 2026) as responses_2026
from engagement_survey s join emp e using (Employee_ID) group by 1 order by 1
""")


eng = {
    "Region": engagement_by("Region"), "Gender": engagement_by("Gender"),
    "Race_Ethnicity": engagement_by("Race_Ethnicity"), "Job_Profile_Name": engagement_by("Job_Profile_Name"),
    "tenure_group": engagement_by("tenure_group", TENURE.format(
        y="datediff('day', e.Last_Date_of_Hire, s.Survey_Date) / 365.25")),
    "age_group": engagement_by("age_group", AGE.format(
        a="e.Employee_Age - floor(datediff('day', s.Survey_Date, e.asof_date) / 365.25)")),
}

con.sql("""
create or replace view spanish as
select distinct Employee_ID from languages where Language = 'Spanish'
""")
spanish_company = q("""
select count(*) as active_employees,
       count(*) filter (where Employee_ID in (select Employee_ID from spanish)) as spanish_speakers
from emp where Worker_Status = 'Active'
""")
spanish_region = q("""
with loc as (
  select l.Location_ID, l.Region, l.Location_Requires_Spanish_Speaker as req,
         count(e.Employee_ID) as actives,
         count(e.Employee_ID) filter (where e.Employee_ID in (select Employee_ID from spanish)) as speakers
  from locations l left join emp e on e.Location_ID = l.Location_ID and e.Worker_Status = 'Active'
  where l.Location_Type = 'Branch' group by 1, 2, 3)
select Region, sum(actives) as active_employees, sum(speakers) as spanish_speakers, count(*) as locations,
       count(*) filter (where speakers > 0) as locations_with_spanish_speaker,
       count(*) filter (where req = 'Y') as locations_requiring_spanish,
       count(*) filter (where req = 'Y' and speakers > 0) as requiring_locations_covered
from loc group by 1 order by 1
""")
spanish_gaps = q("""
select l.Location_ID, l.Location_Name, l.State, l.Area, l.Region, count(e.Employee_ID) as active_employees
from locations l left join emp e on e.Location_ID = l.Location_ID and e.Worker_Status = 'Active'
where l.Location_Requires_Spanish_Speaker = 'Y'
group by 1, 2, 3, 4, 5
having count(e.Employee_ID) filter (where e.Employee_ID in (select Employee_ID from spanish)) = 0
order by l.Region, l.Location_ID
""")
spanish_managers = q("""
with teams as (
  select Manager_ID, count(*) as direct_reports,
         count(*) filter (where Employee_ID in (select Employee_ID from spanish)) as spanish_reports
  from emp where Worker_Status = 'Active' and Manager_ID is not null group by 1)
select count(*) as managers_with_reports, count(*) filter (where spanish_reports > 0) as managers_with_spanish_speaker
from teams
""")
spanish_manager_region = q("""
with teams as (
  select e.Manager_ID, count(*) filter (where e.Employee_ID in (select Employee_ID from spanish)) as spanish_reports
  from emp e where e.Worker_Status = 'Active' and e.Manager_ID is not null group by 1)
select m.Region, count(*) as managers_with_reports, count(*) filter (where t.spanish_reports > 0) as managers_with_spanish_speaker
from teams t join emp m on m.Employee_ID = t.Manager_ID group by 1 order by 1
""")
