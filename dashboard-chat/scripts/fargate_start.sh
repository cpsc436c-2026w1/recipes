#!/bin/bash
# Start ONE task of the app with a public address and print its URL. From here Fargate bills by the second until
# fargate_stop.sh. Refuses to start a second task.
source "$(dirname "$0")/fargate_common.sh"
guard
TASKS=$(running_tasks)
if [ -n "$TASKS" ]; then echo "already running: $TASKS"; exec bash "$HERE/fargate_url.sh"; fi
VPC=$(vpc_id); SG=$(sg_id "$VPC"); SUBNET=$(public_subnet "$VPC")   # the same VPC as fargate_deploy.sh (fargate_common.sh)
[ -z "${DRY:-}" ] || SG=sg-EXAMPLE
case $SG in sg-*) ;; *) echo "FAILED: no security group $NAME in $VPC: run fargate_deploy.sh first" >&2; exit 1 ;; esac
run aws ecs run-task --cluster "$NAME" --task-definition "$NAME" --launch-type FARGATE --count 1 \
  --network-configuration "awsvpcConfiguration={subnets=[$SUBNET],securityGroups=[$SG],assignPublicIp=ENABLED}" \
  --query 'tasks[0].taskArn' --output text
[ -z "${DRY:-}" ] || exit 0
echo "waiting until the task is RUNNING (one to two minutes)"
TASKS=$(running_tasks)
aws ecs wait tasks-running --cluster "$NAME" --tasks $TASKS
exec bash "$HERE/fargate_url.sh"
