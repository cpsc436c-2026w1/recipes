#!/bin/bash
# Remove the tables, the alarms and the topic this recipe creates: starts scripts/clean_up.py with the arguments given here.
#   PREFIX=recipe-yourname bash scripts/teardown.sh          # list what would be removed, remove nothing
#   PREFIX=recipe-yourname bash scripts/teardown.sh --yes    # remove it
# The list, the steps and the exit code are those of scripts/clean_up.py (README, Cost and clean-up). It does not
# remove the Fargate pieces of the web page (scripts/fargate_teardown.sh) or what the Athena extension deployed
# (scripts/clean_up_athena_engine.py).
set -euo pipefail
cd "$(dirname "$0")/.."
exec uv run python scripts/clean_up.py "$@"
