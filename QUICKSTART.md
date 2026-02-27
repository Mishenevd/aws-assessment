# Quick Start Guide

Get up and running with the Unleash Assessment in under 5 minutes.

## Prerequisites

```bash
# Verify installations (or run: make check)
terraform --version  # Should be 1.6+
python3 --version    # Should be 3.11+
aws --version        # AWS CLI v2
make --version       # GNU Make

# Verify AWS credentials
aws sts get-caller-identity
```

## Deploy in 5 Steps

### 1. Configure Variables

```bash
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars`:
```hcl
user_email  = "your-email@example.com"
github_repo = "https://github.com/your-username/aws-assessment"
```

### 2. Check Prerequisites

```bash
make check
```

### 3. Deploy Infrastructure

**Option A: Using Makefile (Recommended)**
```bash
make apply
```

**Option B: Manual Deployment**
```bash
terraform init
terraform plan
terraform apply
```

### 4. Set Permanent Password

**Option A: Using Makefile (Interactive)**
```bash
make set-password
```

**Option B: Manual**
```bash
aws cognito-idp admin-set-user-password \
  --user-pool-id $(terraform output -raw cognito_user_pool_id) \
  --username your-email@example.com \
  --password YourSecurePassword123! \
  --permanent \
  --region us-east-1
```

### 5. Run Tests

**Option A: Using Makefile (Recommended)**
```bash
make test
```

**Option B: Manual Testing**
```bash
pip install -r test/requirements.txt
python test/test_deployment.py \
  --user-pool-id $(terraform output -raw cognito_user_pool_id) \
  --client-id $(terraform output -raw cognito_user_pool_client_id) \
  --username your-email@example.com \
  --password YourSecurePassword123! \
  --us-east-1-url $(terraform output -raw us_east_1_api_endpoint) \
  --eu-west-1-url $(terraform output -raw eu_west_1_api_endpoint)
```

### 6. Verify & Teardown

```bash
# Check your email for 4 SNS messages from Unleash Live

# Destroy infrastructure (interactive)
make destroy
```

## Ultra-Fast Deployment (Using Makefile)

```bash
# Configure tfvars first, then:
make check && \
make apply && \
make set-password && \
make test && \
make destroy
```

## Makefile Commands

```bash
make help           # Show all available commands
make check          # Verify prerequisites
make init           # Initialize Terraform
make validate       # Validate configuration
make unit-test      # Run Lambda unit tests
make plan           # Generate Terraform plan
make apply          # Deploy infrastructure
make outputs        # Show deployment outputs
make set-password   # Configure Cognito password (interactive)
make test           # Run integration tests (interactive)
make destroy        # Tear down infrastructure (interactive)
make clean          # Clean temporary files
make security-scan  # Run tfsec and checkov
make fmt            # Format Terraform files
make lint           # Lint Python code
```

## Expected Output

### Deployment
```
Apply complete! Resources: 45 added, 0 changed, 0 destroyed.

Outputs:

cognito_user_pool_client_id = "abc123..."
cognito_user_pool_id = "us-east-1_xyz789"
eu_west_1_api_endpoint = "https://xyz789.execute-api.eu-west-1.amazonaws.com"
us_east_1_api_endpoint = "https://abc123.execute-api.us-east-1.amazonaws.com"
```

### Testing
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

✅ Region: us-east-1 | Endpoint: /dispatch
   Status Code: 200
   Latency: 523.44 ms
   ✅ Region Validation: us-east-1 (expected: us-east-1)

✅ Region: eu-west-1 | Endpoint: /greet
   Status Code: 200
   Latency: 412.15 ms
   ✅ Region Validation: eu-west-1 (expected: eu-west-1)

✅ Region: eu-west-1 | Endpoint: /dispatch
   Status Code: 200
   Latency: 687.21 ms
   ✅ Region Validation: eu-west-1 (expected: eu-west-1)

================================================================================
✨ Summary: 4/4 tests passed
✨ Region validations: 4/4 correct
================================================================================
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `make: command not found` | Install make (macOS: `xcode-select --install`, Linux: `apt install build-essential`) |
| `terraform: command not found` | Install Terraform from https://terraform.io |
| AWS credentials error | Run `aws configure` |
| Password change fails | Add `--no-cli-pager` flag |
| 403 from API | Token expired, re-run test script |
| ECS task fails | Check CloudWatch logs in AWS console |

## What Gets Created

**us-east-1 (N. Virginia)**
- Cognito User Pool + Client + Test User
- API Gateway HTTP API
- 2 Lambda Functions (Greeter, Dispatcher)
- DynamoDB Table
- ECS Fargate Cluster + Task Definition
- VPC, Subnet, Security Group
- IAM Roles (4x)

**eu-west-1 (Ireland)**
- Same as us-east-1, except Cognito

**Total Resources**: ~45

## Cost

- **Testing**: < $0.50
- **If left running**: ~$5/month

⚠️ **Always run `make destroy` after testing!**

## Next Steps

1. ✅ Verify SNS messages received
2. ✅ Push code to GitHub
3. ✅ Destroy infrastructure
4. ✅ Submit repository URL to Unleash Live

## Need Help?

- 📖 Full documentation: `README.md`
- ✅ Detailed checklist: `DEPLOYMENT_CHECKLIST.md`
- 💻 All commands: `make help`
- 🔧 Check setup: `make check`

---

**Time to Complete**: 25-40 minutes (with Makefile: 15-25 minutes)
