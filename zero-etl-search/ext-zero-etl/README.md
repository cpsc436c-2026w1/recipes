# Extension: the same index with no sync code (OpenSearch Ingestion, zero-ETL)

**What it adds.** An Amazon OpenSearch Ingestion pipeline with the DynamoDB source copies the table into the same
keyword index `items-v1`. It first exports the full table from point-in-time recovery through S3. It then copies every change from the
table's stream. You do not write, test or deploy a function: the pipeline's configuration
(`pipeline.py` `render()`, rendered in `pipeline.example.yaml`) is the whole sync.

**It does not run in the course sandbox.** The sandbox organization's service control policy denies every `osis:*`
call (examples: [`../evidence/main-aws-denied.txt`](../evidence/main-aws-denied.txt) on 2026-11-12 and, on 2026-11-14,
[`../evidence/zero-etl-aws-refused.txt`](../evidence/zero-etl-aws-refused.txt)); an exception has been
asked of LT Hub. Use it in an account that allows OpenSearch Ingestion, or read it as the alternative to the main
scenario's function.

**What changes in the main scenario.** Steps 3 to 6 are replaced. The extension does not use an indexing function, event source mapping or
failure queue. Instead, the extension uses point-in-time recovery on the table, an S3 bucket `$PREFIX-search-<account>` for the export and
for documents the index refuses (`$PREFIX/osis-dlq/`; each teammate's PREFIX has its own folder, so a shared `BUCKET` works), the role `$PREFIX-search-pipeline-role`, and the pipeline
`$PREFIX-items-sync`. The collection, its group and the index are the same. Run one or the other on a table, not both:
two writers to one index would each write every change.

| Decision | What we chose | Why | Constraint or best practice (source) |
|---|---|---|---|
| Lambda against a pipeline | A pipeline here; a function in the main scenario | You do not maintain sync code, and the export joins the stream for you. The pipeline bills per hour while it exists, even without changes, and the course sandbox denies it | AWS docs, ["DynamoDB pipeline blueprint"](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/configure-client-ddb.html) |
| Document id and action | `primary_key` and `opensearch_action` from the pipeline's metadata | One document per item, as in the main scenario | AWS docs, same page |
| Ordering | External versions (`document_version`, `document_version_type: external`) | A retried or late change with an older version is refused, so the newest change wins | AWS docs, same page. That Serverless honours `external` versions is not stated in the AWS docs (unchecked until a run: the pipeline's `documentsVersionConflictErrors` metric shows it) |
| Failed documents | The sink's dead-letter files in S3 (`$PREFIX/osis-dlq/`) | A refused document is kept for a look instead of being dropped or blocking the stream | Data Prepper docs, opensearch sink |
| Pipeline units | 1 to 2 | 1 is the smallest minimum. AWS recommends 2 for availability | AWS docs, [scaling pipelines](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/ingestion-scaling.html) |
| Checks before create | Our `validate()` and the service's `ValidatePipeline` | Pipeline validation errors show in a second on the laptop instead of after a 10-minute create | Course choice |

## Files of this extension

This folder holds only this README. The files of the extension are in the recipe's folders:

| File | What it is |
|---|---|
| `scripts/pipeline.py` | the pipeline's configuration: `render()` builds it from the settings, `validate()` checks it offline; started with `--write` it renders the example again |
| `scripts/pipeline.example.yaml` | `render()` with example values, kept to read |
| `scripts/zero_etl.py` | the run, from your terminal: offline it validates the pipeline and runs the stand-ins; `--target aws` creates the bucket, the role and the pipeline |
| `sim/standin_pipeline.py` | the offline stand-ins: an index with external versions, and a pipeline that reads a moto table and its stream |
| `features/extensions.feature`, `features/steps/steps.py` | the scenarios of R90 and R91 and their steps |
| `tests/test_zero_etl.py` | the offline tests |

Its scripts also import `src/config.py`, `src/mappings.py` and `scripts/infra.py` of the main scenario; they write
the items of `sim/items.jsonl` to the table, and `scripts/clean_up.py` removes what a run in AWS made.

Its scenarios also need `features/environment.py` (it sets the import path) and `features/support.py` (the steps import it): take both, and keep only the steps your scenarios use.

## Copy and test in your project

Start with [zero-etl-search](../README.md). This extension builds on files in `src/`, `scripts/` and `sim/`: [Files of this extension](#files-of-this-extension) names them. Its clean-up is the recipe's `scripts/clean_up.py`. Try it first in your clone, in the recipe folder as it is. Then copy each file you take into your folder of the same name (`src/`, `scripts/`, `sim/`, `features/`, `tests/`), not into a copy of the recipe's folders: the imports work unchanged once your `pyproject.toml` has the recipe's pytest `pythonpath`, and [Where recipe parts go in your repository](../../README.md#where-recipe-parts-go-in-your-repository) says what else to change (the names of your resources, and any file whose name you already use). The files to adapt are `pipeline.py`, `pipeline.example.yaml`, `zero_etl.py` and `standin_pipeline.py`.

Use the source table and keyword index. The alternative deployment creates an Ingestion pipeline, IAM role and export bucket where allowed. Set the source and destination in `pipeline.py`. The pipeline replaces the Lambda stream consumer. Check that an update and delete reach the index.

## Requirements

The form table and the rules are in the [recipe README](../README.md#requirements). The scenarios are in
[`../features/extensions.feature`](../features/extensions.feature).

- **R90** (optional) Where the pipeline is used, the recipe shall copy the table into the index first and then
  apply the stream's changes to the same index.
- **R91** (optional) Where the pipeline is used, the recipe shall write each item under its primary key, with the
  stream's action and an external document version.

**Run it.** Refused in the course sandbox, last tried on 2026-11-14: `--target aws` made the bucket and the
pipeline role, then stopped at its first OpenSearch Ingestion call with `AccessDeniedException ... not authorized to
perform: osis:ValidatePipeline ... with an explicit deny in a service control policy`
(`../evidence/zero-etl-aws-refused.txt`), and `scripts/clean_up.py` removed the bucket and the role
(`../evidence/clean-up-2026-11-14.txt`).
Only the offline run has run; the pipeline itself has not run anywhere.
In an account that allows it, sign in first and check the account with `aws sts get-caller-identity`.

```bash
uv run python scripts/zero_etl.py                      # offline: validate, moto table, stand-in pipeline
PREFIX=recipe-yourname uv run python scripts/zero_etl.py --target aws   # only where osis:* is allowed
PREFIX=recipe-yourname uv run python scripts/clean_up.py            # lists what it would delete; deletes nothing
PREFIX=recipe-yourname uv run python scripts/clean_up.py --yes      # removes the pipeline, bucket and role as well
```

**First deploy**

- **Small run.** Use the fixture below to check that search reflects the updates and the deletion. The offline command verifies that behavior in the stand-in. Course sandboxes deny `osis:CreatePipeline`.
- **Idle resource.** At one Ingestion OCU, the running pipeline costs USD 42.50 (CAD 61.63) for 168 hours, from the ca-central-1 AWS bulk price list (rate recorded in this recipe). CAD uses 1.45 per USD. Storage and any collection charges are additional.
- **Remove and verify.** Export the same `PREFIX` first. With the same `PREFIX`, list with `uv run python scripts/clean_up.py`, then run `uv run python scripts/clean_up.py --yes`. `aws osis get-pipeline --region ca-central-1 --pipeline-name "${PREFIX}-items-sync"` should return `ResourceNotFoundException` after deletion (use the first 28 characters of the name if longer).

After a change to `render()`, write the example again: `uv run python scripts/pipeline.py --write`
(`tests/test_zero_etl.py` fails until you do).

**What you should see** (offline, `evidence/zero-etl-local.txt`):

```
mappings and pipeline definition: valid
initial export: 8 items -> 8 documents in items-v1
search 'waterproof headlamp' before the update: ['I02', 'I04']
stream: 2 changes applied; I04 in the index now: 'Headlamp HX-300', in_stock=True, index_version=1
I08 removed from the table, in the index: False
search 'waterproof headlamp' after the update: ['I04', 'I02']
```

**Cost.** OpenSearch Ingestion: 0.253 USD per Ingestion OCU-hour in ca-central-1 (AWS bulk price list), billed while the pipeline runs, at least 1 OCU: about 6 USD a day for a pipeline left
running, with or without changes. The collection costs the same as in the main scenario. The export from
point-in-time recovery is 0.11 USD per GB (see `dynamodb/ext-nightly-report`). This table is a few kilobytes.
Point-in-time recovery itself is billed per GB-month of table size.

Clean up the same day: stop the pipeline
(`aws osis stop-pipeline --pipeline-name <name>`) or run `scripts/clean_up.py`.

If CreatePipeline refuses a NextGen collection, you can use a classic collection. A classic collection does not scale
to zero; it uses at least 2 OCUs, about 0.53 USD an hour. Create the collection without `collectionGroupName`. The AWS docs name
Serverless search collections as sinks of the DynamoDB pipeline and do not say whether NextGen ones differ
(unchecked).
