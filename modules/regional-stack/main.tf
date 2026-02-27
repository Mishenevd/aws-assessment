# DynamoDB table for greeting logs
resource "aws_dynamodb_table" "greeting_logs" {
  name         = "unleash-assessment-greeting-logs-${var.region}"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "id"

  attribute {
    name = "id"
    type = "S"
  }

  tags = {
    Name        = "unleash-assessment-greeting-logs-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Archive Lambda functions
# NOTE: Using path.root to reference Lambda source files in root module.
# This works because the root module path is accessible from child modules,
# though it makes the module less self-contained. An alternative approach would be
# to pass lambda source paths as variables from the root module.
data "archive_file" "greeter" {
  type        = "zip"
  source_file = "${path.root}/lambda/greeter/handler.py"
  output_path = "${path.root}/.terraform/greeter-${var.region}.zip"
}

data "archive_file" "dispatcher" {
  type        = "zip"
  source_file = "${path.root}/lambda/dispatcher/handler.py"
  output_path = "${path.root}/.terraform/dispatcher-${var.region}.zip"
}

# Greeter Lambda function
resource "aws_lambda_function" "greeter" {
  filename         = data.archive_file.greeter.output_path
  function_name    = "unleash-assessment-greeter-${var.region}"
  role             = aws_iam_role.greeter_lambda.arn
  handler          = "handler.lambda_handler"
  source_code_hash = data.archive_file.greeter.output_base64sha256
  runtime          = "python3.11"
  timeout          = 30

  environment {
    variables = {
      DYNAMODB_TABLE = aws_dynamodb_table.greeting_logs.name
      SNS_TOPIC_ARN  = var.unleash_sns_topic_arn
      USER_EMAIL     = var.user_email
      GITHUB_REPO    = var.github_repo
    }
  }

  tags = {
    Name        = "unleash-assessment-greeter-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Dispatcher Lambda function
resource "aws_lambda_function" "dispatcher" {
  filename         = data.archive_file.dispatcher.output_path
  function_name    = "unleash-assessment-dispatcher-${var.region}"
  role             = aws_iam_role.dispatcher_lambda.arn
  handler          = "handler.lambda_handler"
  source_code_hash = data.archive_file.dispatcher.output_base64sha256
  runtime          = "python3.11"
  timeout          = 30

  environment {
    variables = {
      ECS_CLUSTER       = aws_ecs_cluster.main.name
      TASK_DEFINITION   = aws_ecs_task_definition.sns_publisher.family
      SUBNET_ID         = aws_subnet.public.id
      SECURITY_GROUP_ID = aws_security_group.ecs_tasks.id
    }
  }

  tags = {
    Name        = "unleash-assessment-dispatcher-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# CloudWatch Log Groups
resource "aws_cloudwatch_log_group" "greeter" {
  name              = "/aws/lambda/unleash-assessment-greeter-${var.region}"
  retention_in_days = 7

  tags = {
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

resource "aws_cloudwatch_log_group" "dispatcher" {
  name              = "/aws/lambda/unleash-assessment-dispatcher-${var.region}"
  retention_in_days = 7

  tags = {
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

resource "aws_cloudwatch_log_group" "ecs_tasks" {
  name              = "/ecs/unleash-assessment-${var.region}"
  retention_in_days = 7

  tags = {
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# ECS Cluster
resource "aws_ecs_cluster" "main" {
  name = "unleash-assessment-cluster-${var.region}"

  tags = {
    Name        = "unleash-assessment-cluster-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# ECS Task Definition for SNS publisher
resource "aws_ecs_task_definition" "sns_publisher" {
  family                   = "unleash-assessment-sns-publisher-${var.region}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "256"
  memory                   = "512"
  execution_role_arn       = aws_iam_role.ecs_task_execution.arn
  task_role_arn            = aws_iam_role.ecs_task.arn

  container_definitions = jsonencode([{
    name  = "sns-publisher"
    image = "amazon/aws-cli:latest"
    command = [
      "sns", "publish",
      "--topic-arn", var.unleash_sns_topic_arn,
      "--subject", "Unleash Assessment - ECS Task - ${var.region}",
      "--message", jsonencode({
        email  = var.user_email
        source = "ECS"
        region = var.region
        repo   = var.github_repo
      }),
      "--region", "us-east-1"
    ]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.ecs_tasks.name
        "awslogs-region"        = var.region
        "awslogs-stream-prefix" = "ecs"
      }
    }
  }])

  tags = {
    Name        = "unleash-assessment-sns-publisher-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Local values for cleaner resource configuration
locals {
  # Extract user pool ID from ARN: arn:aws:cognito-idp:region:account:userpool/us-east-1_xxxxx
  user_pool_id = element(reverse(split("/", var.cognito_user_pool_arn)), 0)
}

# API Gateway HTTP API
resource "aws_apigatewayv2_api" "main" {
  name          = "unleash-assessment-api-${var.region}"
  protocol_type = "HTTP"

  cors_configuration {
    allow_origins = ["*"]
    allow_methods = ["GET", "POST", "OPTIONS"]
    allow_headers = ["authorization", "content-type"]
    max_age       = 300
  }

  tags = {
    Name        = "unleash-assessment-api-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Cognito Authorizer
resource "aws_apigatewayv2_authorizer" "cognito" {
  api_id           = aws_apigatewayv2_api.main.id
  authorizer_type  = "JWT"
  identity_sources = ["$request.header.Authorization"]
  name             = "cognito-authorizer"

  jwt_configuration {
    audience = [var.cognito_user_pool_client_id]
    issuer   = "https://cognito-idp.us-east-1.amazonaws.com/${local.user_pool_id}"
  }
}

# Lambda integrations
resource "aws_apigatewayv2_integration" "greeter" {
  api_id                 = aws_apigatewayv2_api.main.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.greeter.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_integration" "dispatcher" {
  api_id                 = aws_apigatewayv2_api.main.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.dispatcher.invoke_arn
  payload_format_version = "2.0"
}

# API Routes
resource "aws_apigatewayv2_route" "greet" {
  api_id             = aws_apigatewayv2_api.main.id
  route_key          = "GET /greet"
  authorization_type = "JWT"
  authorizer_id      = aws_apigatewayv2_authorizer.cognito.id
  target             = "integrations/${aws_apigatewayv2_integration.greeter.id}"
}

resource "aws_apigatewayv2_route" "dispatch" {
  api_id             = aws_apigatewayv2_api.main.id
  route_key          = "GET /dispatch"
  authorization_type = "JWT"
  authorizer_id      = aws_apigatewayv2_authorizer.cognito.id
  target             = "integrations/${aws_apigatewayv2_integration.dispatcher.id}"
}

# API Stage
resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.main.id
  name        = "$default"
  auto_deploy = true

  tags = {
    Name        = "unleash-assessment-api-stage-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Lambda permissions for API Gateway
resource "aws_lambda_permission" "greeter" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.greeter.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.main.execution_arn}/*/*/greet"
}

resource "aws_lambda_permission" "dispatcher" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.dispatcher.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.main.execution_arn}/*/*/dispatch"
}
