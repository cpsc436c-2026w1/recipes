#!/usr/bin/env bash
# The live run of ext-sdk-lambda, from the recipe folder (agent-agentcore/), in your team sandbox, ca-central-1.
#
#   bash scripts/run.sh            build the data and the package, deploy, ask one question, show the 403
#   DRY=1 bash scripts/run.sh      print the commands; run nothing
#
# Needs .env.sdk_lambda (copy .env.sdk_lambda.example; set COURSE_GATEWAY_URL and KB_MCP_TOKEN) and AWS credentials.
# Clean up after: uv run --env-file .env.sdk_lambda python scripts/clean_up_sdk_lambda.py --yes
set -euo pipefail
cd "$(dirname "$0")/.."
ENV=.env.sdk_lambda
MONTH=build/fhvhv_tripdata_2024-03.parquet
MONTH_URL=https://d37ci6vzurychx.cloudfront.net/trip-data/fhvhv_tripdata_2024-03.parquet

run() { echo "+ $*"; if [ "${DRY:-0}" != "1" ]; then "$@"; fi; }

[ -f "$ENV" ] || { echo "copy .env.sdk_lambda.example to $ENV and fill it in first"; exit 1; }
mkdir -p build
[ -f "$MONTH" ] || run curl -fsSL -o "$MONTH" "$MONTH_URL"
run uv run python sim/make_trips.py --from-tlc "$MONTH" --out build/trips.parquet
run uv run --env-file "$ENV" python scripts/deploy.py package
run uv run --env-file "$ENV" python scripts/deploy.py up
run uv run --env-file "$ENV" python scripts/invoke_url.py "How many trips were requested on 2024-03-14?"
run uv run --env-file "$ENV" python scripts/invoke_url.py --unsigned "How many trips?" || true
