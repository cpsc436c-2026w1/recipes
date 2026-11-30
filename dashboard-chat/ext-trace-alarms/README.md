# Trace analysis and alarms

This recipe serves the extension "Trace analysis and alarms". It builds on the main scenario. Read the recipe README first.

## Files of this extension

This folder holds only this README. The files of the extension are in the recipe's folders:

| File | What it is |
|---|---|
| `src/spans.py` | the spans of one answer, and where they are written: a JSON Lines file, or the DynamoDB table `$PREFIX-chat-spans` |
| `src/alarms.py` | the four metrics of a request and the three CloudWatch alarms with their SNS topic |
| `scripts/trace_run.py` | the run, from your terminal: answers the questions, writes spans and metrics and, on AWS, creates the alarms |
| `scripts/analyze.py` | the analysis, from your terminal: the spans in DuckDB, four tables |
| `features/trace_alarms.feature`, `features/steps/extension_steps.py` | the scenarios of R100 to R104 and their steps (the steps file also holds those of the answer cache and of the guardrails) |
| `tests/test_extensions.py`, `tests/test_aws.py` | the offline tests of the spans, the metrics and the alarms (both files also hold tests of other parts) |

Its scripts also import `scripts/run.py` and `scripts/infra.py` of the main scenario and, in `src/`, `chat.py`,
`config.py`, `data.py`, `engine.py`, `model.py`, `prompts.py`, `sqlcheck.py` and `traces.py`; the run reads the
questions of `sim/questions.txt` and the stub replies of `sim/stub_replies.json`.

Its scenarios also need `features/environment.py` (it sets the import path) and `features/support.py` (the steps import it): take both, and keep only the steps your scenarios use.

## What it changes in the main scenario

Step 7 writes spans, records of requests and their calls, and metrics. It creates alarms and analyzes spans:

1. `src/spans.py` turns one answer into linked spans, records of the request and its calls, in the DynamoDB table `$PREFIX-chat-spans`: the request span
   `0000`, then one span per model call and per tool call (`0001`, `0002`, ...), each with `parent_id = 0000`,
   its start, duration, status, tokens and cost. One Query by `trace_id` returns the whole request in order of
   `span_id`.
2. `src/alarms.py` sends four metrics per request to CloudWatch (namespace `$PREFIX/dashboard-chat`): Requests,
   Errors, LatencyMs, CostCAD.
3. `src/alarms.py` creates three alarms that notify the Amazon Simple Notification Service (SNS) topic `$PREFIX-chat-alarms`.
4. `scripts/analyze.py` loads the spans into DuckDB and answers the questions you ask when the chat is slow or expensive.

## Decisions

| Decision | What we chose | Why | Constraint or best practice (source) |
|---|---|---|---|
| Span table key (R100) | Partition key `trace_id` (the request id), sort key `span_id` | One request is one partition: a single Query reads every call in order | L12–L13 (DynamoDB keys); GENOPS03-BP02 (tracing for agents and RAG) |
| What a span holds (R100) | Kind, name, start and duration in ms, status, tokens, cost; the SQL for a tool call | The time and money recorded per call show which calls contribute to a slow or costly answer | GENOPS02-BP02 (monitor model metrics); AI Engineering ch. 10 (monitoring and observability) |
| Errors alarm (R102) | 3 or more failed questions in 5 minutes (assumed threshold) | One failure is noise; several within five minutes point to an outage of the gateway or the app | GENOPS02-BP01 (monitor all application layers) |
| Slow answers alarm (R102) | 90th percentile of 15 s or more in 3 periods of 5 minutes running (assumed threshold) | A percentile shows the slow answers that an average hides | GENOPS02-BP02; L16 (latency) |
| Daily cost alarm (R102) | 0.25 CAD or more in 24 hours (assumed threshold) | The alarm can notify you about a runaway loop within the same day | Course constraint (per-key budget, sandbox budgets) |
| No traffic (R102) | `TreatMissingData = notBreaching` | A period with no data counts as within the threshold | Course choice |
| Analysis (R104) | Spans into DuckDB, SQL over them | The course's tool for questions over records; a Scan is fine for a demo's few hundred items | L15; course choice |

