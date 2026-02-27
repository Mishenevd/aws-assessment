import json
import os
import boto3
from datetime import datetime


def get_sns_client_for_topic(topic_arn: str):
    """
    Create SNS client in the region extracted from TopicArn.
    ARN format: arn:aws:sns:{region}:{account}:{topic}
    """
    try:
        topic_region = topic_arn.split(":")[3]
        return boto3.client("sns", region_name=topic_region)
    except Exception:
        # Fallback to default region if parsing somehow fails
        return boto3.client("sns")


def lambda_handler(event, context):
    """
    Greeter Lambda - Handles /greet endpoint
    1. Writes a record to regional DynamoDB table
    2. Publishes verification message to Unleash SNS topic
    3. Returns 200 OK with region name
    """

    region = os.environ["AWS_REGION"]
    table_name = os.environ["DYNAMODB_TABLE"]
    sns_topic_arn = os.environ["SNS_TOPIC_ARN"]
    user_email = os.environ["USER_EMAIL"]
    github_repo = os.environ["GITHUB_REPO"]

    # Regional DynamoDB (correct as-is)
    dynamodb = boto3.resource("dynamodb")

    # SNS client must match TopicArn region
    sns = get_sns_client_for_topic(sns_topic_arn)

    # Extract user info from authorizer context if available
    request_context = event.get("requestContext", {})
    authorizer = request_context.get("authorizer", {})
    jwt_claims = authorizer.get("jwt", {}).get("claims", {})
    user_sub = jwt_claims.get("sub", "unknown")

    try:
        # Write to DynamoDB
        table = dynamodb.Table(table_name)
        timestamp = datetime.utcnow().isoformat()

        item = {
            "id": f"{user_sub}_{timestamp}",
            "timestamp": timestamp,
            "region": region,
            "user_sub": user_sub,
            "source_ip": request_context.get("http", {}).get("sourceIp", "unknown"),
        }

        table.put_item(Item=item)
        print(f"Successfully wrote to DynamoDB: {item}")

        # Publish to SNS for verification (cross-region safe)
        sns_message = {
            "email": user_email,
            "source": "Lambda",
            "region": region,
            "repo": github_repo,
        }

        response = sns.publish(
            TopicArn=sns_topic_arn,
            Message=json.dumps(sns_message),
            Subject=f"Unleash Assessment - Lambda Greeter - {region}",
        )

        print(f"Successfully published to SNS. MessageId: {response.get('MessageId')}")

        # Return success response
        return {
            "statusCode": 200,
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*",
            },
            "body": json.dumps(
                {
                    "message": "Greetings from Unleash Assessment!",
                    "region": region,
                    "timestamp": timestamp,
                    "dynamodb_record_id": item["id"],
                }
            ),
        }

    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            "statusCode": 500,
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*",
            },
            "body": json.dumps(
                {
                    "error": "Internal server error",
                    "region": region,
                }
            ),
        }