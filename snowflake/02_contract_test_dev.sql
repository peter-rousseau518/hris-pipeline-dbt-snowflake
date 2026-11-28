/* =====================================================================
   HRIS Pipeline - one-time contract test in DEV (Phase 2)
   Proves the 10 reports load into the typed raw tables before ingestion is automated.
   Test only: upload the 10 files from source_system/reports/ to
     s3://hris-landing-dev-pr518/landing/<report>/contract-test/
   (for example landing/workers/contract-test/workers.csv), run this script, then delete those files.
   From Phase 3 on, files only ever arrive through the automated ingestion.
   ===================================================================== */

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COMPUTE_WH;
USE SCHEMA HRIS_DEV.RAW;

LIST @LANDING_STAGE PATTERN = '.*contract-test.*';   -- expect 10 files

COPY INTO WORKERS (employee_id, worker_status, location_id, region, manager_id, employee_age, employee_tenure, race_ethnicity, gender, salary_hourly, last_date_of_hire, original_date_of_hire, termination_date, job_profile_id, business_title, salary_grade, annual_base_salary, hourly_rate,
                  _file_name, _file_row_number, _loaded_at)
FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18,
             METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
      FROM @LANDING_STAGE/workers/contract-test/)
ON_ERROR = ABORT_STATEMENT;

COPY INTO JOB_HISTORY (employee_id, effective_date, event_type, job_profile_id, prior_job_profile_id, location_id, salary_grade, annual_base_salary, hourly_rate,
                  _file_name, _file_row_number, _loaded_at)
FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9,
             METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
      FROM @LANDING_STAGE/job_history/contract-test/)
ON_ERROR = ABORT_STATEMENT;

COPY INTO TERMINATIONS (employee_id, termination_date, termination_type, termination_reason, regrettable, eligible_for_rehire, job_profile_id, location_id, manager_id,
                  _file_name, _file_row_number, _loaded_at)
FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9,
             METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
      FROM @LANDING_STAGE/terminations/contract-test/)
ON_ERROR = ABORT_STATEMENT;

COPY INTO ENGAGEMENT_SURVEY (employee_id, survey_year, survey_date, engagement_score,
                  _file_name, _file_row_number, _loaded_at)
FROM (SELECT $1, $2, $3, $4,
             METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
      FROM @LANDING_STAGE/engagement_survey/contract-test/)
ON_ERROR = ABORT_STATEMENT;

COPY INTO LOCATIONS (location_id, location_name, state, area, area_id, region, division, location_type, location_requires_spanish_speaker, branch_size,
                  _file_name, _file_row_number, _loaded_at)
FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
             METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
      FROM @LANDING_STAGE/locations/contract-test/)
ON_ERROR = ABORT_STATEMENT;

COPY INTO JOB_PROFILES (job_profile_id, job_profile_name, job_family, salary_hourly, eeo1_category, standard_occupational_code, workers_compensation_code, exempt, salary_grade,
                  _file_name, _file_row_number, _loaded_at)
FROM (SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9,
             METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
      FROM @LANDING_STAGE/job_profiles/contract-test/)
ON_ERROR = ABORT_STATEMENT;

COPY INTO SUPERVISORY_ORGS (supervisory_org_id, manager_position, manager_id, manager_job_profile_id, org_level, location_id, scope,
                  _file_name, _file_row_number, _loaded_at)
FROM (SELECT $1, $2, $3, $4, $5, $6, $7,
             METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
      FROM @LANDING_STAGE/supervisory_orgs/contract-test/)
ON_ERROR = ABORT_STATEMENT;

COPY INTO CERTIFICATIONS (employee_id, certification, issue_date, expiration_date,
                  _file_name, _file_row_number, _loaded_at)
FROM (SELECT $1, $2, $3, $4,
             METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
      FROM @LANDING_STAGE/certifications/contract-test/)
ON_ERROR = ABORT_STATEMENT;

COPY INTO LANGUAGES (employee_id, language, proficiency,
                  _file_name, _file_row_number, _loaded_at)
FROM (SELECT $1, $2, $3,
             METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
      FROM @LANDING_STAGE/languages/contract-test/)
ON_ERROR = ABORT_STATEMENT;

COPY INTO EDUCATION (employee_id, highest_education, field_of_study,
                  _file_name, _file_row_number, _loaded_at)
FROM (SELECT $1, $2, $3,
             METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
      FROM @LANDING_STAGE/education/contract-test/)
ON_ERROR = ABORT_STATEMENT;

-- Every row must load. Expected counts are in the right-hand column.
SELECT 'WORKERS' AS table_name, COUNT(*) AS rows_loaded, 17593 AS expected FROM WORKERS
UNION ALL
SELECT 'JOB_HISTORY' AS table_name, COUNT(*) AS rows_loaded, 18562 AS expected FROM JOB_HISTORY
UNION ALL
SELECT 'TERMINATIONS' AS table_name, COUNT(*) AS rows_loaded, 8723 AS expected FROM TERMINATIONS
UNION ALL
SELECT 'ENGAGEMENT_SURVEY' AS table_name, COUNT(*) AS rows_loaded, 22065 AS expected FROM ENGAGEMENT_SURVEY
UNION ALL
SELECT 'LOCATIONS' AS table_name, COUNT(*) AS rows_loaded, 307 AS expected FROM LOCATIONS
UNION ALL
SELECT 'JOB_PROFILES' AS table_name, COUNT(*) AS rows_loaded, 27 AS expected FROM JOB_PROFILES
UNION ALL
SELECT 'SUPERVISORY_ORGS' AS table_name, COUNT(*) AS rows_loaded, 351 AS expected FROM SUPERVISORY_ORGS
UNION ALL
SELECT 'CERTIFICATIONS' AS table_name, COUNT(*) AS rows_loaded, 13892 AS expected FROM CERTIFICATIONS
UNION ALL
SELECT 'LANGUAGES' AS table_name, COUNT(*) AS rows_loaded, 21699 AS expected FROM LANGUAGES
UNION ALL
SELECT 'EDUCATION' AS table_name, COUNT(*) AS rows_loaded, 17593 AS expected FROM EDUCATION
ORDER BY 1;

-- Clean up: empty the tables (this also clears COPY's load history for them),
-- then delete the contract-test folders in S3.
TRUNCATE TABLE WORKERS;
TRUNCATE TABLE JOB_HISTORY;
TRUNCATE TABLE TERMINATIONS;
TRUNCATE TABLE ENGAGEMENT_SURVEY;
TRUNCATE TABLE LOCATIONS;
TRUNCATE TABLE JOB_PROFILES;
TRUNCATE TABLE SUPERVISORY_ORGS;
TRUNCATE TABLE CERTIFICATIONS;
TRUNCATE TABLE LANGUAGES;
TRUNCATE TABLE EDUCATION;
