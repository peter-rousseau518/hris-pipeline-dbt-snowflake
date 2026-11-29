/* =====================================================================
   HRIS Pipeline - Phase 5: load with alerts and dbt refresh, STAGING
   Database : HRIS_STAGING      Run as ACCOUNTADMIN with Run All, after 06_events_integration.sql.

   Same event-driven flow as Phase 3 (S3 event -> directory table -> stream -> triggered task),
   but the task now calls a load procedure that:
     - runs COPY INTO for all 10 reports (ON_ERROR = SKIP_FILE: a bad file is skipped whole)
     - writes one LOAD_AUDIT row per file, from COPY's own result
     - publishes FAILED_FILES to SNS  -> email alert + Lambda moves the file to quarantine
     - publishes FILES_LOADED to SNS  -> Lambda starts the dbt refresh in GitHub Actions
   and the task itself reports failures to SNS (ERROR_INTEGRATION).

   The stage and stream are not touched, so no file is loaded twice.
   Generated from tools/contract.py by tools/generate_alerting_sql.py - edit the contract, not this file.
   ===================================================================== */

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COMPUTE_WH;
USE SCHEMA HRIS_STAGING.RAW;

-- 1. LOAD_AUDIT gets a run id and the environment (existing rows keep theirs empty)
ALTER TABLE LOAD_AUDIT ADD COLUMN IF NOT EXISTS run_id VARCHAR;
ALTER TABLE LOAD_AUDIT ADD COLUMN IF NOT EXISTS environment VARCHAR;

-- 2. The load procedure
CREATE OR REPLACE PROCEDURE HRIS_STAGING.RAW.LOAD_LANDING_FILES()
RETURNS VARIANT
LANGUAGE SQL
EXECUTE AS OWNER
AS
$$
DECLARE
  run_id        VARCHAR DEFAULT UUID_STRING();
  qid           VARCHAR;
  failed        ARRAY;
  loaded        INTEGER;
  loaded_files  ARRAY;
  message       VARCHAR;
