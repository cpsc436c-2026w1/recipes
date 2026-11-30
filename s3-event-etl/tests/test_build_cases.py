"""The design's build tests notification-merge, hang-bounded and glue-run-priced, and the defects the live runs of
2026-11-23 and 2026-11-30 found (each test names it), offline: moto, with Glue's StartJobRun and GetJobRun answered
by a stub."""
import json
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import pytest
from botocore.exceptions import ClientError

import athena_load
import check
import control
import etl_job
import sweep

AT = datetime(2026, 11, 23, 12, 0, tzinfo=timezone.utc)
GOOD = {"delivery_id": "dl-1", "event_type": "trip_requested", "event_id": "ev-1", "trip_id": "t-1",
        "pickup_zone_id": 48, "event_time": "2026-11-23T09:05:10Z", "received_time": "2026-11-23T09:05:11Z"}


@pytest.fixture
def lake(aws, monkeypatch, tmp_path):
    import lake as lake_mod
    import run_log
    for k in ("ENGINE", "ETL_MIN_GAP_MIN", "MAX_RUNS_PER_DAY", "ETL_FAULT", "ETL_FAULT_TIMEOUT_MIN", "START_ON_STAGE"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PREFIX", "recipe")
    monkeypatch.setenv("ETL_LOCAL_DB", str(tmp_path / "lake.duckdb"))
    lake_mod.up(aws, log=lambda *a: None)
    run_log.ensure_run_log(aws)
    aws.client("sns").create_topic(Name="recipe-etl-alerts")
    return aws, lake_mod.bucket_name(aws)


class Session:
    """The moto session, with Glue's job runs and SNS's publish answered here and written down."""

    def __init__(self, real, states):
        self.real, self.states, self.started, self.published = real, list(states), [], []

    def client(self, name, **kw):
        c = self.real.client(name, **kw)
        if name == "glue":
            outer = self

            class Glue:
                exceptions = c.exceptions

                def start_job_run(self, **kw):
                    outer.started.append(kw)
                    return {"JobRunId": f"jr_{len(outer.started)}"}

                def get_job_run(self, JobName, RunId):
                    n = int(RunId.split("_")[1])
                    return {"JobRun": {"Id": RunId, "JobRunState": outer.states[n - 1]}}
            return Glue()
        if name == "sns":
            outer = self

            class Sns:
                def publish(self, **kw):
                    outer.published.append(kw)
                    return {"MessageId": str(len(outer.published))}
            return Sns()
        return c


def stage_one(sess, bucket, name="a"):
    sess.client("s3").put_object(Bucket=bucket, Key=f"stage/trip-events/dt=2026-11-23/{name}-1.jsonl",
                                 Body=(json.dumps(GOOD) + "\n").encode())


# ---- hang-bounded [R60, R70]

def test_hang_bounded_three_timeouts_hold_the_job_until_resume(lake, monkeypatch):
    """Three runs that end TIMEOUT are each recorded failed with one email; then no run starts, the hold is recorded
    once as skipped, and after etl.py resume a run starts (the live run did it with a 1-minute timeout)."""
    real, bucket = lake
    monkeypatch.setenv("ETL_MIN_GAP_MIN", "0")
    monkeypatch.setenv("MAX_RUNS_PER_DAY", "10")
    s = Session(real, ["TIMEOUT", "TIMEOUT", "TIMEOUT", "SUCCEEDED"])
    stage_one(real, bucket)
    for i in range(3):
        at = AT + timedelta(minutes=20 * i)
        assert control.maybe_start(bucket, s, at, log=lambda *a: None)
        sweep.follow_runs(s, at + timedelta(minutes=12), log=lambda *a: None)
    items = control.runs(control.ddb(real))
    assert [control._s(i, "run_state") for i in items] == ["failed"] * 3
    assert all(control._s(i, "error_text") == "TIMEOUT" for i in items)
    assert len(s.published) == 3 and all("failed" in p["Subject"] for p in s.published)
    out = []
    assert control.maybe_start(bucket, s, AT + timedelta(hours=2), log=out.append) is None
    assert control.maybe_start(bucket, s, AT + timedelta(hours=3), log=out.append) is None
    held = [i for i in control.runs(control.ddb(real)) if control._s(i, "error_text") == control.HELD]
    assert len(held) == 1 and control._s(held[0], "run_state") == "skipped" and out == [f"no start: {control.HELD}"] * 2
    monkeypatch.setattr(control, "now", lambda: AT + timedelta(hours=4))
    control.resume(real, log=lambda *a: None)
    assert control.maybe_start(bucket, s, AT + timedelta(hours=4, minutes=1), log=lambda *a: None)
    assert len(s.started) == 4


def test_a_run_still_running_past_its_timeout_and_5_minutes_is_failed(lake, monkeypatch):
    real, bucket = lake
    s = Session(real, ["RUNNING"])
    stage_one(real, bucket)
    assert control.maybe_start(bucket, s, AT, log=lambda *a: None)
    sweep.follow_runs(s, AT + timedelta(minutes=14), log=lambda *a: None)
    assert control._s(control.runs(control.ddb(real))[0], "run_state") == "running"
    sweep.follow_runs(s, AT + timedelta(minutes=control.GLUE_TIMEOUT_MIN + 6), log=lambda *a: None)
    assert control._s(control.runs(control.ddb(real))[0], "run_state") == "failed" and len(s.published) == 1


def test_the_job_is_created_with_a_10_minute_timeout_and_a_fault_only_shortens_one_run(lake, monkeypatch):
    real, bucket = lake
    s = Session(real, [])
    stage_one(real, bucket)
    monkeypatch.setenv("ETL_FAULT", "hang")
    monkeypatch.setenv("ETL_FAULT_TIMEOUT_MIN", "1")
    assert control.maybe_start(bucket, s, AT, log=lambda *a: None)
    assert s.started[0]["Arguments"]["--HANG"] == "true" and s.started[0]["Timeout"] == 1
    monkeypatch.setenv("ETL_FAULT", "nonsense")
    with pytest.raises(ValueError, match="ETL_FAULT is one of"):
        control.fault()
    monkeypatch.delenv("ETL_FAULT")
    assert control.fault() == ({}, {})


# ---- glue-run-priced [R70]

def test_glue_run_priced_from_the_measured_run():
    """The live run of SIM01 on 2026-11-23: ExecutionTime 95 s, DPUSeconds 191 -> 0.0233 USD at 0.44 a DPU-hour.
    Under 180 s, so the Cost section's 90 s assumption is replaced by the measured 191 DPU-seconds, not repriced up."""
    import etl
    c = etl.glue_run_cost({"ExecutionTime": 95, "DPUSeconds": 191.0, "NumberOfWorkers": 2, "WorkerType": "G.1X"})
    assert c["how"] == "DPUSeconds" and round(c["usd"], 4) == 0.0233 and round(c["cad"], 4) == 0.0338
    short = etl.glue_run_cost({"ExecutionTime": 20, "NumberOfWorkers": 2, "WorkerType": "G.1X"})
    assert short["dpu_s"] == 120 and short["how"] == "ExecutionTime x DPU"        # the 1-minute minimum


def test_runs_report_prints_each_run_and_the_total(lake, monkeypatch):
    import etl
    real, _ = lake

    class Glue:
        def get_job_runs(self, **kw):
            return {"JobRuns": [{"Id": "jr_aaaaaaaaaaaa1", "JobRunState": "SUCCEEDED", "ExecutionTime": 95,
                                 "DPUSeconds": 191.0}, {"Id": "jr_bbbbbbbbbbbb2", "JobRunState": "TIMEOUT",
                                                        "ExecutionTime": 70, "DPUSeconds": 140.0}]}

    class S:
        def client(self, name):
            return Glue()
    out = []
    total = etl.runs_report(S(), log=out.append)
    assert round(total, 4) == round(331 / 3600 * 0.44, 4) and out[-1].startswith("total    0.0405 USD")


# ---- notification-merge [R90]

def test_notification_merge_keeps_another_recipes_entry_through_up_and_clean_up(lake, monkeypatch):
    import clean_up
    import etl
    real, bucket = lake
    s3 = real.client("s3")
    real.client("sqs").create_queue(QueueName="quality-gate")
    other = {"Id": "quality-gate", "QueueArn": "arn:aws:sqs:ca-central-1:123456789012:quality-gate",
             "Events": ["s3:ObjectCreated:*"], "Filter": {"Key": {"FilterRules": [
                 {"Name": "prefix", "Value": "raw/orders/"}]}}}
    s3.put_bucket_notification_configuration(Bucket=bucket, NotificationConfiguration={"QueueConfigurations": [other]})
    etl.up(real, deps=False, log=lambda *a: None, sleep=lambda s: None)
    config = s3.get_bucket_notification_configuration(Bucket=bucket)
    assert [e["Id"] for e in config["QueueConfigurations"]] == ["quality-gate"]
    assert [e["Id"] for e in config["LambdaFunctionConfigurations"]] == ["recipe-s3-event-etl"]
    assert clean_up.clean(real, yes=True, log=lambda *a: None) == 0
    config = s3.get_bucket_notification_configuration(Bucket=bucket)
    assert "LambdaFunctionConfigurations" not in config
    assert [e["Id"] for e in config["QueueConfigurations"]] == ["quality-gate"]


def test_notification_merge_an_overlapping_entry_stops_up_naming_its_id():
    """S3 refuses two entries whose prefixes and suffixes overlap for one event type (moto does not): the error
    names the other entry's Id."""
    import etl

    class S3:
        def get_bucket_notification_configuration(self, Bucket):
            return {"LambdaFunctionConfigurations": [{"Id": "a3-quality-gate", "LambdaFunctionArn": "arn:x",
                                                      "Events": ["s3:ObjectCreated:*"]}]}

        def put_bucket_notification_configuration(self, **kw):
            raise ClientError({"Error": {"Code": "InvalidArgument", "Message": "Configurations overlap. "
                               "Configurations on the same bucket cannot share a common event type."}},
                              "PutBucketNotificationConfiguration")
    with pytest.raises(SystemExit, match="overlap another entry's \\(a3-quality-gate\\)"):
        etl.add_entry(S3(), "b", {"Id": "recipe-s3-event-etl", "LambdaFunctionArn": "arn:y",
                                  "Events": ["s3:ObjectCreated:*"]})


class NotValidatedS3:
    """S3 that refuses the first `refusals` writes of the configuration as it did right after AddPermission."""

    def __init__(self, refusals):
        self.refusals, self.puts = refusals, 0

    def get_bucket_notification_configuration(self, Bucket):
        return {}

    def put_bucket_notification_configuration(self, **kw):
        self.puts += 1
        if self.puts <= self.refusals:
            raise ClientError({"Error": {"Code": "InvalidArgument", "Message": "Unable to validate the following "
                               "destination configurations"}}, "PutBucketNotificationConfiguration")


def test_up_writes_the_entry_again_while_s3_cannot_validate_the_function():
    """Live, 2026-11-30: PutBucketNotificationConfiguration straight after AddPermission was refused once with
    "Unable to validate the following destination configurations", and up stopped before the trigger."""
    import etl
    s3, waits, out = NotValidatedS3(2), [], []
    etl.add_entry(s3, "b", {"Id": "recipe-s3-event-etl", "LambdaFunctionArn": "arn:y"}, sleep=waits.append,
                  log=out.append)
    assert s3.puts == 3 and waits == [6, 6]
    assert len(out) == 2 and "try 1 of 10" in out[0] and "try 2 of 10" in out[1]


def test_up_raises_s3s_error_when_the_entry_is_refused_at_every_try():
    import etl
    s3, waits = NotValidatedS3(10 ** 6), []
    with pytest.raises(ClientError, match="Unable to validate the following destination configurations"):
        etl.add_entry(s3, "b", {"Id": "recipe-s3-event-etl", "LambdaFunctionArn": "arn:y"}, sleep=waits.append,
                      log=lambda *a: None)
    assert s3.puts == 10 and waits == [6] * 9                # 54 s of waits, then S3's own error


def test_up_passes_its_sleep_and_log_to_the_entrys_tries(lake, monkeypatch):
    import etl
    real, _ = lake
    got, real_add = {}, etl.add_entry

    def add(s3, bucket, entry, sleep, log):
        got.update(sleep=sleep, log=log)
        return real_add(s3, bucket, entry, sleep, log)

    monkeypatch.setattr(etl, "add_entry", add)
    sleep, log = (lambda s: None), (lambda *a: None)
    etl.up(real, deps=False, log=log, sleep=sleep)
    assert got == {"sleep": sleep, "log": log}


# ---- defects of the live run, 2026-11-23

def test_source_key_is_the_bare_key_on_the_athena_path_too():
    """The Glue job and the offline load write source_key without s3://<bucket>/; the Athena path wrote "$path"."""
    expr = athena_load.source_key_sql("recipe-lake-123456789012")
    sql = athena_load.source_sql("recipe_lake", "recipe-lake-123456789012", {"2026-11-23": ["stage/x.jsonl"]})
    assert f"{expr} AS source_key" in sql and '"$path" AS source_key' not in sql
    got = duckdb.sql("SELECT " + expr.replace('"$path"', "'s3://recipe-lake-123456789012/stage/trip-events/dt=2026-11-23/a.jsonl'"))
    assert got.fetchall()[0][0] == "stage/trip-events/dt=2026-11-23/a.jsonl"


def test_with_athena_the_check_function_does_not_start_a_load(lake, monkeypatch):
    """Live: the check's role has no Athena actions, and its start was recorded as a failed run."""
    real, bucket = lake
    monkeypatch.setenv("ENGINE", "athena")
    key = "raw/trip-events/dt=2026-11-23/0905-a.jsonl"
    real.client("s3").put_object(Bucket=bucket, Key=key, Body=(json.dumps(GOOD) + "\n").encode())
    assert check.check_object(bucket, key, "0A1B", real, start=True, log=lambda *a: None)["good"] == 1
    assert control.runs(control.ddb(real)) == []


def test_up_attaches_no_managed_policy_and_the_glue_role_names_its_catalog_entries(lake):
    """Live: iam:AttachRolePolicy was refused where CreateRole and PutRolePolicy were allowed."""
    import etl
    real, _ = lake
    etl.up(real, deps=False, log=lambda *a: None, sleep=lambda s: None)
    iam = real.client("iam")
    for role in etl.names()["roles"].values():
        assert iam.list_attached_role_policies(RoleName=role)["AttachedPolicies"] == []
    doc = iam.get_role_policy(RoleName="recipe-etl-glue-role", PolicyName="s3-event-etl")["PolicyDocument"]
    doc = json.loads(doc) if isinstance(doc, str) else doc
    glue = next(s for s in doc["Statement"] if "glue:UpdateTable" in s["Action"])
    assert all("recipe_lake" in r or r.endswith(":catalog") for r in glue["Resource"])
    sweep_doc = iam.get_role_policy(RoleName="recipe-etl-sweep-role", PolicyName="s3-event-etl")["PolicyDocument"]
    sweep_doc = json.loads(sweep_doc) if isinstance(sweep_doc, str) else sweep_doc
    assert any("s3:GetBucketLocation" in s["Action"] for s in sweep_doc["Statement"])      # "Unable to verify ... bucket"


def test_a_second_up_with_another_engine_reaches_the_functions_environment(lake, monkeypatch):
    import etl
    real, _ = lake
    etl.up(real, deps=False, log=lambda *a: None, sleep=lambda s: None)
    monkeypatch.setenv("ENGINE", "athena")
    monkeypatch.setenv("ETL_MIN_GAP_MIN", "30")
    etl.up(real, deps=False, log=lambda *a: None, sleep=lambda s: None)
    env = real.client("lambda").get_function_configuration(FunctionName="recipe-etl-sweep")["Environment"]["Variables"]
    assert env["ENGINE"] == "athena" and env["ETL_MIN_GAP_MIN"] == "30"


def test_with_athena_up_creates_the_iceberg_table(lake, monkeypatch):
    """Live: nothing made trip_events_clean without a Glue run, and the first MERGE found no table."""
    import etl
    import tags
    real, _ = lake
    monkeypatch.setenv("ENGINE", "athena")
    etl.up(real, deps=False, log=lambda *a: None, sleep=lambda s: None)
    assert tags.recorded("glue-table", "recipe_lake.trip_events_clean") == "created"
    ddl = etl_job.athena_table_ddl("recipe_lake", "b")
    assert "'table_type' = 'ICEBERG'" in ddl and "PARTITIONED BY (event_day)" in ddl
    assert "LOCATION 's3://b/lake/trip_events_clean/'" in ddl


def test_clean_up_records_every_delete_in_the_ledger(lake, monkeypatch):
    """Live: the teardown found ledger rows still `created` for tables and roles this clean-up had deleted."""
    import clean_up
    import etl
    import tags
    real, _ = lake
    monkeypatch.setenv("ENGINE", "athena")
    etl.up(real, deps=False, log=lambda *a: None, sleep=lambda s: None)
    made = {(r["type"], r["name"]) for r in tags.ledger_rows() if r["state"] == "created"}
    assert clean_up.clean(real, yes=True, log=lambda *a: None) == 0
    still = {k for k in made if tags.recorded(*k) == "created"}
    # kept on purpose: the bucket and workgroup (lake.py down) and the database (other recipes' tables)
    assert {k for k, _ in still} <= {"s3-bucket", "athena-workgroup", "glue-database"}, still


def test_up_waits_until_a_function_reads_its_environment():
    """Live: a function made seconds after its new role failed every call with KMSAccessDeniedException, and S3's
    events of one landing were all lost; up now invokes each function and writes its environment again until it
    answers."""
    import io
    import etl

    class Lam:
        def __init__(self):
            self.calls, self.updates, self.broken = 0, 0, False

        def invoke(self, FunctionName, Payload):
            self.calls += 1
            if self.calls == 1 or self.broken:
                raise ClientError({"Error": {"Code": "KMSAccessDeniedException", "Message": "unable to decrypt"}},
                                  "Invoke")
            if self.calls == 2:
                return {"FunctionError": "Unhandled", "Payload": io.BytesIO(b'{"errorMessage": "x"}')}
            return {"Payload": io.BytesIO(b'{"ready": true}')}

        def update_function_configuration(self, **kw):
            self.updates += 1

        def get_waiter(self, name):
            return type("W", (), {"wait": lambda self, **kw: None})()

    lam = Lam()
    s = type("S", (), {"client": lambda self, name: lam})()
    out = []
    etl.wait_ready(s, "recipe-etl-check", {"PREFIX": "recipe"}, sleep=lambda x: None, log=out.append)
    assert lam.calls == 3 and lam.updates == 2 and "KMSAccessDeniedException" in out[0]
    lam.broken = True                                  # never answers
    with pytest.raises(SystemExit, match="does not answer after 2 tries"):
        etl.wait_ready(s, "recipe-etl-check", {}, tries=2, sleep=lambda x: None, log=out.append)


def test_both_handlers_answer_ready_without_work():
    assert check.handler({"ready": True}) == {"ready": True}
    assert sweep.handler({"ready": True}) == {"ready": True}


def test_clean_up_says_already_gone_and_keeps_the_ledger_right(lake, monkeypatch):
    """Glue DeleteJob and SNS DeleteTopic succeed on a missing name, so a second clean-up printed "removed" for
    what the first had deleted (live, 2026-11-23). Now each resource is asked for first."""
    import clean_up
    import etl
    import tags
    real, _ = lake
    etl.up(real, deps=False, log=lambda *a: None, sleep=lambda s: None)
    real.client("glue").delete_job(JobName="recipe-etl")             # gone before the clean-up, ledger `created`
    dry = []
    assert clean_up.clean(real, yes=False, log=dry.append) == 0
    assert "already gone Glue job recipe-etl" in dry and "would remove function recipe-etl-check" in dry
    assert tags.recorded("glue-job", "recipe-etl") == "created"       # a dry run writes no ledger row
    first = []
    assert clean_up.clean(real, yes=True, log=first.append) == 0
    assert "already gone Glue job recipe-etl" in first and "removed  topic recipe-etl-alerts" in first
    assert tags.recorded("glue-job", "recipe-etl") == "deleted"
    again = []
    assert clean_up.clean(real, yes=True, log=again.append) == 0
    assert not [ln for ln in again if ln.startswith("removed")], again
    assert "already gone topic recipe-etl-alerts" in again and "already gone Glue job recipe-etl" in again


# ---- defects of the live run, 2026-11-30: a refused Athena count left scripts/live_run.sh waiting; a database name
# that starts with a digit

LIVE_RUN = Path(__file__).resolve().parents[1] / "scripts" / "live_run.sh"
ATHENA_OK = ('aws() { case "$2" in start-query-execution) echo q-1;; get-query-execution) echo SUCCEEDED;; '
             'get-query-results) echo 2511;; esac; }')


def run_query(stand_in: str) -> subprocess.CompletedProcess:
    """query() cut out of scripts/live_run.sh and run under the script's own options, with a shell function standing
    in for `aws`. A wait that does not end is stopped after 20 s and fails the test."""
    text = LIVE_RUN.read_text()
    body = text[text.index("query() {"):]
    body = body[:body.index("\n}\n") + 3]
    script = f"set -uo pipefail\nPREFIX=recipe\nsleep() {{ :; }}\n{stand_in}\n{body}query 'SELECT 1'\necho \"returned $?\"\n"
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=20)


