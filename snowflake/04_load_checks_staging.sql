/* =====================================================================
   HRIS Pipeline - load checks for STAGING
   Run after an ingest run has landed files in this environment.
   Run ONE query at a time: click anywhere inside a query, then click Run.
   ===================================================================== */

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COMPUTE_WH;
USE SCHEMA HRIS_STAGING.RAW;

-- Did the task run? Expect STATE = SUCCEEDED (it can take a minute to appear)
SELECT name, state, scheduled_time, completed_time, error_message
FROM TABLE(INFORMATION_SCHEMA.TASK_HISTORY(TASK_NAME => 'LOAD_HRIS_REPORTS'))
ORDER BY scheduled_time DESC LIMIT 5;

-- Which files arrived? Expect 10 rows per ingest run
SELECT * FROM LANDING_FILE_LOG ORDER BY logged_at DESC;

-- Did every file load? Expect 10 rows per run, all LOADED
SELECT * FROM LOAD_AUDIT ORDER BY audited_at DESC, table_name;

-- Rows per file vs. what the source system holds: every row must match
WITH latest AS (
  SELECT table_name, file_name, rows_loaded,
         ROW_NUMBER() OVER (PARTITION BY table_name ORDER BY loaded_at DESC) AS rn
  FROM LOAD_AUDIT WHERE UPPER(status) = 'LOADED'),
expected AS (
  SELECT 'WORKERS' AS table_name, 17593 AS expected_rows
  UNION ALL
  SELECT 'JOB_HISTORY' AS table_name, 18562 AS expected_rows
  UNION ALL
  SELECT 'TERMINATIONS' AS table_name, 8723 AS expected_rows
  UNION ALL
  SELECT 'ENGAGEMENT_SURVEY' AS table_name, 22065 AS expected_rows
  UNION ALL
  SELECT 'LOCATIONS' AS table_name, 307 AS expected_rows
  UNION ALL
  SELECT 'JOB_PROFILES' AS table_name, 27 AS expected_rows
  UNION ALL
  SELECT 'SUPERVISORY_ORGS' AS table_name, 351 AS expected_rows
  UNION ALL
  SELECT 'CERTIFICATIONS' AS table_name, 13892 AS expected_rows
  UNION ALL
  SELECT 'LANGUAGES' AS table_name, 21699 AS expected_rows
  UNION ALL
  SELECT 'EDUCATION' AS table_name, 17593 AS expected_rows)
SELECT e.table_name, l.file_name, l.rows_loaded, e.expected_rows,
       IFF(l.rows_loaded = e.expected_rows, 'MATCH', 'CHECK') AS result
FROM expected e LEFT JOIN latest l ON l.table_name = e.table_name AND l.rn = 1
ORDER BY e.table_name;
