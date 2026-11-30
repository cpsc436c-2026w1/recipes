"""Run the Fargate scripts against a stand-in AWS CLI."""

import os
import subprocess
from pathlib import Path

import pytest


FARGATE = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def fargate(tmp_path):
    fake_aws = tmp_path / "aws"
    fake_aws.write_text("""#!/bin/bash
call="$1 $2"
echo "$call" >> "$AWS_CALLS"
if [ "$call" = "$REFUSED_LOOKUP" ]; then
  echo 'An error occurred (AccessDeniedException): refused by the stand-in' >&2
  exit 254
fi
case "$call" in
  'sts get-caller-identity') echo '111122223333' ;;
  'ecs list-tasks')
    if [ "$CLUSTER_MISSING" = yes ]; then
      echo 'An error occurred (ClusterNotFoundException) when calling the ListTasks operation: Cluster not found.' >&2
      exit 254
    fi
    echo None
    ;;
  'ecs list-task-definitions') ;;
  'ecs describe-clusters'|'ec2 describe-security-groups') echo None ;;
  'ec2 describe-vpcs') echo vpc-example ;;
  'logs describe-log-streams'|'ecr describe-repositories'|'secretsmanager describe-secret'|'logs delete-log-group'|'ecr delete-repository'|'secretsmanager delete-secret') ;;
  *) echo "Unexpected AWS call: $*" >&2; exit 1 ;;
esac
""")
    fake_aws.chmod(0o755)
    calls = tmp_path / "calls"

    def run(script, *args, refused="", missing=False):
        env = {
            **os.environ,
            "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
            "AWS_CALLS": str(calls),
            "AWS_REGION": "ca-central-1",
            "REFUSED_LOOKUP": refused,
            "CLUSTER_MISSING": "yes" if missing else "no",
            "EXEC_ROLE_ARN": "existing-role",
        }
        env.pop("DRY", None)
        result = subprocess.run(
            ["bash", str(FARGATE / script), *args],
            env=env, capture_output=True, text=True, timeout=10,
        )
        return result, calls.read_text().splitlines()

    return run


@pytest.mark.parametrize("lookup", [
    "ecs list-task-definitions",
    "ecs describe-clusters",
    "ec2 describe-security-groups",
    "ec2 describe-vpcs",
    "ecs list-tasks",
])
def test_teardown_reports_refused_lookups_and_keeps_cleaning(fargate, lookup):
    result, calls = fargate("fargate_teardown.sh", "--yes", refused=lookup)

    assert result.returncode == 1
    assert "FAILED look-up:" in result.stderr
    assert "AccessDeniedException" in result.stderr
    assert "NOT DONE:" in result.stderr
    assert "done: everything" not in result.stdout
    assert "secretsmanager delete-secret" in calls


@pytest.mark.parametrize("script", ["fargate_stop.sh", "fargate_start.sh", "fargate_url.sh"])
def test_task_commands_report_a_refused_list_tasks(fargate, script):
    result, calls = fargate(script, refused="ecs list-tasks")

    assert result.returncode == 1
    assert "FAILED look-up: aws ecs list-tasks" in result.stderr
    assert "tasks still running:" not in result.stdout
    assert "no task is running" not in result.stdout
    assert calls[-1] == "ecs list-tasks"


def test_teardown_accepts_an_already_removed_cluster(fargate):
    result, calls = fargate("fargate_teardown.sh", "--yes", missing=True)

    assert result.returncode == 0, result.stderr
    assert "tasks still running: 0" in result.stdout
    assert "done: everything" in result.stdout
    assert "ecs delete-cluster" not in calls
    assert "ecs stop-task" not in calls
