# CPSC 436C recipes

A recipe is a whole task you can clone, run and change: a small but complete **main scenario** that runs end to end,
and **extensions** that each add one capability to it. Each recipe shows one or more practices from the course and
names their source (a lecture, a book chapter, a Well-Architected best practice). This shows you why each step is
built the way it is, as well as how.

Recipes are not assignments and are not graded. Use one when your project needs the piece, copy what you need, and
change the names and the data to your own.

Recipes are recommended (every recipe passes its tests offline, most have a captured run on AWS, and they sometimes capture non-obvious points your team might need), but they are *not required*: a team may copy a whole recipe, take one part of it, or build that part its own way. We are pretty sure every team will find at least a couple useful.

## Project skeleton: a small system in each project shape

These are examples to read and run, one for each project shape (its representative, a folder `rep-<shape>/`). Pick the
row for your project shape. From the root of your clone, run `cd project-skeleton && uv sync` once.
Run your row's command from that folder, then open the HTML file it names. The example uses generated updates.
For team-specific inputs and copy steps, see [Adapt it](project-skeleton/README.md#adapt-it).

| Project shape | Representative | First offline command | Visible result for one job story |
|---|---|---|---|
| Lakehouse first | [`rep-lakehouse-first/`](project-skeleton/rep-lakehouse-first/) | `uv run python scripts/run_lakehouse_first.py --target local --n 12` | An analyst opens `.local/lakehouse-first.html` and sees 7 distinct updates in the last hour. The terminal shows a Parquet file and the same count from DuckDB. |
| Operational first | [`rep-operational-first/`](project-skeleton/rep-operational-first/) | `uv run python scripts/run_operational_first.py --target local --n 12` | An operator opens `.local/operational-first.html` and sees 7 updates in the last hour. The terminal reports `API 7, lake 7` after accepting and exporting the updates. |
| Generative AI first | [`rep-genai-first/`](project-skeleton/rep-genai-first/) | `uv run python scripts/run_genai_first.py --target local --n 12 --llm stub` | A user asks how many updates arrived in the last hour and gets the stub assistant's reply and sees the count in `.local/genai-first.html`. The terminal shows that both the answer and the read-only tool report 7. |

## How a recipe is laid out

| Path | What it holds |
|---|---|
| `README.md` | the recipe, under fixed headings: What you build, Use it when, Main scenario, Decisions, Requirements, Run it, What you should see, Extensions, Cost and clean-up, Adapt it |
| `recipe.toml` | the same recipe for tools and coding assistants: task, shapes, lectures, practices with sources, the reusable files, the check command, the commands, and the constraints to keep |
| `pyproject.toml` | a [uv](https://docs.astral.sh/uv/) project: `uv sync` installs everything |
| `src/` | code that runs as the system: handlers, consumers, pages, agents, and the libraries they import |
| `scripts/` | what you start from a terminal to create, run or measure; `clean_up.py` (or `clean_up.sh`) removes what the main scenario created, and `teardown.sh` starts it; an extension with its own `clean_up_<extension>.py` needs that script run as well |
| `sim/` | simulated data, its generators, and stand-ins for a service (a stub model, a local stand-in for a stream) |
| `features/` | the scenarios that check the recipe's requirements: `uv run behave` |
| `tests/` | offline tests: `uv run pytest -q` passes after a clone, with no Amazon Web Services (AWS) account and no key |
| `evals/` | in some recipes: the cases and expected answers used to evaluate a model's replies |
| `evidence/` | captured runs, account number masked as 111122223333 |
| `ext-<name>/` | one extension: its README says what it adds to the main scenario and lists its files in `src/`, `scripts/`, `sim/`, `features/`, `tests/` and `evals/` |
| other files, in some recipes | `behave.ini`, `.env.example`, `Dockerfile`, `prices.toml`, `experiments/`, `measured/`, `demo/`; a run writes `state/` (its ledger) and `.local/` |

The **Decisions** table in each README has one row per choice: what we chose, why, and the course constraint or best
practice behind it. Comments in the code that start with `Decision (...)` point back to that row.

The project skeleton recipe has one `rep-<name>/` folder for each project shape. Each holds a README that lists the
files of that representative, and the recipe's README compares the three in one table.

`src/` to `evidence/` are the folders your team repository has; a recipe has the ones it needs (some have no `sim/`).
"Where recipe parts go in your repository"
([below](#where-recipe-parts-go-in-your-repository)) says how to take a part.

## Course constraints for every recipe

1. **Region and names.** Everything runs in `ca-central-1`. Every resource name starts with `$PREFIX` (default
   `recipe`). Teammates who share an account each set their own: `PREFIX=recipe-ana`.
2. **Budgets.** Team sandboxes have budgets. Each recipe states the cost of one run and where the number comes from
   (a measured run, the AWS price list, or assumed). Nothing runs on a schedule unless the README says so, and the
   clean-up stops it.
3. **Clean-up.** Each recipe removes everything it made. Run its clean-up when you are done.
4. **No keys in code or in the repo.** Model calls go through the course LLM gateway with your course MCP token, read
   from the environment as `KB_MCP_TOKEN`. Provider keys never reach students. The gateway's address is
   `COURSE_GATEWAY_URL`, also from the environment: you find it on the course page, or in your team repo on
   github.students as a repository variable. The older names `COURSE_MCP_TOKEN` and `GATEWAY_URL` still work when
   the new ones are not set.
5. **Offline first.** `uv sync && uv run pytest -q` runs without an account (moto or a local stand-in, a fake model).
   Bash recipes also print every command before it runs, and `DRY=1` prints them without running anything.
6. **IAM roles.** A recipe may create the roles it needs, each allowed only what the recipe does, and its clean-up
   removes them. Where the README names an environment variable for an existing role (`ROLE_ARN`,
   `LAMBDA_ROLE_ARN`), set it to use a role you already have; the recipe then leaves that role alone.

## Recipes by project shape

| Recipe | What you build | Lakehouse first | Operational first | Generative AI first | Lectures |
|---|---|:---:|:---:|:---:|---|
| [project-skeleton](project-skeleton/) | live updates arrive, are stored, reach the lake and show as one number, with representatives of the three project shapes; ext-backfill: a month of past trips in the lake beside the live ones, counted per day against the source, and in DynamoDB by id (import from S3 or batch writes) | yes | yes | yes | L3, L8, L10–L17 |
| [dynamodb](dynamodb/) | a DynamoDB store keyed by the app's reads, with conditional writes, transactions, an export to the lake, vector search over messages in the same table, and location lookups by map cell (nearby drivers, the nearest stations) | | yes | yes | L10–L13, L17 |
| [lambda-dynamodb](lambda-dynamodb/) | an HTTPS API (Lambda function URL) over that store, with a least-privilege role; extensions: a page of counts by zone with each zone's freshness (`ext-dashboard-page/`, also a lake variant), the read-path latency experiment (`ext-read-path/`) | | yes | | L2–L3, L11–L13, L16 |
| [simulated-runs](simulated-runs/) | simulated events with injected faults and their known answer, one replayer for every target, whole-run checks offline and on AWS, and a daily check of the deployed system | yes | yes | yes | L13–L14 |
| [streaming-ingestion](streaming-ingestion/) | Kinesis → Lambda → DynamoDB with the lag measured; a scheduled source poller and SQS queue ingestion as extensions | yes | yes | | L14 |
| [concurrency-correctness](concurrency-correctness/) | two clients race on one item, a conditional write accepts one, and a retried write applies once | | yes | | L12–L14, L17 |
| [llm-gateway](llm-gateway/) | a client for the course LLM gateway that handles budget and rate refusals, and a model gateway's source and deploy | | | yes | L15–L17 |
| [llm-probes](llm-probes/) | a table of what an LLM endpoint supports, per model | yes | yes | yes | L15–L17 |
| [dashboard-chat](dashboard-chat/) | ask plain-language questions over a team's table and get answers from read-only SQL through the gateway, with a trace for each question. The same feature is available as a web page (Shiny Express with querychat); `ext-athena-engine/`: the chat's SQL runs on Athena over a table in the lake, through a Lambda function whose role reads only two tables in a workgroup with a 100 MB cutoff; 3 queries and 18 s a question, a daily cap of 5 GB billed, Data scanned and cost in each trace | yes | yes | yes | L15–L16 |
| [hybrid-retrieval-eval](hybrid-retrieval-eval/) | keyword search and search by embeddings (numeric representations of meaning), combined by result rank, with an evaluation of the retrieved results | | | yes | L17 |
| [lake-layout-experiment](lake-layout-experiment/) | the same trips table in four layouts (Hive and Iceberg, flat and by day) at three sizes grown past Athena's 10 MB minimum, three zone-count queries 10 times each in Athena and in DuckDB on Lambda, summarised from one SQL file (medians with IQR, billed MB, cost per 1,000 queries) | yes | | | L2, L10–L11 |
| [cdc-to-lake](cdc-to-lake/) | every change to a DynamoDB table reaches an Iceberg table that Athena queries, with its lag measured; extensions add an hourly MERGE INTO with late data rebuilt (`ext-scheduled-merge/`) and compaction by a rule per day, nightly, with alarms (`ext-maintenance/`) | yes | yes | | L11, L13 |
| [s3-event-etl](s3-event-etl/) | each file checked as it lands in S3, bad rows kept with the reason, good rows loaded once into Iceberg by a bounded Glue job or one Athena MERGE | yes | | | L7–L8, L10–L11 |
| [zero-etl-search](zero-etl-search/) | a search index kept in step with a DynamoDB table by a Lambda function on its stream, with a search demo; OpenSearch Ingestion as an extension | | yes | yes | L14, L17 |
| [llm-state-dynamodb](llm-state-dynamodb/) | chat history per signed-in user, an answer cache and traces for an LLM app, in DynamoDB | | yes | yes | L12–L13, L16–L17 |
| [limits-and-alarms](limits-and-alarms/) | a budget, reserved concurrency, and alarms on errors, latency and cost per request | yes | yes | yes | L16–L17 |
| [cost-and-teardown](cost-and-teardown/) | every resource on one list (tags, ledger, inventory by four routes), the cost of a run, 30 days and a year from measured units, and a teardown that proves nothing is left | yes | yes | yes | L1–L2, L11–L12, L16, L18 |
| [mcp-server-minimal](mcp-server-minimal/) | a small MCP server with a schema tool and a read-only query tool over your tables | yes | yes | yes | L15, L17 |
| [agent-agentcore](agent-agentcore/) | a Strands agent whose caps, approval and once-only write live in hooks, with its tools behind an AgentCore Gateway, hosted on AgentCore Runtime, scored by an Inspect eval; `ext-sdk-lambda/`: the bounded agent with Strands or Pydantic AI on Lambda behind a function URL (auth `AWS_IAM`), one read-only SQL tool over one day of trips in DuckDB, the value shown only when the tool log holds it, caps and a 25 s deadline on both SDKs, gateway refusals as `did_not_answer` | yes | yes | yes | L17–L18 |
| [model-routing](model-routing/) | a small model labels each request and app code picks the path; the large model gets only the hard ones | | | yes | L16–L17 |
| [workflow-patterns](workflow-patterns/) | prompt chain, parallel calls and evaluator-optimizer, one short file each, with app code deciding every next step | | | yes | L17–L18 |
| [prompt-optimization](prompt-optimization/) | one LLM step's instructions tuned with GEPA, an instruction optimizer, and reported on test questions the optimizer never saw; its eval matrix reports per group of questions, tests two cells on the same cases and compares a version without the model | | | yes | L15, L17 |

## Recipes by project extension

| Project extension | Recipe and folder |
|---|---|
| Streaming ingestion | [streaming-ingestion](streaming-ingestion/) |
| Windowed aggregates with late records | [streaming-ingestion](streaming-ingestion/) `ext-windowed-aggregates/` |
| Fan-out to several consumers | [streaming-ingestion](streaming-ingestion/) `ext-fan-out/` |
| Polling a source on a schedule (a file per period, missing ones shown) | [streaming-ingestion](streaming-ingestion/) `ext-source-poller/` |
| Events through an SQS queue, a dead-letter queue and a replay | [streaming-ingestion](streaming-ingestion/) `ext-queue-ingest/` |
| Concurrency correctness | [concurrency-correctness](concurrency-correctness/); [concurrency-correctness](concurrency-correctness/) `ext-idempotent-retry/`; [dynamodb](dynamodb/); [dynamodb](dynamodb/) `ext-riders-and-drivers/`; [lambda-dynamodb](lambda-dynamodb/) |
| Operational store to the lake | [dynamodb](dynamodb/) `ext-nightly-report/`; [cdc-to-lake](cdc-to-lake/) |
| Change data capture | [cdc-to-lake](cdc-to-lake/) |
| Lag monitoring | [cdc-to-lake](cdc-to-lake/) `ext-lag-alarm/` |
| Table maintenance, compaction by a rule | [cdc-to-lake](cdc-to-lake/) `ext-maintenance/` |
| Scheduled merge with late data, late data correction | [cdc-to-lake](cdc-to-lake/) `ext-scheduled-merge/` |
| Layout experiment | [lake-layout-experiment](lake-layout-experiment/) |
| File checks and quarantine as files land | [s3-event-etl](s3-event-etl/) |
| Backfill of past data | [project-skeleton](project-skeleton/) `ext-backfill/` |
| Rollback or schema evolution | [cdc-to-lake](cdc-to-lake/) `ext-rollback-or-schema/` |
| Dashboard / page with freshness | [lambda-dynamodb](lambda-dynamodb/) `ext-dashboard-page/` |
| Chat on the dashboard | [dashboard-chat](dashboard-chat/); [dashboard-chat](dashboard-chat/) `ext-shiny-app/`, `ext-feedback/` (a user's thumbs up or down on an answer, stored with its trace) |
| Athena as the chat's engine | [dashboard-chat](dashboard-chat/) `ext-athena-engine/` |
| Answer or retrieval cache | [dashboard-chat](dashboard-chat/) `ext-answer-cache/`; [llm-state-dynamodb](llm-state-dynamodb/) `ext-answer-cache/` |
| Guardrails with a red-team log; injection through stored text (rider comments reach the model only through a tool whose SQL the code writes, as marked data; a citation check and a number check in code; typed attacks and attacks in data rows counted apart, with an eval of 16 cases × 3 runs) | [dashboard-chat](dashboard-chat/) `ext-guardrails-redteam/` |
| Trace analysis and alarms | [dashboard-chat](dashboard-chat/) `ext-trace-alarms/`; [llm-state-dynamodb](llm-state-dynamodb/) `ext-traces/`; [limits-and-alarms](limits-and-alarms/); [lambda-dynamodb](lambda-dynamodb/) `ext-metrics/` |
| Latency experiments | [lambda-dynamodb](lambda-dynamodb/) `ext-read-path/` |
| Nearby and nearest-N lookups by key | [dynamodb](dynamodb/) `ext-nearby/` |
| Vector search over text stored in DynamoDB, with filters | [dynamodb](dynamodb/) `ext-vector-search/` |
| Redeploying a changed function | [lambda-dynamodb](lambda-dynamodb/) `ext-redeploy/` |
| Agent under controlled autonomy | [limits-and-alarms](limits-and-alarms/) `ext-runaway-loop/`; [agent-agentcore](agent-agentcore/); [agent-agentcore](agent-agentcore/) `ext-sdk-lambda/` |
| Hybrid retrieval with an eval | [hybrid-retrieval-eval](hybrid-retrieval-eval/); [hybrid-retrieval-eval](hybrid-retrieval-eval/) `ext-filters/`; [zero-etl-search](zero-etl-search/); [zero-etl-search](zero-etl-search/) `demo/`, `ext-embeddings/` |
| A search index kept in step by a managed pipeline, with no sync code (OpenSearch Ingestion; it does not run in the course sandbox, see its README) | [zero-etl-search](zero-etl-search/) `ext-zero-etl/` |
| Model routing, cheap model first | [model-routing](model-routing/); [model-routing](model-routing/) `ext-eval/`; [hybrid-retrieval-eval](hybrid-retrieval-eval/) `ext-model-routing/` |
| MCP server | [mcp-server-minimal](mcp-server-minimal/); [mcp-server-minimal](mcp-server-minimal/) `ext-confirmed-write/`; [agent-agentcore](agent-agentcore/) (the agent's tools behind an AgentCore Gateway) |
| Prompt optimisation, with an eval example (part of the generative-AI-first shape, not an extension on the proposal page) | [prompt-optimization](prompt-optimization/); [prompt-optimization](prompt-optimization/) `ext-gepa-direct/`, `ext-eval-matrix/` |
| Eval per group of questions, a paired comparison of two alternatives, a version without the model | [prompt-optimization](prompt-optimization/) `ext-eval-matrix/` (`--case rides`, `--compare A,B`) |
| Every model call (any GenAI extension) | [llm-gateway](llm-gateway/); check the endpoint first with [llm-probes](llm-probes/) |
| What a model endpoint supports, checked before you design on it (structured output, tool calls, streaming, prompt cache, reply control, embeddings) | [llm-probes](llm-probes/); [llm-probes](llm-probes/) `ext-structured-output/`, `ext-tool-calls/`, `ext-streaming/`, `ext-prompt-cache/`, `ext-reply-control/`, `ext-embeddings/` |
| Model calls in a fixed workflow (prompt chain, parallel calls, evaluator-optimizer) | [workflow-patterns](workflow-patterns/) |
| Your own gateway in front of a provider key | [llm-gateway](llm-gateway/) `ext-deploy/` |
| Simulated data with known answers, for demos and checks (any extension) | [simulated-runs](simulated-runs/) |
| Every resource on one list, what a run costs, and a teardown (any extension that creates resources) | [cost-and-teardown](cost-and-teardown/) |

## Recipes by problem

Start here when your design already names the problem. Each row points to the folder that shows one way to handle it.

| Problem | Recipe and folder |
|---|---|
| Data arrives twice, late or never, and the counts must still be right | [simulated-runs](simulated-runs/) (test data with deliberate faults, and the correct counts to check against); [streaming-ingestion](streaming-ingestion/) (conditional write); [concurrency-correctness](concurrency-correctness/) `ext-idempotent-retry/` |
| Show how old each number on a page is, and flag a number that is too old | [lambda-dynamodb](lambda-dynamodb/) `ext-dashboard-page/` (also its lake variant) |
| A source publishes a file per period; show which files are missing | [streaming-ingestion](streaming-ingestion/) `ext-source-poller/` |
| Late events must correct daily or monthly summaries | [cdc-to-lake](cdc-to-lake/) `ext-scheduled-merge/` |
| Too many small files: when and how to compact, measured before and after | [cdc-to-lake](cdc-to-lake/) `ext-maintenance/` |
| Choose a partition layout: how much Data scanned each layout needs, and why Athena bills at least 10 MB per query | [lake-layout-experiment](lake-layout-experiment/) |
| Load the history once and check it against the source | [project-skeleton](project-skeleton/) `ext-backfill/` |
| Check each file as it lands; load it with a Glue job or an Athena `MERGE` | [s3-event-etl](s3-event-etl/) |
| Events arrive through a queue; a broken message must not block the rest, and you can replay it later | [streaming-ingestion](streaming-ingestion/) `ext-queue-ingest/` |
| How long your API takes to answer: the slowest 5% and 1% of calls (p95, p99), including the first call after a quiet time | [lambda-dynamodb](lambda-dynamodb/) `ext-read-path/` |
| Find the nearest places or drivers within a distance by looking up keys, not scanning the table | [dynamodb](dynamodb/) `ext-nearby/` |
| What a run, a month and a year cost, including months left idle, and how to delete everything afterwards | [cost-and-teardown](cost-and-teardown/) |
| What one model answer costs, from the tokens of each call you logged | [llm-state-dynamodb](llm-state-dynamodb/) `ext-traces/`; [dashboard-chat](dashboard-chat/) `ext-athena-engine/` |
| Test a model and prompt on fixed questions, count how many pass, and compare with a version that uses no model | [prompt-optimization](prompt-optimization/) `ext-eval-matrix/` |
| Model output that must match a schema, with one retry | [agent-agentcore](agent-agentcore/) `ext-sdk-lambda/`; [llm-probes](llm-probes/) `ext-structured-output/` |
| Stored text (comments, names, abstracts) that carries instructions aimed at the model; check that an answer's cited ids came from the data | [dashboard-chat](dashboard-chat/) `ext-guardrails-redteam/` |
| An agent built with Pydantic AI or Strands that answers one question inside a Lambda function, stopped by a cap on model calls and on time | [agent-agentcore](agent-agentcore/) `ext-sdk-lambda/` |
| A chat that runs safe SQL on Athena | [dashboard-chat](dashboard-chat/) `ext-athena-engine/` |
| An alarm when a change to your table takes too long to show up in lake queries | [cdc-to-lake](cdc-to-lake/) `ext-lag-alarm/` |
| Two writers at once: one wins, each event counted once | [concurrency-correctness](concurrency-correctness/) |
| Each user sees only their own history | [llm-state-dynamodb](llm-state-dynamodb/) |

## Recipes by design item

Start here when your design names the part. Each row points to the folder that shows that part built, tested and
run once.

| Design item | Recipe and folder |
|---|---|
| Kinesis data stream with a Lambda consumer | [streaming-ingestion](streaming-ingestion/) |
| SQS queue in front of a Lambda function, with a dead-letter queue | [streaming-ingestion](streaming-ingestion/) `ext-queue-ingest/` |
| EventBridge schedule that calls a Lambda function to fetch a partner's files | [streaming-ingestion](streaming-ingestion/) `ext-source-poller/` |
| SNS topic that fans out to several consumers | [streaming-ingestion](streaming-ingestion/) `ext-fan-out/` |
| Counts per zone in 5-minute windows from the stream, with late updates counted in the right window | [streaming-ingestion](streaming-ingestion/) `ext-windowed-aggregates/` |
| DynamoDB table keyed by the reads the app makes | [dynamodb](dynamodb/) |
| Second key on a DynamoDB table; writes that change two tables together | [dynamodb](dynamodb/) `ext-riders-and-drivers/` |
| DynamoDB conditional write so two clients cannot both win | [concurrency-correctness](concurrency-correctness/) |
| DynamoDB table of request ids so a retried write applies once | [concurrency-correctness](concurrency-correctness/) `ext-idempotent-retry/` |
| DynamoDB table for nearby lookups (drivers near a point, nearest stations) | [dynamodb](dynamodb/) `ext-nearby/` |
| Lambda function behind a function URL as the API; its logs and metrics; a redeploy | [lambda-dynamodb](lambda-dynamodb/); [lambda-dynamodb](lambda-dynamodb/) `ext-metrics/`; [lambda-dynamodb](lambda-dynamodb/) `ext-redeploy/` |
| Read-only role for a Lambda function (least privilege) | [lambda-dynamodb](lambda-dynamodb/); [dashboard-chat](dashboard-chat/) `ext-athena-engine/` |
| Measured response time of the Lambda function API (p95, p99, first call) | [lambda-dynamodb](lambda-dynamodb/) `ext-read-path/` |
| Dashboard page that shows how old its numbers are | [lambda-dynamodb](lambda-dynamodb/) `ext-dashboard-page/` |
| DynamoDB Streams to the lake (change data capture) | [cdc-to-lake](cdc-to-lake/) |
| Iceberg table merged on a schedule with Athena `MERGE INTO` | [cdc-to-lake](cdc-to-lake/) `ext-scheduled-merge/` |
| Lambda function called by an EventBridge schedule that runs Athena statements (merge, compaction) | [cdc-to-lake](cdc-to-lake/) `ext-scheduled-merge/`; [cdc-to-lake](cdc-to-lake/) `ext-maintenance/` |
| Compaction job for small files; snapshot expiry | [cdc-to-lake](cdc-to-lake/) `ext-maintenance/` |
| CloudWatch alarm on late or missing data in the lake | [cdc-to-lake](cdc-to-lake/) `ext-lag-alarm/` |
| Rollback of a bad load, or a schema change, on an Iceberg table | [cdc-to-lake](cdc-to-lake/) `ext-rollback-or-schema/` |
| S3 landing bucket and an S3 event that starts a check of each file; bad rows set aside | [s3-event-etl](s3-event-etl/) |
| Glue job that loads files into an Iceberg table | [s3-event-etl](s3-event-etl/) |
| One-off load of history (CTAS, DynamoDB import or batch writes) | [project-skeleton](project-skeleton/) `ext-backfill/` |
| Nightly export of a DynamoDB table to S3 for reports | [dynamodb](dynamodb/) `ext-nightly-report/` |
| Lake table layout (Hive or Iceberg, with or without partitions) | [lake-layout-experiment](lake-layout-experiment/) |
| DuckDB in a Lambda function instead of Athena | [lake-layout-experiment](lake-layout-experiment/) |
| Athena workgroup with a limit on Data scanned | [dashboard-chat](dashboard-chat/) `ext-athena-engine/` |
| First end-to-end slice of the system, per project shape | [project-skeleton](project-skeleton/) |
| Simulated events with known faults, replayed into a stream, queue or API | [simulated-runs](simulated-runs/) |
| Cost script, inventory, tags, teardown | [cost-and-teardown](cost-and-teardown/) |
| AWS Budgets alert and CloudWatch alarms for a Lambda function; SNS topic for alarm email; CloudWatch dashboard | [limits-and-alarms](limits-and-alarms/) |
| Cap on an agent's model and tool calls | [limits-and-alarms](limits-and-alarms/) `ext-runaway-loop/` |
| Model call through the course LLM gateway | [llm-gateway](llm-gateway/) |
| Check which features a model endpoint supports before designing on it | [llm-probes](llm-probes/); [llm-probes](llm-probes/) `ext-structured-output/`; [llm-probes](llm-probes/) `ext-tool-calls/`; [llm-probes](llm-probes/) `ext-streaming/`; [llm-probes](llm-probes/) `ext-prompt-cache/`; [llm-probes](llm-probes/) `ext-embeddings/`; [llm-probes](llm-probes/) `ext-reply-control/` |
| Agent with tools on Lambda (Pydantic AI or Strands); the same agent on AgentCore | [agent-agentcore](agent-agentcore/) `ext-sdk-lambda/`; [agent-agentcore](agent-agentcore/) |
| Chat over your tables (the model writes SQL, code checks it) | [dashboard-chat](dashboard-chat/); [dashboard-chat](dashboard-chat/) `ext-athena-engine/` |
| Chat as a web page | [dashboard-chat](dashboard-chat/) `ext-shiny-app/` |
| Guardrails on a chat: checks on the question and the reply, prompt injection, a log of attack attempts | [dashboard-chat](dashboard-chat/) `ext-guardrails-redteam/` |
| CloudWatch alarm on a chat's errors, slow answers or model cost | [dashboard-chat](dashboard-chat/) `ext-trace-alarms/` |
| Thumbs up or down on a chat answer | [dashboard-chat](dashboard-chat/) `ext-feedback/` |
| Eval of the model's answers (cases, scores per model and prompt, a version that uses no model) | [prompt-optimization](prompt-optimization/) `ext-eval-matrix/` |
| Prompt tuning against the eval | [prompt-optimization](prompt-optimization/); [prompt-optimization](prompt-optimization/) `ext-gepa-direct/` |
| Search with keywords and embeddings, with an eval; filters | [hybrid-retrieval-eval](hybrid-retrieval-eval/); [hybrid-retrieval-eval](hybrid-retrieval-eval/) `ext-filters/` |
| DynamoDB table for chat history with an expiry (TTL); answer cache; traces of model calls | [llm-state-dynamodb](llm-state-dynamodb/); [llm-state-dynamodb](llm-state-dynamodb/) `ext-answer-cache/`; [llm-state-dynamodb](llm-state-dynamodb/) `ext-traces/`; [dashboard-chat](dashboard-chat/) `ext-answer-cache/` |
| Router: a small model labels each request and code picks the path; eval of the labels | [model-routing](model-routing/); [model-routing](model-routing/) `ext-eval/`; [hybrid-retrieval-eval](hybrid-retrieval-eval/) `ext-model-routing/` |
| Prompt chain, parallel calls, evaluator loop | [workflow-patterns](workflow-patterns/) |
| MCP server over your tables; a write behind a person's confirmation | [mcp-server-minimal](mcp-server-minimal/); [mcp-server-minimal](mcp-server-minimal/) `ext-confirmed-write/` |
| OpenSearch index updated from a DynamoDB table | [zero-etl-search](zero-etl-search/); [zero-etl-search](zero-etl-search/) `ext-zero-etl/` |
| Embeddings updated when a table item changes (SQS queue and Lambda function, with a dead-letter queue) | [zero-etl-search](zero-etl-search/) `ext-embeddings/` |
| Vector search inside DynamoDB | [dynamodb](dynamodb/) `ext-vector-search/` |
| Your own gateway in front of a provider key | [llm-gateway](llm-gateway/) `ext-deploy/` |

## Where recipe parts go in your repository

A recipe has the folders your team repository has: `src/`, `scripts/`, `sim/`, `features/`, `tests/`, `evidence/`
(your repository also has `docs/`). So a part of a recipe goes to your folder of the same name. Using a recipe has
two steps.

1. **Try the recipe where it is.** In your clone of this repository, in the recipe's folder, unchanged: run
   `uv run pytest -q`, then the README's "Run it". Trying a recipe needs no copy in your repository.
2. **Take the parts you need into your own folders of the same names**, not into a copy of the recipe's folders
   inside your repository. Do this also when you take a whole recipe. Take the files a part imports as well: an
   extension's README lists its files and says what its scripts also import. The table says what to change after
   the move.

| Part of a recipe | Where it is in the recipe | Where it goes in your repository | What to change after the move |
|---|---|---|---|
| Code of the system: handlers, consumers, pages, agents, queries, the libraries they import | `src/` | `src/` | the names that are the recipe's own (tables, streams, fields). The imports work unchanged when pytest's `pythonpath` in your `pyproject.toml` names `src`, `scripts`, `sim` and `.`, as the recipe's does |
| Scripts that create resources or start a run | `scripts/` | `scripts/`, one script for each service | your names for the resources; the paths a `Dockerfile` or a shell script names (`COPY`, `CMD`, `-f`) |
| Clean-up | `scripts/clean_up.py` or `scripts/clean_up.sh`; an extension's own is `scripts/clean_up_<extension>.py`; `scripts/teardown.sh` starts the recipe's | `scripts/`, each started as one step of your `scripts/teardown.sh` | the names it deletes; after it runs, list what is left |
| Generators, simulated data and stand-ins | `sim/` | `sim/` | your events and fields |
| Scenarios | `features/*.feature`, `features/steps/`, `features/environment.py`, `features/support.py` | `features/`, `features/steps/` | the tags: `@R20` in a recipe is the recipe's own requirement. Tag each scenario with your requirement IDs from `docs/requirements.md`; your repository's `tools/check_trace.py` reports a tag it does not find there. One feature file can hold the scenarios of several extensions: take the scenarios of your part and the steps they use |
| Tests | `tests/` | `tests/` | nothing, when the files they import came with them; keep every test of a part you took |
| Evals of a model's answers | `evals/` | `evals/` | your cases |
| Captured runs | `evidence/` | not copied: what your own run returned goes to your `evidence/` | nothing |
| Requirements and decisions | the recipe's README | `docs/requirements.md` and `docs/design.md`, in your own words | your job stories, IDs and numbers |
| Packages | `pyproject.toml` | your `pyproject.toml`, then `uv lock` | take the higher version where two recipes differ; keep `[build-system]` if the recipe's `pyproject.toml` has it (its `src/` holds a package, such as `src/skeleton/` or `src/rides/`) |
| `README.md`, `recipe.toml`, `uv.lock`, `ext-<name>/README.md` | the recipe folder | not copied | nothing |

After the move, run the tests you took in your repository (`uv run pytest -q`, `uv run behave`) before anything runs
in AWS. A recipe passes its tests in its own folder; in yours, the moved files are yours to check.

What to watch when files from a recipe meet yours:

- **The same file from two recipes.** The shared helpers (`scripts/tags.py`, `scripts/lake.py`, `sim/replay.py`,
  `src/rides/events.py`) are the same file in every recipe that has them: keep one copy. A file of that name already
  in your repository can differ from the recipes': compare the two before you replace yours.
- **The same name, different files.** Many recipes have a `scripts/run.py`, `src/handler.py`, `src/config.py`,
  `scripts/config.py` or `scripts/clean_up.py`, and you may have your own. Rename the recipe's file when you take it,
  and everything that names it: the imports, the file name in a Lambda zip and its `Handler` setting, and the paths
  in `features/support.py`. Or merge the two by hand. Do not overwrite a file of yours.
- **A run that cleans up when it ends.** Some runs finish by calling the recipe's whole clean-up unless you pass
  `--keep` (the runs of `streaming-ingestion` and `concurrency-correctness`, for example). That clean-up deletes
  every name of the recipe under `$PREFIX`. In your project, where your own stream or table has that prefix, pass
  `--keep`, or cut the clean-up you take down to the part you took.

## Using more than one recipe

Most projects take parts from several recipes: ingestion from one, a table design from another, a page from a third.
Each recipe was written and tested on its own, so every join between two of them is yours to check.

1. **Pick each part by need.** "Recipes by problem" and "Recipes by design item" name the folder for each need. Often
   it is an extension inside another recipe.
2. **Try each recipe on its own first, in its folder of your clone, under its own prefix** (`PREFIX=t07-ingest`,
   `PREFIX=t07-chat`), and clean it up under that prefix. A recipe's clean-up deletes by name under `$PREFIX` or by the recipe's ledger
   (`state/ledger.jsonl`, one line for each resource its scripts created), so it leaves another prefix alone.
   **In your project, run every part under one `PREFIX`, with your own names for your resources.** Unchanged, some
   recipes use the same name after the prefix: `project-skeleton` and `lambda-dynamodb` both make a function
   `$PREFIX-api` and its role, and `project-skeleton` and `streaming-ingestion` both make a stream and a table
   `$PREFIX-updates`. Rename one of each pair before both run under one prefix. Two kinds of sharing are intended:
   the lake recipes share one bucket, `$PREFIX-lake-<account>`, its workgroups and the run log, as their READMEs
   say, and `lambda-dynamodb` uses the tables of `dynamodb`, which it needs under its own `PREFIX`, made with
   `KEEP=1`.
3. **Put what you take into your existing repository structure**, not into a copy of the recipe's folders: code in
   `src/`, deploy and teardown scripts in `scripts/`, simulated data in `sim/`, scenarios in `features/`, tests in
   `tests/`. "Where recipe parts go in your repository" (the section before this one) has the table and what to
   change after the move. Each extension README has "Copy and test in your project" (which files the part needs).
   Each recipe README has "Adapt it" (where your fields, keys and data go). Change the names and the data to your
   own.
4. **Use one uv project: your repository's.** Add the packages each part needs to your `pyproject.toml` (the
   recipe's `pyproject.toml` lists them). Where two recipes differ, take the higher version (`agent-agentcore` pins
   `duckdb==2.0.0`; others ask for `>=1.1`, `>=1.4` or `>=2.0.0`). Give pytest the `pythonpath` the recipes use
   (`src`, `scripts`, `sim`, `.`; a recipe's `[tool.pytest.ini_options]` has the line). Then run `uv lock` and every
   test you took.
5. **Before you join two parts, check what each relied on.** An example: the consumer of `streaming-ingestion` (`src/consumer.py`)
   can safely run twice on the same record, because its one write carries the condition `attribute_not_exists`: the
   second run stores nothing. Add a second write after it (a daily total, a "current" item), and a retry after a
   failure between the two skips the second write: the record is stored as seen and never counted. Write the marker
   and the total in one transaction, as `streaming-ingestion/ext-windowed-aggregates` and
   `concurrency-correctness/ext-idempotent-retry` do.
6. **Keep the tests of the parts you took, and add one for each join**: the case that crosses the two parts (a record
   delivered twice, a late one, a refused call). Run `uv run pytest -q` offline before anything runs in AWS.
7. **Plan one teardown for every part: your `scripts/teardown.sh`.** `cost-and-teardown` shows one: it lists what
   is running (`scripts/inventory.py`) and runs every clean-up from a steps file (`scripts/teardown.toml`, one entry
   per clean-up). One run covers one prefix and its ledger, so run it once for each prefix you used; its README shows
   how to set another prefix and ledger. List what is running after the clean-up: a finished clean-up command alone
   does not show that everything is gone.

## Before you start

- **Clone.** On your laptop or in CloudShell, run `git clone https://github.com/cpsc436c-2026w1/recipes` and `cd`
  into the recipe folder you need (short link to the repository: ilm.wiki/436c/recipes).
- **Account and region.** Run AWS steps from a **sandbox terminal**, in `ca-central-1`. A sandbox terminal is a
  terminal signed in to your team sandbox: AWS CloudShell, or your laptop after sign-in. CloudShell, opened in your
  sandbox, is signed in already and has the AWS CLI and Python. On your laptop, sign in first (`aws sso login`, or
  the sign-in your team uses). Either way, check the account before a live command: `aws sts get-caller-identity`.
- **uv.** Install [uv](https://docs.astral.sh/uv/). It installs Python and each recipe's packages.
- **Try first, read after.** `uv run pytest -q` and `DRY=1` show what a recipe does before it touches your account.

## Packages

The table lists the packages the recipes use, their purposes and the recipes where they appear. Each recipe folder is a uv project with a `pyproject.toml` that lists its dependencies and a lock file, `uv.lock`. Run the commands in the table inside a recipe folder. The recipes' own READMEs explain each package's use.

| Package or file | What recipes use it for | Recipes |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) and [`pyproject.toml`](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/) | `uv sync` installs the dependency versions recorded in `uv.lock`. `uv run` runs tests and scenarios with commands such as `uv run pytest -q` and `uv run behave`. | every recipe |
| [boto3](https://docs.aws.amazon.com/boto3/latest/) | AWS calls in the scripts and clean-up; see each recipe's README for details | the recipes with an AWS part, listed under their "AWS permissions" |
| [moto](https://docs.getmoto.org/en/latest/) | a stand-in for AWS in the offline tests | the recipes with an AWS part |
| [Pydantic](https://pydantic.dev/docs/validation/latest/get-started/) | the event models every line is validated against; typed settings and typed model output in agent-agentcore | agent-agentcore, cdc-to-lake, cost-and-teardown, lambda-dynamodb, s3-event-etl, simulated-runs, streaming-ingestion |
| [HTTPX](https://www.python-httpx.org/) | HTTP calls to the course LLM gateway and to other model endpoints | agent-agentcore, dashboard-chat, hybrid-retrieval-eval, llm-gateway, llm-probes, model-routing, workflow-patterns, zero-etl-search |
| [DuckDB](https://duckdb.org/docs/2.0/clients/python/overview.html) | SQL over local files in the offline runs; in lake-layout-experiment and agent-agentcore (`ext-sdk-lambda/`) also the engine inside a Lambda function | agent-agentcore, cdc-to-lake, dashboard-chat, lake-layout-experiment, lambda-dynamodb, mcp-server-minimal, project-skeleton, prompt-optimization, s3-event-etl, simulated-runs |
| [pytest](https://docs.pytest.org/en/stable/) | offline tests; run `uv run pytest -q` inside a recipe folder | every recipe |
| [behave](https://behave.readthedocs.io/en/latest/) | scenarios that check the requirements in the recipe's Requirements section; run `uv run behave` inside a recipe folder | every recipe with a Requirements section |
| [DSPy](https://dspy.ai/) and [GEPA](https://github.com/gepa-ai/gepa) | prompt optimization; see the recipe's README for each package's role | prompt-optimization |
| [SciPy](https://scipy.org/) and [NumPy](https://numpy.org/) | the exact McNemar test and the stratified bootstrap of the eval matrix | prompt-optimization; NumPy also in hybrid-retrieval-eval (vector math for the embeddings) |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | a Model Context Protocol (MCP) server and a client that connects to the server | agent-agentcore, mcp-server-minimal |
| [querychat](https://posit-dev.github.io/querychat/) and [Shiny for Python](https://shiny.posit.co/py/), with [chatlas](https://posit-dev.github.io/chatlas/) and [pandas](https://pandas.pydata.org/) | a chat web page over a data table (the `app` dependency group); see the recipe's README for each package's role | dashboard-chat (`ext-shiny-app/`) |
| [opensearch-py](https://docs.opensearch.org/latest/clients/python-low-level/) | signed requests to an OpenSearch Serverless collection; see the recipes' READMEs for details | hybrid-retrieval-eval, zero-etl-search |
| [PyIceberg](https://py.iceberg.apache.org/) | rollback of the Iceberg table and changes to its schema | cdc-to-lake |
| [PyArrow](https://arrow.apache.org/docs/python/) | reading and writing Parquet files | cdc-to-lake, project-skeleton |
| [sqlglot](https://sqlglot.com/) | parsing SQL that a model wrote, so that app code can check it before it runs | agent-agentcore, dashboard-chat |
| [OpenAI Python library](https://github.com/openai/openai-python) | the client for the course LLM gateway, which speaks the OpenAI chat format | project-skeleton (`rep-genai-first/`); agent-agentcore, through the `[openai]` extras of Strands and Pydantic AI |
| [Strands Agents](https://strandsagents.com/) | the agent loop, its hooks (caps, approval before a write) and its tools | agent-agentcore |
| [Pydantic AI](https://pydantic.dev/docs/ai/overview/) | the same agent built with a second framework, with typed output | agent-agentcore (`ext-sdk-lambda/`) |
| [Inspect](https://inspect.aisi.org.uk/) | the eval of the whole agent: a task, a solver and a scorer in code (`agent-client-protocol` is pinned for it) | agent-agentcore |
| [Logfire](https://pydantic.dev/docs/logfire/get-started/) | traces of the agent, sent only when `LOGFIRE_ENABLED=true` | agent-agentcore |
| [pydantic-settings](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/) | settings read from the environment | agent-agentcore, workflow-patterns |
| [Playwright](https://playwright.dev/python/) | opening a page in a browser, in the scenarios tagged `@browser`; skipped when Chromium is not installed | dashboard-chat, lambda-dynamodb |
| [marimo](https://marimo.io/) | the search demo notebook | zero-etl-search (`demo/`) |
| [PyYAML](https://pyyaml.org/) | reading YAML files: eval cases, stub data, a pipeline definition | prompt-optimization, zero-etl-search |
| [uvicorn](https://uvicorn.dev/) | running the HTTP server | llm-gateway (`ext-deploy/`), mcp-server-minimal |
| [tzdata](https://pypi.org/project/tzdata/) | time zone data for Python's `zoneinfo` where the system has none (simulated-runs uses it; the other three declare it) | cost-and-teardown, lambda-dynamodb, s3-event-etl, simulated-runs |

### Worth looking into

The recipes do not use these packages, and no recipe needs them. They are alternatives to compare when a project grows
past a recipe.

| Package | What it is |
|---|---|
| [Pydantic Evals](https://pydantic.dev/docs/ai/evals/evals/) | an evaluation library from the Pydantic project |
| [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/) | a Python framework for agents that hand work to each other and call tools |
| [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) | agents and workflows written as a graph of steps with saved state |
| [Agent Development Kit (ADK)](https://adk.dev/) | Google's framework for building and deploying agents |
| [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview) | Claude Code's agent loop and tools in a library |
