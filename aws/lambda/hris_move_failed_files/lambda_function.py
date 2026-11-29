"""hris-move-failed-files: moves files that broke the load contract into quarantine.

Trigger: subscription to the SNS topic hris-pipeline-events (filter: type = FAILED_FILES).
Snowflake's load procedure publishes a message like:
    {"type": "FAILED_FILES", "environment": "DEV", "run_id": "...",
     "landing_bucket": "hris-landing-dev-pr518", "quarantine_bucket": "hris-quarantine-pr518",
     "failed_files": [{"table": "WORKERS", "file": "s3://.../landing/workers/.../x.csv", "error": "..."}]}

For each failed file it:
  1. copies it to  s3://<quarantine_bucket>/<env>/<report>/<YYYY-MM-DD>/<file name>
  2. writes Snowflake's error next to it as <file name>.error.json
  3. deletes the original from the landing bucket
so the bad file is kept for the source team to fix, and the next load doesn't trip on it again.
Uses only boto3 (built into the Lambda runtime), so there is nothing to package.
"""
import json
from datetime import datetime, timezone
from urllib.parse import unquote_plus

import boto3

s3 = boto3.client("s3")


def split_s3_path(path, default_bucket):
    """Return (bucket, key) for 's3://bucket/key' or for a path relative to the landing folder."""
    if path.startswith("s3://"):
        bucket, _, key = path[len("s3://"):].partition("/")
        return bucket, unquote_plus(key)
    key = path.lstrip("/")
    if not key.startswith("landing/"):
        key = "landing/" + key
    return default_bucket, unquote_plus(key)


def move_file(message, failed, day):
    bucket, key = split_s3_path(failed["file"], message["landing_bucket"])
    parts = key.split("/")
    report = parts[1] if len(parts) > 2 and parts[0] == "landing" else "unknown"
    env = str(message.get("environment", "unknown")).lower()
    dest = f"{env}/{report}/{day}/{parts[-1]}"
    quarantine = message["quarantine_bucket"]

    s3.copy_object(Bucket=quarantine, Key=dest, CopySource={"Bucket": bucket, "Key": key})
    s3.put_object(
        Bucket=quarantine,
        Key=dest + ".error.json",
        Body=json.dumps({"original": f"s3://{bucket}/{key}", "run_id": message.get("run_id"), **failed},
                        indent=2).encode("utf-8"),
        ContentType="application/json",
    )
    s3.delete_object(Bucket=bucket, Key=key)
    return {"from": f"s3://{bucket}/{key}", "to": f"s3://{quarantine}/{dest}"}


def lambda_handler(event, context):
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    moved, errors = [], []
    for record in event.get("Records", []):
        try:
            message = json.loads(record["Sns"]["Message"])
        except (KeyError, json.JSONDecodeError):
            continue
        if message.get("type") != "FAILED_FILES":
            continue
        for failed in message.get("failed_files", []):
            try:
                moved.append(move_file(message, failed, day))
            except Exception as exc:  # keep going; report every file that could not be moved
                errors.append({"file": failed.get("file"), "error": str(exc)})
    print(json.dumps({"moved": moved, "errors": errors}))
    if errors:
        raise RuntimeError(f"{len(errors)} file(s) could not be moved: {errors}")
    return {"moved": moved}
