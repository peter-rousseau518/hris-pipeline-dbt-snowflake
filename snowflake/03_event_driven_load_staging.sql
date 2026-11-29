/* =====================================================================
   HRIS Pipeline - event-driven load for STAGING
   Database : HRIS_STAGING
   Bucket   : s3://hris-landing-staging-pr518/landing/

   How a file gets loaded, with nobody touching it:
     1. The ingest Lambda writes  landing/<report>/<date>/<report>_<timestamp>.csv
     2. S3 sends an event to Snowflake's SQS queue, which refreshes the stage's directory table
     3. The stream on the directory table sees the new file
     4. The triggered task wakes up, logs the file, runs COPY INTO for all 10 reports, and writes
        one LOAD_AUDIT row per file (COPY's load history skips files it already loaded)

   Generated from tools/contract.py by tools/generate_load_sql.py - edit the contract, not this file.
   Run with Run All. Safe to re-run.
   Phase 5 replaces the task with 07_load_with_alerts_<env>.sql (same flow, plus alerts and the dbt refresh).
   Once 07 has run, don't run this script again: it would put back the version without alerts.
   ===================================================================== */

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COMPUTE_WH;
USE SCHEMA HRIS_STAGING.RAW;

-- 1. Turn on the stage's directory table, refreshed automatically by S3 events.
--    (AUTO_REFRESH can only be set when a stage is created, so the stage is re-created
--     with the same URL, integration and file format. The bucket is untouched.)
CREATE OR REPLACE STAGE LANDING_STAGE
  URL                 = 's3://hris-landing-staging-pr518/landing/'
  STORAGE_INTEGRATION = HRIS_S3_INT
  FILE_FORMAT         = CSV_CONTRACT
  DIRECTORY           = (ENABLE = TRUE AUTO_REFRESH = TRUE);

-- 2. Copy the value in the "directory_notification_channel" row: it is the SQS queue ARN
--    for the S3 event notification (guide step D2).
DESC STAGE LANDING_STAGE;

-- 3. The stream: a running list of files that arrived since the task last ran
CREATE OR REPLACE STREAM LANDING_FILES_STREAM ON STAGE LANDING_STAGE;

