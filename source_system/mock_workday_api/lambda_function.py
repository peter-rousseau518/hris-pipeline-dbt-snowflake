"""hris-mock-workday-api: a stand-in for Workday Reports-as-a-Service (RaaS).

API Gateway (HTTP API) route:
    GET /ccx/service/customreport2/{tenant}/{owner}/{report}?format=csv
Header:
    x-api-key: <the key stored in Secrets Manager>

The 10 reports live in a private "source system" bucket that plays the role of the Workday tenant.
The pipeline never reads that bucket directly: it has to call this API, exactly as it would call Workday.

Environment variables:
    SOURCE_BUCKET   hris-source-system-pr518
    SOURCE_PREFIX   reports/
    SECRET_ID       hris/workday-isu
"""
import hmac
import json
import os

import boto3

REPORTS = {
    "workers", "job_history", "terminations", "engagement_survey", "locations",
    "job_profiles", "supervisory_orgs", "certifications", "languages", "education",
}

s3 = boto3.client("s3")
secrets = boto3.client("secretsmanager")
_api_key = None  # cached between invocations


def _expected_key():
    global _api_key
    if _api_key is None:
        secret = secrets.get_secret_value(SecretId=os.environ["SECRET_ID"])["SecretString"]
        _api_key = json.loads(secret)["api_key"]
    return _api_key


def _reply(status, body, content_type="application/json"):
    if content_type == "application/json":
        body = json.dumps(body)
    return {"statusCode": status, "headers": {"Content-Type": content_type}, "body": body}


def lambda_handler(event, context):
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    supplied = headers.get("x-api-key", "")
    if not hmac.compare_digest(supplied.encode(), _expected_key().encode()):
        return _reply(401, {"error": "Invalid or missing API key"})

    report = (event.get("pathParameters") or {}).get("report", "")
    if report not in REPORTS:
        return _reply(404, {"error": f"Report '{report}' not found"})

    fmt = (event.get("queryStringParameters") or {}).get("format", "")
    if fmt != "csv":
        return _reply(400, {"error": "Only format=csv is supported"})

    key = f"{os.environ.get('SOURCE_PREFIX', 'reports/')}{report}.csv"
    obj = s3.get_object(Bucket=os.environ["SOURCE_BUCKET"], Key=key)
    body = obj["Body"].read().decode("utf-8")
    print(json.dumps({"report": report, "bytes": len(body)}))
    return _reply(200, body, "text/csv")
