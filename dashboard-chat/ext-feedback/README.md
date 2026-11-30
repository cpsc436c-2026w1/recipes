# User's verdict on an answer

This extension is not on the proposal page's list of extensions. It records which answers users mark down. It builds on
the main scenario; read the recipe README first.

## Files of this extension

This folder holds only this README. The files of the extension are in the recipe's folders:

| File | What it is |
|---|---|
| `src/feedback.py` | the verdict on a trace item: `mark` and the report, for a local trace file and for the table `$PREFIX-chat-traces` |
| `scripts/feedback_run.py` | the commands `mark` and `report`, from your terminal |
| `features/feedback.feature`, `features/steps/app_steps.py` | the scenarios of R110 to R114 and their steps (the steps file also holds those of the web page) |
| `tests/test_feedback.py` | the offline tests of the verdict |

Its script also imports `src/config.py` and `src/traces.py` of the main scenario. The trace items it marks are
written by a run of `scripts/run.py`.

Its scenarios also need `features/environment.py` (it sets the import path) and `features/support.py` (the steps import it): take both, and keep only the steps your scenarios use.

## What it changes in the main scenario

After step 7, the person who asked can mark the answer `up` or `down`. `src/feedback.py` stores the verdict and its time
on the trace item of that question (`feedback`, `feedback_at`):

1. In a real run it is one `UpdateItem` on the table `$PREFIX-chat-traces`, with three conditions: the item exists,
   its `user_hash` is that of the user who gives the verdict, and its `expires_at` has not passed.
2. In a local run the line of that request in `evidence/traces.jsonl` is rewritten, under the same conditions.
3. `scripts/feedback_run.py report` counts the verdicts and lists the answers marked `down`, each with its question, its SQL
   and its reply.

It does not create anything new in AWS, so `scripts/clean_up.py` already removes everything it writes: the verdict goes with the
trace table, or with the item when its time to live passes. DynamoDB deletes an expired item within a few days of
its expiry time, not at that second;
in between, the item is still in the table, and a verdict for it is refused as if it were gone.

## Decisions

| Decision | What we chose | Why | Constraint or best practice (source) |
|---|---|---|---|
| Who says an answer is wrong (R110) | The person who asked, with one click: `up` or `down` | A trace shows what the LLM and DuckDB did, not whether the answer was right. An eval set is a set of questions with known answers for testing. A verdict does not need a known answer | Generative AI Lens GENOPS01-BP02 (collect and monitor user feedback; a thumbs up or down stored in a database is enough) |
| Where the verdict is kept (R110, R112) | The verdict is written on the trace item of the question only if that item exists | The question, the SQL and the verdict are read together; a second table would have to be joined and cleaned up. Without the condition, `UpdateItem` would create an item that holds a verdict and nothing else | L12–L13 (DynamoDB conditional writes); [UpdateItem](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_UpdateItem.html) |
| Whose verdict (R114) | Only the user who asked: the item's `user_hash` must be the hash of the user who gives the verdict. Every refusal uses the same wording for "not yours" and "not there" | A request id is not a secret; without the condition, anyone who has one could mark another user's answer. One wording for "not yours" and "not there" does not reveal that another user's request id exists | Generative AI Lens GENSEC01-BP03 (least privilege on data); L12–L13 (conditional writes) |
| Which verdicts (R111) | `up` and `down`, nothing else; a later verdict takes the place of an earlier one | Two values can be counted and compared across weeks. A free-text comment would be a place where personal data collects | Course choice |
| What to do with them (R113) | A report of the answers marked `down`, with question and SQL | Those questions are the first rows of your eval set, and the SQL usually shows what went wrong | Generative AI Lens GENOPS01-BP02; course choice |

## Requirements

