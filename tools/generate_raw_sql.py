"""Writes snowflake/01_raw_layer_<env>.sql and snowflake/02_contract_test_dev.sql from tools/contract.py."""
from pathlib import Path

from contract import REPORTS

ROOT = Path(__file__).resolve().parent.parent
ENVS = {"dev": "DEV", "staging": "STAGING", "prod": "PROD"}

for env, ENV in ENVS.items():
    db = f"HRIS_{ENV}"
    out = [f"""/* =====================================================================
   HRIS Pipeline - RAW (bronze) layer for {ENV}
   Database : {db}
   Bucket   : s3://hris-landing-{env}-pr518/landing/   (one folder per report)
   Generated from tools/contract.py by tools/generate_raw_sql.py - edit the contract, not this file.
   Prerequisite: snowflake/00_account_setup.sql. Safe to re-run.
   ===================================================================== */

USE ROLE ACCOUNTADMIN;
USE WAREHOUSE COMPUTE_WH;

-- 1. Database and the bronze schema (SILVER and GOLD are created by dbt)
CREATE DATABASE IF NOT EXISTS {db};
CREATE SCHEMA   IF NOT EXISTS {db}.RAW;
USE SCHEMA {db}.RAW;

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
  URL                 = 's3://hris-landing-{env}-pr518/landing/'
  STORAGE_INTEGRATION = HRIS_S3_INT
  FILE_FORMAT         = CSV_CONTRACT;

-- Checkpoint: runs without error (the folder may still be empty until ingestion runs)
LIST @LANDING_STAGE;

-- 4. Load contract, part 2: one typed table per report, columns in file order.
--    NOT NULL on required fields; every row records its source file, row number and load time.
"""]
    for table, (fname, cols) in REPORTS.items():
        lines = [(f"    {c:<36} {t:<14}" + (" NOT NULL" if req else "")).rstrip() + "," for c, t, req in cols]
        lines += [f"    {'_file_name':<36} {'VARCHAR':<14} NOT NULL,",
                  f"    {'_file_row_number':<36} {'NUMBER':<14} NOT NULL,",
                  f"    {'_loaded_at':<36} {'TIMESTAMP_LTZ':<14} NOT NULL"]
        out.append(f"-- {fname}.csv\nCREATE TABLE IF NOT EXISTS {table} (\n" + "\n".join(lines) + "\n);\n")
    out.append(f"""-- 5. dbt (role TRANSFORMER, used by GitHub Actions) reads RAW and builds SILVER and GOLD
GRANT USAGE         ON DATABASE {db}                  TO ROLE TRANSFORMER;
GRANT CREATE SCHEMA ON DATABASE {db}                  TO ROLE TRANSFORMER;
GRANT USAGE         ON SCHEMA   {db}.RAW              TO ROLE TRANSFORMER;
GRANT SELECT        ON ALL TABLES    IN SCHEMA {db}.RAW TO ROLE TRANSFORMER;
GRANT SELECT        ON FUTURE TABLES IN SCHEMA {db}.RAW TO ROLE TRANSFORMER;

-- Checkpoint: 10 tables
SHOW TABLES IN SCHEMA {db}.RAW;
""")
    (ROOT / "snowflake" / f"01_raw_layer_{env}.sql").write_text("\n".join(out))

# ------------------------------------------------------------------ DEV contract test
t = ["""/* =====================================================================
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
"""]
for table, (fname, cols) in REPORTS.items():
    names = ", ".join(c for c, _, _ in cols)
    pos = ", ".join(f"${i}" for i in range(1, len(cols) + 1))
    t.append(f"""COPY INTO {table} ({names},
                  _file_name, _file_row_number, _loaded_at)
FROM (SELECT {pos},
             METADATA$FILENAME, METADATA$FILE_ROW_NUMBER, CURRENT_TIMESTAMP()
      FROM @LANDING_STAGE/{fname}/contract-test/)
ON_ERROR = ABORT_STATEMENT;
""")
t.append("-- Every row must load. Expected counts are in the right-hand column.\n" + "\nUNION ALL\n".join(
    f"SELECT '{tbl}' AS table_name, COUNT(*) AS rows_loaded, {{{tbl}}} AS expected FROM {tbl}" for tbl in REPORTS) + "\nORDER BY 1;\n")
t.append("""-- Clean up: empty the tables (this also clears COPY's load history for them),
-- then delete the contract-test folders in S3.
""" + "\n".join(f"TRUNCATE TABLE {tbl};" for tbl in REPORTS) + "\n")
sql = "\n".join(t)
import csv  # noqa: E402
for tbl, (fname, _) in REPORTS.items():
    n = sum(1 for _ in open(ROOT / "source_system" / "reports" / f"{fname}.csv")) - 1
    sql = sql.replace("{" + tbl + "}", str(n))
(ROOT / "snowflake" / "02_contract_test_dev.sql").write_text(sql)
print("written")
