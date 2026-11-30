# Tool calls and tool results

Extend the [llm-probes recipe](../README.md) with group `tool-calls`, in [`scripts/tool_calls.py`](../scripts/tool_calls.py).

## Files of this extension

This folder holds only this README. The files of the extension are in the recipe's folders:

| File | What it is |
|---|---|
| `scripts/tool_calls.py` | the group's probe `probe_tools`, which gives the rows `tool call` and `tool result used`, and the tool it offers the model |
| `features/extensions.feature`, `features/steps/probe_steps.py` | the scenarios of R60 to R62 and their steps (both files also hold those of the other groups) |
| `tests/test_probes.py` | the offline tests of every group's probes, against the stand-in endpoint `tests/fake_endpoint.py` |

`scripts/tool_calls.py` is not run on its own: `scripts/probe.py` loads it for the group `tool-calls` (`CHAT_GROUPS`). It also
imports `scripts/endpoint.py` of the main scenario.

Its scenarios also need `features/environment.py` (it sets the import path) and `features/support.py` (the steps import it): take both, and keep only the steps your scenarios use.

## What it adds to the main scenario

For each chat model that answered the main scenario's chat, the group supplies one tool (`run_sql`, one string argument) and a user
message that needs it. Two rows:

| Row | `yes` means | If it says `no` |
|---|---|---|
| tool call | the model returned a tool call with a usable `query` argument | the model answers in text; tools need a different model or prompt |
| tool result used | after the tool result (48213 rows) was sent back, the reply contains that number | the model ignores what the tool returned |

## Decisions

| Decision | What we chose | Why | Constraint or best practice (source) |
|---|---|---|---|
| the tool (R60, R62) | one read-only `run_sql` tool, the shape of the course's L15 tool | tools expose only what the model needs | L15, L17 |
| the tool result (R61) | a made-up number the model cannot guess | a reply with that number shows the result was used | L15 |

## Requirements

The form of these sentences and the six EARS forms are explained in the recipe README,
[Requirements](../README.md#requirements). The numbers go on from the recipe's. The scenarios are in
`features/extensions.feature`.

- **R60** (optional) Where the group `tool-calls` is run, the recipe shall report `tool call` as `yes` only when
  the reply holds a tool call whose arguments are JSON with a `query`.
- **R61** (optional) Where the group `tool-calls` is run, the recipe shall report `tool result used` as `yes`
  only when the reply to the tool result contains the number 48213.
- **R62** (complex) Where the group `tool-calls` is run, if the reply holds no usable tool call, then the recipe
  shall report `tool call` as `no` and send no tool result.

## Copy and test in your project

Start with [llm-probes](../README.md). This extension builds on files in `scripts/`: [Files of this extension](#files-of-this-extension) names them. Try it first in your clone, in the recipe folder as it is. Then copy each file you take into your folder of the same name (`src/`, `scripts/`, `sim/`, `features/`, `tests/`), not into a copy of the recipe's folders: the imports work unchanged once your `pyproject.toml` has the recipe's pytest `pythonpath`, and [Where recipe parts go in your repository](../../README.md#where-recipe-parts-go-in-your-repository) says what else to change (the names of your resources, and any file whose name you already use). The file to adapt is `tool_calls.py`.

Use the existing gateway and model list, or the offline stub. The probe creates no AWS resources. Replace the example tool schema and check that the gateway returns arguments and accepts a matching result.

## Run it

From your local device, run `scripts/probe.py` against the endpoint in `LLM_BASE_URL`. The recipe does not run anything in AWS
(the recipe README, [Where each part runs](../README.md#where-each-part-runs)). In `llm-probes`, with the two
variables set:

```bash
uv run python scripts/probe.py --groups main,tool-calls
```
