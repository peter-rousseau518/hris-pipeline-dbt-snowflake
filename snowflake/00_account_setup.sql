/* =====================================================================
   HRIS Pipeline - one-time account setup (run as ACCOUNTADMIN)
   Creates the storage integration Snowflake uses to read the three HRIS landing
   buckets through an IAM role: no AWS keys are stored anywhere.

   Replace before running:
     <HRIS_ROLE_ARN>   arn:aws:iam::<account_id>:role/hris-snowflake-s3-role
   ===================================================================== */

USE ROLE ACCOUNTADMIN;

-- 1. Storage integration: one per project, so the HRIS role can only read HRIS buckets
CREATE STORAGE INTEGRATION IF NOT EXISTS HRIS_S3_INT
  TYPE                      = EXTERNAL_STAGE
  STORAGE_PROVIDER          = 'S3'
  ENABLED                   = TRUE
  STORAGE_AWS_ROLE_ARN      = '<HRIS_ROLE_ARN>'
  STORAGE_ALLOWED_LOCATIONS = (
    's3://hris-landing-dev-pr518/landing/',
    's3://hris-landing-staging-pr518/landing/',
    's3://hris-landing-prod-pr518/landing/'
  );

-- 2. Copy STORAGE_AWS_IAM_USER_ARN and STORAGE_AWS_EXTERNAL_ID from this output into
--    aws/iam/hris-snowflake-trust-policy.json, then paste it as the role's trust policy in AWS.
DESC INTEGRATION HRIS_S3_INT;

-- Fixing a typo later? Use ALTER, never CREATE OR REPLACE: replacing the integration
-- generates a new external ID and breaks the IAM trust policy.
-- ALTER STORAGE INTEGRATION HRIS_S3_INT SET STORAGE_ALLOWED_LOCATIONS = ( ... );

-- 3. After the trust policy is saved in AWS, check the trust works.
--    Expect "status":"success" for the list action. (Snowflake can only read, so read/write/delete aren't tested.)
-- SELECT SYSTEM$VALIDATE_STORAGE_INTEGRATION('HRIS_S3_INT',
--        's3://hris-landing-dev-pr518/landing/', 'validate.txt', 'list');
