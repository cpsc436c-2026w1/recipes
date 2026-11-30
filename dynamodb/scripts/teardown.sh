#!/bin/bash
# Remove everything this recipe creates: starts scripts/clean_up.sh with the arguments given here.
#   PREFIX=recipe-yourname bash scripts/teardown.sh          # list what would be removed, remove nothing
#   PREFIX=recipe-yourname bash scripts/teardown.sh --yes    # remove it
# The list, the steps and the exit code are those of scripts/clean_up.sh (README, Cost and clean-up); set BUCKET as
# well after ext-nightly-report.
set -euo pipefail
cd "$(dirname "$0")/.."
exec bash scripts/clean_up.sh "$@"
