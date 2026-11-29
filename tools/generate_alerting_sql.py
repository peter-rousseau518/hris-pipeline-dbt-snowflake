"""Writes snowflake/07_load_with_alerts_<env>.sql (Phase 5) from the load contract (tools/contract.py).

Usage: python3 tools/generate_alerting_sql.py dev     (or staging / prod)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from contract import REPORTS  # noqa: E402

env = (sys.argv[1] if len(sys.argv) > 1 else "dev").lower()
ENV = env.upper()
DB = f"HRIS_{ENV}"
LANDING = f"hris-landing-{env}-pr518"
QUARANTINE = "hris-quarantine-pr518"


def copy_block(table, report, cols):
    names = ", ".join(c for c, _, _ in cols)
    pos = ", ".join(f"${i}" for i in range(1, len(cols) + 1))
    return f"""  -- {report}
  COPY INTO {DB}.RAW.{table} ({names},
                  _file_name, _file_row_number, _loaded_at)
    FROM (SELECT {pos},
                 METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
          FROM @{DB}.RAW.LANDING_STAGE/{report}/)
    ON_ERROR = SKIP_FILE;
  qid := LAST_QUERY_ID();
  -- COPY returns one row per file (or one summary row, without "file", when nothing is new)
  INSERT INTO {DB}.RAW.LOAD_AUDIT
      (run_id, environment, table_name, file_name, status, rows_parsed, rows_loaded, error_count, first_error, loaded_at)
  SELECT :run_id, '{ENV}', '{table}', r:"file"::VARCHAR, r:"status"::VARCHAR,
         r:"rows_parsed"::NUMBER, r:"rows_loaded"::NUMBER, r:"errors_seen"::NUMBER, r:"first_error"::VARCHAR,
         CURRENT_TIMESTAMP()
  FROM (SELECT OBJECT_CONSTRUCT(*) AS r FROM TABLE(RESULT_SCAN(:qid)))
  WHERE r:"file" IS NOT NULL;"""


copies = "\n\n".join(copy_block(t, r, c) for t, (r, c) in REPORTS.items())

sql = f"""/* =====================================================================
   HRIS Pipeline - Phase 5: load with alerts and dbt refresh, {ENV}
   Database : {DB}      Run as ACCOUNTADMIN with Run All, after 06_events_integration.sql.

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
USE SCHEMA {DB}.RAW;

-- 1. LOAD_AUDIT gets a run id and the environment (existing rows keep theirs empty)
ALTER TABLE LOAD_AUDIT ADD COLUMN IF NOT EXISTS run_id VARCHAR;
ALTER TABLE LOAD_AUDIT ADD COLUMN IF NOT EXISTS environment VARCHAR;

-- 2. The load procedure
CREATE OR REPLACE PROCEDURE {DB}.RAW.LOAD_LANDING_FILES()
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
{copies}

  -- Summarise this run from the audit table
  SELECT COALESCE(ARRAY_AGG(IFF(status <> 'LOADED',
                                OBJECT_CONSTRUCT('table', table_name, 'file', file_name, 'error', first_error),
                                NULL)), ARRAY_CONSTRUCT()),
         COUNT_IF(status = 'LOADED')
    INTO :failed, :loaded
    FROM {DB}.RAW.LOAD_AUDIT
   WHERE run_id = :run_id;

  -- Bad files: email alert, and the Lambda hris-move-failed-files moves them to quarantine
  IF (ARRAY_SIZE(failed) > 0) THEN
    message := TO_JSON(OBJECT_CONSTRUCT(
      'type',              'FAILED_FILES',
      'environment',       '{ENV}',
      'run_id',            run_id,
      'landing_bucket',    '{LANDING}',
      'quarantine_bucket', '{QUARANTINE}',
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
      FROM {DB}.RAW.LOAD_AUDIT
     WHERE run_id = :run_id AND status = 'LOADED';
    message := TO_JSON(OBJECT_CONSTRUCT(
      'type',         'FILES_LOADED',
      'environment',  '{ENV}',
      'run_id',       run_id,
      'run_at',       CURRENT_TIMESTAMP()::VARCHAR,
      'files_loaded', loaded,
      'loaded_files', loaded_files));
    CALL SYSTEM$SEND_SNOWFLAKE_NOTIFICATION(
      SNOWFLAKE.NOTIFICATION.APPLICATION_JSON(:message),
      SNOWFLAKE.NOTIFICATION.INTEGRATION('HRIS_EVENTS_SNS'));
  END IF;

  RETURN OBJECT_CONSTRUCT('environment', '{ENV}', 'run_id', run_id, 'files_loaded', loaded,
                          'files_failed', ARRAY_SIZE(failed), 'failed_files', failed);
END;
$$;

-- 3. The triggered task: logs the new files, then calls the procedure.
--    ERROR_INTEGRATION sends a message to SNS (and so to your email) if the task itself fails.
CREATE OR REPLACE TASK LOAD_HRIS_REPORTS
  WAREHOUSE         = TRANSFORM_WH
  ERROR_INTEGRATION = HRIS_EVENTS_SNS
  WHEN SYSTEM$STREAM_HAS_DATA('{DB}.RAW.LANDING_FILES_STREAM')
AS
EXECUTE IMMEDIATE
$$
BEGIN
  -- Reading the stream inside DML also empties it for the next run
  INSERT INTO {DB}.RAW.LANDING_FILE_LOG
    SELECT relative_path, size, last_modified::TIMESTAMP_LTZ, METADATA$ACTION, CURRENT_TIMESTAMP()
    FROM {DB}.RAW.LANDING_FILES_STREAM;

  CALL {DB}.RAW.LOAD_LANDING_FILES();
END;
$$;

ALTER TASK LOAD_HRIS_REPORTS RESUME;

-- Checkpoint: state = started, error_integration = HRIS_EVENTS_SNS
SHOW TASKS LIKE 'LOAD_HRIS_REPORTS';
"""
out = Path(__file__).parent.parent / "snowflake" / f"07_load_with_alerts_{env}.sql"
out.write_text(sql)
print("wrote snowflake/" + out.name)
