# Unleash Live - AWS DevOps Assessment

This repository contains the infrastructure-as-code (IaC) implementation for the Unleash Live DevOps Engineer assessment. The solution deploys a multi-region serverless architecture on AWS using Terraform, featuring centralized authentication, regional compute resources, and automated testing.

## Architecture Overview

### Components

**Authentication (us-east-1)**
- Amazon Cognito User Pool for centralized authentication
- JWT-based authorization across all regions

**Regional Deployments (us-east-1 & eu-west-1)**
- API Gateway HTTP API with Cognito authorizer
- Two Lambda functions (Greeter & Dispatcher)
- DynamoDB table for greeting logs
- ECS Fargate cluster with cost-optimized networking
- VPC with public subnet (no NAT gateway for cost savings)

### Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                     us-east-1 (N. Virginia)                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────────┐                                          │
│  │  Cognito Pool    │◄──────────┐                              │
│  │  (Centralized)   │           │                              │
│  └──────────────────┘           │                              │
│                                  │                              │
│  ┌──────────────────────────────┴──────────────────────┐      │
│  │            API Gateway (HTTP API)                    │      │
│  │         JWT Authorizer (/greet, /dispatch)          │      │
│  └───────────────┬──────────────────┬───────────────────┘      │
│                  │                  │                           │
│         ┌────────▼────────┐  ┌─────▼──────┐                   │
│         │  Lambda Greeter │  │  Dispatcher│                    │
│         │  (Python 3.11)  │  │  (Python)  │                    │
│         └────────┬─────────┘  └─────┬──────┘                   │
│                  │                   │                          │
│         ┌────────▼─────────┐  ┌─────▼──────────────┐          │
│         │  DynamoDB Table  │  │  ECS Fargate Task  │          │
│         │  (Greeting Logs) │  │  (SNS Publisher)   │          │
│         └──────────────────┘  └────────────────────┘          │
│                  │                   │                          │
│                  └──────┬────────────┘                          │
│                         │                                       │
│                  ┌──────▼──────────┐                           │
│                  │  SNS Topic      │                            │
│                  │  (Unleash)      │                            │
│                  └─────────────────┘                            │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                     eu-west-1 (Ireland)                         │
├─────────────────────────────────────────────────────────────────┤
│  [Same architecture as us-east-1, except Cognito]              │
│                                                                 │
│  - API Gateway with JWT Authorizer                             │
│  - Lambda Functions (Greeter & Dispatcher)                     │
│  - DynamoDB Table                                              │
│  - ECS Fargate Cluster                                         │
│  - VPC with Public Subnet                                      │
└─────────────────────────────────────────────────────────────────┘
```

## Tech Stack

- **IaC**: Terraform 1.6+
- **Cloud Provider**: AWS
- **Languages**: Python 3.11
- **CI/CD**: GitHub Actions
- **Security Scanning**: tfsec, Checkov

## Project Structure

```
.
├── main.tf                      # Root module with multi-region providers
├── variables.tf                 # Input variables
├── outputs.tf                   # Stack outputs
├── terraform.tfvars.example     # Example variables file
├── modules/
│   ├── cognito/                 # Centralized authentication (us-east-1)
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── regional-stack/          # Reusable regional deployment
│       ├── main.tf              # API Gateway, Lambda, DynamoDB, ECS
│       ├── iam.tf               # IAM roles and policies
│       ├── network.tf           # VPC, subnet, security groups
│       ├── variables.tf
│       └── outputs.tf
├── lambda/
│   ├── requirements-test.txt    # Test dependencies
│   ├── greeter/
│   │   ├── handler.py           # /greet endpoint logic
│   │   └── test_handler.py      # Unit tests for greeter
│   └── dispatcher/
│       ├── handler.py           # /dispatch endpoint logic
│       └── test_handler.py      # Unit tests for dispatcher
├── test/
│   ├── test_deployment.py       # Integration test script
│   └── requirements.txt         # Integration test dependencies
├── .github/
│   └── workflows/
│       └── deploy.yml           # CI/CD pipeline with tests & security
├── Makefile                     # Automation targets
├── README.md                    # Full documentation
└── QUICKSTART.md                # Quick start guide
```

## Prerequisites

- AWS Account with appropriate permissions
- Terraform 1.6 or later
- Python 3.11 or later
- AWS CLI configured with credentials
- Make (usually pre-installed on macOS/Linux)
- An email address for Cognito user creation

## Quick Start with Makefile

The project includes a Makefile for streamlined deployment:

```bash
# Check prerequisites
make check

# View all available commands
make help

