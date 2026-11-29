/* =====================================================================
   HRIS Pipeline - Phase 5: Snowflake -> SNS (run once, as ACCOUNTADMIN)
   Lets Snowflake publish pipeline events to the SNS topic hris-pipeline-events:
   failed files, loaded files (which start the dbt refresh) and task failures.
   Like the storage integration, it uses an IAM role, so no AWS keys are stored.

   Replace before running:
     <SNS_TOPIC_ARN>  arn:aws:sns:<region>:442728149661:hris-pipeline-events
     <SNS_ROLE_ARN>   arn:aws:iam::442728149661:role/hris-snowflake-sns-role
   ===================================================================== */

USE ROLE ACCOUNTADMIN;

CREATE NOTIFICATION INTEGRATION IF NOT EXISTS HRIS_EVENTS_SNS
  ENABLED               = TRUE
  TYPE                  = QUEUE
  NOTIFICATION_PROVIDER = AWS_SNS
  DIRECTION             = OUTBOUND
  AWS_SNS_TOPIC_ARN     = '<SNS_TOPIC_ARN>'
  AWS_SNS_ROLE_ARN      = '<SNS_ROLE_ARN>';

-- The two values for the role's trust policy in AWS (aws/iam/hris-snowflake-sns-trust-policy.json)
DESC NOTIFICATION INTEGRATION HRIS_EVENTS_SNS;
SELECT "property", "property_value"
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
WHERE "property" IN ('SF_AWS_IAM_USER_ARN', 'SF_AWS_EXTERNAL_ID');

-- To fix a typo later, use ALTER, never CREATE OR REPLACE (that makes a new external ID):
-- ALTER NOTIFICATION INTEGRATION HRIS_EVENTS_SNS SET AWS_SNS_TOPIC_ARN = '...';
