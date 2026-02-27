resource "aws_cognito_user_pool" "main" {
  name = "unleash-assessment-pool"

  # Password policy
  password_policy {
    minimum_length                   = 8
    require_lowercase                = true
    require_numbers                  = true
    require_symbols                  = true
    require_uppercase                = true
    temporary_password_validity_days = 7
  }

  # Auto-verified attributes
  auto_verified_attributes = ["email"]

  # Email configuration
  email_configuration {
    email_sending_account = "COGNITO_DEFAULT"
  }

  # Account recovery
  account_recovery_setting {
    recovery_mechanism {
      name     = "verified_email"
      priority = 1
    }
  }

  # User attributes
  schema {
    attribute_data_type      = "String"
    name                     = "email"
    required                 = true
    mutable                  = true
    developer_only_attribute = false

    string_attribute_constraints {
      min_length = 1
      max_length = 256
    }
  }

  tags = {
    Project     = "unleash-assessment"
    Environment = "test"
  }
}

resource "aws_cognito_user_pool_client" "main" {
  name         = "unleash-assessment-client"
  user_pool_id = aws_cognito_user_pool.main.id

  # Allow authentication flows
  explicit_auth_flows = [
    "ALLOW_USER_PASSWORD_AUTH",
    "ALLOW_REFRESH_TOKEN_AUTH",
    "ALLOW_USER_SRP_AUTH"
  ]

  # Token validity
  access_token_validity  = 60 # minutes
  id_token_validity      = 60 # minutes
  refresh_token_validity = 30 # days

  token_validity_units {
    access_token  = "minutes"
    id_token      = "minutes"
    refresh_token = "days"
  }

  # No client secret for simplicity
  generate_secret = false

  # Prevent user existence errors
  prevent_user_existence_errors = "ENABLED"
}

resource "aws_cognito_user" "test_user" {
  user_pool_id = aws_cognito_user_pool.main.id
  username     = var.user_email

  attributes = {
    email          = var.user_email
    email_verified = "true"
  }

  # Temporary password will be sent to email
  temporary_password = random_password.temp_password.result

  lifecycle {
    ignore_changes = [
      temporary_password,
      password
    ]
  }
}

resource "random_password" "temp_password" {
  length  = 16
  special = true
  upper   = true
  lower   = true
  numeric = true
}
