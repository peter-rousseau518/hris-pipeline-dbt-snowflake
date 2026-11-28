"""hris-ingest: pulls the 10 HR reports from the Workday report API and lands them in S3.

Started nightly by EventBridge Scheduler (no one uploads files by hand).
For each report it calls the API with the key from Secrets Manager, checks the response,
and writes the same file to each environment's landing bucket:
    s3://<bucket>/landing/<report>/<extract_date>/<report>_<run_timestamp>.csv
(DEV, STAGING and PROD each load and model their own copy, as they would from a real Workday tenant.)

Every run gets a new file name, so Snowflake's load history never skips a new extract.
If any report fails, the others are still landed and the function ends with an error
(so the failure shows in CloudWatch and the scheduler's metrics).

Environment variables:
    API_BASE_URL     https://<api-id>.execute-api.<region>.amazonaws.com/ccx/service/customreport2/siteone_demo/ISU_HRIS
    SECRET_ID        hris/workday-isu
    LANDING_BUCKETS  hris-landing-dev-pr518,hris-landing-staging-pr518,hris-landing-prod-pr518
                     (comma-separated; the older single LANDING_BUCKET variable still works)
"""
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone

import boto3

# report name -> the first column its header must start with (a cheap "is this the right report?" check)
REPORTS = {
    "workers": "employee_id",
    "job_history": "employee_id",
    "terminations": "employee_id",
    "engagement_survey": "employee_id",
    "locations": "location_id",
    "job_profiles": "job_profile_id",
    "supervisory_orgs": "supervisory_org_id",
    "certifications": "employee_id",
    "languages": "employee_id",
    "education": "employee_id",
}

s3 = boto3.client("s3")
secrets = boto3.client("secretsmanager")


def _api_key():
    secret = secrets.get_secret_value(SecretId=os.environ["SECRET_ID"])["SecretString"]
    return json.loads(secret)["api_key"]


def _fetch(report, key):
    url = f"{os.environ['API_BASE_URL'].rstrip('/')}/{report}?format=csv"
    req = urllib.request.Request(url, headers={"x-api-key": key})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8")


def _landing_buckets():
    value = os.environ.get("LANDING_BUCKETS") or os.environ["LANDING_BUCKET"]
    return [b.strip() for b in value.split(",") if b.strip()]


def lambda_handler(event, context):
    key = _api_key()
    now = datetime.now(timezone.utc)
    extract_date = now.strftime("%Y-%m-%d")
    run_ts = now.strftime("%Y%m%dT%H%M%SZ")
    buckets = _landing_buckets()

    landed, failed = [], []
    for report, first_col in REPORTS.items():
        try:
            body = _fetch(report, key)
            header = body.split("\n", 1)[0].strip().lower()
            rows = body.count("\n") - 1
            if not header.startswith(first_col) or rows < 1:
                raise ValueError(f"unexpected content (header '{header[:40]}', {rows} rows)")
            s3_key = f"landing/{report}/{extract_date}/{report}_{run_ts}.csv"
            for bucket in buckets:
                s3.put_object(Bucket=bucket, Key=s3_key, Body=body.encode("utf-8"), ContentType="text/csv")
            landed.append({"report": report, "rows": rows, "key": s3_key})
        except (urllib.error.URLError, ValueError) as exc:
            failed.append({"report": report, "error": str(exc)})

    summary = {"run_ts": run_ts, "buckets": buckets, "landed": len(landed), "failed": failed, "files": landed}
    print(json.dumps(summary))
    if failed:
        raise RuntimeError(f"{len(failed)} of {len(REPORTS)} reports failed: {failed}")
    return summary