@pytest.mark.skipif(shutil.which("bash") is None, reason="scripts/live_run.sh is a bash script")
@pytest.mark.parametrize("stand_in, said", [
    ('aws() { echo "An error occurred (AccessDeniedException)" >&2; return 254; }', "query not started"),
    ('aws() { [ "$2" = start-query-execution ]; }', "query not started"),                      # no error and no id
    ('aws() { [ "$2" = start-query-execution ] && echo q-1; }', "query q-1: its state was not read")],
    ids=["the start is refused", "the start gives no id", "the state cannot be read"])
def test_the_live_runs_query_ends_its_wait_when_the_start_or_the_state_call_fails(stand_in, said):
    got = run_query(stand_in)
    assert said in got.stdout and got.stdout.rstrip().endswith("returned 1"), got


@pytest.mark.skipif(shutil.which("bash") is None, reason="scripts/live_run.sh is a bash script")
def test_the_live_runs_query_prints_state_and_rows_and_its_script_parses():
    got = run_query(ATHENA_OK)
    assert got.stdout.split() == ["SUCCEEDED", "2511", "returned", "0"], got
    assert subprocess.run(["bash", "-n", str(LIVE_RUN)]).returncode == 0


def test_the_database_name_is_quoted_where_athena_reads_it():
    """Athena refuses an unquoted database name that starts with a digit in a query; a PREFIX such as 436c-team
    gives one."""
    sql = athena_load.source_sql("436c_team_lake", "b", {"2026-11-23": ["stage/x.jsonl"]})
    assert 'FROM "436c_team_lake".trip_events_stage ' in sql
    assert 'FROM \\"$DB\\".trip_events_clean' in LIVE_RUN.read_text()


