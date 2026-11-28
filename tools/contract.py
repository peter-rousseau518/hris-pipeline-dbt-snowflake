"""
The load contract for the 10 HRIS reports: one entry per raw table, columns in file order.
Used by tools/generate_raw_sql.py to write snowflake/01_raw_layer_<env>.sql, and by
tools/check_contract.py to test the source files against it before they ever reach Snowflake.
(name, Snowflake type, required)
"""
REPORTS = {
    "WORKERS": ("workers", [
        ("employee_id", "VARCHAR(10)", True), ("worker_status", "VARCHAR(12)", True),
        ("location_id", "VARCHAR(10)", True), ("region", "VARCHAR(40)", True), ("manager_id", "VARCHAR(10)", False),
        ("employee_age", "NUMBER(3,0)", True), ("employee_tenure", "NUMBER(5,1)", True),
        ("race_ethnicity", "VARCHAR(60)", True), ("gender", "VARCHAR(20)", True), ("salary_hourly", "VARCHAR(10)", True),
        ("last_date_of_hire", "DATE", True), ("original_date_of_hire", "DATE", True),
        ("termination_date", "DATE", False), ("job_profile_id", "VARCHAR(10)", True),
        ("business_title", "VARCHAR(120)", True), ("salary_grade", "VARCHAR(5)", True),
        ("annual_base_salary", "NUMBER(10,2)", True), ("hourly_rate", "NUMBER(8,2)", True)]),
    "JOB_HISTORY": ("job_history", [
        ("employee_id", "VARCHAR(10)", True), ("effective_date", "DATE", True), ("event_type", "VARCHAR(20)", True),
        ("job_profile_id", "VARCHAR(10)", True), ("prior_job_profile_id", "VARCHAR(10)", False),
        ("location_id", "VARCHAR(10)", True), ("salary_grade", "VARCHAR(5)", True),
        ("annual_base_salary", "NUMBER(10,2)", True), ("hourly_rate", "NUMBER(8,2)", True)]),
    "TERMINATIONS": ("terminations", [
        ("employee_id", "VARCHAR(10)", True), ("termination_date", "DATE", True),
        ("termination_type", "VARCHAR(12)", True), ("termination_reason", "VARCHAR(40)", True),
        ("regrettable", "VARCHAR(1)", True), ("eligible_for_rehire", "VARCHAR(1)", True),
        ("job_profile_id", "VARCHAR(10)", True), ("location_id", "VARCHAR(10)", True),
        ("manager_id", "VARCHAR(10)", False)]),
    "ENGAGEMENT_SURVEY": ("engagement_survey", [
        ("employee_id", "VARCHAR(10)", True), ("survey_year", "NUMBER(4,0)", True), ("survey_date", "DATE", True),
        ("engagement_score", "NUMBER(3,1)", True)]),
    "LOCATIONS": ("locations", [
        ("location_id", "VARCHAR(10)", True), ("location_name", "VARCHAR(60)", True), ("state", "VARCHAR(2)", True),
        ("area", "VARCHAR(60)", True), ("area_id", "VARCHAR(10)", True), ("region", "VARCHAR(40)", True),
        ("division", "VARCHAR(20)", True), ("location_type", "VARCHAR(20)", True),
        ("location_requires_spanish_speaker", "VARCHAR(1)", True), ("branch_size", "VARCHAR(10)", True)]),
    "JOB_PROFILES": ("job_profiles", [
        ("job_profile_id", "VARCHAR(10)", True), ("job_profile_name", "VARCHAR(60)", True),
        ("job_family", "VARCHAR(40)", True), ("salary_hourly", "VARCHAR(10)", True),
        ("eeo1_category", "VARCHAR(80)", True), ("standard_occupational_code", "VARCHAR(10)", True),
        ("workers_compensation_code", "VARCHAR(10)", True), ("exempt", "VARCHAR(1)", True),
        ("salary_grade", "VARCHAR(5)", True)]),
    "SUPERVISORY_ORGS": ("supervisory_orgs", [
        ("supervisory_org_id", "VARCHAR(40)", True), ("manager_position", "VARCHAR(40)", True),
        ("manager_id", "VARCHAR(10)", False), ("manager_job_profile_id", "VARCHAR(10)", True),
        ("org_level", "VARCHAR(20)", True), ("location_id", "VARCHAR(10)", True), ("scope", "VARCHAR(40)", True)]),
    "CERTIFICATIONS": ("certifications", [
        ("employee_id", "VARCHAR(10)", True), ("certification", "VARCHAR(60)", True), ("issue_date", "DATE", True),
        ("expiration_date", "DATE", False)]),
    "LANGUAGES": ("languages", [
        ("employee_id", "VARCHAR(10)", True), ("language", "VARCHAR(30)", True), ("proficiency", "VARCHAR(20)", True)]),
    "EDUCATION": ("education", [
        ("employee_id", "VARCHAR(10)", True), ("highest_education", "VARCHAR(40)", True),
        ("field_of_study", "VARCHAR(60)", False)]),
}
