# Embeddings: is a similar pair closer than an unrelated one?

Extend the [llm-probes recipe](../README.md) with group `embeddings`, in [`scripts/embeddings.py`](../scripts/embeddings.py).

## Files of this extension

This folder holds only this README. The files of the extension are in the recipe's folders:

| File | What it is |
|---|---|
| `scripts/embeddings.py` | the group's probe `probe_embeddings` |
| `features/extensions.feature`, `features/steps/probe_steps.py` | the scenarios of R90 and R91 and their steps (both files also hold those of the other groups) |
| `tests/test_probes.py` | the offline tests of every group's probes, against the stand-in endpoint `tests/fake_endpoint.py` |

`scripts/embeddings.py` is not run on its own: `scripts/probe.py` loads it for the group `embeddings` (`EMBEDDING_GROUP`). It also
imports `scripts/endpoint.py` of the main scenario.

Its scenarios also need `features/environment.py` (it sets the import path) and `features/support.py` (the steps import it): take both, and keep only the steps your scenarios use.

## What it adds to the main scenario

For each model with `embed` in its name, the group sends one `POST /embeddings` instead of the chat probes. The request sends three sentences to produce embeddings, vectors that represent the sentences:
two about a forgotten password and one about Parquet. One row, `embeddings`: `yes` when the cosine similarity of the
password pair is higher than that of the unrelated pair. The note gives the number of dimensions and both
similarities.

## Decisions

| Decision | What we chose | Why | Constraint or best practice (source) |
|---|---|---|---|
| check (R90) | a relation (similar pair closer than unrelated pair), not a fixed score | scores differ between models; the relation holds on any useful one | retrieval (L17) |
| dimensions (R91) | printed | an index you build must use the same number | L17 |

## Requirements

The form of these sentences and the six EARS forms are explained in the recipe README,
[Requirements](../README.md#requirements). The numbers go on from the recipe's. The scenarios are in
`features/extensions.feature`.

- **R90** (optional) Where the group `embeddings` is run, the recipe shall report `embeddings` as `yes` only when
  the cosine similarity of the two similar sentences is higher than that of the unrelated pair.
- **R91** (optional) Where the group `embeddings` is run, the recipe shall give the number of dimensions and both
  similarities in the note.

## Copy and test in your project

Start with [llm-probes](../README.md). This extension builds on files in `scripts/`: [Files of this extension](#files-of-this-extension) names them. Try it first in your clone, in the recipe folder as it is. Then copy each file you take into your folder of the same name (`src/`, `scripts/`, `sim/`, `features/`, `tests/`), not into a copy of the recipe's folders: the imports work unchanged once your `pyproject.toml` has the recipe's pytest `pythonpath`, and [Where recipe parts go in your repository](../../README.md#where-recipe-parts-go-in-your-repository) says what else to change (the names of your resources, and any file whose name you already use). The file to adapt is `embeddings.py`.

Use the existing gateway and model list, or the offline stub. The probe creates no AWS resources. Replace the similar and unrelated sentence pairs and compare their cosine similarities.

## Run it

From your local device, run `scripts/probe.py` against the endpoint in `LLM_BASE_URL`. The recipe does not run anything in AWS
(the recipe README, [Where each part runs](../README.md#where-each-part-runs)). In `llm-probes`, with the two
variables set:

```bash
uv run python scripts/probe.py --groups main,embeddings
```