# ---- defects of the live runs, 2026-11-30: S3 sent no event for objects landed seconds after the trigger was
# written, and the script waited without end for the copy; etl.py up failed and the script went on

def cut(*names: str) -> str:
    """The named functions cut out of scripts/live_run.sh."""
    text, out = LIVE_RUN.read_text(), []
    for name in names:
        body = text[text.index(f"\n{name}() {{") + 1:]
        first = body[:body.index("\n")]
        out.append(first + "\n" if first.endswith("}") else body[:body.index("\n}\n") + 3])
    return "".join(out)


def run_cut(names: tuple, stand_in: str, call: str) -> subprocess.CompletedProcess:
    """Functions of the script under its own options, `aws`, `uv` and `sleep` replaced first: no call leaves the
    test, and a wait takes no time."""
    script = (f"set -uo pipefail\nPREFIX=recipe\nB=recipe-lake-1\nsleep() {{ :; }}\nuv() {{ :; }}\n{stand_in}\n"
              f"{cut(*names)}{call}\necho \"returned $?\"\n")
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=20)


@pytest.mark.skipif(shutil.which("bash") is None, reason="scripts/live_run.sh is a bash script")
def test_the_live_runs_query_ends_its_wait_at_its_limit():
    got = run_query('aws() { case "$2" in start-query-execution) echo q-1;; get-query-execution) echo RUNNING;; esac; }')
    assert got.stdout.splitlines() == ["waited 300 s for query q-1 to end: the clean-up follows", "returned 1"], got