# Complete deployment workflow
make init      # Initialize Terraform
make apply     # Deploy infrastructure
make set-password  # Configure Cognito password
make test      # Run integration tests
make destroy   # Tear down infrastructure
```

## Deployment Instructions (Manual)

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd unleash-assessment
```

### 2. Configure Variables

Create a `terraform.tfvars` file:

```bash
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars`:

```hcl
user_email  = "your-email@example.com"
github_repo = "https://github.com/your-username/aws-assessment"
```

### 3. Initialize Terraform

```bash
terraform init
```

### 4. Validate Configuration

```bash
terraform validate
terraform fmt -check -recursive
```

### 5. Review Plan

```bash
terraform plan
```

### 6. Deploy Infrastructure

```bash
terraform apply
```

Type `yes` when prompted.

**Note**: The temporary password for your Cognito user will be generated. You'll need to retrieve it:

```bash
terraform output -json | jq -r '.test_user_credentials.value'
```

### 7. Retrieve Outputs

```bash
# Get Cognito details
terraform output cognito_user_pool_id
terraform output cognito_user_pool_client_id

# Get API endpoints
terraform output us_east_1_api_endpoint
terraform output eu_west_1_api_endpoint

# Get temporary password (marked as sensitive)
terraform output -json test_user_credentials
```

### 8. Change Temporary Password

Before running tests, you must change the temporary password:

```bash
aws cognito-idp admin-set-user-password \
  --user-pool-id <USER_POOL_ID> \
  --username <YOUR_EMAIL> \
  --password <NEW_PERMANENT_PASSWORD> \
  --permanent \
  --region us-east-1
```

## Testing

### Testing Strategy

The project implements a comprehensive multi-layered testing approach:

- **Unit Tests**: Test Lambda functions in isolation with mocked AWS services
- **Integration Tests**: End-to-end tests that verify the entire deployment
- **Security Scanning**: Static analysis of Terraform IaC for security issues

### Lambda Unit Tests

Test individual Lambda functions using `pytest` and `moto` (AWS service mocking):

```bash
# Run all Lambda unit tests
make unit-test

# Or run individually
cd lambda/dispatcher && pytest test_handler.py -v
cd lambda/greeter && pytest test_handler.py -v
```

**Test files:**
- `lambda/dispatcher/test_handler.py` - 5 test cases for ECS dispatch
- `lambda/greeter/test_handler.py` - 8 test cases for DynamoDB/SNS operations

**Coverage:**
- Success and error scenarios
- AWS service mocking (ECS, DynamoDB, SNS)
- Response validation and CORS headers
- User context extraction

### Integration Tests

End-to-end tests that verify the complete deployment:

```bash
# Using Makefile (interactive)
make test

# Manual execution
pip install -r test/requirements.txt
python test/test_deployment.py \
  --user-pool-id <USER_POOL_ID> \
  --client-id <CLIENT_ID> \
  --username <YOUR_EMAIL> \
  --password <YOUR_PASSWORD> \
  --us-east-1-url <US_EAST_1_API_URL> \
  --eu-west-1-url <EU_WEST_1_API_URL>
```

**What the test does:**

1. **Authentication**: Authenticates with Cognito and retrieves JWT token
2. **Concurrent Testing**: Makes concurrent calls to both regions
3. **Endpoint Testing**: Tests `/greet` and `/dispatch` endpoints
4. **Latency Measurement**: Measures and compares response times
5. **Region Validation**: Verifies response region matches expected region

### Expected Output

```
🔐 Authenticating with Cognito...
✅ Authentication successful!

🚀 Testing endpoints concurrently across regions...

================================================================================
📊 TEST RESULTS
================================================================================

✅ Region: us-east-1 | Endpoint: /greet
   Status Code: 200
   Latency: 245.32 ms
   ✅ Region Validation: us-east-1 (expected: us-east-1)
   ...

================================================================================
📈 LATENCY COMPARISON
================================================================================

/greet endpoint:
   us-east-1: 245.32 ms
   eu-west-1: 412.15 ms

/dispatch endpoint:
   us-east-1: 523.44 ms
   eu-west-1: 687.21 ms

================================================================================
✨ Summary: 4/4 tests passed
✨ Region validations: 4/4 correct
================================================================================
```

## Multi-Region Provider Setup

The Terraform configuration uses provider aliases to deploy to multiple regions:

```hcl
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
```

### Module Instantiation

The `regional-stack` module is instantiated twice with different providers:

