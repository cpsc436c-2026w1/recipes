"""What the live teardown of ext-backfill and s3-event-etl (2026-11-23) found, offline in moto: the kinds it left
for a person, a ledger row without an ARN, the IAM route dropped by one refused role, and a steps file per system.
And what the live teardown of this recipe's own run (2026-11-30) found: the replay's ledger row left for a person."""
import importlib.util
import json
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

import inventory
import kinds
import tags

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def team(monkeypatch, tmp_path):
    monkeypatch.setenv("PREFIX", "t00")
    monkeypatch.setenv("TEAM", "t00")
    monkeypatch.setenv("RESOURCES_DOC", str(tmp_path / "resources.md"))


def test_glue_job_sns_topic_schedule_and_notification_entry_are_asked_for_and_deleted(aws, team):
    account = aws.client("sts").get_caller_identity()["Account"]
    glue, sns, sch, s3 = aws.client("glue"), aws.client("sns"), aws.client("scheduler"), aws.client("s3")
    glue.create_job(Name="t00-etl", Role="arn:aws:iam::123456789012:role/r", Command={"Name": "glueetl",
                                                                                       "ScriptLocation": "s3://b/x"})
    sns.create_topic(Name="t00-etl-alerts")
    sch.create_schedule_group(Name="t00-g")
    sch.create_schedule(Name="hourly", GroupName="t00-g", ScheduleExpression="rate(1 hour)",
                        FlexibleTimeWindow={"Mode": "OFF"},
                        Target={"Arn": "arn:aws:lambda:ca-central-1:123456789012:function:f", "RoleArn": "arn:aws:iam::123456789012:role/r"})
    bucket = f"t00-lake-{account}"
    s3.create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": "ca-central-1"})
    aws.client("sqs").create_queue(QueueName="q")
    q = f"arn:aws:sqs:ca-central-1:{account}:q"
    s3.put_bucket_notification_configuration(Bucket=bucket, NotificationConfiguration={"QueueConfigurations": [
        {"Id": "t00-s3-event-etl", "QueueArn": q, "Events": ["s3:ObjectCreated:*"]},
        {"Id": "quality-gate", "QueueArn": q, "Events": ["s3:ObjectRemoved:*"]}]})
    for kind, name in (("glue-job", "t00-etl"), ("sns-topic", "t00-etl-alerts"), ("schedule", "t00-g/hourly"),
                       ("s3-notification", "t00-s3-event-etl")):
        k = kinds.KINDS[kind]
        assert k.exists(aws, name), kind
        k.delete(aws, name)
        assert not k.exists(aws, name), kind
    left = s3.get_bucket_notification_configuration(Bucket=bucket)["QueueConfigurations"]
    assert [e["Id"] for e in left] == ["quality-gate"]                     # the other entry is kept


def test_a_ledger_row_without_an_arn_merges_with_the_tag_route_and_has_its_own_name(aws, team):
    tags.record("glue-job", "t00-etl", "created")                          # s3-event-etl records no ARN
    rows = {r.arn: r for r in inventory._ledger("123456789012").values()}
    arn = "arn:aws:glue:ca-central-1:123456789012:job/t00-etl"
    assert arn in rows and rows[arn].id == "t00-etl"
    inventory._add(rows, arn, "tag")
    assert len(rows) == 1 and rows[arn].found_by == ["ledger", "tag"]
    assert inventory.Row("s3-notification", "t00-s3-event-etl", "s3-notification:t00-s3-event-etl").id == \
        "t00-s3-event-etl"                                                 # not an ARN: its name


def test_a_role_whose_tags_are_refused_does_not_drop_the_iam_route(aws, team, monkeypatch):
    iam = aws.client("iam")
    trust = json.dumps({"Version": "2012-10-17", "Statement": []})
    iam.create_role(RoleName="InnovationSandbox-lease-role", AssumeRolePolicyDocument=trust)
    iam.create_role(RoleName="t00-role", AssumeRolePolicyDocument=trust, Tags=[{"Key": "Team", "Value": "t00"}])
    real_client = aws.client

    def client(name, **kw):
        c = real_client(name, **kw)
        if name == "iam":
            real = c.list_role_tags

            def list_role_tags(RoleName):
                if RoleName.startswith("InnovationSandbox"):
                    raise ClientError({"Error": {"Code": "AccessDenied", "Message": "explicit deny"}}, "ListRoleTags")
                return real(RoleName=RoleName)
            c.list_role_tags = list_role_tags
        return c
    monkeypatch.setattr(aws, "client", client)
    lines = []
    rows = inventory.take(aws, log=lines.append)
    assert [r.name for r in rows if "IAM" in r.found_by] == ["t00-role"]
    assert not [ln for ln in lines if ln.startswith("refused")]
    assert lines == ["skipped  1 IAM roles whose tags are refused (the account's own, not the team's)"]