@pytest.mark.skipif(shutil.which("bash") is None, reason="scripts/live_run.sh is a bash script")
def test_a_wait_of_the_live_run_ends_at_its_limit_with_one_line_or_when_its_command_succeeds():
    got = run_cut(("wait_for",), "aws() { :; }", 'wait_for 30 15 "for nothing: the clean-up follows" false')
    assert got.stdout.splitlines() == ["waited 30 s for nothing: the clean-up follows", "returned 1"], got
    third = 'third() { tries=$((${tries:-0} + 1)); [ "$tries" -ge 3 ]; }'
    got = run_cut(("wait_for",), f"aws() {{ :; }}\n{third}", 'wait_for 30 15 "for the third try" third')
    assert got.stdout.splitlines() == ["returned 0"], got


GLUE_STATES = ('aws() {{ case "$2" in get-job-runs) n=$(($(cat "$T/n" 2>/dev/null || echo 0) + 1)); echo $n > "$T/n"; '
               '[ $n -le {none} ] && echo None || echo jr_1;; get-job-run) echo {state};; esac; }}')


@pytest.mark.skipif(shutil.which("bash") is None, reason="scripts/live_run.sh is a bash script")
def test_the_live_run_waits_for_a_glue_run_that_has_not_started_yet_and_stops_at_15_minutes(tmp_path):
    """The sweep starts the first run after it has staged the last object: the job may have no run for a moment."""
    names = ("wait_for", "last_run", "run_ended", "wait_run")
    got = run_cut(names, f"T={tmp_path}\n" + GLUE_STATES.format(none=2, state="SUCCEEDED"), "wait_run")
    assert got.stdout.splitlines() == ["SUCCEEDED", "returned 0"], got
    (tmp_path / "n").unlink()
    got = run_cut(names, f"T={tmp_path}\n" + GLUE_STATES.format(none=0, state="RUNNING"), "wait_run")
    assert got.stdout.splitlines() == ["waited 900 s for the latest run of recipe-etl to end: the clean-up follows",
                                       "returned 1"], got
    (tmp_path / "n").unlink()
    got = run_cut(names, f"T={tmp_path}\n" + GLUE_STATES.format(none=10 ** 6, state="RUNNING"), "wait_run")
    assert got.stdout.splitlines()[0].startswith("waited 900 s for the latest run") and "returned 1" in got.stdout, got


