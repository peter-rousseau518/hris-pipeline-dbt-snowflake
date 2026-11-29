/* =====================================================================
   HRIS Pipeline - Phase 5 checks: error path and dbt refresh
   Run ONE query at a time: click inside a query, then click Run.
   ===================================================================== */

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COMPUTE_WH;

-- 1. After the bad-file test (guide Part F): the test file is LOAD_FAILED with the reason
SELECT audited_at, environment, table_name, file_name, status, first_error
FROM HRIS_DEV.RAW.LOAD_AUDIT
WHERE status <> 'LOADED' AND run_id IS NOT NULL
ORDER BY audited_at DESC
LIMIT 5;

-- 2. What Snowflake sent to SNS, and whether SNS accepted it (STATUS = SUCCESS)
SELECT created, integration_name, status, error_message, LEFT(message_source, 40) AS source,
       PARSE_JSON(message):"type"::VARCHAR AS message_type
FROM TABLE(HRIS_DEV.INFORMATION_SCHEMA.NOTIFICATION_HISTORY())
ORDER BY created DESC
LIMIT 10;

-- 3. After the full test run (guide Part G): the loads in STAGING and PROD
SELECT 'STAGING' AS env, COUNT_IF(status = 'LOADED') AS loaded, COUNT_IF(status <> 'LOADED') AS failed, MAX(audited_at) AS last_load
FROM HRIS_STAGING.RAW.LOAD_AUDIT WHERE run_id IS NOT NULL AND audited_at > DATEADD(HOUR, -2, CURRENT_TIMESTAMP())
UNION ALL
SELECT 'PROD', COUNT_IF(status = 'LOADED'), COUNT_IF(status <> 'LOADED'), MAX(audited_at)
FROM HRIS_PROD.RAW.LOAD_AUDIT WHERE run_id IS NOT NULL AND audited_at > DATEADD(HOUR, -2, CURRENT_TIMESTAMP());

-- 4. The automatic dbt refresh rebuilt GOLD: a new row a few minutes after the load
SELECT 'STAGING' AS env, refreshed_at, invocation_id FROM HRIS_STAGING.GOLD.REFRESH_LOG
UNION ALL
SELECT 'PROD', refreshed_at, invocation_id FROM HRIS_PROD.GOLD.REFRESH_LOG
ORDER BY refreshed_at DESC;
