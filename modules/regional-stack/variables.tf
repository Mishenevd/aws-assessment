variable "region" {
  description = "AWS region for this deployment"
  type        = string
}

variable "cognito_user_pool_arn" {
  description = "ARN of the centralized Cognito User Pool"
  type        = string
}

variable "cognito_user_pool_client_id" {
  description = "Client ID of the Cognito User Pool"
  type        = string
}

variable "user_email" {
  description = "Email address for SNS notifications"
  type        = string
}

variable "github_repo" {
  description = "GitHub repository URL"
  type        = string
}

variable "unleash_sns_topic_arn" {
  description = "Unleash live SNS topic ARN"
  type        = string
}