# A stand-in for `aws`, `uv` and `sleep`, for the whole script: S3 sends no event at all. Objects are staged only
# when the sweep function is invoked (and not even then with NO_SWEEP=1); Glue runs start, end SUCCEEDED and are
# held after three with a fault until `etl.py resume`; every call is written to $T/calls.
NO_EVENTS = r'''
sleep() { :; }
b64() { printf '%s\n' "$1" | base64; }
uv() {
  echo "uv $* [fault=${ETL_FAULT:-}]" >> "$T/calls"
  case "$*" in
    *"etl.py up"*) return "${UP_EXIT:-0}";;
    *"land_cases.py"*"--again") echo "raw/trip-events/dt=2026-11-30/20261130T0931Z-$RUN-again.jsonl" >> "$T/raw";;
    *"land_cases.py"*) for i in $(seq -w 1 40); do echo "raw/trip-events/dt=2026-11-30/20261130T09${i}Z-$RUN.jsonl"; done > "$T/raw";;
    *"etl.py resume") touch "$T/resumed";;
    *"etl.py sweep")
      if [ "$(cat "$T/faults" 2>/dev/null)" = 111 ] && [ ! -e "$T/resumed" ]; then echo "no start: held after 3 failed runs"; return 0; fi
      [ -n "${ETL_FAULT:-}" ] && printf 1 >> "$T/faults"
      echo x >> "$T/runs";;
  esac
}
aws() {
  echo "aws $*" >> "$T/calls"
  case "$1 $2" in
    "sts get-caller-identity") echo 123456789012;;
    "s3 ls") case "$3" in
        */raw/*) sed 's/^/2026-11-30 09:00:00 100 /' "$T/raw" 2>/dev/null;;
        */stage/trip-events/) sed 's/^/2026-11-30 09:00:00 100 /' "$T/staged" 2>/dev/null;;
      esac;;
    "lambda invoke") case "$*" in
        *"--invocation-type Event"*)            # the sweep: every raw object with no item is checked, then a start
          [ -n "${NO_SWEEP:-}" ] && return 0
          sed -e 's#^raw/#stage/#' -e 's#\.jsonl$#-00000000000000000000000000000000.jsonl#' "$T/raw" > "$T/staged"
          [ "$ENGINE" = glue ] && [ ! -e "$T/runs" ] && echo x > "$T/runs"; return 0;;
        *etl-check*) b64 "repeat   raw/trip-events/dt=2026-11-30/20261130T0931Z-$RUN.jsonl";;
        *) b64 "sweep    nothing waiting";;
      esac;;
    "glue get-job-runs") [ -e "$T/runs" ] && echo "jr_$(wc -l < "$T/runs" | tr -d ' ')" || echo None;;
    "glue get-job-run") case "$*" in *JobRunState,*) echo "SUCCEEDED 95 191.0 10 None";; *) echo SUCCEEDED;; esac;;
    "dynamodb get-item") echo 00000000000000000000000000000000;;
    "dynamodb query") echo finished;;
    "athena start-query-execution") echo q-1;;
    "athena get-query-execution") echo SUCCEEDED;;
    "athena get-query-results") echo "2508 2508 0 0";;
    *) echo "[]";;
  esac
}
'''


