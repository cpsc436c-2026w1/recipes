"""Remove everything this recipe creates for one $PREFIX, in AWS (ca-central-1) or on this machine.

    PREFIX=recipe-yourname uv run python scripts/clean_up.py            # lists what it would delete; deletes nothing
    PREFIX=recipe-yourname uv run python scripts/clean_up.py --yes      # AWS: all three representatives, then .local/
    uv run python scripts/clean_up.py --local --yes                  # only the offline files in .local/

Every step is attempted, also after one fails. Each line says what was removed, what was absent (already gone), or
what FAILED and why; with a failed step the exit code is 1. Running it twice is safe.
"""
import argparse
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

from botocore.exceptions import BotoCoreError, ClientError

HERE = Path(__file__).resolve().parent
for folder in (HERE.parent, HERE.parent / "src"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from scripts.tags import ledger_rows, record  # noqa: E402
from skeleton.aws import workgroup_arn  # noqa: E402
from skeleton.config import TAG, account_id, names, session  # noqa: E402
from skeleton.lake_local import LOCAL_ROOT  # noqa: E402

# Error codes that mean "already gone": such a step is reported as absent, not as a failure.
GONE = {"ResourceNotFoundException", "ResourceNotFound", "NotFoundException", "NotFound", "404", "NoSuchEntity",
        "NoSuchBucket", "EntityNotFoundException", "QueueDoesNotExist", "AWS.SimpleQueueService.NonExistentQueue"}


class Steps:
    """Runs every clean-up step, also after one fails, and keeps what happened to each (README, Cost and clean-up).

    removed: deleted now (with dry_run: would be deleted). absent: was already gone. failed: the call was refused or
    broke; the text says why. A clean-up with anything in `failed` must exit non-zero, so nobody reads it as done.
    """

    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
        self.removed: list[str] = []
        self.absent: list[str] = []
        self.failed: list[str] = []

    def _note(self, what: str, err: Exception) -> None:
        code = getattr(err, "response", {}).get("Error", {}).get("Code", "")
        if code in GONE:
            self.absent.append(what)
        else:
            self.failed.append(f"{what}: {code or type(err).__name__}: {err}")

    def do(self, what: str, fn=None, **kw) -> bool:
        """One delete call. True when it went through (or would, with dry_run)."""
        try:
            if fn and not self.dry_run:
                fn(**kw)
        except (ClientError, BotoCoreError, TimeoutError) as err:
            self._note(what, err)
            return False
        self.removed.append(what)
        return True

    @contextmanager
    def part(self, what: str):
        """A group of look-ups and deletes for one service: an error inside ends this part only."""
        try:
            yield
        except (ClientError, BotoCoreError, TimeoutError) as err:
            self._note(what, err)

    def report(self, log=print) -> int:
        """Print one line per step; return the exit code (1 when any step failed)."""
        verb = "would remove" if self.dry_run else "removed"
        for kind, items in ((verb, self.removed), ("absent", self.absent), ("FAILED", self.failed)):
            for item in items:
                log(f"{kind:<8} {item}")
        return 1 if self.failed else 0


def delete_versions(s3, bucket: str, objects: list[dict]) -> None:
    for start in range(0, len(objects), 1000):
        result = s3.delete_objects(
            Bucket=bucket, Delete={"Objects": objects[start:start + 1000], "Quiet": True})
        if result.get("Errors"):
            raise ClientError({"Error": result["Errors"][0]}, "DeleteObjects")


def clean_lake(s3, athena, n: dict, steps: Steps, shared_catalog: bool) -> None:
    bucket, workgroup = n["bucket"], n["workgroup"]
    rows = ledger_rows()
    created = {(r["type"], r["name"], r["arn"]): r["state"]
               for r in rows if r["script"].startswith("skeleton.")}
    owns_bucket = created.get(("s3-bucket", bucket, "")) == "created"
    owns_workgroup = created.get(("athena-workgroup", workgroup, workgroup_arn(workgroup, bucket))) == "created"
    query_ids = {name.split("/", 1)[1] for (kind, name, _), state in created.items()
                 if kind == "athena-query" and name.startswith(workgroup + "/") and state == "created"}

    data_prefixes = tuple(name.split("/", 1)[1] for (kind, name, _), state in created.items()
                          if kind == "s3-prefix" and name.startswith(bucket + "/") and state == "created")
    objects = []
    mine = []
    bucket_exists = False
    failures_before_listing = len(steps.failed)
    with steps.part(f"S3 bucket {bucket}"):
        pages = s3.get_paginator("list_object_versions").paginate(Bucket=bucket)
        for page in pages:
            objects.extend({"Key": item["Key"], "VersionId": item["VersionId"]}
                           for item in page.get("Versions", []) + page.get("DeleteMarkers", []))
        bucket_exists = True
        if owns_bucket:
            try:
                owns_bucket = TAG in s3.get_bucket_tagging(Bucket=bucket)["TagSet"]
            except ClientError as err:
                if err.response["Error"]["Code"] != "NoSuchTagSet":
                    raise
                owns_bucket = False
        for obj in objects:
            key = obj["Key"]
            result_name = key.removeprefix("athena-results/")
            own_result = (result_name != key and
                          result_name.split(".", 1)[0].removesuffix("-manifest") in query_ids)
            if key.startswith(data_prefixes) or own_result:
                mine.append(obj)
    shared = (shared_catalog or len(steps.failed) != failures_before_listing
              or (bucket_exists and (not owns_bucket or len(mine) != len(objects))))
    can_remove_workgroup = False
    with steps.part(f"Athena workgroup {workgroup}"):
        if not workgroup_exists(athena, workgroup):
            can_remove_workgroup = True
            steps.absent.append(f"Athena workgroup {workgroup}")
        elif (owns_workgroup and not shared
              and TAG in athena.list_tags_for_resource(ResourceARN=workgroup_arn(workgroup, bucket))["Tags"]):
            pages = athena.get_paginator("list_query_executions").paginate(WorkGroup=workgroup)
            foreign_queries = any(set(page["QueryExecutionIds"]) - query_ids for page in pages)
            if foreign_queries:
                can_remove_workgroup = False
                steps.absent.append(f"Athena workgroup {workgroup} (kept: other queries)")
            else:
                can_remove_workgroup = steps.do(f"Athena workgroup {workgroup}", athena.delete_work_group,
                                                WorkGroup=workgroup, RecursiveDeleteOption=True)
            if can_remove_workgroup and not steps.dry_run:
                record("athena-workgroup", workgroup, "deleted", arn=workgroup_arn(workgroup, bucket),
                       script="skeleton.clean_lake")
        else:
            steps.absent.append(f"Athena workgroup {workgroup} (kept: shared or ownership unrecorded)")
    if mine:
        if not steps.do(f"{len(mine)} skeleton object versions in {bucket}", delete_versions,
                        s3=s3, bucket=bucket, objects=mine):
            return
    if bucket_exists:
        if owns_bucket and not shared and can_remove_workgroup:
            if steps.do(f"S3 bucket {bucket}", s3.delete_bucket, Bucket=bucket) and not steps.dry_run:
                record("s3-bucket", bucket, "deleted", script="skeleton.clean_lake")
        else:
            steps.absent.append(f"S3 bucket {bucket} (kept: shared, ownership unrecorded, or cleanup incomplete)")


def clean_catalog(glue, n: dict, steps: Steps) -> bool:
    """Remove the skeleton tables and leave a database that still holds another recipe's tables."""
    database = n["database"]
    if not any(r["type"] == "glue-database" and r["name"] == f"{n['bucket']}/{database}"
               for r in ledger_rows()):
        with steps.part(f"Glue database {database}"):
            glue.get_database(Name=database)
            steps.absent.append(f"Glue database {database} (kept: ownership unrecorded)")
            return True
        return False
    names = {"updates", "updates_export", "events"}
    with steps.part(f"Glue database {database}"):
        pages = glue.get_paginator("get_tables").paginate(DatabaseName=database)
        tables = {t["Name"] for page in pages for t in page["TableList"]}
        if tables <= names:
            if steps.do(f"Glue database {database} and its tables and views", glue.delete_database, Name=database):
                return False
        else:
            for table in sorted(tables & names):
                steps.do(f"Glue table {database}.{table}", glue.delete_table, DatabaseName=database, Name=table)
            steps.absent.append(f"Glue database {database} (kept: other tables)")
            return True
    return bool(steps.failed)


def workgroup_exists(athena, name: str) -> bool:
    """Looked up in the list, page by page: asking for a missing workgroup by name is answered with the same
    error code as a bad request, which says too little to call it absent."""
    kw = {}
    while True:
        page = athena.list_work_groups(**kw)
        if name in [w["Name"] for w in page["WorkGroups"]]:
            return True
        if not page.get("NextToken"):
            return False
        kw = {"NextToken": page["NextToken"]}


def delete_role(iam, name: str) -> None:
    for p in iam.list_role_policies(RoleName=name)["PolicyNames"]:
        iam.delete_role_policy(RoleName=name, PolicyName=p)
    iam.delete_role(RoleName=name)


def clean_aws(sess, n: dict, log=print, dry_run: bool = False) -> Steps:
    fh, kin, lam, logs = (sess.client(s) for s in ("firehose", "kinesis", "lambda", "logs"))
    ddb, glue, athena, s3, iam = (sess.client(s) for s in ("dynamodb", "glue", "athena", "s3", "iam"))
    steps = Steps(dry_run)

    def unless_deleting(what: str, status: str, fn, **kw) -> None:
        """A resource an earlier clean-up is still deleting needs no second delete. A Kinesis or Firehose stream would
        refuse it ("in use"); DynamoDB accepts it without an error, so the table is only reported as already going."""
        if status == "DELETING":
            steps.absent.append(f"{what} (already being deleted)")
        else:
            steps.do(what, fn, **kw)

    # Stop what bills by the hour first: the Firehose stream, then the Kinesis stream (shard-hours).
    with steps.part(f"Firehose stream {n['firehose']}"):
        status = fh.describe_delivery_stream(DeliveryStreamName=n["firehose"])[
            "DeliveryStreamDescription"]["DeliveryStreamStatus"]
        unless_deleting(f"Firehose stream {n['firehose']}", status, fh.delete_delivery_stream,
                        DeliveryStreamName=n["firehose"])
    with steps.part(f"Kinesis stream {n['stream']}"):
        status = kin.describe_stream_summary(StreamName=n["stream"])["StreamDescriptionSummary"]["StreamStatus"]
        unless_deleting(f"Kinesis stream {n['stream']}", status, kin.delete_stream, StreamName=n["stream"],
                        EnforceConsumerDeletion=True)
    steps.do(f"function URL of {n['function']}", lam.delete_function_url_config, FunctionName=n["function"])
    steps.do(f"Lambda function {n['function']}", lam.delete_function, FunctionName=n["function"])
    steps.do(f"log group {n['log_group']}", logs.delete_log_group, logGroupName=n["log_group"])
    with steps.part(f"DynamoDB table {n['table']}"):
        status = ddb.describe_table(TableName=n["table"])["Table"]["TableStatus"]
        # The table has point-in-time recovery, so DynamoDB keeps a system backup of it after the delete, for 35 days
        # at no cost (https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/PointInTimeRecovery_Howitworks.html).
        unless_deleting(f"DynamoDB table {n['table']} (DynamoDB keeps a system backup of it for 35 days, at no cost)", status,
                        ddb.delete_table, TableName=n["table"])
    shared_catalog = clean_catalog(glue, n, steps)
    clean_lake(s3, athena, n, steps, shared_catalog)
    for role in (n["firehose_role"], n["function_role"]):
        with steps.part(f"IAM role {role}"):
            # Only a role this recipe created (it carries the recipe tag); a role you passed in by ARN stays.
            if TAG in iam.list_role_tags(RoleName=role)["Tags"]:
                steps.do(f"IAM role {role}", delete_role, iam=iam, name=role)
            else:
                steps.absent.append(f"IAM role {role} (kept: not created by this recipe)")
    steps.report(log)
    return steps


def clean_local(log=print, dry_run: bool = False) -> None:
    if LOCAL_ROOT.exists():
        if dry_run:
            log(f"would remove {LOCAL_ROOT}/")
            return
        shutil.rmtree(LOCAL_ROOT)
        log(f"removed  {LOCAL_ROOT}/")
    else:
        log(f"absent   {LOCAL_ROOT}/")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--local", action="store_true", help="only remove the offline files")
    p.add_argument("--dry-run", action="store_true", help="list what would be deleted (the default)")
    p.add_argument("--yes", action="store_true", help="delete; without it, only list what would be deleted")
    args = p.parse_args(argv)
    dry = args.dry_run or not args.yes
    failed = []
    if not args.local:
        sess = session()
        failed = clean_aws(sess, names(account=account_id(sess)), dry_run=dry).failed
    clean_local(dry_run=dry)
    if dry:
        print("Nothing deleted. Run again with --yes to delete these.")
    if failed:
        print(f"{len(failed)} steps FAILED: the clean-up is NOT complete. Fix what they say, then run it again")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