-- 4. Two operational tables
CREATE TABLE IF NOT EXISTS LANDING_FILE_LOG (       -- every file the stream reported
    relative_path   VARCHAR,
    size_bytes      NUMBER,
    last_modified   TIMESTAMP_LTZ,
    action          VARCHAR,
    logged_at       TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS LOAD_AUDIT (             -- one row per file COPY tried to load
    table_name          VARCHAR,
    file_name           VARCHAR,
    status              VARCHAR,                    -- Loaded / Load failed / Partially loaded
    rows_loaded         NUMBER,
    rows_parsed         NUMBER,
    error_count         NUMBER,
    first_error         VARCHAR,
    loaded_at           TIMESTAMP_LTZ,
    audited_at          TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

-- 5. The triggered task: no schedule, it runs when the stream has data
CREATE OR REPLACE TASK LOAD_HRIS_REPORTS
  WAREHOUSE = COMPUTE_WH
  WHEN SYSTEM$STREAM_HAS_DATA('HRIS_STAGING.RAW.LANDING_FILES_STREAM')
AS
EXECUTE IMMEDIATE
$$
DECLARE
  run_start TIMESTAMP_LTZ;
BEGIN
  run_start := CURRENT_TIMESTAMP();

  -- a. Log the new files. Reading the stream inside DML also empties it for the next run.
  INSERT INTO HRIS_STAGING.RAW.LANDING_FILE_LOG
    SELECT relative_path, size, last_modified::TIMESTAMP_LTZ, METADATA$ACTION, CURRENT_TIMESTAMP()
    FROM HRIS_STAGING.RAW.LANDING_FILES_STREAM;

  -- b. Load every report. A file that breaks the contract is skipped whole (ON_ERROR = SKIP_FILE)
  --    and shows up in LOAD_AUDIT as "Load failed".
    COPY INTO HRIS_STAGING.RAW.WORKERS (employee_id, worker_status, location_id, region, manager_id, employee_age, employee_tenure, race_ethnicity, gender, salary_hourly, last_date_of_hire, original_date_of_hire, termination_date, job_profile_id, business_title, salary_grade, annual_base_salary, hourly_rate,
                  _file_name, _file_row_number, _loaded_at)
      FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18,
                   METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
            FROM @HRIS_STAGING.RAW.LANDING_STAGE/workers/)
      ON_ERROR = SKIP_FILE;

    COPY INTO HRIS_STAGING.RAW.JOB_HISTORY (employee_id, effective_date, event_type, job_profile_id, prior_job_profile_id, location_id, salary_grade, annual_base_salary, hourly_rate,
                  _file_name, _file_row_number, _loaded_at)
      FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9,
                   METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
            FROM @HRIS_STAGING.RAW.LANDING_STAGE/job_history/)
      ON_ERROR = SKIP_FILE;

    COPY INTO HRIS_STAGING.RAW.TERMINATIONS (employee_id, termination_date, termination_type, termination_reason, regrettable, eligible_for_rehire, job_profile_id, location_id, manager_id,
                  _file_name, _file_row_number, _loaded_at)
      FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9,
                   METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
            FROM @HRIS_STAGING.RAW.LANDING_STAGE/terminations/)
      ON_ERROR = SKIP_FILE;

    COPY INTO HRIS_STAGING.RAW.ENGAGEMENT_SURVEY (employee_id, survey_year, survey_date, engagement_score,
                  _file_name, _file_row_number, _loaded_at)
      FROM (SELECT $1, $2, $3, $4,
                   METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
            FROM @HRIS_STAGING.RAW.LANDING_STAGE/engagement_survey/)
      ON_ERROR = SKIP_FILE;

    COPY INTO HRIS_STAGING.RAW.LOCATIONS (location_id, location_name, state, area, area_id, region, division, location_type, location_requires_spanish_speaker, branch_size,
                  _file_name, _file_row_number, _loaded_at)
      FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
                   METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
            FROM @HRIS_STAGING.RAW.LANDING_STAGE/locations/)
      ON_ERROR = SKIP_FILE;

    COPY INTO HRIS_STAGING.RAW.JOB_PROFILES (job_profile_id, job_profile_name, job_family, salary_hourly, eeo1_category, standard_occupational_code, workers_compensation_code, exempt, salary_grade,
                  _file_name, _file_row_number, _loaded_at)
      FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9,
                   METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
            FROM @HRIS_STAGING.RAW.LANDING_STAGE/job_profiles/)
      ON_ERROR = SKIP_FILE;

    COPY INTO HRIS_STAGING.RAW.SUPERVISORY_ORGS (supervisory_org_id, manager_position, manager_id, manager_job_profile_id, org_level, location_id, scope,
                  _file_name, _file_row_number, _loaded_at)
      FROM (SELECT $1, $2, $3, $4, $5, $6, $7,
                   METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
            FROM @HRIS_STAGING.RAW.LANDING_STAGE/supervisory_orgs/)
      ON_ERROR = SKIP_FILE;

    COPY INTO HRIS_STAGING.RAW.CERTIFICATIONS (employee_id, certification, issue_date, expiration_date,
                  _file_name, _file_row_number, _loaded_at)
      FROM (SELECT $1, $2, $3, $4,
                   METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
            FROM @HRIS_STAGING.RAW.LANDING_STAGE/certifications/)
      ON_ERROR = SKIP_FILE;

    COPY INTO HRIS_STAGING.RAW.LANGUAGES (employee_id, language, proficiency,
                  _file_name, _file_row_number, _loaded_at)
      FROM (SELECT $1, $2, $3,
                   METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
            FROM @HRIS_STAGING.RAW.LANDING_STAGE/languages/)
      ON_ERROR = SKIP_FILE;

    COPY INTO HRIS_STAGING.RAW.EDUCATION (employee_id, highest_education, field_of_study,
                  _file_name, _file_row_number, _loaded_at)
      FROM (SELECT $1, $2, $3,
                   METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
            FROM @HRIS_STAGING.RAW.LANDING_STAGE/education/)
      ON_ERROR = SKIP_FILE;

  -- c. Audit: one row per file this run touched
  INSERT INTO HRIS_STAGING.RAW.LOAD_AUDIT
      (table_name, file_name, status, rows_loaded, rows_parsed, error_count, first_error, loaded_at)
      SELECT 'WORKERS', file_name, status, row_count, row_parsed, error_count, first_error_message, last_load_time
        FROM TABLE(HRIS_STAGING.INFORMATION_SCHEMA.COPY_HISTORY(
               TABLE_NAME => 'HRIS_STAGING.RAW.WORKERS', START_TIME => DATEADD(HOUR, -1, CURRENT_TIMESTAMP())))
        WHERE last_load_time >= :run_start
      UNION ALL
      SELECT 'JOB_HISTORY', file_name, status, row_count, row_parsed, error_count, first_error_message, last_load_time
        FROM TABLE(HRIS_STAGING.INFORMATION_SCHEMA.COPY_HISTORY(
               TABLE_NAME => 'HRIS_STAGING.RAW.JOB_HISTORY', START_TIME => DATEADD(HOUR, -1, CURRENT_TIMESTAMP())))
        WHERE last_load_time >= :run_start
      UNION ALL
      SELECT 'TERMINATIONS', file_name, status, row_count, row_parsed, error_count, first_error_message, last_load_time
        FROM TABLE(HRIS_STAGING.INFORMATION_SCHEMA.COPY_HISTORY(
               TABLE_NAME => 'HRIS_STAGING.RAW.TERMINATIONS', START_TIME => DATEADD(HOUR, -1, CURRENT_TIMESTAMP())))
        WHERE last_load_time >= :run_start
      UNION ALL
      SELECT 'ENGAGEMENT_SURVEY', file_name, status, row_count, row_parsed, error_count, first_error_message, last_load_time
        FROM TABLE(HRIS_STAGING.INFORMATION_SCHEMA.COPY_HISTORY(
               TABLE_NAME => 'HRIS_STAGING.RAW.ENGAGEMENT_SURVEY', START_TIME => DATEADD(HOUR, -1, CURRENT_TIMESTAMP())))
        WHERE last_load_time >= :run_start
      UNION ALL
      SELECT 'LOCATIONS', file_name, status, row_count, row_parsed, error_count, first_error_message, last_load_time
        FROM TABLE(HRIS_STAGING.INFORMATION_SCHEMA.COPY_HISTORY(
               TABLE_NAME => 'HRIS_STAGING.RAW.LOCATIONS', START_TIME => DATEADD(HOUR, -1, CURRENT_TIMESTAMP())))
        WHERE last_load_time >= :run_start
      UNION ALL
      SELECT 'JOB_PROFILES', file_name, status, row_count, row_parsed, error_count, first_error_message, last_load_time
        FROM TABLE(HRIS_STAGING.INFORMATION_SCHEMA.COPY_HISTORY(
               TABLE_NAME => 'HRIS_STAGING.RAW.JOB_PROFILES', START_TIME => DATEADD(HOUR, -1, CURRENT_TIMESTAMP())))
        WHERE last_load_time >= :run_start
      UNION ALL
      SELECT 'SUPERVISORY_ORGS', file_name, status, row_count, row_parsed, error_count, first_error_message, last_load_time
        FROM TABLE(HRIS_STAGING.INFORMATION_SCHEMA.COPY_HISTORY(
               TABLE_NAME => 'HRIS_STAGING.RAW.SUPERVISORY_ORGS', START_TIME => DATEADD(HOUR, -1, CURRENT_TIMESTAMP())))
        WHERE last_load_time >= :run_start
      UNION ALL
      SELECT 'CERTIFICATIONS', file_name, status, row_count, row_parsed, error_count, first_error_message, last_load_time
        FROM TABLE(HRIS_STAGING.INFORMATION_SCHEMA.COPY_HISTORY(
               TABLE_NAME => 'HRIS_STAGING.RAW.CERTIFICATIONS', START_TIME => DATEADD(HOUR, -1, CURRENT_TIMESTAMP())))
        WHERE last_load_time >= :run_start
      UNION ALL
      SELECT 'LANGUAGES', file_name, status, row_count, row_parsed, error_count, first_error_message, last_load_time
        FROM TABLE(HRIS_STAGING.INFORMATION_SCHEMA.COPY_HISTORY(
               TABLE_NAME => 'HRIS_STAGING.RAW.LANGUAGES', START_TIME => DATEADD(HOUR, -1, CURRENT_TIMESTAMP())))
        WHERE last_load_time >= :run_start
      UNION ALL
      SELECT 'EDUCATION', file_name, status, row_count, row_parsed, error_count, first_error_message, last_load_time
        FROM TABLE(HRIS_STAGING.INFORMATION_SCHEMA.COPY_HISTORY(
               TABLE_NAME => 'HRIS_STAGING.RAW.EDUCATION', START_TIME => DATEADD(HOUR, -1, CURRENT_TIMESTAMP())))
        WHERE last_load_time >= :run_start;

  RETURN 'Load complete';
END;
$$;

-- Tasks are created suspended. This starts it.
ALTER TASK LOAD_HRIS_REPORTS RESUME;

-- Checkpoint: state = started
SHOW TASKS LIKE 'LOAD_HRIS_REPORTS';

