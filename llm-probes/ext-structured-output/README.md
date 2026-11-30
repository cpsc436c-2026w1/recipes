# Structured output: does the reply fit a JSON schema?

Extend the [llm-probes recipe](../README.md) with group `structured-output`, in
[`scripts/structured_output.py`](../scripts/structured_output.py).

## Files of this extension

This folder holds only this README. The files of the extension are in the recipe's folders:

| File | What it is |
|---|---|
| `scripts/structured_output.py` | the group's probe `probe_json_schema`, which gives the rows `output fits a JSON schema` and `schema wins over the prompt`, and its JSON schema |
| `features/extensions.feature`, `features/steps/probe_steps.py` | the scenarios of R70 and R71 and their steps (both files also hold those of the other groups) |
| `tests/test_probes.py` | the offline tests of every group's probes, against the stand-in endpoint `tests/fake_endpoint.py` |

`scripts/structured_output.py` is not run on its own: `scripts/probe.py` loads it for the group `structured-output` (`CHAT_GROUPS`). It also
imports `scripts/endpoint.py` of the main scenario.

Its scenarios also need `features/environment.py` (it sets the import path) and `features/support.py` (the steps import it): take both, and keep only the steps your scenarios use.

## What it adds to the main scenario

For each chat model that answered the main scenario's chat, the group sends two requests with the same `response_format`.
The format is a JSON schema, which specifies the fields and types expected in a JSON reply, with `city` and `population`:

| Row | User message | If it says `no` |
|---|---|---|
| output fits a JSON schema | "Extract the city and its population." | parse and check the reply yourself, and retry on a miss |
| schema wins over the prompt | "Reply with one plain English sentence, not JSON." | the schema is a request the model may ignore, so keep checking the reply |

## Decisions

| Decision | What we chose | Why | Constraint or best practice (source) |
|---|---|---|---|
| second request (R71) | the prompt asks for prose while the schema asks for JSON | JSON on both shows the endpoint enforces the schema while the model generates; prose shows it does not | output format (L15) |
| check (R70) | parse the reply and compare its keys and types | a reply that looks like JSON is not enough | L15 |

## Requirements

The form of these sentences and the six EARS forms are explained in the recipe README,
[Requirements](../README.md#requirements). The numbers go on from the recipe's. The scenarios are in
`features/extensions.feature`.

- **R70** (optional) Where the group `structured-output` is run, the recipe shall report `output fits a JSON
  schema` as `yes` only when the reply parses as JSON with exactly `city` and `population`, the population an
  integer.
- **R71** (optional) Where the group `structured-output` is run, the recipe shall send the same schema with a
  user message that asks for a plain sentence, and report `schema wins over the prompt` by the same check.

## Copy and test in your project

Start with [llm-probes](../README.md). This extension builds on files in `scripts/`: [Files of this extension](#files-of-this-extension) names them. Try it first in your clone, in the recipe folder as it is. Then copy each file you take into your folder of the same name (`src/`, `scripts/`, `sim/`, `features/`, `tests/`), not into a copy of the recipe's folders: the imports work unchanged once your `pyproject.toml` has the recipe's pytest `pythonpath`, and [Where recipe parts go in your repository](../../README.md#where-recipe-parts-go-in-your-repository) says what else to change (the names of your resources, and any file whose name you already use). The file to adapt is `structured_output.py`.

Use the existing gateway and model list, or the offline stub. The probe creates no AWS resources. Replace the example schema and check that both replies match your required fields and types.

## Run it

From your local device, run `scripts/probe.py` against the endpoint in `LLM_BASE_URL`. The recipe does not run anything in AWS
(the recipe README, [Where each part runs](../README.md#where-each-part-runs)). In `llm-probes`, with the two
variables set:

```bash
uv run python scripts/probe.py --groups main,structured-output
```