```hcl
# Regional deployment in us-east-1
module "regional_stack_us_east_1" {
  source = "./modules/regional-stack"
  providers = {
    aws = aws.us_east_1
  }
  # ... variables
}

# Regional deployment in eu-west-1
module "regional_stack_eu_west_1" {
  source = "./modules/regional-stack"
  providers = {
    aws = aws.eu_west_1
  }
  # ... variables
}
```

This pattern allows:
- **Modularity**: Single module definition deployed to multiple regions
- **Consistency**: Identical infrastructure in each region
- **Maintainability**: Changes propagate to all regions automatically
- **Scalability**: Easy to add more regions by instantiating the module again

## CI/CD Pipeline

The GitHub Actions workflow (`.github/workflows/deploy.yml`) provides automated testing, security scanning, and deployment:

### Workflow Jobs

1. **Lint and Validate**
   - Terraform format checking
   - Terraform validation
   - Python linting with pylint

2. **Lambda Unit Tests** ✨
   - Runs unit tests for both Lambda functions
   - Generates code coverage reports
   - Uploads coverage to Codecov
   - **Blocks deployment if tests fail**

3. **Security Scan** ✨
   - **tfsec**: Terraform security analysis (MEDIUM+ severity)
   - **Checkov**: IaC security and compliance scanning
   - Uploads SARIF results to GitHub Security tab
   - **Blocks deployment on security findings** (`soft_fail: false`)
   - Provides detailed security alerts in PRs

4. **Plan** (Pull Requests only)
   - Generates Terraform plan
   - Uploads plan as artifact
   - Shows infrastructure changes in PR

5. **Deploy** (Push to main/master or manual trigger)
   - Applies Terraform configuration
   - Extracts and saves deployment outputs
   - Requires passing unit tests and security scans

6. **Integration Tests** ✨ (Post-deployment)
   - Automatically sets Cognito password (if secret configured)
   - Runs end-to-end tests across both regions
   - Validates authentication, endpoints, and regional routing
   - **Fully automated when COGNITO_PASSWORD is configured**

7. **Destroy** (Manual trigger with approval)
   - Requires environment approval
   - Tears down all infrastructure
   - Prevents accidental destruction

### Required GitHub Secrets

Configure these in repository Settings → Secrets and variables → Actions:

| Secret | Required | Purpose |
|--------|----------|---------|
| `AWS_ACCESS_KEY_ID` | Yes | AWS credentials for deployment |
| `AWS_SECRET_ACCESS_KEY` | Yes | AWS credentials for deployment |
| `USER_EMAIL` | Yes | Email for Cognito user creation |
| `COGNITO_PASSWORD` | Optional | Enables automated integration tests |

### Enabling Automated Integration Tests

To enable fully automated integration tests in CI/CD:

1. Deploy infrastructure and set a permanent password locally:
   ```bash
   make apply
   make set-password
   ```

2. Add the password to GitHub Secrets:
   - Navigate to repository → Settings → Secrets and variables → Actions
   - Click "New repository secret"
   - Name: `COGNITO_PASSWORD`
   - Value: Your permanent password
   - Click "Add secret"

3. Next deployment will automatically run integration tests!

### Security Tab Integration

Security scan results are automatically uploaded to GitHub's Security tab:
- Navigate to repository → Security → Code scanning alerts
- View categorized findings from tfsec and Checkov
- Track security issues over time
- Get detailed remediation guidance for each finding
- See security status directly in PRs

## Cost Optimization

### Strategies Implemented

1. **No NAT Gateway**: ECS Fargate tasks run in public subnet with public IP
   - Savings: ~$32/month per NAT Gateway (×2 regions = $64/month)

2. **Pay-Per-Request DynamoDB**: No provisioned capacity
   - Costs only for actual usage

3. **Small Fargate Tasks**: 256 CPU / 512 MB memory
   - Minimal compute footprint

4. **Short Log Retention**: 7 days for CloudWatch Logs
   - Reduces storage costs

5. **Lambda Optimization**: 30-second timeout, minimal memory
   - Pay only for actual execution time

### Estimated Monthly Cost

- **Cognito**: Free tier (50,000 MAUs)
- **API Gateway**: ~$1/million requests
- **Lambda**: Free tier (1M requests, 400K GB-seconds)
- **DynamoDB**: Free tier (25 GB, 25 WCU, 25 RCU)
- **ECS Fargate**: ~$0.01 per task run (256 CPU/512 MB)
- **VPC**: Free (no NAT gateway)

**Total**: ~$0-5/month for light testing usage

## Security Features

### IAM Best Practices

- **Least Privilege**: Each role has minimum required permissions
- **No Wildcards**: Specific resource ARNs in policies
- **Separate Roles**: Distinct roles for Lambda, ECS execution, and ECS tasks

