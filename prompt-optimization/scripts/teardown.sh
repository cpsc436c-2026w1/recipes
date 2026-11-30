#!/bin/bash
# Remove everything this recipe creates: starts scripts/clean_up.py with the arguments given here.
#   bash scripts/teardown.sh          # list what would be removed, remove nothing
#   bash scripts/teardown.sh --yes    # remove it
# The list and the exit code are those of scripts/clean_up.py (README, Cost and clean-up).
set -euo pipefail
cd "$(dirname "$0")/.."
exec uv run python scripts/clean_up.py "$@"
