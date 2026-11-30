# Rules for coding assistants working from these recipes

These recipes are for CPSC 436C project teams. Students read them, and so do coding assistants acting for them. If
you are an assistant, follow these rules when you use a recipe or change one.

## Find the right recipe

- `index.json` lists every recipe: what it builds, the project shapes and extensions it serves, the practices it
  teaches and their sources, the reusable files, and how to validate it. `tools/build_index.py` rebuilds it.
- Start from the two lists in `index.json` (also tables in the README): `problems` when the need is a behaviour ("data
  arrives twice"), `design_items` when the team's design names a part ("a compaction job"). Each row names the
  folders that show it.
- Many needs are answered by an extension: a folder `ext-*/` inside a recipe that holds the extension's `README.md`.
  The README lists the extension's files; its code is in the recipe's `src/`, `scripts/` and `sim/`. `llms.txt` lists
  every extension with one line on what it shows.
- If nothing fits, say so. `llms.txt` lists what this repository does not show; do not present the nearest recipe as
  covering a need it does not.
- The folder `README.md` is the recipe. Read its **Decisions** table before changing code: each row says what was
  chosen, why, and which course constraint or best practice it follows.

## Recommended, not required

- Before you write code for a part of the team's system, look for a recipe that shows it (the two lists above).
  Looking is the rule; using what you find is the team's choice.
- Recipes are recommended (every recipe passes its tests offline, most have a captured run on AWS, and they sometimes capture non-obvious points the team might need), but they are *not required*: a team may copy a whole recipe, take one part of it, or build that part its own way.
- Tell the student which recipe each part starts from and what you changed, or where no existing recipe fits (the course is pretty sure every team will find at least a couple useful).

## More than one recipe in one project

The README section "Using more than one recipe" says what to check. In short:

- Try each recipe on its own first, under its own `PREFIX`, and clean it up under that prefix. In the team's project,
  run every part under one `PREFIX`, and rename what two recipes name the same (`$PREFIX-api` in `project-skeleton`
  and `lambda-dynamodb`; `$PREFIX-updates` in `project-skeleton` and `streaming-ingestion`). The lake recipes share
  one bucket on purpose, and `lambda-dynamodb` uses the tables of `dynamodb`.
- Try a recipe in its own folder of the clone, unchanged. Put what the team takes into the team's existing repository
  structure (code in `src/`, deploy and teardown scripts in `scripts/`, simulated data in `sim/`, scenarios in
  `features/`, tests in `tests/`), not into a copy of the recipe's folders. After the move: give pytest the recipe's
  `pythonpath` (`src`, `scripts`, `sim`, `.`), and the imports then work unchanged; rename a file whose name the team
  already uses, with everything that names it (imports, a Lambda zip entry and its `Handler` setting, paths in
  `features/support.py`); tag the copied scenarios with the team's requirement IDs; add the packages to the team's
  `pyproject.toml`; rerun the copied tests. A run that ends by calling the recipe's whole clean-up deletes every name
  of the recipe under `$PREFIX`: pass `--keep` in the team's project. The README section "Where recipe parts go in your
  repository" has the table ("Copy and test in your project" in an extension README says which files a part needs,
  "Adapt it" in a recipe README where the team's fields and data go).
- Each recipe was tested on its own. Before joining two parts, check what each relied on. A write that is safe to
  repeat because one condition guards it stops being safe when a second write follows it: put both in one
  transaction (`streaming-ingestion/ext-windowed-aggregates`, `concurrency-correctness/ext-idempotent-retry`).
- Keep the tests of the parts taken and add one for each join. Plan one teardown for every part; `cost-and-teardown`
  shows one, run once for each `PREFIX`.

## Keep the course constraints

- Region `ca-central-1`. Every resource name starts with `$PREFIX`. Every recipe that creates AWS resources has a clean-up step; run it after a
  real run, so nothing keeps billing in the team's sandbox. Every clean-up keeps one contract: a bare run (or
  `--dry-run`) lists what it would delete, deletes nothing and ends with "Nothing deleted. Run again with --yes to
  delete these."; only `--yes` deletes. Read the list, then run it again with `--yes`. A new clean-up keeps the same
  contract and has a test of both (bare deletes nothing, `--yes` deletes).
- No keys, tokens or account numbers in code, commits or outputs. Model calls go through the course LLM gateway with
  the student's own course token, read from `KB_MCP_TOKEN` and the address from `COURSE_GATEWAY_URL` in the
  environment. Keep `COURSE_MCP_TOKEN` and `GATEWAY_URL` as the fallback when the new names are not set.
- Offline first: `uv sync && uv run pytest -q` passes without an AWS account. Run against AWS only when the student
  asks for it, and say what it costs (the README's **Cost and clean-up** section).
- When you change a decision, change the README's Decisions row with it, and keep the source of every practice.
- Where a README has a **Requirements** section, a change in what the recipe does changes the requirement (one
  sentence about "the recipe", one "shall", numbered R10, R20 ... with R11, R12 ... under them; an extension's are
  in its own README) and its behave scenario in `features/`, tagged with the number. `python3 tools/check_requirements.py` and `uv run behave` in the folder must pass.
- A recipe folder is self-contained, so a helper two recipes need is copied, not imported. `tools/shared_helpers.toml`
  names the copies that must stay the same; `python3 tools/check_shared.py` fails when they differ. Change every copy
  or none.

## Help the student understand

- Explain changes in terms of the decision and the practice behind it, not only the code.
- Do not present a recipe's example values (limits, prices, thresholds) as rules. Some README values are marked
  "measured" with the captured run in `evidence/`, an AWS documentation link, "course default", or "assumed"; others
  carry no mark.
- Students are graded on their own decisions and their process. Show your reasoning so they can check it; do not
  make design choices for them silently.

