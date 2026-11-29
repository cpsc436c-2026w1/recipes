#!/bin/bash
# Start ONE task of the app with a public address and print its URL. From here Fargate bills by the second until
# stop.sh. Refuses to start a second task.
source "$(dirname "$0")/common.sh"
guard
TASKS=$(running_tasks)
if [ -n "$TASKS" ]; then echo "already running: $TASKS"; exec bash "$HERE/url.sh"; fi
VPC=$(vpc_id); SG=$(sg_id "$VPC"); SUBNET=$(public_subnet "$VPC")   # the same VPC as deploy.sh (common.sh)
[ -z "${DRY:-}" ] || SG=sg-EXAMPLE
case $SG in sg-*) ;; *) echo "FAILED: no security group $NAME in $VPC: run deploy.sh first" >&2; exit 1 ;; esac
run aws ecs run-task --cluster "$NAME" --task-definition "$NAME" --launch-type FARGATE --count 1 \
  --network-configuration "awsvpcConfiguration={subnets=[$SUBNET],securityGroups=[$SG],assignPublicIp=ENABLED}" \
  --query 'tasks[0].taskArn' --output text
[ -z "${DRY:-}" ] || exit 0
echo "waiting until the task is RUNNING (one to two minutes)"
TASKS=$(running_tasks)
aws ecs wait tasks-running --cluster "$NAME" --tasks $TASKS
exec bash "$HERE/url.sh"
