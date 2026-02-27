terraform {
  required_version = ">= 1.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.0"
    }
  }
}

# Primary region provider (us-east-1)
provider "aws" {
  alias  = "us_east_1"
  region = "us-east-1"
}

# Secondary region provider (eu-west-1)
provider "aws" {
  alias  = "eu_west_1"
  region = "eu-west-1"
}

# Cognito User Pool (centralized in us-east-1)
module "cognito" {
  source = "./modules/cognito"
  providers = {
    aws = aws.us_east_1
  }
  user_email = var.user_email
}

# Regional deployment in us-east-1
module "regional_stack_us_east_1" {
  source = "./modules/regional-stack"
  providers = {
    aws = aws.us_east_1
  }

  region                      = "us-east-1"
  cognito_user_pool_arn       = module.cognito.user_pool_arn
  cognito_user_pool_client_id = module.cognito.user_pool_client_id
  user_email                  = var.user_email
  github_repo                 = var.github_repo
  unleash_sns_topic_arn       = var.unleash_sns_topic_arn
}

# Regional deployment in eu-west-1
module "regional_stack_eu_west_1" {
  source = "./modules/regional-stack"
  providers = {
    aws = aws.eu_west_1
  }

  region                      = "eu-west-1"
  cognito_user_pool_arn       = module.cognito.user_pool_arn
  cognito_user_pool_client_id = module.cognito.user_pool_client_id
  user_email                  = var.user_email
  github_repo                 = var.github_repo
  unleash_sns_topic_arn       = var.unleash_sns_topic_arn
}
