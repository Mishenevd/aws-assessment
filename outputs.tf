output "cognito_user_pool_id" {
  description = "Cognito User Pool ID"
  value       = module.cognito.user_pool_id
}

output "cognito_user_pool_client_id" {
  description = "Cognito User Pool Client ID"
  value       = module.cognito.user_pool_client_id
}

output "us_east_1_api_endpoint" {
  description = "API Gateway endpoint in us-east-1"
  value       = module.regional_stack_us_east_1.api_endpoint
}

output "eu_west_1_api_endpoint" {
  description = "API Gateway endpoint in eu-west-1"
  value       = module.regional_stack_eu_west_1.api_endpoint
}

output "test_user_credentials" {
  description = "Test user credentials (temporary password will be sent to email)"
  value = {
    username = var.user_email
    note     = "Check your email for temporary password and change it on first login"
  }
  sensitive = true
}
