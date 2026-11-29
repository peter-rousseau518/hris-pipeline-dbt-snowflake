/* =====================================================================
   HRIS Pipeline - Phase 6 checks: masking and suppression
   Run AFTER the Phase 6 deploy to PROD. Run ONE query at a time
   (click inside a query, then click Run). Each block switches role first.
   ===================================================================== */

-- 1. As a dashboard viewer: individual sensitive fields are masked
USE ROLE HRIS_VIEWER;
USE WAREHOUSE STREAMLIT_WH;
SELECT employee_id, worker_status, gender, race_ethnicity, employee_age, age_group, tenure_group
FROM HRIS_PROD.GOLD.DIM_EMPLOYEE
LIMIT 5;
-- Expect: gender, race_ethnicity and age_group = *****, employee_age = NULL. Tenure is not sensitive.

-- 2. Still as a viewer: KPIs by gender are visible (they are totals, not people)
SELECT dimension, group_value, avg_headcount_r12, ROUND(turnover_rate_r12 * 100, 1) AS turnover_pct
FROM HRIS_PROD.GOLD.KPI_TURNOVER_R12_BY_GROUP
WHERE dimension = 'Gender';

-- 3. As an HR analyst: the same rows, unmasked
USE ROLE HR_ANALYST;
USE WAREHOUSE STREAMLIT_WH;
SELECT employee_id, worker_status, gender, race_ethnicity, employee_age, age_group, tenure_group
FROM HRIS_PROD.GOLD.DIM_EMPLOYEE
LIMIT 5;

-- 4. Small groups are suppressed for everyone: no score where fewer than 5 people responded
SELECT dimension, group_value, survey_year, responses, avg_engagement_score, is_small_group
FROM HRIS_PROD.GOLD.KPI_ENGAGEMENT_BY_GROUP
WHERE is_small_group
ORDER BY dimension, group_value, survey_year;

-- 5. Which columns carry a policy (run as ACCOUNTADMIN)
USE ROLE ACCOUNTADMIN;
SELECT ref_entity_name AS table_name, ref_column_name AS column_name, policy_name
FROM TABLE(HRIS_PROD.INFORMATION_SCHEMA.POLICY_REFERENCES(
       REF_ENTITY_NAME => 'HRIS_PROD.GOLD.DIM_EMPLOYEE', REF_ENTITY_DOMAIN => 'table'));
