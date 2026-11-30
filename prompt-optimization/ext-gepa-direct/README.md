# GEPA without DSPy: optimize an existing system prompt string

Use this when your app already sends a system prompt of its own (written by hand, or by a library such as
querychat) and you are not using DSPy. The `gepa` library is the optimizer that `dspy.GEPA` wraps. Here it is called
directly, as the L15 demo did ([`evals/gepa/optimize.py`](https://github.com/cpsc436c-2026w1/l15-genai-querychat/tree/main/evals/gepa/optimize.py) in the L15 demo repository).

## Files of this extension

This folder holds only this README. The files of the extension are in the recipe's folders:

| File | What it is |
|---|---|
| `scripts/optimize_direct.py` | the run, from your terminal: the `gepa` library over the system prompt string (`HEAD`, `SEED_INSTRUCTIONS`, `PromptAdapter`), then the before and after table on the test questions |
| `features/extensions.feature`, `features/steps/run_steps.py` | the scenarios of R60 to R63 and their steps |
| `tests/test_extensions.py`, `tests/test_stops.py`, `tests/test_splits.py` | the offline tests |

Its script also imports `src/data.py`, `src/models.py`, `scripts/metric.py` and `scripts/report.py` of the main
scenario and the stub `sim/stub.py`; it reads the orders of `sim/orders.csv` and the questions of
`evals/questions.yml` and `evals/test.yml`, and `scripts/clean_up.py` removes the run folders.

Its scenarios also need `features/environment.py` (it sets the import path) and `features/support.py` (the steps import it): take both, and keep only the steps your scenarios use.

## What changes in the main scenario

| Step in the main scenario | Here | Why |
|---|---|---|
| 2. The step is a DSPy signature | The step is a prompt string and one chat call: `render(instructions)` builds the system prompt, the question is the user message, `extract_sql()` takes the query from the reply | The text being optimized is the very system prompt your app sends, through your app's own call. `dspy.GEPA` would put DSPy's own prompt format around it |
| 3. GEPA calls a five-argument metric | GEPA calls `PromptAdapter`: `evaluate()` runs a batch and returns outputs and scores. For each train question, `make_reflective_dataset()` returns the input, the output and the metric's feedback | The `gepa` library requires these methods in an adapter for the program |
| Reflection through DSPy | GEPA's own reflection prompt, sent as one user message; the reply carries the new instructions in a ``` block | No adapter: the `gepa` library reads the reply text itself |

Unchanged: the data and splits (`src/data.py`), the metric (`scripts/metric.py`), the spend cap (`Budget` in
`src/models.py`, with `stop_callbacks=[budget.stop]`, which also ends the search after a refused or failed call), the test report (`scripts/report.py`).

As in the L15 run, the system prompt has two parts: `HEAD` (the role line and the tables) stays as written, and
GEPA rewrites only `SEED_INSTRUCTIONS`.

## Requirements

The form of these sentences and the six EARS forms are explained in the recipe README,
[Requirements](../README.md#requirements). The numbers go on from the recipe's; the scenarios are in
`features/extensions.feature`.

- **R60** (optional) Where `ext-gepa-direct` is used, the recipe shall rewrite only the instructions at the end of
  the system prompt string and leave its head as written.
- **R61** (optional) Where `ext-gepa-direct` is used, the recipe shall write the same before and after table on the
  test questions as the main scenario, with the test questions kept away from both models until the search has
  ended.
- **R62** (complex) Where `ext-gepa-direct` is used, if the first call of the search is refused or fails, then the
  recipe shall exit with one line that says so and write nothing.
- **R63** (complex) Where `ext-gepa-direct` is used, if a later call of the search is refused or fails, then the
  recipe shall cut the search at that call and still write the result it has.

## Copy and test in your project

Start with [prompt-optimization](../README.md). This extension builds on files in `src/`, `scripts/`, `sim/` and `evals/`: [Files of this extension](#files-of-this-extension) names them. Its clean-up is the recipe's `scripts/clean_up.py`. Try it first in your clone, in the recipe folder as it is. Then copy each file you take into your folder of the same name (`src/`, `scripts/`, `sim/`, `features/`, `tests/`), not into a copy of the recipe's folders: the imports work unchanged once your `pyproject.toml` has the recipe's pytest `pythonpath`, and [Where recipe parts go in your repository](../../README.md#where-recipe-parts-go-in-your-repository) says what else to change (the names of your resources, and any file whose name you already use). The file to adapt is `optimize_direct.py`.

Use the gateway client and keep separate training and test questions. It creates evaluation results locally. Pass your app's system prompt to GEPA, then check the tuned prompt on the test questions.

## Run it

Where it runs: on your laptop, offline on the stub or with the course LLM gateway; nothing runs in AWS (the recipe
README, [Where each part runs](../README.md#where-each-part-runs)). In `prompt-optimization`:

```bash
uv run python scripts/optimize_direct.py                     # offline, stub models
uv run python scripts/optimize_direct.py --target gateway    # needs COURSE_GATEWAY_URL and KB_MCP_TOKEN
```

It writes `runs/direct-<time>/report.md` with the same before and after table as the main scenario; the stub run is in
`evidence/ext-gepa-direct/`. `--verbose` prints GEPA's log of every iteration.

## Adapt it

Replace `HEAD`, `SEED_INSTRUCTIONS` and `extract_sql()` with your app's prompt and reply parsing. If your app sends
the prompt through a library, call the library inside `PromptAdapter.evaluate()` with the candidate's instructions,
so that the optimizer tests the prompt exactly as your app sends it.
