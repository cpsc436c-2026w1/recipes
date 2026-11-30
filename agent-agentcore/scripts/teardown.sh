#!/bin/bash
# Remove everything this recipe's deploy creates: starts scripts/clean_up.py with the arguments given here.
#   bash scripts/teardown.sh          # list what would be removed, remove nothing
#   bash scripts/teardown.sh --yes    # remove it
# The settings are those of .env, as in the README's commands. The list, the steps and the exit code are those of
# scripts/clean_up.py (README, Cost and clean-up). ext-sdk-lambda has its own clean-up: scripts/clean_up_sdk_lambda.py.
set -euo pipefail
cd "$(dirname "$0")/.."
exec uv run --env-file .env python scripts/clean_up.py "$@"
