import json
import os
import boto3

def lambda_handler(event, context):
    region = os.environ["AWS_REGION"]
    cluster_name = os.environ["ECS_CLUSTER"]
    task_definition = os.environ["TASK_DEFINITION"]
    subnet_id = os.environ["SUBNET_ID"]
    security_group_id = os.environ["SECURITY_GROUP_ID"]

    ecs = boto3.client("ecs", region_name=region)

    try:
        response = ecs.run_task(
            cluster=cluster_name,
            taskDefinition=task_definition,
            launchType="FARGATE",
            networkConfiguration={
                "awsvpcConfiguration": {
                    "subnets": [subnet_id],
                    "securityGroups": [security_group_id],
                    "assignPublicIp": "ENABLED",
                }
            },
            platformVersion="LATEST",
        )

        failures = response.get("failures", [])
        tasks = response.get("tasks", [])

        if failures:
            print(f"Task failures: {failures}")
            return {
                "statusCode": 500,
                "headers": {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"},
                "body": json.dumps({"error": "Failed to start ECS task", "failures": failures, "region": region}),
            }

        task_arn = tasks[0]["taskArn"] if tasks else "unknown"
        print(f"Successfully started ECS task: {task_arn}")

        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"},
            "body": json.dumps(
                {"message": "ECS task dispatched successfully", "region": region, "task_arn": task_arn, "cluster": cluster_name}
            ),
        }

    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"},
            "body": json.dumps({"error": "Internal server error", "details": str(e), "region": region}),
        }
