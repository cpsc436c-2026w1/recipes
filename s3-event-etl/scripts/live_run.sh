#!/bin/bash
# The live run of s3-event-etl in your lease (ca-central-1), captured with the account masked:
#   PREFIX=etl-yourname bash scripts/live_run.sh [email]                 # the Glue path: writes .local/main.txt (or $OUT)
#   ENGINE=athena PREFIX=etl-yourname bash scripts/live_run.sh [email]   # the Athena path (.local/main-athena.txt)
# up; SIM01 with SIM02's three broken lines (sim/land_cases.py); the checks and the first run; SIM03's copy and an
# event sent twice; with Glue, two runs failed after their MERGE and one hung to a 1-minute timeout, the hold,
# etl.py resume and the run that loads; the counts, the runs' cost, the clean-up and what is left.
# Every wait has a limit. Past it, and when etl.py up fails, the script prints one line, goes on to the clean-up
# and exits 1 at its end.
# The Glue path costs about 0.12 USD (five runs), the Athena path under 0.01 (README, Cost and clean-up).
set -uo pipefail
cd "$(dirname "$0")/.."
: "${PREFIX:?set PREFIX to a short lowercase prefix no other resource in your lease uses}"
ACCT=$(aws sts get-caller-identity --query Account --output text) || exit 1
OUT=${OUT:-.local/main$([ "${ENGINE:-}" = athena ] && echo -athena).txt}   # evidence/ holds the recorded run: a new run goes to .local/ unless OUT says so
mkdir -p "$(dirname "$OUT")"
B="$PREFIX-lake-$ACCT"; RUN=live$(date -u +%H%M%S); DB=${PREFIX//-/_}_lake; ENGINE=${ENGINE:-glue}; export ENGINE
mask() { sed -E -e "s/$ACCT/111122223333/g" -e 's#assumed-role/[^[:space:]/]+(/[^[:space:]]+)?#assumed-role/<role>#g' \
             -e 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}/you@example.com/g' -e "s#$PWD/##g"; }
sweep_fn() {   # the sweep function under its own role; its log tail
  echo "\$ aws lambda invoke $PREFIX-etl-sweep"
  aws lambda invoke --function-name "$PREFIX-etl-sweep" --log-type Tail --query LogResult --output text /dev/null \
    | base64 -d | grep -v '^START\|^END\|^checked'
}
wait_for() {   # wait_for <limit s> <every s> "<what, and what follows>" <command ...>: until the command succeeds;
               # past the limit, one line with the seconds waited, and 1. The seconds are the sleeps, counted.
  local limit=$1 every=$2 what=$3 waited=0; shift 3
  until "$@"; do
    [ "$waited" -ge "$limit" ] && { echo "waited $waited s $what"; return 1; }
    sleep "$every"; waited=$((waited + every))
  done
}
last_run() { aws glue get-job-runs --job-name "$PREFIX-etl" --max-items 1 --query 'JobRuns[0].Id' --output text | head -1; }
run_ended() {  # the job's latest run has ended; R is its id (None while the job has no run: the wait goes on)
  local state
  R=$(last_run); [ -n "$R" ] && [ "$R" != None ] || return 1
  state=$(aws glue get-job-run --job-name "$PREFIX-etl" --run-id "$R" --query JobRun.JobRunState --output text)
  [[ $state =~ SUCCEEDED|FAILED|TIMEOUT|ERROR|STOPPED ]]
}
wait_run() {   # until the job's latest run has ended; then its state, time and DPU-seconds
  # 15 min: the job's timeout of 10 and 5 more, the time after which the sweep records a run as failed (src/sweep.py)
  wait_for 900 15 "for the latest run of $PREFIX-etl to end: the clean-up follows" run_ended || return 1
  aws glue get-job-run --job-name "$PREFIX-etl" --run-id "$R" \
      --query 'JobRun.[JobRunState,ExecutionTime,DPUSeconds,Timeout,ErrorMessage]' --output text
}
glue_run() {   # glue_run [ETL_FAULT] [timeout]: start one from the terminal, wait for its end, the sweep follows it
  local before try started=0
  before=$(last_run)
  for try in 1 2 3 4 5 6; do                  # Glue refuses a start for a few seconds after a run ends: skipped
    echo "\$ ETL_MIN_GAP_MIN=0 MAX_RUNS_PER_DAY=10 ${1:+ETL_FAULT=$1 }${2:+ETL_FAULT_TIMEOUT_MIN=$2 }scripts/etl.py sweep"
    ETL_MIN_GAP_MIN=0 MAX_RUNS_PER_DAY=10 ETL_FAULT=${1:-} ETL_FAULT_TIMEOUT_MIN=${2:-} uv run python scripts/etl.py sweep
    [ "$(last_run)" != "$before" ] && { started=1; break; }; sleep 20
  done
  [ "$started" = 1 ] || { echo "waited 120 s for etl.py sweep to start a Glue run (6 tries): the clean-up follows"; return 1; }
  wait_run || return 1
  sweep_fn; return 0
}
staged() {     # staged <part of the key> <how many>: n = the staged objects with that part in their key; 1 while n < how many
  # grep -c, not grep -q: with pipefail, grep -q ending early fails the pipeline and the loop never ends
  n=$(aws s3 ls "s3://$B/stage/trip-events/" --recursive | grep -c -- "$1"); [ "$n" -ge "$2" ]
}
wait_staged() {   # wait_staged <part of the key> <how many> <s for S3's events> <s for the sweep>
  # S3 can take minutes to start sending events after the trigger is written (README, Run it live), and an object
  # that lands before then gets no event. The sweep function checks every raw object that has no item in the run
  # log, and the schedule runs it once an hour: past the first limit the script invokes it once. The call does not
  # wait for the sweep's end (--invocation-type Event): 110 checks may take longer than the 60 s the CLI waits.
  wait_for "$3" 5 "for S3's events (not every object is staged): the sweep function is invoked to check the rest" \
      staged "$1" "$2" && return 0
  aws lambda invoke --function-name "$PREFIX-etl-sweep" --invocation-type Event /dev/null >/dev/null
  wait_for "$4" 15 "for the sweep function to stage the rest: the clean-up follows" staged "$1" "$2"
}
query() {      # one Athena query in <PREFIX>-wg: its state, Data scanned and rows; 1 when it was not started or followed
  local waited=0
  # A refused start gives no id (aws has printed why), and the wait below does not end for an id that is empty: stop here.
  Q=$(aws athena start-query-execution --work-group "$PREFIX-wg" --query-string "$1" --query QueryExecutionId --output text) \
    && [ -n "$Q" ] || { echo "query not started: $1"; return 1; }
  until s=$(aws athena get-query-execution --query-execution-id "$Q" --query QueryExecution.Status.State --output text) \
          || { echo "query $Q: its state was not read, so the wait ends"; return 1; }
        [[ $s =~ SUCCEEDED|FAILED|CANCELLED ]]; do
    # 5 min: the limit the recipe gives its own Athena query (QUERY_TIMEOUT_S, src/athena_load.py)
    [ "$waited" -ge 300 ] && { echo "waited $waited s for query $Q to end: the clean-up follows"; return 1; }
    sleep 1; waited=$((waited + 1))
  done
  aws athena get-query-execution --query-execution-id "$Q" --query 'QueryExecution.[Status.State,Statistics.DataScannedInBytes]' --output text
  aws athena get-query-results --query-execution-id "$Q" --query 'ResultSet.Rows[].Data[].VarCharValue' --output text
}
steps() {      # every step before the clean-up; 1 when up failed or a wait passed its limit (one line says which)
  local up ok
  uv run python sim/generate.py SIM01 >/dev/null
  echo "\$ ENGINE=$ENGINE scripts/etl.py up";   uv run python scripts/etl.py up ${1:+--email "$1"}; up=$?; echo "exit $up"
  [ "$up" = 0 ] || { echo "etl.py up failed: nothing is landed, the clean-up follows"; return 1; }
  uv run python scripts/lake.py workgroup "$PREFIX-wg"
  echo "\$ sim/land_cases.py --run-id $RUN"; uv run python sim/land_cases.py --run-id "$RUN" --bucket "$B"
  echo "\$ wait for the checks (staged objects of this run, as many as landed: 109 to 111)"
  want=$(aws s3 ls "s3://$B/raw/trip-events/" --recursive | grep -c "$RUN.jsonl")
  # 2 min for S3's events (the time R10 assumes from a raw object to its staged object), then 6 min for the sweep
  # function (its timeout is 330 s)
  wait_staged "$RUN" "$want" 120 360; ok=$?; echo "staged $n of $want"; [ "$ok" = 0 ] || return 1
  echo "\$ quarantine"; aws s3 ls "s3://$B/quarantine/trip-events-rows/" --recursive | grep "$RUN"
  if [ "$ENGINE" = glue ]; then
    wait_run || return 1; sweep_fn            # the first run, started by the first check (or by the sweep), followed
  fi
  echo "\$ sim/land_cases.py --again, and the created event of the copied object sent again"
  uv run python sim/land_cases.py --run-id "$RUN" --bucket "$B" --again
  K=$(aws s3 ls "s3://$B/raw/trip-events/" --recursive | awk '{print $4}' | grep "$RUN.jsonl" | sort | sed -n 31p)
  SEQ=$(aws dynamodb get-item --table-name "$PREFIX-runs" --key "{\"job\":{\"S\":\"etl-object\"},\"run_id\":{\"S\":\"$K\"}}" \
        --query Item.sequencer.S --output text)
  printf '{"Records":[{"s3":{"bucket":{"name":"%s"},"object":{"key":"%s","sequencer":"%s"}}}]}' "$B" "$K" "$SEQ" > /tmp/$RUN-event.json
  aws lambda invoke --function-name "$PREFIX-etl-check" --payload "fileb:///tmp/$RUN-event.json" --log-type Tail \
      --query LogResult --output text /dev/null | base64 -d | grep '^repeat'
  # the copy staged: by its event within 1 min, or by the sweep function within 2 more (a staged key holds the raw
  # key's stem either way). With Glue that sweep starts no run: the function's gap since the first run is 6 hours.
  wait_staged "$RUN-again-" 1 60 120 || return 1
  if [ "$ENGINE" = glue ]; then               # the copy waits (the gap): the failed runs below load it, keep it waiting
    glue_run after-merge && glue_run hang 1 && glue_run after-merge || return 1
    echo "\$ scripts/etl.py sweep   # 3 failed runs in a row"
    ETL_MIN_GAP_MIN=0 MAX_RUNS_PER_DAY=10 uv run python scripts/etl.py sweep
    echo "\$ scripts/etl.py resume"; uv run python scripts/etl.py resume
    glue_run || return 1
    echo "\$ scripts/etl.py runs"; uv run python scripts/etl.py runs
  else
    for i in 1 2 3 4 5 6 7 8 9 10; do         # the sweep's MERGE; the hourly sweep may have started it already
      sweep_fn
      s=$(aws dynamodb query --table-name "$PREFIX-runs" --key-condition-expression "job = :j" --no-scan-index-forward \
          --expression-attribute-values '{":j":{"S":"etl"}}' --max-items 1 --query 'Items[0].run_state.S' --output text | head -1)
      [ "$s" = finished ] && break; sleep 30
    done
    [ "$s" = finished ] || { echo "waited 300 s for the sweep's MERGE to finish (the latest run is $s): the clean-up follows"; return 1; }
  fi
  echo "\$ the run log (etl)"
  aws dynamodb query --table-name "$PREFIX-runs" --key-condition-expression "job = :j" \
      --expression-attribute-values '{":j":{"S":"etl"}}' --query 'Items[].[run_id.S,run_state.S,failed_step.S]' --output text
  echo "\$ count: rows, event_ids, from the copy, source_key as a path"
  query "SELECT count(*), count(DISTINCT event_id), count_if(source_key LIKE '%-again-%'), count_if(source_key LIKE 's3://%') FROM \"$DB\".trip_events_clean WHERE event_id LIKE '$RUN%'"
}
mkdir -p evidence
{
  steps "$@"; ran=$?
  echo "\$ scripts/clean_up.py";         uv run python scripts/clean_up.py | tail -3
  echo "\$ scripts/clean_up.py --yes";   uv run python scripts/clean_up.py --yes; cleaned=$?; echo "exit $cleaned"
  echo "\$ what is left"
  aws lambda list-functions --query "Functions[?starts_with(FunctionName, '$PREFIX-etl')].FunctionName"
  aws glue list-jobs --query "JobNames[?starts_with(@, '$PREFIX-etl')]"; aws s3 ls "s3://$B/stage/"
  aws scheduler list-schedule-groups --name-prefix "$PREFIX-s3-event-etl" --query 'ScheduleGroups[].[Name,State]'
  aws s3api get-bucket-notification-configuration --bucket "$B"
  [ "$ran" = 0 ] && [ "$cleaned" = 0 ]        # the script's exit code: 1 when a step or the clean-up did not pass
} 2>&1 | mask | tee "$OUT"