### Network Security

- **Security Groups**: Restrictive egress rules (HTTPS only)
- **No Ingress**: ECS tasks don't accept inbound traffic
- **VPC Isolation**: Resources deployed in dedicated VPC

### Authentication

- **JWT Tokens**: Secure API authorization via Cognito
- **Token Expiry**: 60-minute access token validity
- **Strong Password Policy**: Enforced through Cognito

## Verification

After running the test script successfully, the Unleash Live SNS topic will receive messages with:

```json
{
  "email": "your-email@example.com",
  "source": "Lambda",
  "region": "us-east-1",
  "repo": "https://github.com/your-username/aws-assessment"
}
```

```json
{
  "email": "your-email@example.com",
  "source": "ECS",
  "region": "us-east-1",
  "repo": "https://github.com/your-username/aws-assessment"
}
```

(Similar messages from eu-west-1)

## Teardown

**IMPORTANT**: To avoid ongoing AWS charges, destroy the infrastructure after testing:

```bash
terraform destroy
```

Type `yes` when prompted.

Verify all resources are deleted:

```bash
# Check Lambda functions
aws lambda list-functions --region us-east-1 | grep unleash-assessment
aws lambda list-functions --region eu-west-1 | grep unleash-assessment

# Check API Gateways
aws apigatewayv2 get-apis --region us-east-1 | grep unleash-assessment
aws apigatewayv2 get-apis --region eu-west-1 | grep unleash-assessment

# Check ECS clusters
aws ecs list-clusters --region us-east-1 | grep unleash-assessment
aws ecs list-clusters --region eu-west-1 | grep unleash-assessment
```

## Troubleshooting

### Cognito Password Issues

If you can't authenticate:

```bash
# Reset password
aws cognito-idp admin-set-user-password \
  --user-pool-id <USER_POOL_ID> \
  --username <YOUR_EMAIL> \
  --password <NEW_PASSWORD> \
  --permanent \
  --region us-east-1
```

### API Gateway 403 Errors

- Verify JWT token is valid (not expired)
- Check Cognito authorizer configuration
- Ensure `Authorization` header is set correctly

### ECS Task Failures

Check CloudWatch Logs:

```bash
aws logs tail /ecs/unleash-assessment-us-east-1 --follow --region us-east-1
```

Common issues:
- IAM permissions for SNS publish
- Network connectivity (security group, subnet)
- Task definition misconfiguration

### Terraform State Issues

If state becomes corrupted:

```bash
# Backup state
cp terraform.tfstate terraform.tfstate.backup

# Refresh state
terraform refresh

# If needed, import resources manually
terraform import <resource_type>.<resource_name> <resource_id>
```

## Development

### Adding New Regions

To add another region (e.g., ap-southeast-1):

1. Add provider alias in `main.tf`:

```hcl
provider "aws" {
  alias  = "ap_southeast_1"
  region = "ap-southeast-1"
}
```

2. Instantiate regional stack module:

```hcl
module "regional_stack_ap_southeast_1" {
  source = "./modules/regional-stack"
  providers = {
    aws = aws.ap_southeast_1
  }
  region                    = "ap-southeast-1"
  cognito_user_pool_arn     = module.cognito.user_pool_arn
  cognito_user_pool_client_id = module.cognito.user_pool_client_id
  user_email                = var.user_email
  github_repo               = var.github_repo
  unleash_sns_topic_arn     = var.unleash_sns_topic_arn
}
```

3. Add output:

```hcl
output "ap_southeast_1_api_endpoint" {
  description = "API Gateway endpoint in ap-southeast-1"
  value       = module.regional_stack_ap_southeast_1.api_endpoint
}
```

### Modifying Lambda Functions

1. Edit handler code in `lambda/greeter/handler.py` or `lambda/dispatcher/handler.py`
2. Run `terraform apply` - Terraform will detect source code changes and redeploy

### Testing Locally

```bash
# Run Lambda unit tests
make unit-test

# Validate Terraform
terraform fmt -recursive
terraform validate

# Lint Python
make lint
# or manually:
pylint lambda/greeter/handler.py
pylint lambda/dispatcher/handler.py
pylint test/test_deployment.py

# Security scan
make security-scan
# or manually:
tfsec . --minimum-severity MEDIUM
checkov -d . --framework terraform
```

## License

This project is created for the Unleash Live DevOps Engineer assessment.

## Contact

For questions about this assessment, please contact the Unleash Live recruiting team.

---

**Built with** ❤️ **for Unleash Live**