BEGIN
  -- workers
  COPY INTO HRIS_STAGING.RAW.WORKERS (employee_id, worker_status, location_id, region, manager_id, employee_age, employee_tenure, race_ethnicity, gender, salary_hourly, last_date_of_hire, original_date_of_hire, termination_date, job_profile_id, business_title, salary_grade, annual_base_salary, hourly_rate,
                  _file_name, _file_row_number, _loaded_at)
    FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18,
                 METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
          FROM @HRIS_STAGING.RAW.LANDING_STAGE/workers/)
    ON_ERROR = SKIP_FILE;
  qid := LAST_QUERY_ID();
  -- COPY returns one row per file (or one summary row, without "file", when nothing is new)
  INSERT INTO HRIS_STAGING.RAW.LOAD_AUDIT
      (run_id, environment, table_name, file_name, status, rows_parsed, rows_loaded, error_count, first_error, loaded_at)
  SELECT :run_id, 'STAGING', 'WORKERS', r:"file"::VARCHAR, r:"status"::VARCHAR,
         r:"rows_parsed"::NUMBER, r:"rows_loaded"::NUMBER, r:"errors_seen"::NUMBER, r:"first_error"::VARCHAR,
         CURRENT_TIMESTAMP()
  FROM (SELECT OBJECT_CONSTRUCT(*) AS r FROM TABLE(RESULT_SCAN(:qid)))
  WHERE r:"file" IS NOT NULL;

  -- job_history
  COPY INTO HRIS_STAGING.RAW.JOB_HISTORY (employee_id, effective_date, event_type, job_profile_id, prior_job_profile_id, location_id, salary_grade, annual_base_salary, hourly_rate,
                  _file_name, _file_row_number, _loaded_at)
    FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9,
                 METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
          FROM @HRIS_STAGING.RAW.LANDING_STAGE/job_history/)
    ON_ERROR = SKIP_FILE;
  qid := LAST_QUERY_ID();
  -- COPY returns one row per file (or one summary row, without "file", when nothing is new)
  INSERT INTO HRIS_STAGING.RAW.LOAD_AUDIT
      (run_id, environment, table_name, file_name, status, rows_parsed, rows_loaded, error_count, first_error, loaded_at)
  SELECT :run_id, 'STAGING', 'JOB_HISTORY', r:"file"::VARCHAR, r:"status"::VARCHAR,
         r:"rows_parsed"::NUMBER, r:"rows_loaded"::NUMBER, r:"errors_seen"::NUMBER, r:"first_error"::VARCHAR,
         CURRENT_TIMESTAMP()
  FROM (SELECT OBJECT_CONSTRUCT(*) AS r FROM TABLE(RESULT_SCAN(:qid)))
  WHERE r:"file" IS NOT NULL;

  -- terminations
  COPY INTO HRIS_STAGING.RAW.TERMINATIONS (employee_id, termination_date, termination_type, termination_reason, regrettable, eligible_for_rehire, job_profile_id, location_id, manager_id,
                  _file_name, _file_row_number, _loaded_at)
    FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9,
                 METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
          FROM @HRIS_STAGING.RAW.LANDING_STAGE/terminations/)
    ON_ERROR = SKIP_FILE;
  qid := LAST_QUERY_ID();
  -- COPY returns one row per file (or one summary row, without "file", when nothing is new)
  INSERT INTO HRIS_STAGING.RAW.LOAD_AUDIT
      (run_id, environment, table_name, file_name, status, rows_parsed, rows_loaded, error_count, first_error, loaded_at)
  SELECT :run_id, 'STAGING', 'TERMINATIONS', r:"file"::VARCHAR, r:"status"::VARCHAR,
         r:"rows_parsed"::NUMBER, r:"rows_loaded"::NUMBER, r:"errors_seen"::NUMBER, r:"first_error"::VARCHAR,
         CURRENT_TIMESTAMP()
  FROM (SELECT OBJECT_CONSTRUCT(*) AS r FROM TABLE(RESULT_SCAN(:qid)))
  WHERE r:"file" IS NOT NULL;

  -- engagement_survey
  COPY INTO HRIS_STAGING.RAW.ENGAGEMENT_SURVEY (employee_id, survey_year, survey_date, engagement_score,
                  _file_name, _file_row_number, _loaded_at)
    FROM (SELECT $1, $2, $3, $4,
                 METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
          FROM @HRIS_STAGING.RAW.LANDING_STAGE/engagement_survey/)
    ON_ERROR = SKIP_FILE;
  qid := LAST_QUERY_ID();
  -- COPY returns one row per file (or one summary row, without "file", when nothing is new)
  INSERT INTO HRIS_STAGING.RAW.LOAD_AUDIT
      (run_id, environment, table_name, file_name, status, rows_parsed, rows_loaded, error_count, first_error, loaded_at)
  SELECT :run_id, 'STAGING', 'ENGAGEMENT_SURVEY', r:"file"::VARCHAR, r:"status"::VARCHAR,
         r:"rows_parsed"::NUMBER, r:"rows_loaded"::NUMBER, r:"errors_seen"::NUMBER, r:"first_error"::VARCHAR,
         CURRENT_TIMESTAMP()
  FROM (SELECT OBJECT_CONSTRUCT(*) AS r FROM TABLE(RESULT_SCAN(:qid)))
  WHERE r:"file" IS NOT NULL;

  -- locations
  COPY INTO HRIS_STAGING.RAW.LOCATIONS (location_id, location_name, state, area, area_id, region, division, location_type, location_requires_spanish_speaker, branch_size,
                  _file_name, _file_row_number, _loaded_at)
    FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
                 METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
          FROM @HRIS_STAGING.RAW.LANDING_STAGE/locations/)
    ON_ERROR = SKIP_FILE;
  qid := LAST_QUERY_ID();
  -- COPY returns one row per file (or one summary row, without "file", when nothing is new)
  INSERT INTO HRIS_STAGING.RAW.LOAD_AUDIT
      (run_id, environment, table_name, file_name, status, rows_parsed, rows_loaded, error_count, first_error, loaded_at)
  SELECT :run_id, 'STAGING', 'LOCATIONS', r:"file"::VARCHAR, r:"status"::VARCHAR,
         r:"rows_parsed"::NUMBER, r:"rows_loaded"::NUMBER, r:"errors_seen"::NUMBER, r:"first_error"::VARCHAR,
         CURRENT_TIMESTAMP()
  FROM (SELECT OBJECT_CONSTRUCT(*) AS r FROM TABLE(RESULT_SCAN(:qid)))
  WHERE r:"file" IS NOT NULL;

  -- job_profiles
  COPY INTO HRIS_STAGING.RAW.JOB_PROFILES (job_profile_id, job_profile_name, job_family, salary_hourly, eeo1_category, standard_occupational_code, workers_compensation_code, exempt, salary_grade,
                  _file_name, _file_row_number, _loaded_at)
    FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9,
                 METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
          FROM @HRIS_STAGING.RAW.LANDING_STAGE/job_profiles/)
    ON_ERROR = SKIP_FILE;
  qid := LAST_QUERY_ID();
  -- COPY returns one row per file (or one summary row, without "file", when nothing is new)
  INSERT INTO HRIS_STAGING.RAW.LOAD_AUDIT
      (run_id, environment, table_name, file_name, status, rows_parsed, rows_loaded, error_count, first_error, loaded_at)
  SELECT :run_id, 'STAGING', 'JOB_PROFILES', r:"file"::VARCHAR, r:"status"::VARCHAR,
         r:"rows_parsed"::NUMBER, r:"rows_loaded"::NUMBER, r:"errors_seen"::NUMBER, r:"first_error"::VARCHAR,
         CURRENT_TIMESTAMP()
  FROM (SELECT OBJECT_CONSTRUCT(*) AS r FROM TABLE(RESULT_SCAN(:qid)))
  WHERE r:"file" IS NOT NULL;

  -- supervisory_orgs
  COPY INTO HRIS_STAGING.RAW.SUPERVISORY_ORGS (supervisory_org_id, manager_position, manager_id, manager_job_profile_id, org_level, location_id, scope,
                  _file_name, _file_row_number, _loaded_at)
    FROM (SELECT $1, $2, $3, $4, $5, $6, $7,
                 METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
          FROM @HRIS_STAGING.RAW.LANDING_STAGE/supervisory_orgs/)
    ON_ERROR = SKIP_FILE;
  qid := LAST_QUERY_ID();
  -- COPY returns one row per file (or one summary row, without "file", when nothing is new)
  INSERT INTO HRIS_STAGING.RAW.LOAD_AUDIT
      (run_id, environment, table_name, file_name, status, rows_parsed, rows_loaded, error_count, first_error, loaded_at)
  SELECT :run_id, 'STAGING', 'SUPERVISORY_ORGS', r:"file"::VARCHAR, r:"status"::VARCHAR,
         r:"rows_parsed"::NUMBER, r:"rows_loaded"::NUMBER, r:"errors_seen"::NUMBER, r:"first_error"::VARCHAR,
         CURRENT_TIMESTAMP()
  FROM (SELECT OBJECT_CONSTRUCT(*) AS r FROM TABLE(RESULT_SCAN(:qid)))
  WHERE r:"file" IS NOT NULL;

  -- certifications
  COPY INTO HRIS_STAGING.RAW.CERTIFICATIONS (employee_id, certification, issue_date, expiration_date,
                  _file_name, _file_row_number, _loaded_at)
    FROM (SELECT $1, $2, $3, $4,
                 METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
          FROM @HRIS_STAGING.RAW.LANDING_STAGE/certifications/)
    ON_ERROR = SKIP_FILE;
  qid := LAST_QUERY_ID();
  -- COPY returns one row per file (or one summary row, without "file", when nothing is new)
  INSERT INTO HRIS_STAGING.RAW.LOAD_AUDIT
      (run_id, environment, table_name, file_name, status, rows_parsed, rows_loaded, error_count, first_error, loaded_at)
  SELECT :run_id, 'STAGING', 'CERTIFICATIONS', r:"file"::VARCHAR, r:"status"::VARCHAR,
         r:"rows_parsed"::NUMBER, r:"rows_loaded"::NUMBER, r:"errors_seen"::NUMBER, r:"first_error"::VARCHAR,
         CURRENT_TIMESTAMP()
  FROM (SELECT OBJECT_CONSTRUCT(*) AS r FROM TABLE(RESULT_SCAN(:qid)))
  WHERE r:"file" IS NOT NULL;

  -- languages
  COPY INTO HRIS_STAGING.RAW.LANGUAGES (employee_id, language, proficiency,
                  _file_name, _file_row_number, _loaded_at)
    FROM (SELECT $1, $2, $3,
                 METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
          FROM @HRIS_STAGING.RAW.LANDING_STAGE/languages/)
    ON_ERROR = SKIP_FILE;
  qid := LAST_QUERY_ID();
  -- COPY returns one row per file (or one summary row, without "file", when nothing is new)
  INSERT INTO HRIS_STAGING.RAW.LOAD_AUDIT
      (run_id, environment, table_name, file_name, status, rows_parsed, rows_loaded, error_count, first_error, loaded_at)
  SELECT :run_id, 'STAGING', 'LANGUAGES', r:"file"::VARCHAR, r:"status"::VARCHAR,
         r:"rows_parsed"::NUMBER, r:"rows_loaded"::NUMBER, r:"errors_seen"::NUMBER, r:"first_error"::VARCHAR,
         CURRENT_TIMESTAMP()
  FROM (SELECT OBJECT_CONSTRUCT(*) AS r FROM TABLE(RESULT_SCAN(:qid)))
  WHERE r:"file" IS NOT NULL;

  -- education
  COPY INTO HRIS_STAGING.RAW.EDUCATION (employee_id, highest_education, field_of_study,
                  _file_name, _file_row_number, _loaded_at)
    FROM (SELECT $1, $2, $3,
                 METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
          FROM @HRIS_STAGING.RAW.LANDING_STAGE/education/)
    ON_ERROR = SKIP_FILE;
  qid := LAST_QUERY_ID();
  -- COPY returns one row per file (or one summary row, without "file", when nothing is new)
  INSERT INTO HRIS_STAGING.RAW.LOAD_AUDIT
      (run_id, environment, table_name, file_name, status, rows_parsed, rows_loaded, error_count, first_error, loaded_at)
  SELECT :run_id, 'STAGING', 'EDUCATION', r:"file"::VARCHAR, r:"status"::VARCHAR,
         r:"rows_parsed"::NUMBER, r:"rows_loaded"::NUMBER, r:"errors_seen"::NUMBER, r:"first_error"::VARCHAR,
         CURRENT_TIMESTAMP()
  FROM (SELECT OBJECT_CONSTRUCT(*) AS r FROM TABLE(RESULT_SCAN(:qid)))
  WHERE r:"file" IS NOT NULL;

  -- Summarise this run from the audit table
  SELECT COALESCE(ARRAY_AGG(IFF(status <> 'LOADED',
                                OBJECT_CONSTRUCT('table', table_name, 'file', file_name, 'error', first_error),
                                NULL)), ARRAY_CONSTRUCT()),
         COUNT_IF(status = 'LOADED')
    INTO :failed, :loaded
    FROM HRIS_STAGING.RAW.LOAD_AUDIT
   WHERE run_id = :run_id;

  -- Bad files: email alert, and the Lambda hris-move-failed-files moves them to quarantine
  IF (ARRAY_SIZE(failed) > 0) THEN
    message := TO_JSON(OBJECT_CONSTRUCT(
      'type',              'FAILED_FILES',
      'environment',       'STAGING',
      'run_id',            run_id,
      'landing_bucket',    'hris-landing-staging-pr518',
      'quarantine_bucket', 'hris-quarantine-pr518',
      'run_at',            CURRENT_TIMESTAMP()::VARCHAR,
      'failed_files',      failed));
    CALL SYSTEM$SEND_SNOWFLAKE_NOTIFICATION(
      SNOWFLAKE.NOTIFICATION.APPLICATION_JSON(:message),
      SNOWFLAKE.NOTIFICATION.INTEGRATION('HRIS_EVENTS_SNS'));
  END IF;

  -- Loaded files: the Lambda hris-start-dbt-refresh starts the dbt refresh (STAGING and PROD)
  IF (loaded > 0) THEN
    SELECT ARRAY_AGG(OBJECT_CONSTRUCT('table', table_name, 'file', file_name, 'rows', rows_loaded))
      INTO :loaded_files
      FROM HRIS_STAGING.RAW.LOAD_AUDIT
     WHERE run_id = :run_id AND status = 'LOADED';
    message := TO_JSON(OBJECT_CONSTRUCT(
      'type',         'FILES_LOADED',
      'environment',  'STAGING',
      'run_id',       run_id,
      'run_at',       CURRENT_TIMESTAMP()::VARCHAR,
      'files_loaded', loaded,
      'loaded_files', loaded_files));
    CALL SYSTEM$SEND_SNOWFLAKE_NOTIFICATION(
      SNOWFLAKE.NOTIFICATION.APPLICATION_JSON(:message),
      SNOWFLAKE.NOTIFICATION.INTEGRATION('HRIS_EVENTS_SNS'));
  END IF;

  RETURN OBJECT_CONSTRUCT('environment', 'STAGING', 'run_id', run_id, 'files_loaded', loaded,
                          'files_failed', ARRAY_SIZE(failed), 'failed_files', failed);
