import json
import os
import pytest
from moto import mock_aws
import boto3
from botocore.stub import Stubber, ANY

from handler import lambda_handler


@pytest.fixture
def mock_env():
    """Set up environment variables for testing"""
    os.environ["AWS_REGION"] = "us-east-1"
    os.environ["DYNAMODB_TABLE"] = "test-greetings-table"
    os.environ["SNS_TOPIC_ARN"] = "arn:aws:sns:us-east-1:123456789012:test-topic"
    os.environ["USER_EMAIL"] = "test@example.com"
    os.environ["GITHUB_REPO"] = "https://github.com/test/repo"
    yield
    for key in ["AWS_REGION", "DYNAMODB_TABLE", "SNS_TOPIC_ARN", "USER_EMAIL", "GITHUB_REPO"]:
        os.environ.pop(key, None)


@pytest.fixture
def lambda_event():
    """Mock API Gateway event"""
    return {
        "requestContext": {
            "http": {"method": "GET", "path": "/greet", "sourceIp": "127.0.0.1"},
            "authorizer": {"jwt": {"claims": {"sub": "test-user-123", "email": "user@example.com"}}},
        }
    }


@pytest.fixture
def lambda_context():
    """Mock Lambda context"""
    class MockContext:
        def __init__(self):
            self.function_name = "test-greeter"
            self.memory_limit_in_mb = 128
            self.invoked_function_arn = "arn:aws:lambda:us-east-1:123456789012:function:test-greeter"
            self.aws_request_id = "test-request-id"

    return MockContext()


def _create_dynamodb_table(region_name: str):
    dynamodb = boto3.resource("dynamodb", region_name=region_name)
    return dynamodb.create_table(
        TableName=os.environ["DYNAMODB_TABLE"],
        KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )


@mock_aws
def test_greeter_success(mock_env, lambda_event, lambda_context, monkeypatch):
    """Test successful greeting with DynamoDB write and SNS publish"""
    _create_dynamodb_table("us-east-1")

    # Create moto SNS topic in us-east-1 and set env var to its real ARN
    sns_use1 = boto3.client("sns", region_name="us-east-1")
    topic = sns_use1.create_topic(Name="test-topic")
    os.environ["SNS_TOPIC_ARN"] = topic["TopicArn"]

    # Stub publish to ensure deterministic behavior
    stubber = Stubber(sns_use1)
    stubber.add_response(
        "publish",
        {"MessageId": "msg-123"},
        {"TopicArn": topic["TopicArn"], "Message": ANY, "Subject": ANY},
    )
    stubber.activate()

    # Patch boto3.client so handler gets our stubbed SNS client
    real_client = boto3.client

    def patched_client(service_name, *args, **kwargs):
        if service_name == "sns":
            return sns_use1
        return real_client(service_name, *args, **kwargs)

    monkeypatch.setattr(boto3, "client", patched_client)

    response = lambda_handler(lambda_event, lambda_context)

    stubber.deactivate()

    assert response["statusCode"] == 200
    assert response["headers"]["Content-Type"] == "application/json"

    body = json.loads(response["body"])
    assert body["message"] == "Greetings from Unleash Assessment!"
    assert body["region"] == "us-east-1"
    assert "timestamp" in body
    assert "dynamodb_record_id" in body


@mock_aws
def test_greeter_cross_region_topic_uses_topic_region_client(mock_env, lambda_event, lambda_context, monkeypatch):
    """
    Regression test:
    Lambda executes in eu-west-1, but SNS topic is in us-east-1.
    Handler must create SNS client with region_name='us-east-1' derived from TopicArn.
    """
    os.environ["AWS_REGION"] = "eu-west-1"
    os.environ["SNS_TOPIC_ARN"] = "arn:aws:sns:us-east-1:123456789012:test-topic"

    # DynamoDB is regional (eu-west-1)
    _create_dynamodb_table("eu-west-1")

    # Stub SNS publish on a us-east-1 client
    sns_use1 = boto3.client("sns", region_name="us-east-1")
    stubber = Stubber(sns_use1)
    stubber.add_response(
        "publish",
        {"MessageId": "msg-xregion-1"},
        {"TopicArn": os.environ["SNS_TOPIC_ARN"], "Message": ANY, "Subject": ANY},
    )
    stubber.activate()

    # Ensure handler requests SNS client with region_name == 'us-east-1'
    real_client = boto3.client

    def patched_client(service_name, *args, **kwargs):
        if service_name == "sns":
            assert kwargs.get("region_name") == "us-east-1"
            return sns_use1
        return real_client(service_name, *args, **kwargs)

    monkeypatch.setattr(boto3, "client", patched_client)

    resp = lambda_handler(lambda_event, lambda_context)

    stubber.deactivate()

    assert resp["statusCode"] == 200
    body = json.loads(resp["body"])
    assert body["region"] == "eu-west-1"


