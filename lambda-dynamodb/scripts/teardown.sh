#!/bin/bash
# Remove everything this recipe creates: starts scripts/clean_up.py with the arguments given here.
#   PREFIX=recipe-yourname bash scripts/teardown.sh          # list what would be removed, remove nothing
#   PREFIX=recipe-yourname bash scripts/teardown.sh --yes    # remove it
# The list, the steps and the exit code are those of scripts/clean_up.py (README, Cost and clean-up): what the
# extensions made, from the ledger, then the main scenario's API with scripts/clean_up.sh. The tables of the dynamodb
# recipe stay.
set -euo pipefail
cd "$(dirname "$0")/.."
exec uv run python scripts/clean_up.py "$@"
