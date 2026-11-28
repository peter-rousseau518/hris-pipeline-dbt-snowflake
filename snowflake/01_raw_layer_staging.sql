/* =====================================================================
   HRIS Pipeline - RAW (bronze) layer for STAGING
   Database : HRIS_STAGING
   Bucket   : s3://hris-landing-staging-pr518/landing/   (one folder per report)
   Generated from tools/contract.py by tools/generate_raw_sql.py - edit the contract, not this file.
   Prerequisite: snowflake/00_account_setup.sql. Safe to re-run.
   ===================================================================== */

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COMPUTE_WH;

-- 1. Database and the bronze schema (SILVER and GOLD are created by dbt)
CREATE DATABASE IF NOT EXISTS HRIS_STAGING;
CREATE SCHEMA   IF NOT EXISTS HRIS_STAGING.RAW;
USE SCHEMA HRIS_STAGING.RAW;

-- 2. Load contract, part 1: the file format
--    Empty fields become NULL; a row with the wrong number of columns fails the file.
CREATE OR REPLACE FILE FORMAT CSV_CONTRACT
  TYPE                           = CSV
  SKIP_HEADER                    = 1
  FIELD_OPTIONALLY_ENCLOSED_BY   = '"'
  NULL_IF                        = ('')
  EMPTY_FIELD_AS_NULL            = TRUE
  DATE_FORMAT                    = 'YYYY-MM-DD'
  ERROR_ON_COLUMN_COUNT_MISMATCH = TRUE;

-- 3. Stage on the landing folder (read-only access through the HRIS storage integration)
CREATE STAGE IF NOT EXISTS LANDING_STAGE
  URL                 = 's3://hris-landing-staging-pr518/landing/'
  STORAGE_INTEGRATION = HRIS_S3_INT
  FILE_FORMAT         = CSV_CONTRACT;

-- Checkpoint: runs without error (the folder may still be empty until ingestion runs)
LIST @LANDING_STAGE;

-- 4. Load contract, part 2: one typed table per report, columns in file order.
--    NOT NULL on required fields; every row records its source file, row number and load time.

-- workers.csv
CREATE TABLE IF NOT EXISTS WORKERS (
    employee_id                          VARCHAR(10)    NOT NULL,
    worker_status                        VARCHAR(12)    NOT NULL,
    location_id                          VARCHAR(10)    NOT NULL,
    region                               VARCHAR(40)    NOT NULL,
    manager_id                           VARCHAR(10),
    employee_age                         NUMBER(3,0)    NOT NULL,
    employee_tenure                      NUMBER(5,1)    NOT NULL,
    race_ethnicity                       VARCHAR(60)    NOT NULL,
    gender                               VARCHAR(20)    NOT NULL,
    salary_hourly                        VARCHAR(10)    NOT NULL,
    last_date_of_hire                    DATE           NOT NULL,
    original_date_of_hire                DATE           NOT NULL,
    termination_date                     DATE,
    job_profile_id                       VARCHAR(10)    NOT NULL,
    business_title                       VARCHAR(120)   NOT NULL,
    salary_grade                         VARCHAR(5)     NOT NULL,
    annual_base_salary                   NUMBER(10,2)   NOT NULL,
    hourly_rate                          NUMBER(8,2)    NOT NULL,
    _file_name                           VARCHAR        NOT NULL,
    _file_row_number                     NUMBER         NOT NULL,
    _loaded_at                           TIMESTAMP_LTZ  NOT NULL
);

-- job_history.csv
CREATE TABLE IF NOT EXISTS JOB_HISTORY (
    employee_id                          VARCHAR(10)    NOT NULL,
    effective_date                       DATE           NOT NULL,
    event_type                           VARCHAR(20)    NOT NULL,
    job_profile_id                       VARCHAR(10)    NOT NULL,
    prior_job_profile_id                 VARCHAR(10),
    location_id                          VARCHAR(10)    NOT NULL,
    salary_grade                         VARCHAR(5)     NOT NULL,
    annual_base_salary                   NUMBER(10,2)   NOT NULL,
    hourly_rate                          NUMBER(8,2)    NOT NULL,
    _file_name                           VARCHAR        NOT NULL,
    _file_row_number                     NUMBER         NOT NULL,
    _loaded_at                           TIMESTAMP_LTZ  NOT NULL
);

-- terminations.csv
CREATE TABLE IF NOT EXISTS TERMINATIONS (
    employee_id                          VARCHAR(10)    NOT NULL,
    termination_date                     DATE           NOT NULL,
    termination_type                     VARCHAR(12)    NOT NULL,
    termination_reason                   VARCHAR(40)    NOT NULL,
    regrettable                          VARCHAR(1)     NOT NULL,
    eligible_for_rehire                  VARCHAR(1)     NOT NULL,
    job_profile_id                       VARCHAR(10)    NOT NULL,
    location_id                          VARCHAR(10)    NOT NULL,
    manager_id                           VARCHAR(10),
    _file_name                           VARCHAR        NOT NULL,
    _file_row_number                     NUMBER         NOT NULL,
    _loaded_at                           TIMESTAMP_LTZ  NOT NULL
);