@mock_aws
def test_greeter_missing_table_returns_500(mock_env, lambda_event, lambda_context, monkeypatch):
    """If DynamoDB table doesn't exist, should return 500 (even if SNS works)."""
    # Set up SNS stub so SNS won't be the reason for failure
    sns_use1 = boto3.client("sns", region_name="us-east-1")
    stubber = Stubber(sns_use1)
    stubber.add_response(
        "publish",
        {"MessageId": "msg-123"},
        {"TopicArn": os.environ["SNS_TOPIC_ARN"], "Message": ANY, "Subject": ANY},
    )
    stubber.activate()

    real_client = boto3.client

    def patched_client(service_name, *args, **kwargs):
        if service_name == "sns":
            return sns_use1
        return real_client(service_name, *args, **kwargs)

    monkeypatch.setattr(boto3, "client", patched_client)

    response = lambda_handler(lambda_event, lambda_context)

    stubber.deactivate()

    assert response["statusCode"] == 500
    body = json.loads(response["body"])
    assert "error" in body


@mock_aws
def test_greeter_missing_sns_topic_returns_500(mock_env, lambda_event, lambda_context):
    """If SNS publish fails, should return 500."""
    _create_dynamodb_table("us-east-1")

    # Leave SNS_TOPIC_ARN as a topic that does not exist in moto, and do NOT stub.
    # boto3/moto should throw and handler should return 500.
    response = lambda_handler(lambda_event, lambda_context)

    assert response["statusCode"] == 500
    body = json.loads(response["body"])
    assert "error" in body


def test_greeter_response_headers(mock_env, lambda_event, lambda_context):
    response = lambda_handler(lambda_event, lambda_context)

    assert "Access-Control-Allow-Origin" in response["headers"]
    assert response["headers"]["Access-Control-Allow-Origin"] == "*"
    assert "Content-Type" in response["headers"]


def test_greeter_response_structure(mock_env, lambda_event, lambda_context):
    response = lambda_handler(lambda_event, lambda_context)

    assert "statusCode" in response
    assert "headers" in response
    assert "body" in response
    assert isinstance(response["statusCode"], int)
    assert isinstance(response["headers"], dict)
    assert isinstance(response["body"], str)

    body = json.loads(response["body"])
    assert "region" in body


@mock_aws
def test_greeter_user_context_extraction(mock_env, lambda_event, lambda_context, monkeypatch):
    _create_dynamodb_table("us-east-1")

    sns_use1 = boto3.client("sns", region_name="us-east-1")
    topic = sns_use1.create_topic(Name="test-topic")
    os.environ["SNS_TOPIC_ARN"] = topic["TopicArn"]

    stubber = Stubber(sns_use1)
    stubber.add_response(
        "publish",
        {"MessageId": "msg-123"},
        {"TopicArn": topic["TopicArn"], "Message": ANY, "Subject": ANY},
    )
    stubber.activate()

    real_client = boto3.client

    def patched_client(service_name, *args, **kwargs):
        if service_name == "sns":
            return sns_use1
        return real_client(service_name, *args, **kwargs)

    monkeypatch.setattr(boto3, "client", patched_client)

    response = lambda_handler(lambda_event, lambda_context)

    stubber.deactivate()

    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert "test-user-123" in body["dynamodb_record_id"]


@mock_aws
def test_greeter_missing_user_context(mock_env, lambda_context, monkeypatch):
    event_no_auth = {"requestContext": {"http": {"method": "GET", "path": "/greet", "sourceIp": "127.0.0.1"}}}

    _create_dynamodb_table("us-east-1")

    sns_use1 = boto3.client("sns", region_name="us-east-1")
    topic = sns_use1.create_topic(Name="test-topic")
    os.environ["SNS_TOPIC_ARN"] = topic["TopicArn"]

    stubber = Stubber(sns_use1)
    stubber.add_response(
        "publish",
        {"MessageId": "msg-123"},
        {"TopicArn": topic["TopicArn"], "Message": ANY, "Subject": ANY},
    )
    stubber.activate()

    real_client = boto3.client

    def patched_client(service_name, *args, **kwargs):
        if service_name == "sns":
            return sns_use1
        return real_client(service_name, *args, **kwargs)

    monkeypatch.setattr(boto3, "client", patched_client)

    response = lambda_handler(event_no_auth, lambda_context)

    stubber.deactivate()

    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert "unknown" in body["dynamodb_record_id"]