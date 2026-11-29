# SNS topic `hris-pipeline-events`: subscriptions and filter policies

Every event in the pipeline goes to one topic. Each subscriber gets only the messages it needs, through a
subscription filter policy with scope **Message body** (SNS → Topics → hris-pipeline-events → Subscriptions →
select the subscription → Edit → Subscription filter policy).

| Subscription | Filter policy | Receives |
|---|---|---|
| Email | `filter-email.json` | Everything except `FILES_LOADED`: failed files, Snowflake task failures, ingest Lambda failures |
| Lambda `hris-move-failed-files` | `filter-move-failed-files.json` | Only `FAILED_FILES` |
| Lambda `hris-start-dbt-refresh` | `filter-dbt-refresh.json` | Only `FILES_LOADED` |

Who publishes:

| Publisher | Message |
|---|---|
| Snowflake load procedure (`RAW.LOAD_LANDING_FILES`) | `{"type": "FAILED_FILES", ...}` when a file breaks the load contract; `{"type": "FILES_LOADED", ...}` when files load |
| Snowflake task `LOAD_HRIS_REPORTS` (error integration) | Snowflake's task-failure message (no `type` field) |
| Lambda `hris-ingest` (on-failure destination) | Lambda's failure record (no `type` field) |

The `"exists": false` condition in `filter-email.json` is what lets the last two, which have no `type`, reach email.
