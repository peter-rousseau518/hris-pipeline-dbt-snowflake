/* =====================================================================
   HRIS Pipeline - Phase 6: privacy and dashboard setup (run as ACCOUNTADMIN, with Run All)

   Part 1  Two roles: HR_ANALYST (sees individual sensitive fields) and HRIS_VIEWER (does not)
   Part 2  Masking policies in each environment (GOVERNANCE schema). dbt attaches them to the
           sensitive columns after every build (macros/masking.sql).
   Part 3  Grants: TRANSFORMER may apply the policies; the two roles may read PROD
   Part 4  Loads move to TRANSFORM_WH; the dashboard gets its own schema and uses STREAMLIT_WH
   Part 5  Checks

   Run this BEFORE merging the Phase 6 pull request: dbt needs the policies to exist.
   Safe to re-run.
   ===================================================================== */

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COMPUTE_WH;

-- ---------------------------------------------------------------------
-- Part 1. Roles, granted to you so you can test both views of the data
-- ---------------------------------------------------------------------
CREATE ROLE IF NOT EXISTS HR_ANALYST  COMMENT = 'HR analytics: sees gender, race/ethnicity, age and pay for individuals';
CREATE ROLE IF NOT EXISTS HRIS_VIEWER COMMENT = 'Dashboard and report viewers: KPIs only; individual sensitive fields are masked';

SET me = CURRENT_USER();
GRANT ROLE HR_ANALYST  TO USER IDENTIFIER($me);
GRANT ROLE HRIS_VIEWER TO USER IDENTIFIER($me);

-- ---------------------------------------------------------------------
-- Part 2. Masking policies, one set per environment
--   Unmasked only when the CURRENT role is HR_ANALYST, TRANSFORMER (dbt has to read real values
--   to build the KPIs), SYSADMIN or ACCOUNTADMIN. Everyone else sees '*****' or NULL.
--   CURRENT_ROLE() is used on purpose: it ignores secondary roles, so switching to HRIS_VIEWER
--   in a worksheet really shows the masked view.
-- ---------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS HRIS_DEV.GOVERNANCE;

CREATE MASKING POLICY IF NOT EXISTS HRIS_DEV.GOVERNANCE.MASK_PII_STRING AS (val VARCHAR) RETURNS VARCHAR ->
  CASE WHEN CURRENT_ROLE() IN ('HR_ANALYST', 'TRANSFORMER', 'SYSADMIN', 'ACCOUNTADMIN') THEN val
       ELSE '*****' END
  COMMENT = 'Gender, race/ethnicity, age group';

CREATE MASKING POLICY IF NOT EXISTS HRIS_DEV.GOVERNANCE.MASK_PII_NUMBER AS (val NUMBER) RETURNS NUMBER ->
  CASE WHEN CURRENT_ROLE() IN ('HR_ANALYST', 'TRANSFORMER', 'SYSADMIN', 'ACCOUNTADMIN') THEN val
       ELSE NULL END
  COMMENT = 'Age and pay';

CREATE SCHEMA IF NOT EXISTS HRIS_STAGING.GOVERNANCE;

CREATE MASKING POLICY IF NOT EXISTS HRIS_STAGING.GOVERNANCE.MASK_PII_STRING AS (val VARCHAR) RETURNS VARCHAR ->
  CASE WHEN CURRENT_ROLE() IN ('HR_ANALYST', 'TRANSFORMER', 'SYSADMIN', 'ACCOUNTADMIN') THEN val
       ELSE '*****' END
  COMMENT = 'Gender, race/ethnicity, age group';

CREATE MASKING POLICY IF NOT EXISTS HRIS_STAGING.GOVERNANCE.MASK_PII_NUMBER AS (val NUMBER) RETURNS NUMBER ->
  CASE WHEN CURRENT_ROLE() IN ('HR_ANALYST', 'TRANSFORMER', 'SYSADMIN', 'ACCOUNTADMIN') THEN val
       ELSE NULL END
  COMMENT = 'Age and pay';

CREATE SCHEMA IF NOT EXISTS HRIS_PROD.GOVERNANCE;

CREATE MASKING POLICY IF NOT EXISTS HRIS_PROD.GOVERNANCE.MASK_PII_STRING AS (val VARCHAR) RETURNS VARCHAR ->
  CASE WHEN CURRENT_ROLE() IN ('HR_ANALYST', 'TRANSFORMER', 'SYSADMIN', 'ACCOUNTADMIN') THEN val
       ELSE '*****' END
  COMMENT = 'Gender, race/ethnicity, age group';

CREATE MASKING POLICY IF NOT EXISTS HRIS_PROD.GOVERNANCE.MASK_PII_NUMBER AS (val NUMBER) RETURNS NUMBER ->
  CASE WHEN CURRENT_ROLE() IN ('HR_ANALYST', 'TRANSFORMER', 'SYSADMIN', 'ACCOUNTADMIN') THEN val
       ELSE NULL END
  COMMENT = 'Age and pay';