def test_a_steps_file_per_system(tmp_path):
    spec = importlib.util.spec_from_file_location("teardown_lf", ROOT / "scripts" / "teardown.py")
    teardown = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(teardown)
    for name in ("teardown-backfill.toml", "teardown-s3etl.toml"):
        steps = teardown.steps(ROOT / "scripts" / name)
        assert steps[-1]["command"] == "scripts/lake.py down --yes" and steps[0]["command"].startswith("cd ../")


# ---- the live teardown of 2026-11-30: the ledger row `s3-replay` that scripts/demo_run.py writes

BUCKET = "t00-lake-123456789012"            # moto's account
RAW = "raw/trip-events/dt=2026-11-30/20261130T0900Z-"


def load_teardown():
    spec = importlib.util.spec_from_file_location("teardown_replay", ROOT / "scripts" / "teardown.py")
    teardown = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(teardown)
    return teardown


def keys(s3) -> list[str]:
    return sorted(o["Key"] for o in s3.list_objects_v2(Bucket=BUCKET).get("Contents", []))


@pytest.fixture(params=["teardown.toml", ""], ids=["the steps of teardown.toml", "no steps"])
def steps_file(request, tmp_path):
    """The recipe's own steps (scripts/lake.py down runs last), or none: then the teardown's own deletes do the work."""
    (tmp_path / "none.toml").write_text("")
    return ROOT / "scripts" / request.param if request.param else tmp_path / "none.toml"


def test_the_replay_kind_finds_and_deletes_the_files_of_its_run_id_only(aws, team):
    import lake
    s3, k = aws.client("s3"), kinds.KINDS["s3-replay"]
    assert not k.exists(aws, "run-1")                                       # no bucket: nothing of the run is there
    lake.up(aws, log=lambda *_: None)
    others = [RAW + "run-10.jsonl", RAW + "teamrun.jsonl", "team/own.csv"]  # a run whose id starts alike; a team's own
    for key in [RAW + "run-1.jsonl", RAW + "run-1-again.jsonl", *others]:
        s3.put_object(Bucket=BUCKET, Key=key, Body=b"{}\n")
    assert k.exists(aws, "run-1")
    k.delete(aws, "run-1")
    assert not k.exists(aws, "run-1") and keys(s3) == sorted(others)


def test_a_teardown_with_a_replay_row_is_complete(aws, team, steps_file):
    import lake
    lake.up(aws, log=lambda *_: None)
    aws.client("s3").put_object(Bucket=BUCKET, Key=RAW + "run-1.jsonl", Body=b"{}\n")
    tags.record("s3-replay", "run-1", "created", script="scripts/demo_run.py", clean="scripts/lake.py down")
    teardown, lines = load_teardown(), []
    assert teardown.teardown(aws, log=lines.append, dry_run=True, steps_file=steps_file) == 0
    assert any(ln.startswith("would delete") and ln.endswith(" run-1") for ln in lines), lines
    # the bucket goes before the row is asked for (by the last step, or by the teardown itself): the row is then gone too
    assert teardown.teardown(aws, log=lines.append, steps_file=steps_file) == 0, lines
    assert lines[-1].startswith("teardown complete: 0 still there, 0 by hand")
    assert tags.recorded("s3-replay", "run-1") == "deleted" and tags.recorded("s3-bucket", BUCKET) == "deleted"


def test_a_teardown_with_a_replay_row_keeps_a_borrowed_bucket_and_the_files_of_others(aws, team, steps_file):
    import lake
    s3 = aws.client("s3")
    s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "ca-central-1"})
    others = [RAW + "teamrun.jsonl", "team/own.csv"]
    for key in [RAW + "run-1.jsonl", *others]:
        s3.put_object(Bucket=BUCKET, Key=key, Body=b"{}\n")
    assert lake.up(aws, log=lambda *_: None) == "borrowed"
    tags.record("s3-replay", "run-1", "created", script="scripts/demo_run.py", clean="scripts/lake.py down")
    teardown, lines = load_teardown(), []
    assert teardown.teardown(aws, log=lines.append, steps_file=steps_file) == 0, lines
    assert lines[-1].startswith("teardown complete: 0 still there, 0 by hand")
    assert keys(s3) == sorted(others)                                       # the bucket and what is not the run's
    assert tags.recorded("s3-replay", "run-1") == "deleted" and tags.recorded("s3-bucket", BUCKET) == "borrowed"