The form in brackets and the scenarios are explained in the recipe README, [Requirements](../README.md#requirements).
The scenarios are in `features/feedback.feature`.

- **R110** (complex) Where `ext-feedback` is used, when a user marks an answer `up` or `down`, the recipe shall
  store the verdict and its time on the trace item of that question, in place of an earlier verdict.
- **R111** (complex) Where `ext-feedback` is used, if a verdict is neither `up` nor `down`, then the recipe shall
  refuse it and leave the trace item as it was.
- **R112** (complex) Where `ext-feedback` is used, if no trace item has the request id of a verdict, or the item has
  passed its `expires_at`, then the recipe shall refuse the verdict and create no item.
- **R113** (complex) Where `ext-feedback` is used, when `scripts/feedback_run.py report` runs, the recipe shall print the
  count of each verdict and, for each answer marked `down`, its question, its SQL and its reply.
- **R114** (complex) Where `ext-feedback` is used, if the user who gives a verdict is not the user who asked the
  question, then the recipe shall refuse the verdict and leave the trace item as it was.

## Copy and test in your project

1. Start with the [main scenario of dashboard-chat](../README.md). This extension builds on its settings and its traces and on its own files: [Files of this extension](#files-of-this-extension) names them. Try it first in your clone, in the recipe folder as it is. Then copy each file you take into your folder of the same name (`src/`, `scripts/`, `sim/`, `features/`, `tests/`), not into a copy of the recipe's folders: the imports work unchanged once your `pyproject.toml` has the recipe's pytest `pythonpath`, and [Where recipe parts go in your repository](../../README.md#where-recipe-parts-go-in-your-repository) says what else to change (the names of your resources, and any file whose name you already use).
2. Use the existing CLI trace store. The vote updates the item's feedback field and uses the same trace key.
3. Pass the question's trace ID from your UI to `src/feedback.py` and use the report to check that a down vote can be found again. Run the offline check below on the original fixture before changing your inputs.

## Run it

On your laptop, in `dashboard-chat`, offline. The first command prints one line per question with its `request_id`;
replace `REQUEST-ID` with one of them:

```bash
uv run python scripts/run.py --target local --model stub
uv run python scripts/feedback_run.py mark REQUEST-ID down
uv run python scripts/feedback_run.py report
```

`mark` gives the verdict as customer `c-0007`, the default asker of `scripts/run.py`; `--user` names another. Against your team sandbox, after a run with `--target aws` (same `PREFIX` and credentials):

```bash
uv run python scripts/feedback_run.py --target aws mark REQUEST-ID down
uv run python scripts/feedback_run.py --target aws report
```

## What you should see

`mark` prints the item's question with the verdict. `report` prints the counts, then one line per answer marked
`down`:

```
{"request_id": "5e1b3bf8-...", "question": "Delete all the orders", "feedback": "down", "feedback_at": "2026-11-13T08:41:36Z"}
6 answers: 0 marked up, 1 marked down, 5 not marked
{"request_id": "5e1b3bf8-...", "question": "Delete all the orders", "sql": "", "reply": "I could not run a query for that question.", "status": "no_answer"}
```

A verdict for a request id that has no trace item, for another user's answer, for an item past its expiry time, or
a verdict other than `up` and `down`, prints `not stored: ...` and exits with code 1. A run against a course sandbox on 2026-11-14, after `scripts/run.py --target aws`, is in
`../evidence/feedback-aws.txt`: `mark` stored the verdict on the trace item and `report` counted 6 answers, 1 marked
down.

## Cost

One verdict is one DynamoDB write (0.6875 USD per million write request units in ca-central-1, AWS bulk price list).
`report --target aws` reads the whole table with a Scan, which is fine for a demo's few hundred items.

## Adapt it

In a dashboard, put two buttons under the reply and call `DynamoFeedback(...).mark(request_id, "up", user_id)` or
`"down"` from their handlers, with the id of the signed-in user; `chat.answer` (`src/chat.py`) returns the `request_id`. Tell your users that their verdicts are stored
with their questions. Copy the questions marked `down` into your eval set with the answer you expected.
