import json
import os
import pytest
from moto import mock_aws
import boto3
from handler import lambda_handler


@pytest.fixture
def mock_env():
    """Set up environment variables for testing"""
    os.environ['AWS_REGION'] = 'us-east-1'
    os.environ['ECS_CLUSTER'] = 'test-cluster'
    os.environ['TASK_DEFINITION'] = 'test-task-def'
    os.environ['SUBNET_ID'] = 'subnet-12345'
    os.environ['SECURITY_GROUP_ID'] = 'sg-12345'
    yield
    # Cleanup
    for key in ['ECS_CLUSTER', 'TASK_DEFINITION', 'SUBNET_ID', 'SECURITY_GROUP_ID']:
        os.environ.pop(key, None)


@pytest.fixture
def lambda_event():
    """Mock API Gateway event"""
    return {
        'requestContext': {
            'http': {
                'method': 'GET',
                'path': '/dispatch',
                'sourceIp': '127.0.0.1'
            },
            'authorizer': {
                'jwt': {
                    'claims': {
                        'sub': 'test-user-123'
                    }
                }
            }
        }
    }


@pytest.fixture
def lambda_context():
    """Mock Lambda context"""
    class MockContext:
        def __init__(self):
            self.function_name = 'test-dispatcher'
            self.memory_limit_in_mb = 128
            self.invoked_function_arn = 'arn:aws:lambda:us-east-1:123456789012:function:test-dispatcher'
            self.aws_request_id = 'test-request-id'

    return MockContext()


@mock_aws
def test_dispatcher_success(mock_env, lambda_event, lambda_context):
    """Test successful ECS task dispatch"""
    # Set up mock ECS
    ecs_client = boto3.client('ecs', region_name='us-east-1')

    # Create mock cluster
    ecs_client.create_cluster(clusterName='test-cluster')

    # Register mock task definition
    ecs_client.register_task_definition(
        family='test-task-def',
        taskRoleArn='arn:aws:iam::123456789012:role/ecsTaskRole',
        executionRoleArn='arn:aws:iam::123456789012:role/ecsTaskExecutionRole',
        networkMode='awsvpc',
        containerDefinitions=[
            {
                'name': 'test-container',
                'image': 'nginx:latest',
                'memory': 512,
            }
        ],
        requiresCompatibilities=['FARGATE'],
        cpu='256',
        memory='512'
    )

    # Mock VPC resources
    ec2_client = boto3.client('ec2', region_name='us-east-1')
    vpc = ec2_client.create_vpc(CidrBlock='10.0.0.0/16')
    subnet = ec2_client.create_subnet(
        VpcId=vpc['Vpc']['VpcId'],
        CidrBlock='10.0.1.0/24'
    )
    sg = ec2_client.create_security_group(
        GroupName='test-sg',
        Description='Test security group',
        VpcId=vpc['Vpc']['VpcId']
    )

    # Update environment with real IDs
    os.environ['SUBNET_ID'] = subnet['Subnet']['SubnetId']
    os.environ['SECURITY_GROUP_ID'] = sg['GroupId']

    # Execute Lambda handler
    response = lambda_handler(lambda_event, lambda_context)

    # Assertions
    assert response['statusCode'] == 200
    assert 'Content-Type' in response['headers']
    assert response['headers']['Content-Type'] == 'application/json'

    body = json.loads(response['body'])
    assert body['message'] == 'ECS task dispatched successfully'
    assert body['region'] == 'us-east-1'
    assert body['cluster'] == 'test-cluster'
    assert 'task_arn' in body


@mock_aws
def test_dispatcher_missing_cluster(mock_env, lambda_event, lambda_context):
    """Test handling when ECS cluster doesn't exist"""
    # Don't create cluster - should trigger error

    response = lambda_handler(lambda_event, lambda_context)

    # Should return 500 error
    assert response['statusCode'] == 500
    body = json.loads(response['body'])
    assert 'error' in body
    assert body['region'] == 'us-east-1'


@mock_aws
def test_dispatcher_invalid_task_definition(mock_env, lambda_event, lambda_context):
    """Test handling when task definition doesn't exist"""
    # Create cluster but not task definition
    ecs_client = boto3.client('ecs', region_name='us-east-1')
    ecs_client.create_cluster(clusterName='test-cluster')

    response = lambda_handler(lambda_event, lambda_context)

    # Should return 500 error
    assert response['statusCode'] == 500
    body = json.loads(response['body'])
    assert 'error' in body


def test_dispatcher_response_headers(mock_env, lambda_event, lambda_context):
    """Test that CORS headers are present"""
    response = lambda_handler(lambda_event, lambda_context)

    assert 'Access-Control-Allow-Origin' in response['headers']
    assert response['headers']['Access-Control-Allow-Origin'] == '*'
    assert 'Content-Type' in response['headers']


def test_dispatcher_response_structure(mock_env, lambda_event, lambda_context):
    """Test response structure regardless of success/failure"""
    response = lambda_handler(lambda_event, lambda_context)

    # Check basic response structure
    assert 'statusCode' in response
    assert 'headers' in response
    assert 'body' in response
    assert isinstance(response['statusCode'], int)
    assert isinstance(response['headers'], dict)
    assert isinstance(response['body'], str)

    # Body should be valid JSON
    body = json.loads(response['body'])
    assert 'region' in body