def run_script(tmp_path, **env) -> tuple[subprocess.CompletedProcess, list[str]]:
    """The whole of scripts/live_run.sh, read by a shell that has NO_EVENTS' `aws`, `uv` and `sleep` already: the
    script's own lines run, and none of them reaches AWS or a script of the recipe."""
    import os
    (tmp_path / "t").mkdir()
    env = {**os.environ, "T": str(tmp_path / "t"), "OUT": str(tmp_path / "out.txt"), "ENGINE": "glue", **env}
    got = subprocess.run(["bash", "-c", NO_EVENTS + 'source "$0"', str(LIVE_RUN)], capture_output=True, text=True,
                         timeout=120, env=env)
    mine = '{"Records":[{"s3":{"bucket":{"name":"recipe-test-lake-'
    for left in Path("/tmp").glob("live??????-event.json"):          # the event file the script wrote in this run
        if left.stat().st_uid == os.getuid() and left.read_text().startswith(mine):
            left.unlink()
    calls = (tmp_path / "t" / "calls").read_text().splitlines()
    assert got.stdout == (tmp_path / "out.txt").read_text()
    return got, calls


CLEAN_UP = ["uv run python scripts/clean_up.py [fault=]", "uv run python scripts/clean_up.py --yes [fault=]"]


@pytest.mark.skipif(shutil.which("bash") is None, reason="scripts/live_run.sh is a bash script")
def test_the_live_run_goes_to_the_clean_up_when_up_fails(tmp_path):
    got, calls = run_script(tmp_path, UP_EXIT="1")
    out = got.stdout.splitlines()
    at = out.index("exit 1")
    assert out[at + 1:at + 3] == ["etl.py up failed: nothing is landed, the clean-up follows", "$ scripts/clean_up.py"]
    assert not [c for c in calls if "land_cases" in c or "lake.py" in c or " s3 ls s3://recipe-test-lake-123456789012/raw" in c]
    assert [c for c in calls if "clean_up.py" in c] == CLEAN_UP and "$ what is left" in out
    assert got.returncode == 1               # a run that did not do its steps does not exit 0


