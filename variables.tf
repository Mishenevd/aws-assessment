variable "user_email" {
  description = "Email address for Cognito test user and SNS notifications"
  type        = string
}

variable "github_repo" {
  description = "GitHub repository URL for this assessment"
  type        = string
}

variable "unleash_sns_topic_arn" {
  description = "Unleash live SNS topic ARN for verification"
  type        = string
}