-- ---------------------------------------------------------------------
-- Part 3. Grants
-- ---------------------------------------------------------------------
-- dbt (TRANSFORMER) attaches the policies in every environment, including CI schemas in DEV
GRANT USAGE ON SCHEMA HRIS_DEV.GOVERNANCE TO ROLE TRANSFORMER;
GRANT APPLY ON MASKING POLICY HRIS_DEV.GOVERNANCE.MASK_PII_STRING TO ROLE TRANSFORMER;
GRANT APPLY ON MASKING POLICY HRIS_DEV.GOVERNANCE.MASK_PII_NUMBER TO ROLE TRANSFORMER;
GRANT USAGE ON SCHEMA HRIS_STAGING.GOVERNANCE TO ROLE TRANSFORMER;
GRANT APPLY ON MASKING POLICY HRIS_STAGING.GOVERNANCE.MASK_PII_STRING TO ROLE TRANSFORMER;
GRANT APPLY ON MASKING POLICY HRIS_STAGING.GOVERNANCE.MASK_PII_NUMBER TO ROLE TRANSFORMER;
GRANT USAGE ON SCHEMA HRIS_PROD.GOVERNANCE TO ROLE TRANSFORMER;
GRANT APPLY ON MASKING POLICY HRIS_PROD.GOVERNANCE.MASK_PII_STRING TO ROLE TRANSFORMER;
GRANT APPLY ON MASKING POLICY HRIS_PROD.GOVERNANCE.MASK_PII_NUMBER TO ROLE TRANSFORMER;

-- Both roles read PROD GOLD; only HR_ANALYST also reads SILVER (which still holds pay)
GRANT USAGE ON WAREHOUSE STREAMLIT_WH TO ROLE HR_ANALYST;
GRANT USAGE ON WAREHOUSE STREAMLIT_WH TO ROLE HRIS_VIEWER;
GRANT USAGE ON DATABASE HRIS_PROD TO ROLE HR_ANALYST;
GRANT USAGE ON DATABASE HRIS_PROD TO ROLE HRIS_VIEWER;
GRANT USAGE ON SCHEMA HRIS_PROD.GOLD TO ROLE HR_ANALYST;
GRANT USAGE ON SCHEMA HRIS_PROD.GOLD TO ROLE HRIS_VIEWER;
GRANT SELECT ON ALL TABLES    IN SCHEMA HRIS_PROD.GOLD TO ROLE HR_ANALYST;
GRANT SELECT ON FUTURE TABLES IN SCHEMA HRIS_PROD.GOLD TO ROLE HR_ANALYST;
GRANT SELECT ON ALL TABLES    IN SCHEMA HRIS_PROD.GOLD TO ROLE HRIS_VIEWER;
GRANT SELECT ON FUTURE TABLES IN SCHEMA HRIS_PROD.GOLD TO ROLE HRIS_VIEWER;
GRANT USAGE ON SCHEMA HRIS_PROD.SILVER TO ROLE HR_ANALYST;
GRANT SELECT ON ALL VIEWS    IN SCHEMA HRIS_PROD.SILVER TO ROLE HR_ANALYST;
GRANT SELECT ON FUTURE VIEWS IN SCHEMA HRIS_PROD.SILVER TO ROLE HR_ANALYST;

-- ---------------------------------------------------------------------
-- Part 4. Warehouses and the dashboard schema
--   TRANSFORM_WH and STREAMLIT_WH already exist (Walmart Phase 6), with resource monitors.
--   A task's warehouse can only be changed while it is suspended.
-- ---------------------------------------------------------------------
ALTER TASK HRIS_DEV.RAW.LOAD_HRIS_REPORTS SUSPEND;
ALTER TASK HRIS_DEV.RAW.LOAD_HRIS_REPORTS SET WAREHOUSE = TRANSFORM_WH;
ALTER TASK HRIS_DEV.RAW.LOAD_HRIS_REPORTS RESUME;
ALTER TASK HRIS_STAGING.RAW.LOAD_HRIS_REPORTS SUSPEND;
ALTER TASK HRIS_STAGING.RAW.LOAD_HRIS_REPORTS SET WAREHOUSE = TRANSFORM_WH;
ALTER TASK HRIS_STAGING.RAW.LOAD_HRIS_REPORTS RESUME;
ALTER TASK HRIS_PROD.RAW.LOAD_HRIS_REPORTS SUSPEND;
ALTER TASK HRIS_PROD.RAW.LOAD_HRIS_REPORTS SET WAREHOUSE = TRANSFORM_WH;
ALTER TASK HRIS_PROD.RAW.LOAD_HRIS_REPORTS RESUME;

CREATE SCHEMA IF NOT EXISTS HRIS_PROD.DASHBOARD COMMENT = 'Streamlit app: HRIS Workforce Dashboard';

-- ---------------------------------------------------------------------
-- Part 5. Checks
-- ---------------------------------------------------------------------
SHOW MASKING POLICIES IN ACCOUNT;                         -- 6 policies: 2 in each HRIS database
SHOW TASKS LIKE 'LOAD_HRIS_REPORTS' IN ACCOUNT;           -- warehouse TRANSFORM_WH, state started