## Requirements

The form in brackets and the scenarios are explained in the recipe README, [Requirements](../README.md#requirements).
The scenarios are in `features/trace_alarms.feature`.

- **R100** (optional) Where `ext-trace-alarms` is used, the recipe shall write, for each question, one request span
  `0000` and one span per model call and per tool call with `parent_id` `0000`.
- **R101** (optional) Where `ext-trace-alarms` is used with `--target aws`, the recipe shall send four metrics per
  question (`Requests`, `Errors`, `LatencyMs`, `CostCAD`) to the CloudWatch namespace `$PREFIX/dashboard-chat`.
- **R102** (optional) Where `ext-trace-alarms` is used with `--target aws`, the recipe shall create three alarms
  that notify the SNS topic `$PREFIX-chat-alarms`: 3 or more errors in 5 minutes, a 90th percentile answer time of
  15 s or more in 3 periods of 5 minutes, 0.25 CAD or more in 24 hours.
- **R103** (complex) Where `ext-trace-alarms` is used, if a span write or a metric call fails, then the recipe shall
  print the failure and return the answer as it is.
- **R104** (complex) Where `ext-trace-alarms` is used, when `scripts/analyze.py` runs, the recipe shall print four tables
  from the spans: per request, time by kind of call, calls per request, slowest requests.

## Copy and test in your project

1. Start with the [main scenario of dashboard-chat](../README.md). This extension builds on its run, its chat and its traces and on its own files: [Files of this extension](#files-of-this-extension) names them. Try it first in your clone, in the recipe folder as it is. Then copy each file you take into your folder of the same name (`src/`, `scripts/`, `sim/`, `features/`, `tests/`), not into a copy of the recipe's folders: the imports work unchanged once your `pyproject.toml` has the recipe's pytest `pythonpath`, and [Where recipe parts go in your repository](../../README.md#where-recipe-parts-go-in-your-repository) says what else to change (the names of your resources, and any file whose name you already use).
2. Reuse the CLI's trace table. The AWS path adds CloudWatch metrics and three alarms with an SNS topic.
3. Preserve the request ID when adding spans through `src/spans.py`. Adapt alarm thresholds in `src/alarms.py` and check a request with a known model-call count. Run the offline check below on the original fixture before changing your inputs.

## Run it

```bash
uv run python scripts/trace_run.py --target local --model stub     # spans in evidence/spans.jsonl
uv run python scripts/analyze.py
PREFIX=recipe-yourname uv run python scripts/trace_run.py --target aws --email you@example.com
PREFIX=recipe-yourname uv run python scripts/analyze.py --target aws
```

SNS sends a confirmation link to the email address; alarms reach you only after you click it.

## What you should see

Check `evidence/trace-stub.txt` for one line per request with its number of calls, then four tables. In the stub run,
in the stub run: an answered question has 3 calls (model, tool, model), and a question the model declines has 1. The
`calls per request` table counts both. In the stub run, the tool call (DuckDB) took most of the time. With the
gateway, the model calls do, which is the first thing the table shows you: in a real run with `--target aws`
(2026-11-12, [`evidence/trace-aws.txt`](../evidence/trace-aws.txt)), model calls took 99.3% of the time.

```
time by kind of call
│ kind       │ calls │ total_ms │ pct  │
│ tool_call  │     5 │     ...  │ ...  │
│ model_call │    11 │     ...  │ ...  │
```

## Cost

Three alarms at 0.10 USD per alarm-month and four custom metrics at 0.30 USD per metric-month; the same price list
gives an account its first 10 alarms and first 10 custom metrics of a month at no charge (AWS bulk price list,
ca-central-1).
That a short demo pays only a part of a month for each is assumed, not read in the price list.
`scripts/clean_up.py` deletes the alarms and the topic. A CloudWatch metric cannot be deleted. It expires 15 months after
its last data point,
so stop sending data when you are done.

## Adapt it

Set the thresholds in `THRESHOLDS` (`src/alarms.py`) from a week of your own traces: run `scripts/analyze.py`, read the p90, and
put the alarm above it. Add a span kind for any other call your app makes (a retrieval, a second model).
