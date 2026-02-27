# IAM role for Greeter Lambda
resource "aws_iam_role" "greeter_lambda" {
  name = "unleash-assessment-greeter-lambda-${var.region}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "lambda.amazonaws.com"
      }
    }]
  })

  tags = {
    Name        = "unleash-assessment-greeter-lambda-role-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Policy for Greeter Lambda
resource "aws_iam_role_policy" "greeter_lambda" {
  name = "greeter-lambda-policy"
  role = aws_iam_role.greeter_lambda.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:PutItem"
        ]
        Resource = aws_dynamodb_table.greeting_logs.arn
      },
      {
        Effect = "Allow"
        Action = [
          "sns:Publish"
        ]
        Resource = var.unleash_sns_topic_arn
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "${aws_cloudwatch_log_group.greeter.arn}:*"
      }
    ]
  })
}

# IAM role for Dispatcher Lambda
resource "aws_iam_role" "dispatcher_lambda" {
  name = "unleash-assessment-dispatcher-lambda-${var.region}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "lambda.amazonaws.com"
      }
    }]
  })

  tags = {
    Name        = "unleash-assessment-dispatcher-lambda-role-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Policy for Dispatcher Lambda
resource "aws_iam_role_policy" "dispatcher_lambda" {
  name = "dispatcher-lambda-policy"
  role = aws_iam_role.dispatcher_lambda.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ecs:RunTask"
        ]
        Resource = aws_ecs_task_definition.sns_publisher.arn
        Condition = {
          ArnEquals = {
            "ecs:cluster" = aws_ecs_cluster.main.arn
          }
        }
      },
      {
        Effect = "Allow"
        Action = [
          "iam:PassRole"
        ]
        Resource = [
          aws_iam_role.ecs_task_execution.arn,
          aws_iam_role.ecs_task.arn
        ]
        Condition = {
          StringEquals = {
            "iam:PassedToService" = "ecs-tasks.amazonaws.com"
          }
        }
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "${aws_cloudwatch_log_group.dispatcher.arn}:*"
      }
    ]
  })
}

# IAM role for ECS task execution (pulling images, logging)
resource "aws_iam_role" "ecs_task_execution" {
  name = "unleash-assessment-ecs-exec-${var.region}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "ecs-tasks.amazonaws.com"
      }
    }]
  })

  tags = {
    Name        = "unleash-assessment-ecs-exec-role-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Attach AWS managed policy for ECS task execution
resource "aws_iam_role_policy_attachment" "ecs_task_execution" {
  role       = aws_iam_role.ecs_task_execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

# IAM role for ECS task (application permissions)
resource "aws_iam_role" "ecs_task" {
  name = "unleash-assessment-ecs-task-${var.region}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "ecs-tasks.amazonaws.com"
      }
    }]
  })

  tags = {
    Name        = "unleash-assessment-ecs-task-role-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Policy for ECS task to publish to SNS
resource "aws_iam_role_policy" "ecs_task" {
  name = "ecs-task-policy"
  role = aws_iam_role.ecs_task.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "sns:Publish"
        ]
        Resource = var.unleash_sns_topic_arn
      }
    ]
  })
}