@pytest.mark.skipif(shutil.which("bash") is None, reason="scripts/live_run.sh is a bash script")
@pytest.mark.parametrize("engine", ["glue", "athena"])
def test_the_live_run_passes_when_s3_sends_no_event(tmp_path, engine):
    """Live: the objects landed seconds after the trigger was written got no event, and neither did the copy. The
    script invokes the sweep function once for each wait, and every later step runs."""
    got, calls = run_script(tmp_path, ENGINE=engine)
    out = got.stdout.splitlines()
    said = "for S3's events (not every object is staged): the sweep function is invoked to check the rest"
    assert [ln for ln in out if ln.startswith("waited ")] == [f"waited 120 s {said}", f"waited 60 s {said}"], got
    assert len([c for c in calls if "--invocation-type Event" in c and "recipe-test-etl-sweep" in c]) == 2
    assert "staged 40 of 40" in out and "SUCCEEDED" in out and out[out.index("SUCCEEDED") + 1] == "2508 2508 0 0"
    assert got.returncode == 0
    assert [c for c in calls if "clean_up.py" in c] == CLEAN_UP
    faults = [c.split("[fault=")[1].rstrip("]") for c in calls if c.startswith("uv run python scripts/etl.py sweep")]
    if engine == "glue":                 # two runs stopped after their MERGE and one hung, the held sweep, the run after resume
        assert faults == ["after-merge", "hang", "after-merge", "", ""] and "$ scripts/etl.py runs" in out
        assert out.count("SUCCEEDED 95 191.0 10 None") == 5
    else:
        assert faults == [] and "$ scripts/etl.py runs" not in out


@pytest.mark.skipif(shutil.which("bash") is None, reason="scripts/live_run.sh is a bash script")
def test_the_live_run_goes_to_the_clean_up_when_nothing_is_staged_within_the_limits(tmp_path):
    got, calls = run_script(tmp_path, NO_SWEEP="1")
    out = got.stdout.splitlines()
    at = out.index("waited 360 s for the sweep function to stage the rest: the clean-up follows")
    assert out[at - 1].startswith("waited 120 s for S3's events") and out[at + 1:at + 3] == ["staged 0 of 40",
                                                                                              "$ scripts/clean_up.py"]
    assert not [c for c in calls if "--again" in c] and [c for c in calls if "clean_up.py" in c] == CLEAN_UP
    assert got.returncode == 1
