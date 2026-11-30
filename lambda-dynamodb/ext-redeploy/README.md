# Redeploy a changed handler

Extension of the [lambda-dynamodb recipe](../README.md). After you change `src/handler.py` (a new action, a new
condition), the extension puts the new code into the Lambda function created by `scripts/run.sh` and calls the function once.

## Files of this extension

This folder holds only this README. The files of the extension are in the recipe's folders:

| File | What it is |
|---|---|
| `scripts/run_redeploy.sh` | the run, from your terminal: zips `src/handler.py`, replaces the function's code (or creates the function) and calls it once |
| `features/extensions.feature`, `features/steps/script_steps.py` | the scenarios of R80 to R82 and their steps (the feature also holds those of metrics, the step file those of the main scenario) |
| `tests/test_dry_run.py` | the offline test of the dry run's commands (the file also holds the main scenario's tests) |

Its script also reads `scripts/lib.sh` and packages `src/handler.py`, both of the main scenario.

Its scenarios also need `features/environment.py` (it sets the import path) and `features/support.py` (the steps import it): take both, and keep only the steps your scenarios use.

## What it changes in the main scenario

Nothing. It needs the function: run `KEEP=1 bash scripts/run.sh` first.

## Steps

1. The script packages `src/handler.py` as a zip with `handler.py` at its top level.
2. If the function exists, the script replaces its code (`update-function-code`) and waits until the update is done.
   If the function does not exist, the script creates it with the role from `scripts/run.sh`, after a 10-second wait
   for a new role (`ROLE_WAIT` changes the wait).
3. The script calls the function once with an event and prints the reply.

## Decisions

| Decision | What we chose | Why | Constraint or best practice (source) |
|---|---|---|---|
| redeploy in place (R80, R81) | replace the code of the existing function | the URL, the role, the resource policy and the log group stay the same, so callers do not notice | L3 |
| test after deploy (R82) | one direct call with a known event | a broken handler shows at once, before an app calls it | L3 |

## Requirements

The form in brackets and the scenarios are explained in the recipe README, [Requirements](../README.md#requirements).
The scenarios are in `features/extensions.feature`.

- **R80** (complex) Where `ext-redeploy` is used, when the function exists, the recipe shall replace the function's
  code with `src/handler.py` and wait until the update is done, without a change to its URL, its role or its
  permissions.
- **R81** (complex) Where `ext-redeploy` is used, when the function does not exist, the recipe shall create it with
  the role of `scripts/run.sh`, or with `ROLE_ARN` when that is set.
- **R82** (complex) Where `ext-redeploy` is used, when the code is in place, the recipe shall call the function once
  with a `get` event and print the status and the reply.

## Copy and test in your project

Start with [lambda-dynamodb](../README.md). This extension builds on the main scenario (`scripts/run.sh`, `src/handler.py`), on `scripts/lib.sh` and on its own files: [Files of this extension](#files-of-this-extension) names them. Its clean-up is the recipe's `scripts/clean_up.py` and `scripts/clean_up.sh`. Try it first in your clone, in the recipe folder as it is. Then copy each file you take into your folder of the same name (`src/`, `scripts/`, `sim/`, `features/`, `tests/`), not into a copy of the recipe's folders: the imports work unchanged once your `pyproject.toml` has the recipe's pytest `pythonpath`, and [Where recipe parts go in your repository](../../README.md#where-recipe-parts-go-in-your-repository) says what else to change (the names of your resources, and any file whose name you already use). The file to adapt is `scripts/run_redeploy.sh`.

Reuse the existing Lambda function, IAM role and function URL. Update src/handler.py and redeploy its package. Call the old URL to check the changed behavior.

## Run it

Run by us on 2026-11-14 in a course sandbox (`../evidence/ext-redeploy.txt`): the update went from `InProgress` to
complete, and the call returned `status: 200` with no error. In a sandbox terminal (the recipe README says what that
is), sign in and check that the account is the one you expect:

```bash
aws sso login                                 # or the sign-in your team uses; not needed in CloudShell
aws sts get-caller-identity                   # the account you expect, before anything is changed
```

In the sandbox terminal, in `lambda-dynamodb`, with the `PREFIX` of your `KEEP=1 bash scripts/run.sh`:

```bash
export PREFIX=recipe-ana AWS_REGION=ca-central-1
DRY=1 bash scripts/run_redeploy.sh     # prints the commands only
bash scripts/run_redeploy.sh           # after each change to src/handler.py
```

Clean-up: this extension does not create anything new; `bash scripts/clean_up.sh` (it lists what it would delete), then `bash scripts/clean_up.sh --yes` removes the API as before. Cost: see below.

## What you should see

The script prints the function's state and the status of the update (`Active`, `InProgress` in the captured run).
It waits until the update is done. The call then returns `status: 200` without an `error` and prints the trip as JSON.
The first call after a redeploy starts a new environment: in the captured runs its `REPORT` line has an
`Init Duration` (484.52 ms). A `FunctionError` in
the second line means the new handler failed; its traceback is in the log group (`ext-metrics`).

## Cost

One request and a few milliseconds of Lambda time: well under one cent (0.20 USD per million requests, AWS bulk price
list for ca-central-1).