-- engagement_survey.csv
CREATE TABLE IF NOT EXISTS ENGAGEMENT_SURVEY (
    employee_id                          VARCHAR(10)    NOT NULL,
    survey_year                          NUMBER(4,0)    NOT NULL,
    survey_date                          DATE           NOT NULL,
    engagement_score                     NUMBER(3,1)    NOT NULL,
    _file_name                           VARCHAR        NOT NULL,
    _file_row_number                     NUMBER         NOT NULL,
    _loaded_at                           TIMESTAMP_LTZ  NOT NULL
);

-- locations.csv
CREATE TABLE IF NOT EXISTS LOCATIONS (
    location_id                          VARCHAR(10)    NOT NULL,
    location_name                        VARCHAR(60)    NOT NULL,
    state                                VARCHAR(2)     NOT NULL,
    area                                 VARCHAR(60)    NOT NULL,
    area_id                              VARCHAR(10)    NOT NULL,
    region                               VARCHAR(40)    NOT NULL,
    division                             VARCHAR(20)    NOT NULL,
    location_type                        VARCHAR(20)    NOT NULL,
    location_requires_spanish_speaker    VARCHAR(1)     NOT NULL,
    branch_size                          VARCHAR(10)    NOT NULL,
    _file_name                           VARCHAR        NOT NULL,
    _file_row_number                     NUMBER         NOT NULL,
    _loaded_at                           TIMESTAMP_LTZ  NOT NULL
);

-- job_profiles.csv
CREATE TABLE IF NOT EXISTS JOB_PROFILES (
    job_profile_id                       VARCHAR(10)    NOT NULL,
    job_profile_name                     VARCHAR(60)    NOT NULL,
    job_family                           VARCHAR(40)    NOT NULL,
    salary_hourly                        VARCHAR(10)    NOT NULL,
    eeo1_category                        VARCHAR(80)    NOT NULL,
    standard_occupational_code           VARCHAR(10)    NOT NULL,
    workers_compensation_code            VARCHAR(10)    NOT NULL,
    exempt                               VARCHAR(1)     NOT NULL,
    salary_grade                         VARCHAR(5)     NOT NULL,
    _file_name                           VARCHAR        NOT NULL,
    _file_row_number                     NUMBER         NOT NULL,
    _loaded_at                           TIMESTAMP_LTZ  NOT NULL
);

-- supervisory_orgs.csv
CREATE TABLE IF NOT EXISTS SUPERVISORY_ORGS (
    supervisory_org_id                   VARCHAR(40)    NOT NULL,
    manager_position                     VARCHAR(40)    NOT NULL,
    manager_id                           VARCHAR(10),
    manager_job_profile_id               VARCHAR(10)    NOT NULL,
    org_level                            VARCHAR(20)    NOT NULL,
    location_id                          VARCHAR(10)    NOT NULL,
    scope                                VARCHAR(40)    NOT NULL,
    _file_name                           VARCHAR        NOT NULL,
    _file_row_number                     NUMBER         NOT NULL,
    _loaded_at                           TIMESTAMP_LTZ  NOT NULL
);

-- certifications.csv
CREATE TABLE IF NOT EXISTS CERTIFICATIONS (
    employee_id                          VARCHAR(10)    NOT NULL,
    certification                        VARCHAR(60)    NOT NULL,
    issue_date                           DATE           NOT NULL,
    expiration_date                      DATE,
    _file_name                           VARCHAR        NOT NULL,
    _file_row_number                     NUMBER         NOT NULL,
    _loaded_at                           TIMESTAMP_LTZ  NOT NULL
);

-- languages.csv
CREATE TABLE IF NOT EXISTS LANGUAGES (
    employee_id                          VARCHAR(10)    NOT NULL,
    language                             VARCHAR(30)    NOT NULL,
    proficiency                          VARCHAR(20)    NOT NULL,
    _file_name                           VARCHAR        NOT NULL,
    _file_row_number                     NUMBER         NOT NULL,
    _loaded_at                           TIMESTAMP_LTZ  NOT NULL
);

-- education.csv
CREATE TABLE IF NOT EXISTS EDUCATION (
    employee_id                          VARCHAR(10)    NOT NULL,
    highest_education                    VARCHAR(40)    NOT NULL,
    field_of_study                       VARCHAR(60),
    _file_name                           VARCHAR        NOT NULL,
    _file_row_number                     NUMBER         NOT NULL,
    _loaded_at                           TIMESTAMP_LTZ  NOT NULL
);

-- 5. dbt (role TRANSFORMER, used by GitHub Actions) reads RAW and builds SILVER and GOLD
GRANT USAGE         ON DATABASE HRIS_STAGING                  TO ROLE TRANSFORMER;
GRANT CREATE SCHEMA ON DATABASE HRIS_STAGING                  TO ROLE TRANSFORMER;
GRANT USAGE         ON SCHEMA   HRIS_STAGING.RAW              TO ROLE TRANSFORMER;
GRANT SELECT        ON ALL TABLES    IN SCHEMA HRIS_STAGING.RAW TO ROLE TRANSFORMER;
GRANT SELECT        ON FUTURE TABLES IN SCHEMA HRIS_STAGING.RAW TO ROLE TRANSFORMER;

-- Checkpoint: 10 tables
SHOW TABLES IN SCHEMA HRIS_STAGING.RAW;
