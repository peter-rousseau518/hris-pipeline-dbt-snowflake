# S3 security and retention settings

| Bucket | Holds | Default encryption | Bucket policy | Versioning | Lifecycle |
|---|---|---|---|---|---|
| `hris-landing-prod-pr518` | Nightly extracts, PROD | SSE-KMS `alias/hris-pipeline`, Bucket Key on | TLS only | On | Glacier Flexible Retrieval after 90 days; delete after 2,555 days (7 years) |
| `hris-landing-staging-pr518` | Nightly extracts, STAGING | Same | TLS only | On | Delete after 90 days |
| `hris-landing-dev-pr518` | Nightly extracts, DEV | Same | TLS only | On | Delete after 90 days |
| `hris-quarantine-pr518` | Files that broke the contract, by environment | Same | TLS only | On | Delete after 180 days |
| `hris-source-system-pr518` | The mock Workday tenant's 10 reports | Same | TLS only | On | None (it is the system of record) |

Every lifecycle rule also deletes old (noncurrent) versions 30 days after they are replaced or deleted, and
aborts incomplete multipart uploads after 7 days.

**Why 7 years in PROD:** HR record-keeping rules commonly require employment records for several years after
separation, so PROD keeps every original extract for 7 years (most of that in low-cost Glacier). DEV and STAGING
can always be reloaded, so they keep 90 days.

**Bucket policies** (`bucket-policies/<bucket>.json`) deny any request that doesn't use TLS (HTTPS), so data
can't travel unencrypted. **Encryption** uses one customer-managed KMS key, `alias/hris-pipeline`. Every role
that reads or writes those objects or the SNS topic has `../iam/hris-kms-use-policy.json` attached:
`hris-snowflake-s3-role`, `hris-snowflake-sns-role`, and the roles of `hris-ingest`, `hris-mock-workday-api`
and `hris-move-failed-files`.
