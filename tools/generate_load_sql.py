"""Writes snowflake/03_event_driven_load_<env>.sql from the load contract (tools/contract.py).

Usage: python3 tools/generate_load_sql.py            (writes dev; pass staging / prod for the others)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from contract import REPORTS  # noqa: E402

env = (sys.argv[1] if len(sys.argv) > 1 else "dev").lower()
DB = f"HRIS_{env.upper()}"
BUCKET = f"hris-landing-{env}-pr518"
EXPECTED = {"WORKERS": 17593, "JOB_HISTORY": 18562, "TERMINATIONS": 8723, "ENGAGEMENT_SURVEY": 22065,
            "LOCATIONS": 307, "JOB_PROFILES": 27, "SUPERVISORY_ORGS": 351, "CERTIFICATIONS": 13892,
            "LANGUAGES": 21699, "EDUCATION": 17593}


def copy_stmt(table, report, cols):
    names = ", ".join(c for c, _, _ in cols)
    pos = ", ".join(f"${i}" for i in range(1, len(cols) + 1))
    return f"""    COPY INTO {DB}.RAW.{table} ({names},
                  _file_name, _file_row_number, _loaded_at)
      FROM (SELECT {pos},
                   METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
            FROM @{DB}.RAW.LANDING_STAGE/{report}/)
      ON_ERROR = SKIP_FILE;"""


copies = "\n\n".join(copy_stmt(t, r, c) for t, (r, c) in REPORTS.items())
audit = "\n      UNION ALL\n".join(
    f"""      SELECT '{t}', file_name, status, row_count, row_parsed, error_count, first_error_message, last_load_time
        FROM TABLE({DB}.INFORMATION_SCHEMA.COPY_HISTORY(
               TABLE_NAME => '{DB}.RAW.{t}', START_TIME => DATEADD(HOUR, -1, CURRENT_TIMESTAMP())))
        WHERE last_load_time >= :run_start"""
    for t in REPORTS)
expected = "\n  UNION ALL\n".join(
    f"  SELECT '{t}' AS table_name, {n} AS expected_rows" for t, n in EXPECTED.items())

sql = f"""/* =====================================================================
   HRIS Pipeline - event-driven load for {env.upper()}
   Database : {DB}
   Bucket   : s3://{BUCKET}/landing/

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
USE SCHEMA {DB}.RAW;

-- 1. Turn on the stage's directory table, refreshed automatically by S3 events.
--    (AUTO_REFRESH can only be set when a stage is created, so the stage is re-created
--     with the same URL, integration and file format. The bucket is untouched.)
CREATE OR REPLACE STAGE LANDING_STAGE
  URL                 = 's3://{BUCKET}/landing/'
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
  WHEN SYSTEM$STREAM_HAS_DATA('{DB}.RAW.LANDING_FILES_STREAM')
AS
EXECUTE IMMEDIATE
$$
DECLARE
  run_start TIMESTAMP_LTZ;
BEGIN
  run_start := CURRENT_TIMESTAMP();

  -- a. Log the new files. Reading the stream inside DML also empties it for the next run.
  INSERT INTO {DB}.RAW.LANDING_FILE_LOG
    SELECT relative_path, size, last_modified::TIMESTAMP_LTZ, METADATA$ACTION, CURRENT_TIMESTAMP()
    FROM {DB}.RAW.LANDING_FILES_STREAM;

  -- b. Load every report. A file that breaks the contract is skipped whole (ON_ERROR = SKIP_FILE)
  --    and shows up in LOAD_AUDIT as "Load failed".
{copies}

  -- c. Audit: one row per file this run touched
  INSERT INTO {DB}.RAW.LOAD_AUDIT
      (table_name, file_name, status, rows_loaded, rows_parsed, error_count, first_error, loaded_at)
{audit};

  RETURN 'Load complete';
END;
$$;

-- Tasks are created suspended. This starts it.
ALTER TASK LOAD_HRIS_REPORTS RESUME;

-- Checkpoint: state = started
SHOW TASKS LIKE 'LOAD_HRIS_REPORTS';

"""

checks = f"""/* =====================================================================
   HRIS Pipeline - load checks for {env.upper()}
   Run after an ingest run has landed files in this environment.
   Run ONE query at a time: click anywhere inside a query, then click Run.
   ===================================================================== */

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COMPUTE_WH;
USE SCHEMA {DB}.RAW;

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
{expected})
SELECT e.table_name, l.file_name, l.rows_loaded, e.expected_rows,
       IFF(l.rows_loaded = e.expected_rows, 'MATCH', 'CHECK') AS result
FROM expected e LEFT JOIN latest l ON l.table_name = e.table_name AND l.rn = 1
ORDER BY e.table_name;
"""
root = Path(__file__).parent.parent / "snowflake"
for name, text in ((f"03_event_driven_load_{env}.sql", sql), (f"04_load_checks_{env}.sql", checks)):
    (root / name).write_text(text)
    print("wrote snowflake/" + name)
