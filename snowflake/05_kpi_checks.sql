/* =====================================================================
   HRIS Pipeline - KPI checks after a dbt deploy (Phase 4)
   Compares GOLD in HRIS_PROD with the numbers in the HRIS KPI Workbook.
   Run ONE query at a time: click inside a query, then click Run.
   To check STAGING instead, change HRIS_PROD to HRIS_STAGING in the USE line.
   ===================================================================== */

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COMPUTE_WH;
USE SCHEMA HRIS_PROD.GOLD;

-- 1. What dbt built: expect 4 dims, 4 facts, 6 KPI marts and REFRESH_LOG (15 tables)
SHOW TABLES IN SCHEMA HRIS_PROD.GOLD;

-- 2. Workforce KPIs for the latest month. Every row should say MATCH.
WITH latest AS (
  SELECT * FROM KPI_WORKFORCE_MONTHLY
  QUALIFY ROW_NUMBER() OVER (ORDER BY month_start DESC) = 1
),
engagement AS (
  SELECT * FROM KPI_ENGAGEMENT_BY_YEAR WHERE survey_year = 2026
),
spanish AS (
  SELECT AVG(IFF(is_spanish_speaker, 1, 0)) AS share FROM DIM_EMPLOYEE WHERE is_active
),
managers AS (
  SELECT AVG(IFF(has_spanish_speaking_report, 1, 0)) AS share FROM KPI_SPANISH_MANAGERS
),
locations AS (
  SELECT COUNT_IF(requires_spanish_speaker AND has_spanish_speaker) / COUNT_IF(requires_spanish_speaker) AS share,
         COUNT_IF(coverage_gap) AS gaps
  FROM KPI_SPANISH_LOCATIONS
),
results AS (
  SELECT 'Headcount (Nov 2026)' AS kpi, (SELECT headcount FROM latest)::VARCHAR AS actual, '8870' AS expected
  UNION ALL SELECT 'Average headcount R12',     (SELECT avg_headcount_r12 FROM latest)::VARCHAR, '9042.4'
  UNION ALL SELECT 'Terminations R12',          (SELECT terminations_r12 FROM latest)::VARCHAR, '3020'
  UNION ALL SELECT 'Turnover R12 %',            TO_VARCHAR(ROUND((SELECT turnover_rate_r12 FROM latest) * 100, 1)), '33.4'
  UNION ALL SELECT 'Voluntary turnover R12 %',  TO_VARCHAR(ROUND((SELECT voluntary_turnover_rate_r12 FROM latest) * 100, 1)), '23.0'
  UNION ALL SELECT 'Promotions (Nov 2026)',     (SELECT promotions FROM latest)::VARCHAR, '33'
  UNION ALL SELECT 'Promotions YTD 2026',       (SELECT promotions_ytd FROM latest)::VARCHAR, '361'
  UNION ALL SELECT 'Engagement score 2026',     TO_VARCHAR((SELECT avg_engagement_score FROM engagement)), '3.74'
  UNION ALL SELECT 'Survey response rate %',    TO_VARCHAR(ROUND((SELECT response_rate FROM engagement) * 100, 1)), '82.5'
  UNION ALL SELECT 'Spanish-speaking %',        TO_VARCHAR(ROUND((SELECT share FROM spanish) * 100, 1)), '20.4'
  UNION ALL SELECT 'Managers with Spanish speaker %', TO_VARCHAR(ROUND((SELECT share FROM managers) * 100, 1)), '90.0'
  UNION ALL SELECT 'Requiring branches covered %',    TO_VARCHAR(ROUND((SELECT share FROM locations) * 100, 1)), '97.7'
  UNION ALL SELECT 'Coverage gaps (branches)',  (SELECT gaps FROM locations)::VARCHAR, '4'
)
SELECT kpi, actual, expected,
       IFF(TRY_TO_DOUBLE(actual) = TRY_TO_DOUBLE(expected), 'MATCH', 'CHECK') AS result
FROM results;

-- 3. Turnover by region (the same breakdown the workbook's "Turnover R12 by Filter" tab shows)
SELECT group_value AS region, avg_headcount_r12, terminations_r12,
       ROUND(turnover_rate_r12 * 100, 1) AS turnover_pct
FROM KPI_TURNOVER_R12_BY_GROUP
WHERE dimension = 'Region'
ORDER BY region;

-- 4. When was GOLD last rebuilt? One row per successful dbt build.
SELECT * FROM REFRESH_LOG ORDER BY refreshed_at DESC;
