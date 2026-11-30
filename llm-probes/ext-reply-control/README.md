# Reply control: repeat at temperature 0, and max_tokens

Extend the [llm-probes recipe](../README.md) with group `reply-control`, in [`scripts/reply_control.py`](../scripts/reply_control.py).

## Files of this extension

This folder holds only this README. The files of the extension are in the recipe's folders:

| File | What it is |
|---|---|
| `scripts/reply_control.py` | the group's probes `probe_repeat` and `probe_max_tokens` |
| `features/extensions.feature`, `features/steps/probe_steps.py` | the scenarios of R50 to R52 and their steps (both files also hold those of the other groups) |
| `tests/test_probes.py` | the offline tests of every group's probes, against the stand-in endpoint `tests/fake_endpoint.py` |

`scripts/reply_control.py` is not run on its own: `scripts/probe.py` loads it for the group `reply-control` (`CHAT_GROUPS`). It also
imports `scripts/endpoint.py` of the main scenario.

Its scenarios also need `features/environment.py` (it sets the import path) and `features/support.py` (the steps import it): take both, and keep only the steps your scenarios use.

## What it adds to the main scenario

For each chat model that answered the main scenario's chat, the group sends the requests in the table:

| Row | Request | If it says `no` |
|---|---|---|
| same reply on repeat | the same one-word request twice at temperature 0 | the same question can get two answers, so an evaluation of this model's answers needs several runs per question |
| max_tokens stops the reply | "count from 1 to 50" with `"max_tokens": 5` | your own limit on reply length does not hold |

**Reasoning tokens.** A reasoning model writes hidden reasoning before the reply, and those tokens count against
`max_tokens` and are billed as output. In the captured run `qwen3.8-27b` spent all 5 allowed tokens on reasoning and
the reply text was empty. Give such a model a larger `max_tokens` than the reply needs.

## Decisions

| Decision | What we chose | Why | Constraint or best practice (source) |
|---|---|---|---|
| limit (R51, R52) | 5 tokens on a reply that needs about 100 | the stop is plain to see: `finish_reason` is `length` | L15 |
| repeat (R50) | two calls, compared as text | a difference at temperature 0 is the cheapest sign that evals need several runs | L15, L17 |

## Requirements

The form of these sentences and the six EARS forms are explained in the recipe README,
[Requirements](../README.md#requirements). The numbers go on from the recipe's. The scenarios are in
`features/extensions.feature`.

- **R50** (optional) Where the group `reply-control` is run, the recipe shall report `same reply on repeat` as
  `yes` only when two one-word chats at temperature 0 return the same text.
- **R51** (optional) Where the group `reply-control` is run, the recipe shall report `max_tokens stops the reply`
  as `yes` only when a request with `max_tokens` 5 ends with `finish_reason` `length` and at most 5 completion
  tokens.
- **R52** (complex) Where the group `reply-control` is run, when a reply stopped by `max_tokens` has no text, the
  recipe shall say in the note that all its tokens were reasoning.

## Copy and test in your project

Start with [llm-probes](../README.md). This extension builds on files in `scripts/`: [Files of this extension](#files-of-this-extension) names them. Try it first in your clone, in the recipe folder as it is. Then copy each file you take into your folder of the same name (`src/`, `scripts/`, `sim/`, `features/`, `tests/`), not into a copy of the recipe's folders: the imports work unchanged once your `pyproject.toml` has the recipe's pytest `pythonpath`, and [Where recipe parts go in your repository](../../README.md#where-recipe-parts-go-in-your-repository) says what else to change (the names of your resources, and any file whose name you already use). The file to adapt is `reply_control.py`.

Use the existing gateway and model list, or the offline stub. The probe creates no AWS resources. Use your test prompt and compare the repeated replies and output token cap.

## Run it

From your local device, run `scripts/probe.py` against the endpoint in `LLM_BASE_URL`. The recipe does not run anything in AWS
(the recipe README, [Where each part runs](../README.md#where-each-part-runs)). In `llm-probes`, with the two
variables set:

```bash
uv run python scripts/probe.py --groups main,reply-control
```