END;
$$;

-- 3. The triggered task: logs the new files, then calls the procedure.
--    ERROR_INTEGRATION sends a message to SNS (and so to your email) if the task itself fails.
CREATE OR REPLACE TASK LOAD_HRIS_REPORTS
  WAREHOUSE         = TRANSFORM_WH
  ERROR_INTEGRATION = HRIS_EVENTS_SNS
  WHEN SYSTEM$STREAM_HAS_DATA('HRIS_STAGING.RAW.LANDING_FILES_STREAM')
AS
EXECUTE IMMEDIATE
$$
BEGIN
  -- Reading the stream inside DML also empties it for the next run
  INSERT INTO HRIS_STAGING.RAW.LANDING_FILE_LOG
    SELECT relative_path, size, last_modified::TIMESTAMP_LTZ, METADATA$ACTION, CURRENT_TIMESTAMP()
    FROM HRIS_STAGING.RAW.LANDING_FILES_STREAM;

  CALL HRIS_STAGING.RAW.LOAD_LANDING_FILES();
END;
$$;

ALTER TASK LOAD_HRIS_REPORTS RESUME;

-- Checkpoint: state = started, error_integration = HRIS_EVENTS_SNS
SHOW TASKS LIKE 'LOAD_HRIS_REPORTS';
